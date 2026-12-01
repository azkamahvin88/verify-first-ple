# Real-model smoke test — gemini-3.5-flash-lite (Google AI Studio free tier)

Date: 1 Dec 2026. Model: `gemini-3.5-flash-lite` via the registered Gemini
connector (`custom.gemini`), free tier, no billing. Prompt: the synthetic
beam task (span 6.0 m, w 12 kN/m, S355, I = 4440 cm4), asking for the three
numbers as `RESULT key = value unit` lines. `--max-tokens 600`. Two runs.

Raw output: `gemini-smoke-raw.txt` (second run; the first run was
equivalent and was not saved separately).

## Result — 2 of 3 numbers correct, third never stated

| Quantity | True value | Model output |
|---|---|---|
| Mmax | 54.0 kNm | **54.0 kNm ✓** (formula shown, correct) |
| S_req | 253.5 cm3 | **253.5 cm3 ✓** (via 5400 kNcm / 21.3 kN/cm2) |
| Deflection δ | 22.8 mm | **never stated** — both runs spent the remaining budget restating unit conversions (N/mm, kN/cm2) and were cut off mid-equation |

## What this actually proves (and does not prove)

- Proves: a real, small, free-tier model follows the "compute with
  formulas, show the numbers" instruction and gets closed-form beam
  numbers right. The harness's model-call path (prompt → numbers) works
  on a real model, not only on the stub.
- Does NOT prove: anything about PLE dev scores, or about Gemini 4 Neon
  (the Stage-2 target model, which was not run locally — no GCP billing
  account). Flash-lite is a much smaller model than Neon.
- The failure mode is the writeup's point: left to prose, even a correct
  model rambles and never lands the number. That is exactly why the
  harness forces arithmetic into `calc.py` (the script either prints the
  number or it does not) and why the deterministic verifier diffs quoted
  numbers against the script instead of trusting prose.
