# verify-first-ple

An open-source agent harness for **Physical-Engineering's Last Exam (PLE)**
— Google's 85-task benchmark of real structural / civil / electrical /
mechanical engineering work — built for the Kaggle competition
*Google – Agent Harness on Physical-Engineering's Last Exam*
($400,000; deadline 5 Jan 2027 23:59 UTC).

**The idea:** most PLE harnesses are a model + a tool loop + an LLM
self-review. That fails engineering tasks in a specific way: the model
writes a plausible number in the report that disagrees with the script
that computed it, and the LLM reviewer — reading the same prose — nods
along. This harness adds a **deterministic recompute gate** between the
worker and the reviewer: the worker must do its arithmetic in a script,
the gate re-runs the script and diffs every quoted number, and only then
does an LLM verifier get a say. A number the model cannot recompute
cannot ship.

## Layout

| Path | What it is |
|---|---|
| `harness/` | **The submittable unit.** `serve.py` + `taskbridge.py` + `verify.py` + `submission.yaml` (model `google-cloud/gemini-4-neon`) + `requirements.txt` (`websockets` only) + `README.md` + `figures/` (3 writeup figures) + MIT `LICENSE`. See `harness/README.md` for the full pipeline and the operator steps (`kit check`, `eval/run.py`). |
| `WRITEUP-DRAFT.md` | Kaggle writeup draft (1,669 words, limit 2,000) covering all 5 rubric criteria. Figures referenced as `harness/figures/*.png`. |
| `tests/` | Mock evaluator, stub model, 3 synthetic tasks + independent grader, verifier unit tests, figure generator, `REPORT.md`, and `local-runs/` transcripts. |
| `NOTES.md` | Honest status: what was tested, what is still blocked, odds, and the user steps to submit. |

## Status (1 Dec 2026)

- Verifier unit tests: **5/5 PASS**. End-to-end synthetic tasks: **4/4, grade 1.000**.
- **Not yet done:** `kit check` / `eval/run.py` (needs Docker + `uv` + a
  Hugging Face token for the gated dev dataset) and any Gemini 4 Neon run
  (needs a GCP billing account). The writeup's §6 honesty box says so
  explicitly — do not submit before the dev score exists.
- No API keys in this repo; no hard-coded task answers; the harness never
  reads graders or `artifacts/`.

## License

MIT. See `harness/LICENSE`.
