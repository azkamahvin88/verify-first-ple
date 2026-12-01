# verify-first-ple

An open-source agent harness for **Physical-Engineering's Last Exam (PLE)**
— Google's 85-task benchmark of real structural / civil / electrical /
mechanical engineering work — built for the Kaggle competition
*Google – Agent Harness on Physical-Engineering's Last Exam*
($400,000; deadline 5 Jan 2027 23:59 UTC).

Target model: **`google-cloud/gemini-4-neon`** — the best-scoring model on
the published PLE leaderboard (0.507 mean on the private set with its
native harness; 0.599 on the 29-task dev set with hermes).

## The idea in one paragraph

Most PLE harnesses are a model + a tool loop + an LLM self-review. That
fails engineering tasks in a specific way: the model writes a plausible
number in the report that disagrees with the script that computed it, and
the LLM reviewer — reading the same prose — nods along. This harness adds
a **deterministic recompute gate** between the worker and the reviewer:
the worker must do its arithmetic in a `calc*.py` script that prints
`RESULT <key> = <value>` lines; `verify.py` re-runs the script from scratch
inside the task container and checks that every quoted number in every
deliverable matches within 0.1%, that all deliverables exist and are
non-empty, that no placeholder text survives, and that CSV/JSON files
parse. Only then does an LLM verifier (fresh conversation, no worker
reasoning) get a say, and only then do fix rounds run. A number the model
cannot recompute cannot ship.

## Pipeline

```
evaluator ──WS──▶ serve.py ──▶ 1. PLAN (read-only: explore, classify domain,
                                 name every deliverable + method + units)
                              2. WORK (calc.py → run → quote RESULT lines;
                                 write deliverables; deliverables.txt)
                              3. DETERMINISTIC VERIFY (verify.py in-container:
                                 re-run calc, diff numbers, placeholders,
                                 CSV/JSON parse, existence)
                              4. LLM VERIFY (fresh context: PASS or issues)
                              5. FIX (≤2 rounds; re-verify after each)
                              ──▶ done + final_message summary
                ◀── task container (exec / read_file / write_file / http)
                ◀── model API (OpenAI-compatible, via egress proxy only)
```

Time is budgeted against the task deadline (6 h): plan 10%, work until 25%
remains, verify 12.5%, fix rounds, wrap-up 4 min. `final_message` is updated
after every stage, so even a timeout or crash still delivers a summary of
what exists — deliverables already written are still graded.

## Files

| File | What it is |
|---|---|
| `serve.py` | WebSocket server + five-stage agent loop + stdlib-urllib OpenAI-compatible model client (no SDK; retries 429/5xx, context-overflow trimming, Claude cache marks) |
| `taskbridge.py` | Original implementation of the PLE serve protocol v1: `Session` (exec/read/write/http/log/usage), `MCPClient` (Streamable HTTP: initialize / tools/list / tools/call) |
| `verify.py` | Deterministic verifier, runs inside the task container (copied in, run, removed) |
| `submission.yaml` | Entry declaration: name `verify-first-ple`, model `google-cloud/gemini-4-neon` |
| `requirements.txt` | `websockets` only — the model client is stdlib `urllib` |
| `artifacts/` | Populated only by `eval/run.py` (see below); currently a README |

MCP servers are supported, not ignored: when a task offers them, their
tools are listed (names + one-line descriptions only — a catalog can be
~500 KB) and exposed to the model as `mcp_list_tools` / `mcp_call_tool`.

## Local testing (what was actually run)

No Docker / `uv` on this machine, and the dev dataset is gated (needs a
Hugging Face token), so the official `kit check` / `eval/run.py` could
**not** be run here. What was run instead — all in `../tests/`:

* **Protocol conformance** (`mock_eval.py` + `stub_model.py`): a fake
  evaluator speaking protocol v1 and a scripted stub model drive `serve.py`
  end to end on three synthetic engineering tasks; asserts `done` is sent,
  deliverables are written, and no malformed frames occur.
* **Synthetic engineering tasks** (`tasks/beam`, `tasks/cable`,
  `tasks/cooling`): a steel beam, an LV cable schedule, and a cooling-loop
  life-cycle cost, each with an independent grader that recomputes the
  answers from the inputs.
* **Deterministic verifier unit tests** (`test_verify.py`): correct files
  pass; a report quoting a wrong number, a missing deliverable, a
  placeholder, and a broken CSV each fail with the right issue.
* **Real-model smoke test** (`local-runs/gemini-smoke.md`): one
  `gemini-3.5-flash-lite` call (Google AI Studio free tier) on the beam
  task, proving a real model follows the calc-with-code instruction.

See `../tests/REPORT.md` for the numbers. These synthetic results are
**not** PLE dev scores and must not be quoted as such.

## Generating artifacts/ (operator steps)

On a machine with Docker, `uv`, and a Hugging Face read token:

```bash
git clone https://github.com/google-research/ple.git
# accept the dataset terms at
# https://huggingface.co/datasets/google/physical-engineerings-last-exam
export HF_TOKEN=<read token>
uv tool install harbor==0.20.0 --with websockets
# local model proxy (billed to your GCP project) OR a personal key:
gcloud auth application-default login
export VERTEXAI_PROJECT=<project> MODEL_PROXY_KEY=$(openssl rand -hex 24)
# from the ple checkout:
uv run python -m kit check <path-to-this-harness>
uv run python eval/run.py <path-to-this-harness>   # writes artifacts/
uv run python -m kit artifacts <path-to-this-harness>
git add -A && git commit -m "PLE harness submission" && git push
```

Then submit on Kaggle: Writeups → New Writeup (≤2,000 words) → Project
Links: this repo + the 40-char commit SHA at the top → Submit.
**Do not** submit before `kit check` reports `ready to submit`.

## Fair play

No hard-coded task answers, no task-specific branching, no reading of
graders or reference files, no reading of `artifacts/` at build or run
time, no hosts other than the model endpoint, no API keys in the repo.
The harness never inspects a task's grader; it only reads the project
files the task itself provides.

## License

MIT. See `LICENSE`.
