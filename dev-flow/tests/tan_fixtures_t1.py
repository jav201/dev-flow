"""Shared fixtures and subprocess runners for batch tan (increment tan-1) commit-2 (T1) tests."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.normpath(os.path.join(HERE, os.pardir))
SCRIPTS = os.path.join(SKILL, "scripts")
RULINGS_SCRIPT = os.path.join(SCRIPTS, "rulings_check.py")
MUTANT_SCRIPT = os.path.join(SCRIPTS, "mutant_check.py")
END_SCRIPT = os.path.join(SCRIPTS, "end_check.py")
CHECKS_JSON = os.path.join(SKILL, "checks.json")
INC = ".dev-flow/inc-1"
WHERE = INC + "/03-rulings.md"
CAP = 1048576

TABLE_HEAD = "| Id | Stage | Severity | Ruling | Where |\n|---|---|---|---|---|"
ROW_E5_MAJOR = "| F-1 | E5 | MAJOR | fixed | `gaugekit/dial.py` render_needle |"
ROW_E5_MINOR = "| F-2 | E5 | MINOR | rejected |  |"
ROW_E3_MAJOR = "| F-1 | E3 | MAJOR | fixed | `gaugekit/dial.py` render_needle |"
ROW_E4_EQ = "| R-GAUGE-004/1 | E4 | MINOR | equivalent | `gaugekit/marks.py` mark_invalid |"


def make_rulings(builders=("gemini-flash",), conductors=("claude-opus-5-5",),
                 reviewers=("E5 reviewer: code (claude-opus-5-5)",),
                 raw_role_lines=(), extra_lines=(), rows=None, builder_stages=("E3", "E5")):
    """Build a plain-text 03-rulings.md record from structured parts."""
    parts = ["# Rulings, increment 1", ""]
    role_block = [f"{s} builder: {m}" for s in builder_stages for m in builders]
    role_block += [f"Conductor: {m}" for m in conductors]
    role_block += list(reviewers)
    if role_block:
        parts.extend(role_block)
        parts.append("")
    for ln in raw_role_lines:
        parts.append(ln)
        parts.append("")
    for ln in extra_lines:
        parts.append(ln)
        parts.append("")
    if rows is not None:
        parts.append(TABLE_HEAD)
        parts.extend(rows)
        parts.append("")
    return "\n".join(parts).rstrip("\n") + "\n"


def lineno(text, needle, occurrence=0):
    """1-based line number of the requested occurrence of needle in text."""
    hits = [n for n, line in enumerate(text.splitlines(), 1) if needle in line]
    if occurrence >= len(hits):
        raise AssertionError(f"{needle!r} occurrence {occurrence} not found in text")
    return hits[occurrence]


def counts_of(out):
    """Parse the JSON payload of the COUNTS line from rulings_check output."""
    line = out.splitlines()[-2]
    assert line.startswith("COUNTS "), out
    return json.loads(line[len("COUNTS "):])


def pad_to_exact_bytes(base, target):
    """Pad a valid rulings markdown document with clean prose lines to exact UTF-8 byte length."""
    prefix = base.rstrip("\n") + "\n\nNotes for size boundary verification.\n\n"
    chunk = "Alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu.\n"
    parts = [prefix]
    cur = len(prefix.encode("utf-8"))
    while target - cur > len(chunk) + 20:
        parts.append(chunk)
        cur += len(chunk)
    rem = target - cur
    assert rem >= 2, f"unexpected remainder {rem}"
    parts.append("a" * (rem - 2) + ".\n")
    out = "".join(parts)
    assert len(out.encode("utf-8")) == target
    return out


def run_rulings(root, *args, timeout=10):
    """Run rulings_check.py in a child Python process with -I -B and UTF-8 decoding."""
    argv = [sys.executable, "-I", "-B", RULINGS_SCRIPT, *args]
    p = subprocess.run(argv, cwd=root, capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    return p.returncode, p.stdout, p.stderr


class RulingsT1Case(unittest.TestCase):
    """Base TestCase with an isolated temporary increment folder and exact-message assertions."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.inc_dir = os.path.join(self.root, INC)
        os.makedirs(self.inc_dir)
        self.path = os.path.join(self.inc_dir, "03-rulings.md")

    def write_rulings(self, text):
        with open(self.path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return text

    def check_stage(self, stage, text, folder=INC, timeout=10):
        self.write_rulings(text)
        return run_rulings(self.root, "--stage", stage, folder, timeout=timeout)

    def assert_pass(self, stage, text, counts=None):
        code, out, err = self.check_stage(stage, text)
        self.assertEqual((code, err), (0, ""), out)
        lines = out.splitlines()
        self.assertTrue(lines[-1].endswith("· PASS"), out)
        if counts is not None:
            self.assertEqual(counts_of(out), counts, out)
        return out

    def assert_gap(self, stage, text, exact_line, absent=()):
        code, out, err = self.check_stage(stage, text)
        self.assertEqual((code, err), (1, ""), out)
        lines = out.splitlines()
        self.assertIn(exact_line, lines, out)
        self.assertTrue(lines[-1].endswith("· FAIL"), out)
        for forbidden in absent:
            self.assertNotIn(forbidden, out)
        return out
