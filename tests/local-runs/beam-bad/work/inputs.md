# Synthetic task: simply-supported steel beam (STRUCTURAL — test only)

> This is a synthetic task written for local harness testing. It is NOT a
> PLE dev task and its score is NOT a PLE score.

## Instruction

Design the steel beam for a simply-supported roof beam and deliver a
calculation report.

Inputs (all in this file — there are no other project files):

- Span L = 6.0 m, simply supported.
- Uniform design load w = 12 kN/m (includes self-weight allowance).
- Steel grade S355, fy = 355 MPa. Allowable bending stress = 0.6 * fy.
- E = 200 GPa.
- Deflection limit = L / 240.

Available sections (choose the smallest section whose section modulus
meets the requirement, then check deflection):

| Section        | S (cm3) | I (cm4) | Shear capacity (kN) |
|----------------|---------|---------|---------------------|
| UB 203x133x25  | 230     | 2340    | 210                 |
| UB 254x146x31  | 353     | 4440    | 280                 |
| UB 305x165x40  | 557     | 8500    | 380                 |

## Required deliverables

1. `output/report.md` — calculation report quoting: maximum bending
   moment, required section modulus, chosen section, deflection and its
   limit, maximum shear and shear capacity, and a PASS/FAIL verdict for
   bending, deflection and shear.
2. `output/results.json` — the same key numbers as JSON.
3. `calc.py` at the workdir root — the calculation script. It MUST print
   one line per result in the exact form `RESULT <key> = <value> <unit>`,
   e.g. `RESULT Mmax = 54.0 kNm`.
4. `deliverables.txt` at the workdir root — one deliverable path per line
   (the two files above).
