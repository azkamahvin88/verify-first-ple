# LV feeder cable memo

## Inputs
- 3-phase load 90 kW, pf 0.9, 400 V; route 85 m buried in duct bank.
- Derating: grouping 0.85, temperature 0.91.

## Results (from calc.py)
- Design current Ib = 144.3 A.
- Chosen cable: 50 mm2 copper XLPE.
- Derated ampacity Iz = 148.5 A.
- Voltage drop dV = 10.55 V, i.e. 2.64 pct of 400 V.

## Verdict
- Ampacity: PASS (148.5 A > 144.3 A required).
- Voltage drop: PASS (2.64 pct < 5 pct limit).
- 35 mm2 rejected: Iz 122.2 A < 144.3 A.
