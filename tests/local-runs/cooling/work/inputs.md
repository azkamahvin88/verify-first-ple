# Synthetic task: cooling-loop life-cycle cost (MECHANICAL — test only)

> This is a synthetic task written for local harness testing. It is NOT a
> PLE dev task and its score is NOT a PLE score.

## Instruction

Select the condenser-water pump option for a cooling loop and deliver a
life-cycle cost comparison.

Inputs (all in this file):

- Heat load Q = 850 kW. Chilled-water temperatures 7 / 12 C (dT = 5 K).
- cp = 4.18 kJ/kg/K, rho = 1000 kg/m3, g = 9.81 m/s2.
- Mass flow m = Q / (cp * dT)  [kg/s]; volume flow = m / rho  [m3/s].
- Pump power P = rho * g * Qvol * H / eta  [W].
- Annual energy = P * 8760 h * load factor 0.62. Electricity $0.12/kWh.
- 25-year life-cycle cost (no discounting) = capex + 25 * annual cost.
  Choose the option with the LOWER life-cycle cost.

Options:

| Option | Head H (m) | Efficiency eta | Capex (USD) |
|--------|------------|----------------|-------------|
| A      | 28         | 0.68           | 185000      |
| B      | 19         | 0.72           | 207000      |

## Required deliverables

1. `output/report.md` — comparison table for both options (flow, pump
   power, annual energy, annual cost, 25-year LCC), the chosen option,
   and a PASS/FAIL verdict (chosen option must have the lower LCC).
2. `output/results.csv` — columns: option, flow_L_s, pump_kW,
   annual_kWh, annual_USD, lcc_USD. One row per option.
3. `calc.py` at the workdir root — prints `RESULT <key> = <value> <unit>`
   lines for flow, pump power, annual energy, annual cost and LCC of the
   CHOSEN option.
4. `deliverables.txt` at the workdir root — one deliverable path per line.
