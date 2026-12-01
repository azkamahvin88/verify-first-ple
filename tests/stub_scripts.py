"""Scripted stub-model turns for local harness tests.

The stub plays a competent model deterministically so the HARNESS
machinery (protocol, stages, deterministic verifier, fix loop) can be
tested end to end without a real model call. Each stage is a list of
turns; a turn is either tool calls or a final text reply.

Stages: plan, work, verify, fix. ``beam-bad`` reuses the beam task but
its worker deliberately quotes a wrong deflection (228.0 mm instead of
22.8 mm) so the deterministic verifier must catch it and the fix round
must correct it.
"""

BEAM_CALC = '''L = 6.0
w = 12.0
Mmax = w * L ** 2 / 8
sigma_allow = 0.6 * 355
S_req = Mmax * 1e6 / sigma_allow / 1000
sections = [("UB 203x133x25", 230, 2340, 210),
            ("UB 254x146x31", 353, 4440, 280),
            ("UB 305x165x40", 557, 8500, 380)]
chosen = next(s for s in sections if s[1] >= S_req)
I = chosen[2] * 1e-8
E = 200e9
delta = 5 * 12000 * L ** 4 / (384 * E * I) * 1000
delta_limit = L / 240 * 1000
Vmax = w * L / 2
print(f"RESULT Mmax = {Mmax:.1f} kNm")
print(f"RESULT S_req = {S_req:.1f} cm3")
print(f"RESULT delta = {delta:.1f} mm")
print(f"RESULT delta_limit = {delta_limit:.1f} mm")
print(f"RESULT Vmax = {Vmax:.1f} kN")
print(f"RESULT shear_capacity = {chosen[3]:.1f} kN")
print(f"Chosen section: {chosen[0]}")
'''

BEAM_REPORT = """# Roof beam calculation report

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
"""

BEAM_REPORT_BAD = """# Roof beam calculation report

## Inputs
- Span L = 6.0 m, simply supported; uniform load w = 12 kN/m.
- Steel S355, fy = 355 MPa; allowable bending stress 0.6 x fy = 213 MPa.
- E = 200 GPa; deflection limit L/240 = 25.0 mm.

## Results (from calc.py)
- Maximum bending moment Mmax = 54.0 kNm.
- Required section modulus S_req = 253.5 cm3.
- Chosen section: UB 254x146x31 (S = 353 cm3, I = 4440 cm4).
- Deflection delta = 228.0 mm, limit 25.0 mm.
- Maximum shear Vmax = 36.0 kN, shear capacity 280 kN.

## Verdict
- Bending: PASS (353 cm3 > 253.5 cm3 required).
- Deflection: FAIL (228.0 mm > 25.0 mm limit).
- Shear: PASS (36.0 kN < 280 kN capacity).
"""

BEAM_RESULTS_JSON = """{"Mmax_kNm": 54.0, "S_req_cm3": 253.5, "delta_mm": 22.8, "delta_limit_mm": 25.0, "Vmax_kN": 36.0, "shear_capacity_kN": 280.0, "section": "UB 254x146x31"}
"""

CABLE_CALC = '''import math
P = 90e3; V = 400; pf = 0.9; length = 85
Ib = P / (math.sqrt(3) * V * pf)
table = {35: (158, 1.10), 50: (192, 0.86), 70: (238, 0.61), 95: (286, 0.45)}
chosen = None
for size in sorted(table):
    base, mv = table[size]
    Iz = base * 0.85 * 0.91
    if Iz >= Ib:
        chosen = (size, Iz, mv)
        break
size, Iz, mv = chosen
dV = mv * Ib * length / 1000
dV_pct = dV / V * 100
print(f"RESULT Ib = {Ib:.1f} A")
print(f"RESULT Iz = {Iz:.1f} A")
print(f"RESULT dV = {dV:.2f} V")
print(f"RESULT dV_pct = {dV_pct:.2f} pct")
print(f"Chosen cable: {size} mm2")
'''

CABLE_SCHEDULE = """size_mm2,Ib_A,Iz_A,dV_V,dV_pct,verdict
35,144.3,122.2,13.5,3.37,REJECT
50,144.3,148.5,10.55,2.64,ACCEPT
70,144.3,184.1,7.48,1.87,ACCEPT
95,144.3,221.2,5.52,1.38,ACCEPT
"""

CABLE_REPORT = """# LV feeder cable memo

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
"""

COOLING_CALC = '''Q = 850.0; cp = 4.18; dT = 5.0
m = Q / (cp * dT)
Qvol = m / 1000.0
results = {}
for name, H, eta, capex in [("A", 28, 0.68, 185000), ("B", 19, 0.72, 207000)]:
    P = 1000 * 9.81 * Qvol * H / eta / 1000
    kwh = P * 8760 * 0.62
    cost = kwh * 0.12
    lcc = capex + 25 * cost
    results[name] = (P, kwh, cost, lcc)
chosen = min(results, key=lambda k: results[k][3])
P, kwh, cost, lcc = results[chosen]
print(f"RESULT flow = {m:.1f} L/s")
print(f"RESULT pump = {P:.2f} kW")
print(f"RESULT annual_kwh = {kwh:.0f} kWh")
print(f"RESULT annual_cost = {cost:.0f} USD")
print(f"RESULT lcc = {lcc:.0f} USD")
print(f"Chosen option: {chosen}")
'''

COOLING_REPORT = """# Cooling-loop life-cycle cost comparison

## Inputs
- Heat load 850 kW; chilled water 7/12 C (dT 5 K); cp 4.18 kJ/kg/K.
- Electricity $0.12/kWh; load factor 0.62; 25-year horizon, no discounting.

## Results (from calc.py)
- Mass flow = 40.7 L/s (same for both options).
- Option A: pump 16.43 kW, annual energy 89225 kWh, annual cost 10707 USD, LCC 452675 USD.
- Option B: pump 10.53 kW, annual energy 57182 kWh, annual cost 6862 USD, LCC 378546 USD.
- Chosen option: B. Pump power 10.53 kW, annual energy 57182 kWh, annual cost 6862 USD, 25-year LCC 378546 USD.

## Verdict
- PASS: option B has the lower life-cycle cost (378546 USD < 452675 USD).
"""

COOLING_CSV = """option,flow_L_s,pump_kW,annual_kWh,annual_USD,lcc_USD
A,40.7,16.43,89225,10707,452675
B,40.7,10.53,57182,6862,378546
"""


def _tool(name, **args):
    import json as _json
    return {"name": name, "arguments": _json.dumps(args)}


def _turn(*calls, content=None):
    return {"content": content,
            "tool_calls": [{"name": c["name"], "arguments": c["arguments"]}
                            for c in calls] if calls else [],
            "finish": "tool_calls" if calls else "stop"}


def _plan(task, deliverables):
    return [
        _turn(_tool("bash", command="ls -la")),
        _turn(_tool("read_file", path="inputs.md")),
        _turn(content=(
            f"Plan for {task} (structural/civil/electrical/mechanical as per inputs).\n"
            f"Deliverables: {deliverables}.\n"
            "Method: read inputs.md, write calc.py printing RESULT lines, run it, "
            "quote its numbers in the deliverables, write deliverables.txt.\n"
            "Units: SI throughout (kN, m, mm, A, V, kW, kWh, USD). "
            "Failure modes to avoid: quoting a number that differs from calc.py, "
            "missing deliverable file, wrong units.")),
    ]


def _verify(report_path):
    return [
        _turn(_tool("read_file", path=report_path)),
        _turn(content="PASS"),
    ]


BEAM = {
    "plan": _plan("beam", "output/report.md, output/results.json, calc.py, deliverables.txt"),
    "work": [
        _turn(_tool("write_file", path="calc.py", content=BEAM_CALC)),
        _turn(_tool("bash", command="python3 calc.py")),
        _turn(_tool("write_file", path="output/report.md", content=BEAM_REPORT)),
        _turn(_tool("write_file", path="output/results.json", content=BEAM_RESULTS_JSON)),
        _turn(_tool("write_file", path="deliverables.txt",
                    content="output/report.md\noutput/results.json\n")),
        _turn(content="Wrote output/report.md and output/results.json. Beam: Mmax 54.0 kNm, "
                      "S_req 253.5 cm3, section UB 254x146x31, deflection 22.8 mm vs 25.0 mm "
                      "limit, shear 36.0 kN vs 280 kN. All checks PASS."),
    ],
    "verify": _verify("output/report.md"),
    "fix": [_turn(content="No fix needed.")],
}

BEAM_BAD = {
    "plan": BEAM["plan"],
    "work": [
        _turn(_tool("write_file", path="calc.py", content=BEAM_CALC)),
        _turn(_tool("bash", command="python3 calc.py")),
        _turn(_tool("write_file", path="output/report.md", content=BEAM_REPORT_BAD)),
        _turn(_tool("write_file", path="output/results.json", content=BEAM_RESULTS_JSON)),
        _turn(_tool("write_file", path="deliverables.txt",
                    content="output/report.md\noutput/results.json\n")),
        _turn(content="Wrote output/report.md and output/results.json. Beam: Mmax 54.0 kNm, "
                      "deflection 228.0 mm vs 25.0 mm limit. Deflection FAIL."),
    ],
    "verify": [
        _turn(_tool("read_file", path="output/report.md")),
        _turn(content="1. output/report.md: deflection quoted as 228.0 mm but calc.py "
                      "prints delta = 22.8 mm — the report disagrees with its own "
                      "calculation script. Fix the quoted number and the verdict."),
    ],
    "fix": [
        _turn(_tool("write_file", path="output/report.md", content=BEAM_REPORT)),
        _turn(content="Fixed output/report.md: deflection corrected to 22.8 mm, "
                      "verdict changed to PASS. All other numbers unchanged."),
    ],
}

# Second verify round after a fix uses the plain PASS script.
BEAM_BAD["verify2"] = _verify("output/report.md")

CABLE = {
    "plan": _plan("cable", "output/schedule.csv, output/report.md, calc.py, deliverables.txt"),
    "work": [
        _turn(_tool("write_file", path="calc.py", content=CABLE_CALC)),
        _turn(_tool("bash", command="python3 calc.py")),
        _turn(_tool("write_file", path="output/schedule.csv", content=CABLE_SCHEDULE)),
        _turn(_tool("write_file", path="output/report.md", content=CABLE_REPORT)),
        _turn(_tool("write_file", path="deliverables.txt",
                    content="output/schedule.csv\noutput/report.md\n")),
        _turn(content="Wrote output/schedule.csv and output/report.md. Cable: Ib 144.3 A, "
                      "chosen 50 mm2, Iz 148.5 A, voltage drop 10.55 V (2.64 pct). PASS."),
    ],
    "verify": _verify("output/report.md"),
    "fix": [_turn(content="No fix needed.")],
}

COOLING = {
    "plan": _plan("cooling", "output/report.md, output/results.csv, calc.py, deliverables.txt"),
    "work": [
        _turn(_tool("write_file", path="calc.py", content=COOLING_CALC)),
        _turn(_tool("bash", command="python3 calc.py")),
        _turn(_tool("write_file", path="output/report.md", content=COOLING_REPORT)),
        _turn(_tool("write_file", path="output/results.csv", content=COOLING_CSV)),
        _turn(_tool("write_file", path="deliverables.txt",
                    content="output/report.md\noutput/results.csv\n")),
        _turn(content="Wrote output/report.md and output/results.csv. Cooling: flow 40.7 L/s, "
                      "chosen option B, pump 10.53 kW, annual 57182 kWh, LCC 378546 USD. PASS."),
    ],
    "verify": _verify("output/report.md"),
    "fix": [_turn(content="No fix needed.")],
}

SCRIPTS = {"beam": BEAM, "beam-bad": BEAM_BAD, "cable": CABLE, "cooling": COOLING}
