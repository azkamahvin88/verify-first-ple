#!/usr/bin/env python3
"""Local end-to-end runner: stub model + harness + mock evaluator.

For each synthetic task: copy inputs into a fresh workdir, start the
scripted stub model and the real harness (serve.py), drive one session
with the mock evaluator, then grade the deliverables independently.

Writes tests/local-runs/<task>/transcript.json and
tests/local-runs/report.json. Exit 0 only when every task reaches `done`
with zero malformed frames and a grade of 1.0.
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
HARNESS = os.path.join(ROOT, "harness")
VENV_PY = os.path.join(ROOT, ".venv-test", "bin", "python")
TASKS = ["beam", "beam-bad", "cable", "cooling"]
BASE_TASK = {"beam-bad": "beam"}


def wait_port(port, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                return True
        except OSError:
            time.sleep(0.2)
    return False


def main():
    sys.path.insert(0, HERE)
    from grade import GRADERS

    runs_dir = os.path.join(HERE, "local-runs")
    os.makedirs(runs_dir, exist_ok=True)
    results = {}
    overall_ok = True

    for i, task in enumerate(TASKS):
        stub_port = 18101 + i
        serve_port = 18701 + i
        base = BASE_TASK.get(task, task)
        workdir = os.path.join(runs_dir, task, "work")
        shutil.rmtree(os.path.join(runs_dir, task), ignore_errors=True)
        os.makedirs(workdir)
        shutil.copy(os.path.join(HERE, "tasks", base, "inputs.md"),
                    os.path.join(workdir, "inputs.md"))
        transcript_path = os.path.join(runs_dir, task, "transcript.json")
        t0 = time.time()

        stub_env = dict(os.environ, STUB_TASK=task, STUB_PORT=str(stub_port))
        serve_env = dict(os.environ,
                         PORT=str(serve_port),
                         OPENAI_BASE_URL=f"http://127.0.0.1:{stub_port}/v1",
                         OPENAI_API_KEY="test-key",
                         MODEL_NAME="stub-test-model")
        stub = subprocess.Popen([VENV_PY, os.path.join(HERE, "stub_model.py")],
                                env=stub_env, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        serve = subprocess.Popen([VENV_PY, os.path.join(HARNESS, "serve.py")],
                                 env=serve_env, cwd=HARNESS,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True)
        try:
            if not wait_port(stub_port) or not wait_port(serve_port):
                results[task] = {"ok": False, "error": "server did not start"}
                overall_ok = False
                continue
            proc = subprocess.run(
                [VENV_PY, os.path.join(HERE, "mock_eval.py"),
                 "--harness-ws", f"ws://127.0.0.1:{serve_port}",
                 "--workdir", workdir,
                 "--instruction-file", os.path.join(workdir, "inputs.md"),
                 "--out", transcript_path],
                capture_output=True, text=True, timeout=600)
            transcript = json.load(open(transcript_path))
            score, checks = GRADERS[task](workdir)
            failed = [name for name, ok in checks if not ok]
            ok = (transcript.get("done") is not None
                  and transcript.get("malformed", 1) == 0
                  and score == 1.0)
            results[task] = {
                "ok": ok,
                "done": transcript.get("done") is not None,
                "error": transcript.get("error"),
                "requests": transcript.get("request_count"),
                "malformed": transcript.get("malformed"),
                "model_calls": len(transcript.get("usage", [])),
                "grade": round(score, 3),
                "failed_checks": failed,
                "seconds": round(time.time() - t0, 1),
                "final_message": (transcript.get("done") or "")[:400],
            }
            if not ok:
                overall_ok = False
            print(f"[{task}] ok={ok} grade={score:.3f} "
                  f"requests={transcript.get('request_count')} "
                  f"malformed={transcript.get('malformed')} "
                  f"model_calls={len(transcript.get('usage', []))} "
                  f"failed={failed}")
        finally:
            stub.terminate()
            serve.terminate()
            try:
                out, _ = serve.communicate(timeout=10)
                if not results.get(task, {}).get("ok"):
                    print(f"--- serve.py output for {task} (tail) ---")
                    print("\n".join(out.splitlines()[-30:]))
            except subprocess.TimeoutExpired:
                serve.kill()

    with open(os.path.join(runs_dir, "report.json"), "w") as fh:
        json.dump(results, fh, indent=2)
    print("OVERALL:", "PASS" if overall_ok else "FAIL")
    return 0 if overall_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
