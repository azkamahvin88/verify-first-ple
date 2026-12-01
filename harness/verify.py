#!/usr/bin/env python3
"""Deterministic verifier for PLE deliverables (runs INSIDE the task container).

No model calls. It checks what an LLM self-review routinely misses:

1. every declared deliverable exists and is non-empty;
2. no placeholder text (TBD / TODO / lorem / "[insert ...") survives;
3. every number a calculation script prints as ``RESULT <key> = <value>``
   appears in a deliverable within 0.1% — the recompute gate. The worker
   must keep its arithmetic in a ``calc*.py`` script that prints those
   lines; the verifier re-runs the script from scratch and diffs, so a
   hand-typed number in the report cannot disagree with the code;
4. CSV files parse and have no empty numeric cells; JSON files parse;
5. deliverable formats are ones the graders extract directly
   (.md/.txt/.csv/.json/.py/.html/.pdf/.docx/.xlsx/.pptx).

Usage:
    python3 verify.py --workdir /app --calc calc.py --calc solve.py \\
        --deliverable /app/output/report.md --deliverable /app/output/results.csv

Prints a JSON report on stdout and exits 0 when every check passes,
1 otherwise. The harness feeds the issue list back to the worker.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import os
import re
import subprocess
import sys

PLACEHOLDERS = re.compile(
    r"\bTBD\b|\bTODO\b|\bXXX\b|lorem ipsum|\[insert|\[TODO|\{TODO|<<.*?>>",
    re.I,
)
# RESULT key = value [unit]  — value may use , as thousands separator
RESULT_RE = re.compile(
    r"^RESULT\s+([A-Za-z0-9_.\-]+)\s*=\s*([-+0-9][0-9,]*\.?[0-9]*(?:[eE][-+]?[0-9]+)?)"
    r"(?:\s+([A-Za-z/%^0-9.\-]+))?\s*$"
)
NUM_RE = re.compile(r"[-+]?[0-9][0-9,]*\.?[0-9]*(?:[eE][-+]?[0-9]+)?")
READABLE_EXTS = {".txt", ".md", ".csv", ".json", ".yaml", ".yml", ".py",
                 ".html", ".xml", ".pdf", ".docx", ".xlsx", ".pptx"}
REL_TOL = 1e-3  # 0.1%


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def run_calc(path: str, workdir: str) -> tuple[dict[str, tuple[float, str]], list[str]]:
    """Re-run a calculation script; return {key: (value, unit)} and errors."""
    try:
        proc = subprocess.run(
            [sys.executable, path], cwd=workdir, capture_output=True,
            text=True, timeout=300)
    except Exception as exc:  # noqa: BLE001 - report, don't crash the verifier
        return {}, [f"calc {path}: could not run ({exc})"]
    results, errors = {}, []
    if proc.returncode != 0:
        errors.append(f"calc {path}: exit {proc.returncode}: "
                      f"{(proc.stdout + proc.stderr)[-500:].strip()}")
    for line in proc.stdout.splitlines():
        m = RESULT_RE.match(line.strip())
        if m:
            try:
                results[m.group(1)] = (_num(m.group(2)), m.group(3) or "")
            except ValueError:
                errors.append(f"calc {path}: unparsable RESULT line: {line!r}")
    if not results and not errors:
        errors.append(f"calc {path}: printed no RESULT lines")
    return results, errors


def check_deliverable(path: str, results: dict[str, tuple[float, str]]) -> list[str]:
    issues = []
    if not os.path.isfile(path):
        return [f"missing deliverable: {path}"]
    size = os.path.getsize(path)
    if size == 0:
        return [f"empty deliverable: {path}"]
    ext = os.path.splitext(path)[1].lower()
    if ext and ext not in READABLE_EXTS:
        issues.append(f"deliverable {path}: extension {ext} is not one the "
                      "graders extract directly; prefer .md/.csv/.json/.pdf")
    if ext in (".pdf", ".docx", ".xlsx", ".pptx"):
        return issues  # binary: existence + size is all we can check here
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError as exc:
        return [f"deliverable {path}: unreadable ({exc})"]
    ph = sorted(set(PLACEHOLDERS.findall(text)))
    if ph:
        issues.append(f"deliverable {path}: placeholder text survives: {ph[:5]}")
    if ext == ".csv":
        try:
            rows = list(csv.reader(io.StringIO(text)))
            if not rows:
                issues.append(f"deliverable {path}: CSV has no rows")
            for i, row in enumerate(rows[1:], start=2):
                for j, cell in enumerate(row):
                    if cell.strip() == "" and j < len(rows[0]):
                        issues.append(f"deliverable {path}: CSV empty cell "
                                      f"row {i} col {j + 1}")
                        break
        except csv.Error as exc:
            issues.append(f"deliverable {path}: CSV does not parse ({exc})")
    if ext == ".json":
        try:
            json.loads(text)
        except ValueError as exc:
            issues.append(f"deliverable {path}: JSON does not parse ({exc})")
    # Recompute gate (prose deliverables only — a CSV schedule has its own
    # structure and its numbers are checked by its own columns, not by
    # free-text search): every RESULT number must appear in the file.
    if ext in (".md", ".txt", ".html", ".xml"):
        numbers = [_num(m.group(0)) for m in NUM_RE.finditer(text)]
        for key, (value, unit) in results.items():
            if value == 0:
                ok = any(n == 0 for n in numbers)
            else:
                ok = any(abs(n - value) <= REL_TOL * abs(value) for n in numbers)
            if not ok:
                issues.append(
                    f"deliverable {path}: number mismatch for {key}: calc says "
                    f"{value:g} {unit}, not found (within 0.1%) in the file — "
                    "the report disagrees with its own calculation script")
    return issues


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic PLE deliverable verifier")
    ap.add_argument("--workdir", default=".")
    ap.add_argument("--calc", action="append", default=[],
                    help="calculation script to re-run (repeatable)")
    ap.add_argument("--deliverable", action="append", default=[],
                    help="deliverable path to check (repeatable)")
    args = ap.parse_args(argv)

    issues: list[str] = []
    results: dict[str, tuple[float, str]] = {}
    for calc in args.calc:
        path = calc if os.path.isabs(calc) else os.path.join(args.workdir, calc)
        res, errs = run_calc(path, args.workdir)
        results.update(res)
        issues += errs
    if not args.deliverable:
        issues.append("no deliverables declared to check")
    for d in args.deliverable:
        path = d if os.path.isabs(d) else os.path.join(args.workdir, d)
        issues += check_deliverable(path, results)

    report = {"pass": not issues, "issues": issues,
              "checked_results": sorted(results),
              "deliverables": args.deliverable, "calc_scripts": args.calc}
    print(json.dumps(report, indent=2))
    return 0 if not issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
