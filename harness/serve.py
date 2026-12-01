#!/usr/bin/env python3
"""verify-first-ple: a PLE agent harness built around deterministic verification.

Pipeline (one model, five stages, time-boxed against the task deadline):

  1. PLAN (read-only tools) — explore the project, classify the domain and
     grading shape, write a plan naming every deliverable, its path/format,
     the engineering method, and how the result will be checked.
  2. WORK — execute the plan. Arithmetic lives in a ``calc*.py`` script the
     worker writes and runs; numbers in reports are quoted from its output,
     never typed by hand.
  3. DETERMINISTIC VERIFY — ``verify.py`` (copied into the task container,
     run, then removed) re-runs the calc script and diffs every number
     against the deliverables; it also checks existence, placeholders,
     and CSV/JSON parseability. No model call, no judgement — just facts.
  4. LLM VERIFY — a fresh conversation (instruction + plan + worker summary
     only) returns PASS or a numbered issue list.
  5. FIX — up to two rounds feeding verifier issues back to the worker.

Design choices that matter for engineering tasks (see README.md / writeup):
  * compute with code, quote from code output — the single biggest source
    of rubric-task failure in our local runs was a number in the prose
    disagreeing with the script that produced it;
  * a recompute gate the model cannot talk its way past;
  * MCP tools are exposed to the model when the task offers MCP servers
    (documents / spreadsheets / CAD), instead of ignoring them;
  * the harness never crashes a task without a summary: ``final_message``
    is updated after every stage, and every failure path ends in ``done``.

Model access: OpenAI-compatible Chat Completions over plain ``urllib``
(no SDK), reading ``OPENAI_BASE_URL`` / ``OPENAI_API_KEY`` (falling back
to ``MODEL_BASE_URL`` / ``MODEL_API_KEY``) and ``MODEL_NAME`` exactly as
the evaluator injects them. No provider-hosted tools, no web search,
no other host.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import time
import urllib.error
import urllib.request

import taskbridge

MODEL = os.environ.get("MODEL_NAME", "")
BASE_URL = (os.environ.get("OPENAI_BASE_URL")
            or os.environ.get("MODEL_BASE_URL", "")).rstrip("/")
API_KEY = os.environ.get("OPENAI_API_KEY") or os.environ.get("MODEL_API_KEY", "")

MAX_EFFORT_MODELS = ("claude", "glm", "gpt-6", "deepseek-v4")
EFFORT = os.environ.get("REASONING_EFFORT") or (
    "max" if any(m in MODEL.lower() for m in MAX_EFFORT_MODELS) else "high")
MAX_OUTPUT_TOKENS = int(os.environ.get("MAX_OUTPUT_TOKENS", "32000"))
MAX_TURNS = int(os.environ.get("MAX_TURNS", "120"))
VERIFY_ROUNDS = int(os.environ.get("VERIFY_ROUNDS", "2"))
WRAP_UP_SEC = 240
RESULT_CHARS = 20_000
RETRY_WAITS = (5, 15, 30, 60, 120)
MAX_NUDGES = 3
CUT_KEEP = 1000
CONTEXT_FULL = re.compile(
    r"context.?(length|window)|prompt is too long|maximum prompt length"
    r"|exceed[^.]{0,40}(token|context)", re.I)
CACHE_MARK = "claude" in MODEL.lower()

SYSTEM = """You are an expert licensed engineer working on a real project task in a \
Linux container with no internet access. Your tools act inside it, and bash starts \
in {workdir}. Read the task and every file it points to before you start. Compute \
with code, never by hand: write a calculation script (calc.py), run it, and quote \
its printed numbers in your deliverables. Write each deliverable exactly where \
and in the format the task asks, then open it again and check it. When you are \
done, reply without calling a tool: a short summary of each deliverable, where \
it is, and the key results."""

PLANNER = """You are the planner. Explore ONLY (bash + read_file; do not write \
any deliverable yet). List the project files, read the task instruction and the \
key input files, and produce a structured plan as your final reply (no tool \
call): (1) task domain and what grading will check, (2) each required \
deliverable with its exact path and format, (3) the engineering method for \
each (formulas, code clauses, standards to apply), (4) the calculation script \
to write and what RESULT lines it must print, (5) units to use everywhere, \
(6) the three most likely failure modes and how to avoid them. Be concrete: \
name files, paths, and numbers."""

WORKER = """You are the worker. Execute this plan exactly. Task instruction: \
{instruction}\n\nPlan:\n{plan}\n\nRules: compute with code (write calc.py, run \
it, quote its RESULT lines); write each deliverable at its planned path and \
format; keep a machine-readable results file next to the deliverables; when \
done, reply without a tool call with a summary: each deliverable, its path, \
and the key numbers."""

VERIFIER = """You are an independent verifier. You did NOT do this work. Task \
instruction: {instruction}\n\nPlan:\n{plan}\n\nWorker summary:\n{summary}\n\n\
Deterministic verifier report (facts, not opinions):\n{report}\n\n\
Inspect the deliverables with read-only tools (bash + read_file). Reply with \
exactly one line `PASS` if the deliverables satisfy the task, the plan, and \
the verifier report — or a numbered list of concrete issues, each naming the \
file and the fix. Do not rewrite the deliverables yourself."""

FIXER = """Fix these issues in the deliverables. Deterministic verifier \
report:\n{report}\n\nReviewer issues:\n{issues}\n\nRules: fix by editing the \
calculation script and re-running it when a number is wrong, then update the \
deliverables to match the new output. When done, reply without a tool call \
with a short summary of what changed."""


def tool(name, description, **params):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object",
                       "properties": {k: {"type": v} for k, v in params.items()},
                       "required": list(params)}}}


BASE_TOOLS = [
    tool("bash", "Run a bash command (120 s limit); return exit code and output.",
         command="string"),
    tool("read_file", "Read a text file.", path="string"),
    tool("write_file", "Create or overwrite a file; parent folders are created.",
         path="string", content="string"),
]
MCP_TOOLS = [
    tool("mcp_list_tools", "List tools of one of the task's MCP servers.",
         server="string"),
    tool("mcp_call_tool", "Call a tool on one of the task's MCP servers.",
         server="string", tool_name="string", arguments="string"),
]
READ_TOOLS = [t for t in BASE_TOOLS if t["function"]["name"] != "write_file"]


def clip(text):
    if len(text) <= RESULT_CHARS:
        return text
    half = RESULT_CHARS // 2
    return (f"{text[:half]}\n[... {len(text) - RESULT_CHARS} characters cut ...]\n"
            f"{text[-half:]}")


def marked(messages):
    if not CACHE_MARK:
        return messages
    out = list(messages)
    for i in {0, len(out) - 1}:
        m, content = out[i], out[i].get("content")
        if isinstance(content, str) and content:
            out[i] = {**m, "content": [{"type": "text", "text": content,
                                        "cache_control": {"type": "ephemeral"}}]}
        else:
            out[i] = {**m, "cache_control": {"type": "ephemeral"}}
    return out


class ModelError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def _http_post(payload: dict, timeout: float) -> dict:
    """One Chat Completions call over stdlib urllib (no SDK dependency)."""
    req = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {API_KEY}"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        raise ModelError(f"HTTP {exc.code}: {exc.read()[:500]!r}",
                         status=exc.code) from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ModelError(f"connection failed: {exc}") from None


async def ask(session, messages, tools, *, wrap_up=False):
    """Call the model with retries; returns (reply_dict, usage_dict)."""
    payload = {"model": MODEL, "messages": marked(messages),
               "tools": tools or None,
               "tool_choice": "none" if (wrap_up or not tools) else "auto",
               "reasoning_effort": EFFORT,
               "max_completion_tokens": MAX_OUTPUT_TOKENS}
    payload = {k: v for k, v in payload.items() if v is not None}
    waits = iter(RETRY_WAITS)
    while True:
        left = session.time_left()
        timeout = 1800 if left is None else max(60.0, min(1800.0, left - 60))
        try:
            data = await asyncio.to_thread(_http_post, payload, timeout)
            choice = (data.get("choices") or [{}])[0]
            return choice.get("message") or {}, data.get("usage") or {}
        except ModelError as exc:
            status = exc.status
            if status == 400 and CONTEXT_FULL.search(str(exc)):
                if await shorten(session, messages):
                    continue
                raise
            wait = next(waits, None)
            if wait is None or not (status is None or status in (408, 409, 429)
                                    or (status is not None and status >= 500)):
                raise
            await session.log(f"model call failed ({str(exc)[:200]}); retry in {wait} s")
            await asyncio.sleep(wait)


async def shorten(session, messages):
    long = [n for n, m in enumerate(messages)
            if m["role"] == "tool" and len(str(m.get("content") or "")) > 2 * CUT_KEEP]
    if not long:
        return False
    for n in long[:max(1, len(long) // 2)]:
        messages[n]["content"] = (str(messages[n]["content"])[:CUT_KEEP]
                                  + "\n[... cut to save context; run the tool again if needed]")
    await session.log(f"context full: cut {len(long[:max(1, len(long) // 2)])} old tool results")
    return True


async def run_tool(session, fn, mcp):
    """Execute one model tool call in the task container; return its text."""
    name = fn.get("name", "")
    try:
        args = json.loads(fn.get("arguments") or "{}")
        if not isinstance(args, dict):
            raise TypeError("not a JSON object")
        fn["arguments"] = json.dumps(args, allow_nan=False)
    except (TypeError, ValueError) as exc:
        fn["arguments"] = "{}"
        return f"error: the arguments are not a JSON object ({exc}); send the call again"
    try:
        if name == "bash":
            r = await session.exec(args["command"])
            return clip(f"exit code {r['exit_code']}\n{r['output']}")
        if name == "read_file":
            return clip((await session.read_file(args["path"])).decode("utf-8", "replace"))
        if name == "write_file":
            n = await session.write_file(args["path"], args["content"])
            return f"wrote {n} bytes to {args['path']}"
        if name == "mcp_list_tools":
            client = mcp.get(args["server"])
            if client is None:
                return f"error: no MCP server named {args['server']!r}"
            tools = await client.list_tools()
            # A catalog can hold hundreds of tools (~500 KB): send names +
            # one-line descriptions only, never full schemas.
            lines = [f"- {t['name']}: {t.get('description', '')[:160]}" for t in tools]
            return clip(f"{len(tools)} tools on {args['server']}:\n" + "\n".join(lines))
        if name == "mcp_call_tool":
            client = mcp.get(args["server"])
            if client is None:
                return f"error: no MCP server named {args['server']!r}"
            try:
                call_args = json.loads(args.get("arguments") or "{}")
            except ValueError:
                return "error: arguments must be a JSON object string"
            result = await client.call_tool(args["tool_name"], call_args)
            return clip(json.dumps(result)[:RESULT_CHARS])
        return f"error: there is no tool named {name}"
    except (taskbridge.TaskError, taskbridge.MCPError, KeyError, ValueError) as exc:
        return f"error: {type(exc).__name__}: {exc}"


async def agent_loop(session, messages, tools, mcp, *, deadline_share=None,
                   update_final=True):
    """Run a tool-calling loop until the model answers without a tool call.

    Returns the model's final text. ``deadline_share`` (0..1) stops the loop
    once that fraction of the task time is used, so later stages keep theirs.
    ``update_final`` is False for stages whose reply must NOT become the
    task's final message (plan, LLM verify) — only the worker/fix summaries
    are deliverable summaries.
    """
    nudges, head, turns, final_text = 0, "", 0, ""
    total = session.limits.get("agent_timeout_sec") or 0
    while True:
        turns += 1
        if turns > MAX_TURNS:
            await session.log("max turns reached; wrapping up")
            return head or final_text or "(max turns reached)"
        left = session.time_left()
        if left is not None and deadline_share is not None and total:
            used = total - left
            if used >= deadline_share * total:
                return head or final_text or "(stage time used)"
        wrap_up = left is not None and left < WRAP_UP_SEC
        if wrap_up and messages[-1:] != [{"role": "user", "content":
                                          "Time is almost up. Stop and reply with your summary."}]:
            messages.append({"role": "user",
                             "content": "Time is almost up. Stop and reply with your summary."})
        try:
            reply, usage = await asyncio.wait_for(
                ask(session, messages, tools, wrap_up=wrap_up),
                timeout=None if left is None or wrap_up else max(60.0, left - WRAP_UP_SEC))
        except asyncio.TimeoutError:
            continue
        if usage:
            details = usage.get("prompt_tokens_details") or {}
            await session.usage(MODEL, usage.get("prompt_tokens", 0),
                                usage.get("completion_tokens", 0),
                                details.get("cached_tokens", 0) or 0)
        text = head + (reply.get("content") or "")
        if text:
            final_text = text
            if update_final:
                session.final_message = text
        calls = reply.get("tool_calls") or []
        if wrap_up or not calls:
            if wrap_up or (reply.get("content") and reply.get("finish_reason") != "length") \
                    or nudges >= MAX_NUDGES:
                return final_text
            nudges, head = nudges + 1, text
            if reply.get("content"):
                messages.append({k: v for k, v in reply.items() if v is not None})
            messages.append({"role": "user", "content":
                             "Your reply was cut off; continue where it stopped."
                             if reply.get("finish_reason") == "length"
                             else "Continue the task, and finish with your summary."})
            continue
        nudges, head = 0, ""
        messages.append({k: v for k, v in reply.items() if v is not None})
        for call in calls:
            fn = call.get("function") or {}
            await session.log(f"{fn.get('name')} {str(fn.get('arguments', ''))[:200]}")
            content = await run_tool(session, fn, mcp)
            messages.append({"role": "tool", "tool_call_id": call.get("id", ""),
                             "content": content})
        if left is not None:
            messages[-1]["content"] += f"\n[{int(session.time_left() // 60)} minutes left]"


async def deterministic_verify(session):
    """Copy verify.py in, run it over the worker's deliverables, remove it.

    Returns (passed: bool, report_text: str). The worker is told to leave
    ``calc*.py`` scripts and a ``deliverables.txt`` manifest (one path per
    line) in the workdir; when either is missing the verifier still runs
    over whatever deliverables it can find, and says so.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        with open(os.path.join(here, "verify.py"), "rb") as fh:
            verifier_src = fh.read()
    except OSError as exc:
        return False, f"deterministic verifier unavailable: {exc}"
    scratch = f"{session.workdir.rstrip('/')}/.ple_verify"
    try:
        await session.write_file(f"{scratch}/verify.py", verifier_src)
        listing = await session.exec(
            f"ls {scratch} 2>/dev/null; ls *.py calc*.py 2>/dev/null; "
            f"cat deliverables.txt 2>/dev/null; "
            # Only the worker's manifest and ./output are deliverable
            # sources: a blanket find would also sweep inputs.md and other
            # project files that legitimately do not quote the results.
            f"find ./output -maxdepth 3 -name '*.md' -o -maxdepth 3 -name '*.csv' "
            f"-o -maxdepth 3 -name '*.json' 2>/dev/null | head -50")
        out = listing.get("output", "")
        calcs, deliverables = [], []
        for line in out.splitlines():
            line = line.strip()
            if line.endswith(".py") and ("calc" in line or "solve" in line):
                calcs.append(line)
            elif line.startswith("/") or line.endswith((".md", ".csv", ".json", ".pdf")):
                if ".ple_verify" not in line and line not in deliverables:
                    deliverables.append(line)
        cmd = ["python3", f"{scratch}/verify.py", "--workdir", session.workdir]
        for c in sorted(set(calcs)):
            cmd += ["--calc", c]
        for d in deliverables:
            cmd += ["--deliverable", d]
        if not deliverables:
            return False, ("deterministic verifier: no deliverables found to "
                           "check (worker left no deliverables.txt and no "
                           ".md/.csv/.json under the workdir)")
        result = await session.exec(" ".join(cmd), timeout_sec=300)
        return result["exit_code"] == 0, clip(result["output"])
    except (taskbridge.TaskError, taskbridge.Cancelled) as exc:
        return False, f"deterministic verifier failed to run: {exc}"
    finally:
        with taskbridge.contextlib.suppress(Exception):
            await session.exec(f"rm -rf {scratch}", timeout_sec=60)


async def solve(session):
    workdir = session.workdir
    # --- MCP setup -------------------------------------------------------
    mcp: dict[str, taskbridge.MCPClient] = {}
    for server in session.mcp_servers:
        name, url = server.get("name"), server.get("url")
        if name and url:
            try:
                client = taskbridge.MCPClient(session, url)
                await client.initialize()
                mcp[name] = client
                await session.log(f"MCP server ready: {name} ({url})")
            except (taskbridge.TaskError, taskbridge.MCPError) as exc:
                await session.log(f"MCP server {name} unavailable: {exc}")
    tools = BASE_TOOLS + (MCP_TOOLS if mcp else [])
    read_tools = READ_TOOLS + (MCP_TOOLS if mcp else [])

    # --- 1. Plan ---------------------------------------------------------
    await session.log("stage 1/5: plan (read-only)")
    plan_msgs = [{"role": "system", "content": SYSTEM.format(workdir=workdir)},
                 {"role": "user", "content": PLANNER + "\n\nTask:\n" + session.instruction}]
    plan = await agent_loop(session, plan_msgs, read_tools, mcp,
                            deadline_share=0.10, update_final=False)
    await session.log(f"plan done ({len(plan)} chars)")

    # --- 2. Work ---------------------------------------------------------
    await session.log("stage 2/5: work")
    work_msgs = [{"role": "system", "content": SYSTEM.format(workdir=workdir)},
                 {"role": "user", "content": WORKER.format(
                     instruction=session.instruction, plan=plan)}]
    summary = await agent_loop(session, work_msgs, tools, mcp, deadline_share=0.75)
    session.final_message = summary

    # --- 3. Deterministic verify ----------------------------------------
    await session.log("stage 3/5: deterministic verify")
    passed, report = await deterministic_verify(session)
    await session.log(f"deterministic verify: {'PASS' if passed else 'ISSUES'}\n{report[:2000]}")

    # --- 4+5. LLM verify + fix rounds ------------------------------------
    issues = "" if passed else report
    for rnd in range(VERIFY_ROUNDS + 1):
        left = session.time_left()
        if left is not None and left < WRAP_UP_SEC + 120:
            break
        await session.log(f"stage 4/5: LLM verify (round {rnd + 1})")
        verify_msgs = [{"role": "system", "content": SYSTEM.format(workdir=workdir)},
                       {"role": "user", "content": VERIFIER.format(
                           instruction=session.instruction, plan=plan,
                           summary=summary, report=report)}]
        verdict = await agent_loop(session, verify_msgs, read_tools, mcp,
                                   update_final=False)
        if verdict.strip().upper().startswith("PASS"):
            await session.log("LLM verifier: PASS")
            break
        issues = verdict
        if rnd == VERIFY_ROUNDS:
            break
        left = session.time_left()
        if left is not None and left < WRAP_UP_SEC + 300:
            break
        await session.log(f"stage 5/5: fix round {rnd + 1}")
        fix_msgs = [{"role": "system", "content": SYSTEM.format(workdir=workdir)},
                    {"role": "user", "content": FIXER.format(
                        report=report, issues=issues)}]
        summary = await agent_loop(session, fix_msgs, tools, mcp)
        session.final_message = summary
        passed, report = await deterministic_verify(session)
        await session.log(f"deterministic re-verify: {'PASS' if passed else 'ISSUES'}")
        if passed:
            issues = ""

    final = session.final_message or summary or "(no deliverables produced)"
    if issues:
        final += ("\n\nNote: verification still lists open issues at wrap-up:\n"
                  + issues[:2000])
    session.final_message = final
    return final


if __name__ == "__main__":
    if not BASE_URL or not API_KEY:
        raise SystemExit("OPENAI_BASE_URL/OPENAI_API_KEY (or MODEL_BASE_URL/MODEL_API_KEY) "
                         "are required; the evaluator injects them")
    taskbridge.run(solve)
