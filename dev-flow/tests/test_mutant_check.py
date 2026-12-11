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
        p = subprocess.run([sys.executable, "-I", SCRIPT], cwd=self.root, capture_output=True, text=True)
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


class Reader(MutantBase):
    def test_tab_in_rulings_is_a_gap(self):
        """E4-6 (F10): a reader finding in 03-rulings.md is a gap here, since the survivor reads it."""
        self.edit("mark_invalid", "mark\tinvalid", "03-rulings.md", RULINGS)
        self.bad("03-rulings.md", "tab: use spaces")

    def test_comment_in_rulings_is_a_gap(self):
        """E4-6 (F10): an HTML comment in 03-rulings.md is a gap here."""
        self.write("03-rulings.md", RULINGS + "\n<!-- hidden -->\n")
        self.bad("03-rulings.md", "tag, a comment")

    def test_tab_in_requirements_is_a_gap(self):
        """E4-2 (F10): a reader finding in 01-requirements.md is a gap of this check too."""
        path = os.path.join(self.root, INC, "01-requirements.md")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("Invalid marks", text)
        self.write("01-requirements.md", text.replace("Invalid marks", "Invalid\tmarks"))
        self.bad("01-requirements.md", "tab: use spaces")

    def test_comment_in_requirements_is_a_gap(self):
        """E4-2 (F10): an HTML comment in 01-requirements.md is a gap."""
        path = os.path.join(self.root, INC, "01-requirements.md")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.write("01-requirements.md", text + "\n<!-- hidden -->\n")
        self.bad("01-requirements.md", "tag, a comment")


class Hardened(MutantBase):
    """Counterexamples found by mutating mutant_check.py: each fails on a named mutant and passes on the real code."""

    def counts(self, out):
        return json.loads(out.splitlines()[-2][7:])

    def test_header_takes_two_digit_counts(self):
        """E4-2 (F10): N is any run of digits: ten mutants under `mutant-run: 10 mutant(s)` pass."""
        names = [f"R-GAUGE-001/{n}" for n in range(1, 7)] + [f"R-GAUGE-00{n}" for n in range(2, 6)]
        self.write("evidence/mutants.txt", "mutant-run: 10 mutant(s)\n" + "".join(f"{n}: KILLED\n" for n in names))
        out = self.passes()
        self.assertEqual(self.counts(out), {"mutants": 10, "killed": 10, "ruled": 0})

    def test_header_word_is_exactly_mutant_s(self):
        """E4-2 (F10, contract amendment 4): the header writes the literal `mutant(s)`; `mutants` is a refused line."""
        self.edit("mutant-run: 6 mutant(s) over", "mutant-run: 6 mutants over")
        self.bad("has no first line")

    def test_detail_lines_stack(self):
        """E4-2 (F10): a detail line may stand under another detail line, not only under a verdict line."""
        self.edit("    same range test, other form\n", "    same range test, other form\n    second note\n")
        self.passes()

    def test_empty_transcript_is_two_gaps_and_no_refused_line(self):
        """E4-2 (F10): an empty file is `no first line` and `names no mutant`, and its end of file is not a refused line."""
        self.write("evidence/mutants.txt", "")
        out = self.bad("has no first line")
        self.assertEqual(len([x for x in out.splitlines() if x.startswith("MUTANT  ")]), 2, out)

    def test_header_declares_more_than_the_names(self):
        """E4-2 (F10): the distinct names are exactly N: a header of 7 over 6 names is a gap, as 5 over 6 is."""
        self.edit("mutant-run: 6 ", "mutant-run: 7 ")
        self.bad("declares 7 mutant(s), the transcript names 6 distinct")

    def test_counts_report_the_declared_n(self):
        """E4-2 (F10): COUNTS mutants is N as the first line declares it, also when the names disagree."""
        self.edit("mutant-run: 6 ", "mutant-run: 5 ")
        out = self.bad("declares 5 mutant(s)")
        self.assertEqual(self.counts(out), {"mutants": 5, "killed": 5, "ruled": 1})
        self.write("evidence/mutants.txt", "mutant-run: 3 mutant(s)\n")
        out = self.bad("names no mutant")
        self.assertEqual(self.counts(out), {"mutants": 3, "killed": 0, "ruled": 0})

    def test_survivor_ruled_rejected_or_removed_passes(self):
        """E4-6 (F10): `rejected` and `removed` accept a survivor as `equivalent` and `deferred` do."""
        for word in ("rejected", "removed"):
            with self.subTest(ruling=word):
                self.edit("| equivalent |", f"| {word} |", "03-rulings.md", RULINGS)
                out = self.passes()
                self.assertEqual(self.counts(out)["ruled"], 1)

    def test_ruling_must_name_the_survivor(self):
        """E4-6 (F10): an E4 row for ANOTHER id does not rule the survivor."""
        self.edit("| R-GAUGE-004/1 | E4 |", "| R-GAUGE-005 | E4 |", "03-rulings.md", RULINGS)
        self.bad("mutant 'R-GAUGE-004/1' last verdict is SURVIVED", "no 03-rulings.md row with Stage E4")

    def test_rulings_gap_is_reported_once_for_many_survivors(self):
        """E4-6 (F10): the rulings file is read once however many survivors need it: its own gap is one line."""
        self.edit("R-GAUGE-004/2: KILLED", "R-GAUGE-004/2: SURVIVED")
        rulings = RULINGS.replace("E3: no findings.", "E3: no\tfindings.") + "| R-GAUGE-004/2 | E4 | MINOR | equivalent |  |\n"
        self.write("03-rulings.md", rulings)
        out = self.bad("03-rulings.md", "tab: use spaces")
        self.assertEqual(len([x for x in out.splitlines() if "tab: use spaces" in x]), 1, out)

    def test_every_requirement_without_a_mutant_is_named(self):
        """E4-6 (F10): each active requirement with no mutant has its own gap, not only the first."""
        self.write("evidence/mutants.txt", GOOD.replace("R-GAUGE-005: KILLED\n", "").replace("R-GAUGE-002: KILLED\n", ""))
        out = self.bad("requirement R-GAUGE-005 has no mutant")
        self.assertIn("requirement R-GAUGE-002 has no mutant", out)

    def test_requirements_with_no_active_requirement(self):
        """E4-6 (F10): a requirements file that holds no active requirement is a gap of its own."""
        self.write("01-requirements.md", "# Requirements\n\nNothing is required yet.\n")
        self.bad("01-requirements.md", "holds no active requirement")

    def test_missing_requirements_file_is_a_gap(self):
        """E4-2 (F10): a folder with no 01-requirements.md fails with a gap, never passes on nothing."""
        os.remove(os.path.join(self.root, INC, "01-requirements.md"))
        self.bad("01-requirements.md", "cannot be read")

    def test_transcript_that_is_not_utf8(self):
        """E4-2 (F10): a transcript that is not UTF-8 is a gap (exit 1), not a traceback."""
        with open(os.path.join(self.root, INC, "evidence", "mutants.txt"), "wb") as f:
            f.write(GOOD.encode("utf-8") + b"\xff\xfe\n")
        code, out, err = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertNotIn("Traceback", err)
        self.assertIn("is not valid UTF-8", out)

    def test_two_folders_are_a_usage_error(self):
        """E4-2: exactly one folder argument; two exit 2."""
        self.assertEqual(self.run_check(INC, INC)[0], 2)


    def test_header_has_one_space_after_the_colon(self):
        """E4-2 (F10): the runner writes `mutant-run: <N>` with one space; two spaces is a refused line."""
        self.edit("mutant-run: 6 ", "mutant-run:  6 ")
        self.bad("has no first line")

    def test_detail_line_needs_a_visible_character(self):
        """E4-2 (F10): a line of four spaces under a verdict is not a detail line."""
        self.edit("R-GAUGE-002: KILLED\n", "R-GAUGE-002: KILLED\n    \n")
        self.bad("mutants.txt:5:", "a line the mutant runner does not write")

    def test_names_are_requirement_ids_with_a_number_suffix(self):
        """E4-2 (F10): a name is an HLR-, LLR- or R- id with `/<digits>`; `US-1`, `R-GAUGE-004/` are refused lines, LLR- is a name."""
        for bad in ("US-1: KILLED", "R-GAUGE-004/: KILLED", "R-GAUGE-004/x: KILLED"):
            with self.subTest(line=bad):
                self.write("evidence/mutants.txt", GOOD + bad + "\n")
                self.bad("mutants.txt:11:", "a line the mutant runner does not write")
        self.write("evidence/mutants.txt", GOOD + "LLR-GAUGE-001: KILLED\n")
        self.bad("mutant 'LLR-GAUGE-001' is not an active requirement")
        self.write("evidence/mutants.txt", GOOD + "HLR-GAUGE-001: KILLED\n")
        self.bad("mutant 'HLR-GAUGE-001' is not an active requirement")


if __name__ == "__main__":
    unittest.main()
