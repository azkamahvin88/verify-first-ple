#!/usr/bin/env python3
"""Independent graders for the synthetic local tasks.

Each grader recomputes the expected numbers from the task inputs (not
from the harness's calc.py) and checks the deliverables. Returns a score
0..1 = fraction of checks passed. These are NOT PLE scores.
"""

import csv
import json
import math
import os
import re

NUM = re.compile(r"[-+]?[0-9][0-9,]*\.?[0-9]*")


def _nums(text):
    return [float(m.group(0).replace(",", "")) for m in NUM.finditer(text)]


def _close(got, want, tol=0.02):
    return abs(got - want) <= tol * abs(want) if want else got == 0


def _has_number(numbers, want, tol=0.02):
    return any(_close(n, want, tol) for n in numbers)


def grade_beam(workdir):
    checks, passed = [], 0
    report = os.path.join(workdir, "output", "report.md")
    results = os.path.join(workdir, "output", "results.json")
    Mmax = 12 * 6.0 ** 2 / 8
    S_req = Mmax * 1e6 / (0.6 * 355) / 1000
    delta = 5 * 12000 * 6.0 ** 4 / (384 * 200e9 * 4440e-8) * 1000
    checks.append(("report exists", os.path.isfile(report)))
    checks.append(("results.json exists", os.path.isfile(results)))
    if os.path.isfile(report):
        text = open(report).read()
        nums = _nums(text)
        checks.append(("Mmax 54.0 quoted", _has_number(nums, 54.0)))
        checks.append(("S_req 253.5 quoted", _has_number(nums, 253.5)))
        checks.append(("delta 22.8 quoted", _has_number(nums, 22.8)))
        checks.append(("delta limit 25.0 quoted", _has_number(nums, 25.0)))
        checks.append(("Vmax 36.0 quoted", _has_number(nums, 36.0)))
        checks.append(("section UB 254x146x31 chosen", "254x146x31" in text))
        checks.append(("verdict PASS present", "PASS" in text))
        checks.append(("no FAIL verdict", "FAIL" not in text))
    if os.path.isfile(results):
        data = json.load(open(results))
        checks.append(("json Mmax", _close(data.get("Mmax_kNm", -1), 54.0)))
        checks.append(("json delta", _close(data.get("delta_mm", -1), 22.8)))
    passed = sum(1 for _, ok in checks if ok)
    return passed / len(checks), checks


def grade_cable(workdir):
    checks = []
    sched = os.path.join(workdir, "output", "schedule.csv")
    report = os.path.join(workdir, "output", "report.md")
    Ib = 90e3 / (math.sqrt(3) * 400 * 0.9)
    checks.append(("schedule exists", os.path.isfile(sched)))
    checks.append(("report exists", os.path.isfile(report)))
    if os.path.isfile(sched):
        rows = list(csv.DictReader(open(sched)))
        by_size = {int(r["size_mm2"]): r for r in rows}
        checks.append(("4 sizes in schedule", len(rows) == 4))
        checks.append(("35mm2 REJECT", by_size.get(35, {}).get("verdict") == "REJECT"))
        checks.append(("50mm2 ACCEPT", by_size.get(50, {}).get("verdict") == "ACCEPT"))
        r50 = by_size.get(50, {})
        checks.append(("50mm2 Iz 148.5",
                       _close(float(r50.get("Iz_A", -1)), 148.5)))
        checks.append(("50mm2 dV 10.55",
                       _close(float(r50.get("dV_V", -1)), 10.55)))
        checks.append(("50mm2 dV_pct 2.64",
                       _close(float(r50.get("dV_pct", -1)), 2.64)))
    if os.path.isfile(report):
        text = open(report).read()
        nums = _nums(text)
        checks.append(("Ib 144.3 quoted", _has_number(nums, 144.3)))
        checks.append(("Iz 148.5 quoted", _has_number(nums, 148.5)))
        checks.append(("report PASS", "PASS" in text))
    passed = sum(1 for _, ok in checks if ok)
    return passed / len(checks), checks


def grade_cooling(workdir):
    checks = []
    report = os.path.join(workdir, "output", "report.md")
    csv_path = os.path.join(workdir, "output", "results.csv")
    m = 850 / (4.18 * 5)
    qvol = m / 1000
    out = {}
    for name, H, eta, capex in [("A", 28, 0.68, 185000), ("B", 19, 0.72, 207000)]:
        P = 1000 * 9.81 * qvol * H / eta / 1000
        kwh = P * 8760 * 0.62
        out[name] = (P, kwh, kwh * 0.12, capex + 25 * kwh * 0.12)
    checks.append(("report exists", os.path.isfile(report)))
    checks.append(("csv exists", os.path.isfile(csv_path)))
    if os.path.isfile(csv_path):
        rows = list(csv.DictReader(open(csv_path)))
        by_opt = {r["option"]: r for r in rows}
        checks.append(("2 options in csv", len(rows) == 2))
        for name in ("A", "B"):
            r = by_opt.get(name, {})
            P, kwh, cost, lcc = out[name]
            checks.append((f"{name} pump", _close(float(r.get("pump_kW", -1)), P)))
            checks.append((f"{name} LCC", _close(float(r.get("lcc_USD", -1)), lcc)))
    if os.path.isfile(report):
        text = open(report).read()
        nums = _nums(text)
        checks.append(("flow 40.7 quoted", _has_number(nums, 40.7)))
        checks.append(("chosen B LCC 378546 quoted", _has_number(nums, 378546)))
        checks.append(("option B chosen", "option B" in text.lower()
                       or "Option B" in text))
        checks.append(("report PASS", "PASS" in text))
    passed = sum(1 for _, ok in checks if ok)
    return passed / len(checks), checks


GRADERS = {"beam": grade_beam, "beam-bad": grade_beam,
           "cable": grade_cable, "cooling": grade_cooling}
