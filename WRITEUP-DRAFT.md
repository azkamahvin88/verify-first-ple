# verify-first-ple: a harness that refuses to ship a number it cannot recompute

**Headline finding.** In engineering work, the most dangerous model failure is not a wrong calculation — it is a right calculation quoted wrong. Our harness adds a deterministic recompute gate between the worker and the reviewer: the worker must do its arithmetic in a script, the gate re-runs the script and diffs every quoted number, and only then does an LLM verifier get a say. On our local runs this gate caught a deflection quoted 10x wrong (228.0 mm instead of 22.8 mm) and fixed it in one round. Everything else in this writeup is either published leaderboard data or a local synthetic run, labelled as such — we did not run the PLE dev set here (see §6).

## 1. Architecture

Figure 1 shows the pipeline: **plan → work → deterministic verify → LLM verify → fix (≤2 rounds)**, time-boxed against the 6-hour task limit (plan 10%, work until 25% remains, verify 12.5%, wrap-up 4 minutes). The model is called only through the OpenAI-compatible Chat Completions endpoint the evaluator injects, using standard-library `urllib` — no SDK, so the only dependency is `websockets` for the serve protocol. The harness implements protocol v1 itself (exec / read_file / write_file / http, plus a Streamable-HTTP MCP client), reports token usage, and updates `final_message` after every stage, so even a timeout still delivers a summary of what exists.

Two design choices matter. First, **compute with code, quote from code**: the worker writes a `calc.py` that prints `RESULT <key> = <value> <unit>` lines, runs it, and quotes those lines in the deliverables. Second, **the gate the model cannot talk its way past**: `verify.py` is copied into the task container, re-runs `calc.py` from scratch, and checks that every quoted number matches within 0.1%, that all deliverables exist and are non-empty, that no placeholder text survives, and that CSV/JSON files parse. It is then removed. The LLM verifier runs in a fresh conversation (instruction + plan + worker summary only, no worker reasoning) and returns `PASS` or numbered issues.

![Figure 1: architecture](harness/figures/fig1-architecture.png)

## 2. A concrete task: the beam, step by step

Our synthetic beam task asks for a simply-supported steel beam design (span 6.0 m, uniform load 12 kN/m, S355). A licensed engineer would: read the brief, list the checks (bending, deflection, shear), compute by hand or spreadsheet, select a section from a table, and write a calculation report a checker can follow. Our agent's trajectory mirrors that shape but differs in two places. Where the engineer trusts a checked spreadsheet, the agent trusts nothing: the plan stage names the deliverable paths, the method, and the units up front; the worker writes `calc.py`, which prints `Mmax = 54.0 kNm`, `S_req = 253.5 cm3`, `delta = 22.8 mm` against a 25.0 mm limit; the report quotes exactly those numbers. Where the engineer relies on a second engineer, we rely on the gate first and the LLM second: the gate re-ran the script and confirmed all six quoted numbers; the LLM verifier then read the report and passed it. The run took 11 model calls and produced a report plus a machine-readable `results.json`, both graded 1.000 by an independent grader that recomputed the answers from the inputs.

The separation shows up in what each stage catches. The gate catches arithmetic and transcription slips; the LLM verifier catches judgement slips (wrong section chosen, a check omitted). Neither catches a wrong method chosen confidently at plan time — that is the residual risk, and it is why the plan stage is read-only and explicit about method before any number exists.

## 3. Insight and failure analysis

**Non-obvious finding 1: prose reasoning rambles; scripts terminate.** We smoke-tested a real small model (Gemini 3.5 Flash-Lite, free tier) on the same beam task. It computed the moment (54.0 kNm) and section modulus (253.5 cm3) correctly, then spent the rest of its budget restating unit conversions and was cut off before ever stating the deflection (22.8 mm). A script either prints the number or it does not. This is the empirical case for forcing arithmetic into code.

**Non-obvious finding 2: the reviewer's reply can destroy the deliverable summary.** In our first end-to-end run the LLM verifier's one-word reply, `PASS`, overwrote the worker's deliverable summary as `final_message` — the text the grader reads. The fix (verify/plan stages never update `final_message`) is a one-line change with an outsized effect, and it is the kind of bug only an end-to-end run finds.

**Controlled comparison: with vs without the gate.** We sabotaged one run so the worker quoted deflection as 228.0 mm. Without the gate that report ships and the independent grade is 0.833. With the gate, the mismatch is flagged, the fix round rewrites the report to 22.8 mm, the re-verify passes, and the grade is 1.000 — at a cost of 4 extra model calls (15 vs 11). The gate pays for itself whenever a task has more than a handful of quoted numbers.

**What failed.** Three ideas failed in local testing and were removed: (a) applying the recompute gate to CSV files, which falsely failed schedules that legitimately do not quote every number — the gate now covers prose only; (b) sweeping the whole workdir for deliverables, which falsely flagged the input brief for not quoting results — discovery is now the worker's manifest plus `./output/`; (c) an OpenAI SDK client, dropped for stdlib `urllib` to cut the dependency surface in the 2 GiB build container. A fourth failure is structural, not a bug: our harness has no defence against a confidently wrong method selected at plan time. That is where future work belongs — a second, independent plan (different framing, same inputs) compared before work starts.

![Figure 3: local failure breakdown](harness/figures/fig3-failure-breakdown.png)

## 4. Cross-model generalizability

We tested on two real models locally (a scripted stub for protocol tests, and Gemini 3.5 Flash-Lite for the smoke test) and, for the claim that matters, on the published dev leaderboard, which covers six models across seven harnesses. The published pattern is stark: switching models moves the dev score from 0.003 (Llama 4 Maverick) to 0.599 (Gemini 4 Neon), while switching harnesses on one model moves it by at most 0.272 — model choice dominates, harness choice refines.

| Model (best harness) | Dev score | $/task | Local test |
|---|---|---|---|
| Gemini 4 Neon (hermes) | 0.599 | 13.01 | — (target model, not run locally) |
| Gemini 4 Neon (agy) | 0.591 | 8.84 | — |
| Claude Opus 5.5 (claude-code) | 0.551 | 17.30 | — |
| Gemini 4 Hydrogen (opencode) | 0.501 | 3.64 | — |
| Gemini 3.8 Flash (claude-code) | 0.303 | 2.43 | — |
| Gemini 3.5 Flash-Lite (this work) | — | 0 (free tier) | 2 of 3 beam numbers correct; deflection never stated |
| Stub (deterministic script) | — | 0 | 4/4 synthetic tasks, grade 1.000, 0 malformed frames |

Three changes help every model: the recompute gate (model-agnostic — it checks numbers, not prose), the read-only plan stage, and truncating MCP tool catalogues to names plus one-line descriptions (a catalogue can be ~500 KB, and no model benefits from reading all of it). Two changes are model-specific: Claude cache-breakpoint marks on the system prompt and newest message (other providers cache automatically), and the reasoning level — `max` for Claude/GLM, `high` for Gemini (Gemini 4 Argon returns 400 on a token budget). Our committed target is **`google-cloud/gemini-4-neon`**: the best published dev score, and the best published private-set score (0.507 with its native harness).

## 5. Efficiency and scaling

Figure 2 plots the published dev score against cost per task. Two facts stand out. First, score plateaus around 0.59–0.60 for Neon no matter how much the harness spends ($7.18–$16.83 per task buy almost nothing at the top). Second, the cheap frontier point is real: Gemini 4 Hydrogen with opencode scores 0.501 at $3.64 per task — two-thirds of the cost buys five-sixths of the score. Our harness is designed for the gap between those points: Neon-level accuracy at agy-level cost (target ≥0.59 at ≤$9/task, marked as a projection in Figure 2). The mechanism is substitution, not sampling: deterministic checks replace LLM verify turns (our synthetic tasks used 11–15 model calls each, with no parallel sampling), and the fix loop is capped at two rounds. The remaining headroom is not in more turns — the published plateau says extra compute stops helping — but in better plans: domain judgement (which code clause applies, which drawing callout governs) is where hidden-task points will be won or lost, and no amount of re-verification fixes a wrong plan.

![Figure 2: score vs cost](harness/figures/fig2-score-vs-cost.png)

## 6. What we did not verify (read this before trusting §2–§5)

We did not run the PLE dev set. This machine has no Docker and no `uv`, and the dev dataset is gated behind a Hugging Face token, so `kit check`, `kit artifacts`, and `eval/run.py` were never run here and `artifacts/` is not yet populated. We did not run Gemini 4 Neon locally (no GCP billing account). The beam, cable, and cooling tasks above are synthetic tasks we wrote for testing; their grades are not PLE scores. What we did verify is real but narrower: the protocol implementation (0 malformed frames across 4 sessions), the verifier's ability to catch injected errors (5/5 unit tests; the sabotaged end-to-end run), and a real small model following the calc-with-code instruction. The next step before submission is mechanical: on a machine with Docker, `uv`, and a Hugging Face token, run `kit check`, then `eval/run.py` to populate `artifacts/`, and report the true dev score. If it lands below ~0.45, the honest conclusion is that the gate helps but the plan stage needs the second-opinion work described in §3 — and the writeup should say so.

## 7. Reproducibility

Repo: https://github.com/azkamahvin88/verify-first-ple (public; `harness/`
is the submittable unit): `submission.yaml` (model
`google-cloud/gemini-4-neon`), `serve.py`, `taskbridge.py`, `verify.py`,
`requirements.txt` (`websockets` only), MIT license. Local tests:
`tests/test_verify.py` (5/5), `tests/run_local.py` (4/4 synthetic tasks,
grade 1.000), `tests/figures.py` (regenerates all figures). No API keys
in the repo; no hard-coded task answers; the harness never reads graders
or `artifacts/`.
