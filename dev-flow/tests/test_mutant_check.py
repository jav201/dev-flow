"""mutant_check.py (E4-2, E4-6, F10): the good transcript passes with its exact counts; every rule has a known-bad transcript (or rulings
file) made by ONE asserted edit of the good one, and the check must print a MUTANT line naming the subject and exit 1. The invented
toy project of toy.py supplies the requirements (five active, one withdrawn)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import toy  # noqa: E402

SCRIPT = os.path.join(HERE, os.pardir, "scripts", "mutant_check.py")
INC = ".dev-flow/inc-1"

GOOD = """\
mutant-run: 6 mutant(s) over the gauge slice
R-GAUGE-001/1: KILLED
    needle fixed at zero angle
R-GAUGE-002: KILLED
R-GAUGE-003/1: KILLED the dial was cleared

R-GAUGE-004/1: SURVIVED an equivalent rewrite
    same range test, other form
R-GAUGE-004/2: KILLED
R-GAUGE-005: KILLED
"""
RULINGS = """\
# Rulings, increment 1

E3: no findings.

| Id | Stage | Severity | Ruling | Where |
|---|---|---|---|---|
| R-GAUGE-004/1 | E4 | MINOR | equivalent | `gaugekit/marks.py` mark_invalid |
"""


class MutantBase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        toy.build(self.root)
        self.write("evidence/mutants.txt", GOOD)
        self.write("03-rulings.md", RULINGS)

    def write(self, rel, text):
        with open(os.path.join(self.root, INC, rel), "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def edit(self, old, new, rel="evidence/mutants.txt", base=GOOD):
        self.assertIn(old, base)
        text = base.replace(old, new, 1)
        self.assertNotEqual(text, base, "the edit changed nothing")
        self.write(rel, text)

    def run_check(self, *args):
        argv = [sys.executable, "-I", SCRIPT] + (list(args) if args else [INC])
        p = subprocess.run(argv, cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout, p.stderr

    def bad(self, *needles):
        code, out, _ = self.run_check()
        self.assertEqual(code, 1, out)
        lines = [x for x in out.splitlines() if x.startswith("MUTANT  ") and all(n in x for n in needles)]
        self.assertTrue(lines, f"no MUTANT line holding {needles} in:\n{out}")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        return out

    def passes(self):
        code, out, _ = self.run_check()
        self.assertEqual(code, 0, out)
        return out


class Good(MutantBase):
    def test_good_passes_with_exact_counts(self):
        """E4-2 (F10): the good transcript passes, COUNTS and the last line are exact."""
        lines = self.passes().splitlines()
        self.assertEqual(json.loads(lines[-2][7:]), {"mutants": 6, "killed": 5, "ruled": 1})
        self.assertEqual(lines[-1], "mutant_check: 6 mutant(s), 5 killed, 1 ruled, 0 gap(s) · PASS")

    def test_survivor_killed_by_a_later_line_needs_no_ruling(self):
        """E4-6 (F10): a re-run appended after a fix ends in KILLED; no ruling is read, so no rulings file is needed."""
        self.edit("    same range test, other form\n", "    same range test, other form\nR-GAUGE-004/1: KILLED after the fix\n")
        os.remove(os.path.join(self.root, INC, "03-rulings.md"))
        out = self.passes()
        self.assertEqual(json.loads(out.splitlines()[-2][7:]), {"mutants": 6, "killed": 6, "ruled": 0})

    def test_ruling_deferred_passes(self):
        """E4-6 (F10): `deferred`, like `rejected` and `removed`, accepts a survivor."""
        self.edit("| equivalent |", "| deferred |", "03-rulings.md", RULINGS)
        self.passes()

    def test_timeout_with_a_ruling_passes(self):
        """E4-6 (F10): a TIMEOUT is ruled like a survivor."""
        self.edit("R-GAUGE-004/1: SURVIVED", "R-GAUGE-004/1: TIMEOUT")
        self.passes()


class Usage(MutantBase):
    def test_no_argument(self):
        """E4-2: no folder argument exits 2."""
        p = subprocess.run([sys.executable, "-I", SCRIPT], cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 2)

    def test_option(self):
        """E4-2: an option the check does not take exits 2."""
        self.assertEqual(self.run_check("--all")[0], 2)

    def test_missing_transcript(self):
        """E4-2 (F10): a folder with no evidence/mutants.txt fails with a gap."""
        os.remove(os.path.join(self.root, INC, "evidence", "mutants.txt"))
        self.bad("mutants.txt", "cannot be read")

    def test_empty_transcript(self):
        """E4-2 (F10): an empty transcript inspected nothing, so it fails."""
        self.write("evidence/mutants.txt", "")
        self.bad("has no first line")
        self.bad("names no mutant")


class Grammar(MutantBase):
    def test_typed_line_appended(self):
        """E4-2 (F10): a typed `5/5 killed` line appended to generated evidence is refused, with its line number."""
        self.write("evidence/mutants.txt", GOOD + "5/5 killed\n")
        self.bad("mutants.txt:11:", "a line the mutant runner does not write")

    def test_first_line_missing(self):
        """E4-2 (F10): a transcript that does not open with `mutant-run:` is a gap."""
        self.edit("mutant-run: 6 mutant(s) over the gauge slice\n", "")
        self.bad("has no first line `mutant-run: <N> mutant(s)`")

    def test_blank_first_line(self):
        """E4-2 (F10): the first line is the `mutant-run:` line, not a blank one."""
        self.write("evidence/mutants.txt", "\n" + GOOD)
        self.bad("mutants.txt:1:", "a line the mutant runner does not write")

    def test_header_twice(self):
        """E4-2 (F10): the `mutant-run:` line appears once."""
        self.write("evidence/mutants.txt", GOOD + "mutant-run: 6 mutant(s)\n")
        self.bad("mutants.txt:11:", "a line the mutant runner does not write")

    def test_unknown_verdict_word(self):
        """E4-2 (F10): a verdict word outside the four is a refused line."""
        self.edit("R-GAUGE-005: KILLED", "R-GAUGE-005: PASSED")
        self.bad("mutants.txt:10:", "a line the mutant runner does not write")

    def test_detail_after_a_blank_line(self):
        """E4-2 (F10): a detail line stands directly under a verdict line, not after a blank."""
        self.edit("\nR-GAUGE-004/1: SURVIVED", "\n    orphan detail\nR-GAUGE-004/1: SURVIVED")
        self.bad("mutants.txt:7:", "a line the mutant runner does not write")

    def test_detail_with_three_spaces(self):
        """E4-2 (F10): a detail line starts with four spaces."""
        self.edit("    needle fixed", "   needle fixed")
        self.bad("mutants.txt:3:", "a line the mutant runner does not write")

    def test_blank_line_with_spaces(self):
        """E4-2 (F10): a blank line is empty; a line of spaces is not written by the runner."""
        self.edit("dial was cleared\n\n", "dial was cleared\n  \n")
        self.bad("mutants.txt:6:")


class Names(MutantBase):
    def test_count_differs_from_header(self):
        """E4-2 (F10): the distinct names are exactly N; a header that says 5 over 6 names is a gap."""
        self.edit("mutant-run: 6 ", "mutant-run: 5 ")
        self.bad("declares 5 mutant(s), the transcript names 6 distinct")

    def test_zero_mutants(self):
        """E4-2 (F10): N >= 1; `0 mutants` over a transcript of no verdict fails."""
        self.write("evidence/mutants.txt", "mutant-run: 0 mutant(s)\n")
        self.bad("names no mutant")

    def test_requirement_with_no_mutant(self):
        """E4-6 (F10): every active requirement has a mutant: R-GAUGE-005 has none."""
        self.edit("R-GAUGE-005: KILLED\n", "")
        self.bad("requirement R-GAUGE-005 has no mutant")

    def test_name_not_an_active_requirement(self):
        """E4-6 (F10): a mutant named for a requirement that does not exist is a gap."""
        self.edit("R-GAUGE-005: KILLED", "R-GAUGE-099: KILLED")
        self.bad("mutant 'R-GAUGE-099' is not an active requirement")

    def test_name_of_a_withdrawn_requirement(self):
        """E4-6 (F10): a withdrawn requirement is not active, so a mutant named for it is a gap."""
        self.edit("R-GAUGE-005: KILLED", "R-GAUGE-006: KILLED")
        self.bad("mutant 'R-GAUGE-006' is not an active requirement")


class Verdicts(MutantBase):
    def test_survivor_deferred_with_major_or_blocker_is_a_gap(self):
        """R-9: a survivor ruled `deferred` at severity MAJOR or BLOCKER is still open (as at E3): a gap, not a closed control."""
        for severity in ("MAJOR", "BLOCKER"):
            with self.subTest(severity=severity):
                self.write("03-rulings.md", RULINGS.replace("| MINOR | equivalent |", f"| {severity} | deferred |"))
                self.bad("mutant 'R-GAUGE-004/1'", f"{severity} ruled deferred", "still open")

    def test_survivor_equivalent_major_and_deferred_minor_close_it(self):
        """R-9: `equivalent` at MAJOR and `deferred` at MINOR still close a surviving control."""
        self.write("03-rulings.md", RULINGS.replace("| MINOR | equivalent |", "| MAJOR | equivalent |"))
        self.passes()
        self.write("03-rulings.md", RULINGS.replace("| equivalent |", "| deferred |"))
        self.passes()

    def test_anchor_missing(self):
        """E4-6 (F10): a last verdict ANCHOR-MISSING is a gap, ruled or not."""
        self.edit("R-GAUGE-005: KILLED", "R-GAUGE-005: ANCHOR-MISSING")
        self.bad("mutant 'R-GAUGE-005'", "ANCHOR-MISSING")

    def test_survivor_with_no_ruling_row(self):
        """E4-6 (F10): a SURVIVED name with no row in 03-rulings.md is a gap."""
        self.write("03-rulings.md", "\n".join(RULINGS.split("\n")[:6]) + "\n| F-1 | E3 | MINOR | rejected |  |\n")
        self.bad("mutant 'R-GAUGE-004/1' last verdict is SURVIVED", "no 03-rulings.md row with Stage E4")

    def test_survivor_ruled_fixed(self):
        """E4-6 (F10): a `fixed` row is not enough: the fix must show as an appended KILLED line."""
        self.edit("| equivalent |", "| fixed |", "03-rulings.md", RULINGS)
        self.bad("mutant 'R-GAUGE-004/1' last verdict is SURVIVED and ruled 'fixed'")

    def test_survivor_with_an_empty_ruling(self):
        """E4-6 (F10): a row with an empty Ruling does not rule the survivor."""
        self.edit("| equivalent |", "|  |", "03-rulings.md", RULINGS)
        self.bad("mutant 'R-GAUGE-004/1' last verdict is SURVIVED", "no 03-rulings.md row")

    def test_survivor_ruled_at_another_stage(self):
        """E4-6 (F10): the row must be Stage E4; an E5 row does not rule it."""
        self.edit("| E4 |", "| E5 |", "03-rulings.md", RULINGS)
        self.bad("mutant 'R-GAUGE-004/1' last verdict is SURVIVED")

    def test_survivor_with_no_rulings_file(self):
        """E4-6 (F10): a survivor needs the rulings file; its absence is a gap."""
        os.remove(os.path.join(self.root, INC, "03-rulings.md"))
        self.bad("03-rulings.md", "cannot be read")
        self.bad("mutant 'R-GAUGE-004/1' last verdict is SURVIVED")

    def test_timeout_without_ruling(self):
        """E4-6 (F10): a TIMEOUT with no ruling row is a gap."""
        self.edit("R-GAUGE-004/2: KILLED", "R-GAUGE-004/2: TIMEOUT")
        self.bad("mutant 'R-GAUGE-004/2' last verdict is TIMEOUT")

    def test_killed_then_survived_is_a_survivor(self):
        """E4-6 (F10): the LAST verdict counts: a KILLED line followed by a SURVIVED one leaves a survivor."""
        self.edit("R-GAUGE-005: KILLED\n", "R-GAUGE-005: KILLED\nR-GAUGE-005: SURVIVED\n")
        self.bad("mutant 'R-GAUGE-005' last verdict is SURVIVED")


if __name__ == "__main__":
    unittest.main()
