#!/usr/bin/env python3
"""Mock PLE evaluator: speaks serve protocol v1 against a temp workdir.

Connects to the harness WebSocket server, sends one task message, then
executes exec / read_file / write_file requests inside the workdir with
plain subprocess/file calls (no Docker). Records every frame, counts
malformed frames (bad JSON, unknown type, missing id...), and writes a
transcript JSON with the final `done`/`error` outcome.

Usage:
  python3 mock_eval.py --harness-ws ws://127.0.0.1:18765 \\
      --workdir /tmp/task-beam --instruction-file tasks/beam/inputs.md \\
      --out transcript.json
"""

import argparse
import asyncio
import base64
import json
import os
import subprocess
import sys

import websockets

MAX_OUTPUT = 100_000


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--harness-ws", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--instruction-file", required=True)
    ap.add_argument("--timeout-sec", type=int, default=3600)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    with open(args.instruction_file) as fh:
        instruction = fh.read()
    os.makedirs(args.workdir, exist_ok=True)

    transcript: dict = {"requests": [], "logs": [], "usage": [],
                        "malformed": 0, "done": None, "error": None}
    n = 0

    def record(kind, detail):
        transcript["requests"].append({"kind": kind, "detail": str(detail)[:300]})

    async with websockets.connect(args.harness_ws, max_size=16 << 20,
                                  ping_interval=None) as ws:
        await ws.send(json.dumps({
            "type": "task", "protocol": 1, "session": "mock-session-1",
            "instruction": instruction, "workdir": args.workdir,
            "limits": {"agent_timeout_sec": args.timeout_sec,
                       "exec_timeout_sec": 600,
                       "max_output_bytes": MAX_OUTPUT,
                       "max_write_bytes": 10_000_000},
            "mcp_servers": []}))
        while True:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=args.timeout_sec + 60)
            except (asyncio.TimeoutError, websockets.exceptions.ConnectionClosed):
                break
            try:
                msg = json.loads(raw)
            except ValueError:
                transcript["malformed"] += 1
                continue
            if not isinstance(msg, dict) or "type" not in msg:
                transcript["malformed"] += 1
                continue
            mtype = msg["type"]
            if mtype == "done":
                transcript["done"] = msg.get("final_message", "")
                break
            if mtype == "error":
                transcript["error"] = msg.get("message", "")
                break
            if mtype == "log":
                transcript["logs"].append(msg.get("text", ""))
                continue
            if mtype == "usage":
                transcript["usage"].append(msg)
                continue
            if mtype not in ("exec", "read_file", "write_file", "http"):
                transcript["malformed"] += 1
                await ws.send(json.dumps({"type": "result", "id": msg.get("id"),
                                          "ok": False, "error": "unknown type"}))
                continue
            rid = msg.get("id")
            if not rid:
                transcript["malformed"] += 1
                continue
            result: dict = {"type": "result", "id": rid}
            try:
                if mtype == "exec":
                    n += 1
                    record("exec", msg.get("command"))
                    proc = subprocess.run(
                        msg["command"], shell=True, cwd=args.workdir,
                        capture_output=True, text=True,
                        timeout=min(msg.get("timeout_sec") or 120, 600))
                    out = proc.stdout + proc.stderr
                    result.update({"exit_code": proc.returncode,
                                   "output": out[:MAX_OUTPUT],
                                   "truncated": len(out) > MAX_OUTPUT,
                                   "timed_out": False, "ok": True})
                elif mtype == "read_file":
                    record("read_file", msg.get("path"))
                    path = msg["path"]
                    if not os.path.isabs(path):
                        path = os.path.join(args.workdir, path)
                    with open(path, "rb") as fh:
                        data = fh.read()
                    result.update({"ok": True,
                                   "content_b64": base64.b64encode(data).decode(),
                                   "size": len(data), "truncated": False})
                elif mtype == "write_file":
                    record("write_file", msg.get("path"))
                    path = msg["path"]
                    if not os.path.isabs(path):
                        path = os.path.join(args.workdir, path)
                    os.makedirs(os.path.dirname(path) or args.workdir, exist_ok=True)
                    data = base64.b64decode(msg.get("content_b64") or "")
                    mode = "ab" if msg.get("append") else "wb"
                    with open(path, mode) as fh:
                        fh.write(data)
                    result.update({"ok": True, "size": os.path.getsize(path)})
                elif mtype == "http":
                    record("http", msg.get("url"))
                    result.update({"ok": False,
                                   "error": "mock evaluator has no MCP servers"})
            except FileNotFoundError as exc:
                result.update({"ok": False, "error": f"not found: {exc}"})
            except subprocess.TimeoutExpired:
                result.update({"exit_code": 124, "output": "", "truncated": False,
                               "timed_out": True, "ok": True})
            except Exception as exc:  # noqa: BLE001 - mock must answer something
                result.update({"ok": False, "error": f"{type(exc).__name__}: {exc}"})
            await ws.send(json.dumps(result))

    # deliverable inventory after the run
    inventory = []
    for root, _dirs, files in os.walk(args.workdir):
        for f in sorted(files):
            p = os.path.join(root, f)
            inventory.append(os.path.relpath(p, args.workdir))
    transcript["inventory"] = sorted(inventory)
    transcript["request_count"] = len(transcript["requests"])
    with open(args.out, "w") as fh:
        json.dump(transcript, fh, indent=2)
    print(f"done={transcript['done'] is not None} "
          f"error={transcript['error']} "
          f"requests={transcript['request_count']} "
          f"malformed={transcript['malformed']}")
    return 0 if transcript["done"] is not None else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
