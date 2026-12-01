# Local test report — verify-first-ple (1 Dec 2026)

All runs on this machine (Python 3.12, no Docker, no `uv`). The official
PLE dev set was NOT run: the dataset is gated (needs a Hugging Face token
and accepting its terms) and `kit check` / `eval/run.py` need Docker.
Nothing below is a PLE dev score.

## 1. Deterministic verifier unit tests — 5/5 PASS

`python3 tests/test_verify.py` (stdlib `unittest`, ~1 s):

| Test | Result |
|---|---|
| correct deliverables pass | PASS |
| report quoting a wrong number fails with a mismatch issue | PASS (issue names the key: `delta`) |
| missing deliverable fails | PASS |
| placeholder text (`TBD`) fails | PASS |
| CSV with an empty cell fails | PASS |

One real bug found by the tests and fixed: the recompute gate was first
applied to CSV files too, and a CSV that legitimately does not quote the
calc numbers failed. The gate now applies to prose deliverables only
(.md/.txt/.html/.xml); CSVs keep parse + empty-cell checks.

## 2. End-to-end harness runs — 4/4 grade 1.000, 0 malformed frames

`.venv-test/bin/python tests/run_local.py` (~10 s total): the real
`harness/serve.py` against a mock protocol-v1 evaluator and a scripted
stub model, on three synthetic engineering tasks plus one sabotaged run.

| Task | Grade* | Protocol requests | Malformed frames | Model calls | Done? |
|---|---|---|---|---|---|
| beam (structural) | 1.000 | 12 | 0 | 11 | yes |
| beam-bad (sabotaged: deflection quoted 10x wrong) | 1.000 | 18 | 0 | 15 | yes |
| cable (electrical) | 1.000 | 12 | 0 | 11 | yes |
| cooling (mechanical) | 1.000 | 12 | 0 | 11 | yes |

\* Independent grader recomputing answers from the task inputs
(tests/grade.py); fraction of checks passed. Synthetic tasks, not PLE.

Beam-bad is the key result: the deterministic verifier caught the 10x
deflection error (228.0 mm quoted vs 22.8 mm computed), the fix round
corrected the report, the re-verify passed, and the LLM verifier passed
on round 2. Without the gate, the wrong number would have shipped
(grade 0.833 at first check).

Two more real bugs found by these runs and fixed:

1. **Verifier overwrote the final message.** The LLM verifier's reply
   (`PASS`) replaced the worker's deliverable summary as
   `final_message`. Fixed: verify/plan stages no longer update
   `final_message` (`update_final=False`).
2. **Verifier swept non-deliverables.** A blanket `find` also checked
   `inputs.md`, which legitimately does not quote the results, producing
   false positives. Fixed: only `deliverables.txt` + `./output/` are
   checked.

## 3. Real-model smoke test — gemini-3.5-flash-lite

One free-tier call per run, two runs, on the beam task
(`tests/local-runs/gemini-smoke.md`, raw output saved). The model got
Mmax = 54.0 kNm ✓ and S_req = 253.5 cm3 ✓, then spent the rest of its
budget restating unit conversions and was cut off before stating the
deflection (true 22.8 mm). Lesson recorded in the writeup: prose
reasoning rambles; a script either prints the number or it does not.

## 4. Not run here (needs the operator)

- `uv run python -m kit check` / `kit artifacts` (needs Docker + `uv`)
- `uv run python eval/run.py` on the 29 public dev tasks (needs Docker,
  `uv`, HF token, and a model proxy or personal key) — this is what
  populates `harness/artifacts/`
- Any run on Gemini 4 Neon (the Stage-2 target model; no GCP billing
  account on this machine)

## 5. Reproduce

```bash
python3 -m venv .venv-test && .venv-test/bin/pip install websockets
python3 tests/test_verify.py
.venv-test/bin/python tests/run_local.py
python3 tests/figures.py
```
