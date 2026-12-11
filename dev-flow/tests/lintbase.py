"""Shared helpers for the requirements-lint tests: every known-bad file is the toy's 01-requirements.md plus ONE
asserted edit, so a test can only go red for the reason it names."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.normpath(os.path.join(HERE, os.pardir))
SCRIPTS = os.path.join(SKILL, "scripts")
LINT = os.path.join(SCRIPTS, "req_lint.py")
sys.path.insert(0, HERE)
import toy  # noqa: E402

REQ = toy.REQ
S1 = "The system shall render the needle at the reading angle."
CTL1 = "a mutant that fixes the angle at zero"
THR4 = "- **Pass threshold:** 3/3 ranges"
CTL4 = "- **Negative control:** a mutant that accepts any range"
ST4 = "- **Statement:** If a reading is out of range, then the system shall mark the gauge invalid."


def rep(text, old, new, count=1):
    """Replace old by new and fail the test when old is not found exactly `count` times: an edit that changes nothing is a bug."""
    assert text.count(old) == count, f"edit target found {text.count(old)} times, expected {count}: {old!r}"
    assert old != new
    return text.replace(old, new)


def many(n, first_story=True):
    """A small valid file with n active table requirements (for the size notice)."""
    rows = "".join(f"| R-WIDGET-{i:03d} | The system shall list widget {i}. {'[US-1]' if i or first_story else ''} | >= 1 | a mutant that skips it |\n"
                   for i in range(1, n + 1))
    return ("# Widgets\n\n**US-1.** As an operator, I want a list.\n\n| Id | Requirement | Pass threshold | Negative control |\n|---|---|---|---|\n"
            + rows + "\n## Slice\n\n| Function | File | Requirements |\n|---|---|---|\n| list_widgets | widgetkit/list.py | R-WIDGET-001 |\n")


class Lint(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name

    def run_lint(self, text, *args):
        with open(os.path.join(self.dir, "req.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        p = subprocess.run([sys.executable, "-I", LINT, "req.md", *args], cwd=self.dir, capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout

    def lineno(self, text, needle):
        for n, line in enumerate(text.split("\n"), 1):
            if needle in line:
                return n
        raise AssertionError(f"{needle!r} not in text")

    def finds(self, out, rule, where, *needles):
        return [x for x in out.splitlines() if x.startswith(f"FAIL {rule} {where}:") and all(n in x for n in needles)]

    def bad(self, text, rule, where, *needles):
        code, out = self.run_lint(text)
        self.assertEqual(code, 1, out)
        self.assertTrue(self.finds(out, rule, where, *needles), f"no FAIL {rule} {where} {needles} in:\n{out}")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        self.assertRegex(out.splitlines()[-1], r"[1-9]\d* finding\(s\)")
        return out

    def ok(self, text, *args):
        code, out = self.run_lint(text, *args)
        self.assertEqual(code, 0, out)
        self.assertNotIn("FAIL ", out)
        return out

    def counts(self, out):
        lines = out.splitlines()
        self.assertTrue(lines[-2].startswith("COUNTS "), out)
        return json.loads(lines[-2][7:])
