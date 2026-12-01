#!/usr/bin/env python3
"""Unit tests for harness/verify.py (stdlib only).

Covers: a correct deliverable set passes; a report quoting a wrong
number fails with a mismatch issue; a missing deliverable, a placeholder,
and an unparsable CSV each fail with the right issue.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest

HARNESS = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "..", "harness")
VERIFY = os.path.join(HARNESS, "verify.py")

CALC = """print("RESULT Mmax = 54.0 kNm")
print("RESULT delta = 22.8 mm")
"""

GOOD_REPORT = """# Report
- Mmax = 54.0 kNm.
- Deflection delta = 22.8 mm.
"""

BAD_REPORT = """# Report
- Mmax = 54.0 kNm.
- Deflection delta = 228.0 mm.
"""


class VerifyTests(unittest.TestCase):
    def _run(self, files):
        tmp = tempfile.mkdtemp()
        for name, content in files.items():
            path = os.path.join(tmp, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as fh:
                fh.write(content)
        proc = subprocess.run(
            [sys.executable, VERIFY, "--workdir", tmp,
             "--calc", "calc.py",
             "--deliverable", "report.md",
             "--deliverable", "data.csv"],
            capture_output=True, text=True, timeout=120)
        return proc.returncode, json.loads(proc.stdout)

    def test_good_passes(self):
        code, report = self._run({
            "calc.py": CALC,
            "report.md": GOOD_REPORT,
            "data.csv": "a,b\n1,2\n",
        })
        self.assertEqual(code, 0, report)
        self.assertTrue(report["pass"])

    def test_wrong_number_fails(self):
        code, report = self._run({
            "calc.py": CALC,
            "report.md": BAD_REPORT,
            "data.csv": "a,b\n1,2\n",
        })
        self.assertEqual(code, 1)
        self.assertTrue(any("delta" in i and "mismatch" in i
                            for i in report["issues"]), report["issues"])

    def test_missing_deliverable_fails(self):
        code, report = self._run({
            "calc.py": CALC,
            "report.md": GOOD_REPORT,
        })
        self.assertEqual(code, 1)
        self.assertTrue(any("missing deliverable" in i
                            for i in report["issues"]), report["issues"])

    def test_placeholder_fails(self):
        code, report = self._run({
            "calc.py": CALC,
            "report.md": GOOD_REPORT + "\nSection 3: TBD.\n",
            "data.csv": "a,b\n1,2\n",
        })
        self.assertEqual(code, 1)
        self.assertTrue(any("placeholder" in i
                            for i in report["issues"]), report["issues"])

    def test_bad_csv_fails(self):
        code, report = self._run({
            "calc.py": CALC,
            "report.md": GOOD_REPORT,
            "data.csv": "a,b\n1,\n",
        })
        self.assertEqual(code, 1)
        self.assertTrue(any("empty cell" in i
                            for i in report["issues"]), report["issues"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
