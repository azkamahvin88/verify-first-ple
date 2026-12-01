# Roof beam calculation report

## Inputs
- Span L = 6.0 m, simply supported; uniform load w = 12 kN/m.
- Steel S355, fy = 355 MPa; allowable bending stress 0.6 x fy = 213 MPa.
- E = 200 GPa; deflection limit L/240 = 25.0 mm.

## Results (from calc.py)
- Maximum bending moment Mmax = 54.0 kNm.
- Required section modulus S_req = 253.5 cm3.
- Chosen section: UB 254x146x31 (S = 353 cm3, I = 4440 cm4).
- Deflection delta = 22.8 mm, limit 25.0 mm.
- Maximum shear Vmax = 36.0 kN, shear capacity 280 kN.

## Verdict
- Bending: PASS (353 cm3 > 253.5 cm3 required).
- Deflection: PASS (22.8 mm < 25.0 mm limit).
- Shear: PASS (36.0 kN < 280 kN capacity).
