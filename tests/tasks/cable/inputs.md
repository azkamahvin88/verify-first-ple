# Synthetic task: LV cable schedule (ELECTRICAL — test only)

> This is a synthetic task written for local harness testing. It is NOT a
> PLE dev task and its score is NOT a PLE score.

## Instruction

Size the low-voltage feeder cable for a small plant room and deliver a
cable schedule.

Inputs (all in this file):

- 3-phase load P = 90 kW, power factor 0.9, supply 400 V.
- Route length = 85 m, buried in a duct bank.
- Derating: grouping factor 0.85, temperature factor 0.91 (35 C ambient).
- Voltage-drop limit = 5% of 400 V.
- Design current Ib = P / (sqrt(3) * V * pf).
- A cable is acceptable when its derated ampacity Iz = Iz_base * 0.85 * 0.91
  is >= Ib. Choose the SMALLEST acceptable cable.

Copper XLPE cable table:

| Size (mm2) | Iz_base (A) | mV/A/m |
|------------|-------------|--------|
| 35         | 158         | 1.10   |
| 50         | 192         | 0.86   |
| 70         | 238         | 0.61   |
| 95         | 286         | 0.45   |

Voltage drop dV (V) = mV/A/m * Ib * length / 1000.

## Required deliverables

1. `output/schedule.csv` — columns: size_mm2, Ib_A, Iz_A, dV_V, dV_pct,
   verdict. One row per cable size considered, verdict ACCEPT/REJECT.
2. `output/report.md` — memo quoting design current, chosen size, derated
   ampacity, voltage drop in V and %, and a PASS/FAIL verdict.
3. `calc.py` at the workdir root — prints `RESULT <key> = <value> <unit>`
   lines for Ib, Iz (chosen cable), dV, dV_pct.
4. `deliverables.txt` at the workdir root — one deliverable path per line.
