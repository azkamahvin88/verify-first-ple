#!/usr/bin/env python3
"""Scripted stub model: a tiny OpenAI-compatible Chat Completions server.

Reads STUB_TASK (beam | beam-bad | cable | cooling) and serves turns from
tests/stub_scripts.py. Stage is detected from the second message:
"You are the planner" / "You are the worker" / "independent verifier" /
"Fix these issues". Each stage has its own turn counter. After the script
runs out it answers "Done." so the harness always terminates.

Usage: STUB_TASK=beam STUB_PORT=18080 python3 stub_model.py
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stub_scripts import SCRIPTS  # noqa: E402

TASK = os.environ.get("STUB_TASK", "beam")
PORT = int(os.environ.get("STUB_PORT", "18080"))
SCRIPT = SCRIPTS[TASK]
COUNTERS: dict[str, int] = {}
CALLS: list[dict] = []


def detect_stage(messages):
    text = ""
    for m in messages[1:2]:
        text += str(m.get("content") or "")
    if "You are the planner" in text:
        return "plan"
    if "You are the worker" in text:
        return "work"
    if "independent verifier" in text:
        # After a fix round the verifier must use the PASS script, not the
        # issues script: gate on whether the fix stage has run at all.
        if COUNTERS.get("fix", 0) > 0 and "verify2" in SCRIPT:
            return "verify2"
        return "verify"
    if "Fix these issues" in text:
        return "fix"
    return "work"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_response(404)
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        messages = body.get("messages") or []
        stage = detect_stage(messages)
        turns = SCRIPT.get(stage, [])
        idx = COUNTERS.get(stage, 0)
        COUNTERS[stage] = idx + 1
        if idx < len(turns):
            turn = turns[idx]
        else:
            turn = {"content": "Done.", "tool_calls": [], "finish": "stop"}
        CALLS.append({"stage": stage, "turn": idx,
                      "tool_calls": [c["name"] for c in turn["tool_calls"]]})
        msg = {"role": "assistant", "content": turn["content"]}
        if turn["tool_calls"]:
            msg["tool_calls"] = [
                {"id": f"call_{stage}_{idx}_{i}", "type": "function",
                 "function": {"name": c["name"], "arguments": c["arguments"]}}
                for i, c in enumerate(turn["tool_calls"])]
        payload = {"id": "stub-1", "object": "chat.completion",
                   "choices": [{"index": 0, "message": msg,
                                "finish_reason": turn["finish"]}],
                   "usage": {"prompt_tokens": 1000, "completion_tokens": 200,
                             "total_tokens": 1200}}
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    print(f"stub model for task {TASK} on :{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
