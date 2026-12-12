"""The reader and hardened cases of mutant_check.py, split from test_mutant_check.py to keep each module short."""

import json
import os
import unittest

from test_mutant_check import GOOD, INC, MutantBase, RULINGS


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


if __name__ == '__main__':
    unittest.main()
