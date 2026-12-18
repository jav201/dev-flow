"""The hardened cases of rulings_check.py, split from test_rulings_check.py to keep each module short."""

import json
import os
import sys
import unittest

from test_rulings_check import GOOD, INC, NONE, RulingBase, SCRIPT


class Hardened(RulingBase):
    """Counterexamples found by mutating rulings_check.py: each fails on a named mutant and passes on the real code."""

    def counts(self, out):
        return json.loads(out.splitlines()[-2][7:])

    def passes(self):
        code, out, _ = self.run_check()
        self.assertEqual(code, 0, out)
        return out

    def test_header_is_read_case_insensitive(self):
        """E3-5 (F8): the header is compared case-insensitively, so a lower-case header is the same header."""
        self.edit("| Id | Stage | Severity | Ruling | Where |", "| id | STAGE | severity | Ruling | where |")
        self.passes()

    def test_extra_column_is_a_header_gap(self):
        """E3-5 (F8): a sixth column is not the header, however the rows fill it."""
        text = "\n".join(ln + (" Note |" if "Severity" in ln else "---|" if ln.startswith("|---") else " x |") if ln.startswith("|") else ln
                          for ln in GOOD.split("\n"))
        self.assertNotEqual(text, GOOD)
        self.write(text)
        self.bad("the header is not")

    def test_ids_of_the_closed_grammar(self):
        """E3-5 (F8): `F-` with no digits and `R-GAUGE-004/` with no number are not ids; HLR- and LLR- ids are."""
        for bad in ("F-", "R-GAUGE-004/"):
            with self.subTest(bad=bad):
                self.edit("| R-GAUGE-004/1 |", f"| {bad} |")
                self.bad(f"Id '{bad}' is not")
        for good in ("HLR-GAUGE-004/1", "LLR-GAUGE-004", "R-GAUGE-004"):
            with self.subTest(good=good):
                self.edit("| R-GAUGE-004/1 |", f"| {good} |")
                self.passes()

    def test_stage_vocabulary_is_exactly_four(self):
        """E3-5 (F8): E1 is a stage; E0, E2 and E6 are not."""
        self.edit("| F-3 | E5 |", "| F-3 | E1 |")
        self.passes()
        for bad in ("E0", "E2", "E6"):
            with self.subTest(bad=bad):
                self.edit("| F-3 | E5 |", f"| F-3 | {bad} |")
                self.bad("row 'F-3'", f"Stage '{bad}' is not one of")

    def test_blocker_is_a_severity_and_counts_as_major(self):
        """E3-5 (F8): a BLOCKER finding ruled and placed passes and counts in `major`; CRITICAL is not a severity."""
        self.edit("| F-1 | E3 | MAJOR |", "| F-1 | E3 | BLOCKER |")
        self.assertEqual(self.counts(self.passes()), {"findings": 2, "major": 1, "ruled": 2})
        self.edit("| F-1 | E3 | MAJOR |", "| F-1 | E3 | CRITICAL |")
        self.bad("row 'F-1'", "Severity 'CRITICAL' is not one of")

    def test_blocker_without_where(self):
        """E3-5 (F8): a BLOCKER with an empty Where is a gap, as a MAJOR is."""
        self.edit("| MAJOR | fixed | `gaugekit/dial.py` render_needle |", "| BLOCKER | fixed |  |")
        self.bad("row 'F-1'", "Where is empty on a BLOCKER row")

    def test_every_ruling_word_is_accepted_and_no_other(self):
        """E3-5 (F8): fixed, removed, deferred (on a MINOR) are rulings; open, wontfix and `fi**xed**` are not."""
        for good in ("removed", "deferred", "fixed"):
            with self.subTest(good=good):
                self.edit("| F-2 | E3 | MINOR | rejected |", f"| F-2 | E3 | MINOR | {good} |")
                self.passes()
        for bad in ("open", "wontfix", "fi**xed**"):
            with self.subTest(bad=bad):
                self.edit("| F-2 | E3 | MINOR | rejected |", f"| F-2 | E3 | MINOR | {bad} |")
                self.bad("row 'F-2'", "is not empty or one of fixed")

    def test_where_placeholder_in_either_reading(self):
        """E3-5 (F8): a Where of `T**BD**` or `to**be**` is a placeholder in one of the two readings."""
        for cell in ("T**BD**", "to**be**"):
            with self.subTest(cell=cell):
                self.edit("`gaugekit/dial.py` render_needle", cell)
                self.bad("row 'F-1'", "Where is a placeholder")

    def test_pair_twice_on_any_stage(self):
        """E3-5 (F8): the (Id, Stage) key is judged for every stage, E5 included."""
        self.edit("| F-3 | E5 | MINOR |  |  |\n", "| F-3 | E5 | MINOR |  |  |\n| F-3 | E5 | MINOR |  |  |\n")
        self.bad("row 'F-3' Stage 'E5' appears twice")

    def test_line_inside_a_fence_is_not_the_stage_answer(self):
        """E3-5 (F8): `E3: no findings.` in a code fence is code, not the text line the stage needs."""
        self.edit("E3: no findings.\n", "```\nE3: no findings.\n```\n", NONE)
        self.bad("no E3 row and no line")

    def test_file_with_no_table_and_the_line_passes(self):
        """E3-5 (F8): at most one table: none, with `E3: no findings.`, is a pass with zero counts."""
        self.write(
            "# Rulings, increment 1\n\n"
            "E3 builder: gemini-flash\n"
            "Conductor: claude-opus-5-5\n"
            "E3 reviewer: design (claude-opus-5-5)\n\n"
            "E3: no findings.\n"
        )
        out = self.passes()
        self.assertEqual(self.counts(out), {"findings": 0, "major": 0, "ruled": 0})

    def test_counts_an_unruled_finding_and_a_blocker(self):
        """E3-5 (F8): `major` counts BLOCKER and MAJOR; `ruled` counts only findings with a ruling, even when the file has gaps."""
        self.edit("| F-1 | E3 | MAJOR | fixed |", "| F-1 | E3 | BLOCKER | fixed |")
        self.edit("| F-2 | E3 | MINOR | rejected |  |", "| F-2 | E3 | MINOR |  |  |", base=self.read_back())
        code, out, _ = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertEqual(self.counts(out), {"findings": 2, "major": 1, "ruled": 1})
        self.assertEqual(out.splitlines()[-1], "rulings_check: 2 finding(s), 1 major, 1 ruled, 1 gap(s) · FAIL")

    def read_back(self):
        with open(os.path.join(self.root, INC, "03-rulings.md"), encoding="utf-8") as f:
            return f.read()

    def test_missing_file_is_exactly_one_gap(self):
        """E3-5 (F8): a missing file is one gap with zero counts, not also `no E3 row`."""
        os.remove(os.path.join(self.root, INC, "03-rulings.md"))
        code, out, _ = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertEqual(len([x for x in out.splitlines() if x.startswith("RULING  ")]), 1, out)
        self.assertEqual(self.counts(out), {"findings": 0, "major": 0, "ruled": 0})

    def test_rulings_function_returns_the_gaps(self):
        """E3-5 (F8): the public reader returns the table's gaps to mutant_check, not only the rows."""
        self.edit("| MAJOR | fixed |", "| Major | fixed |")
        sys.path.insert(0, os.path.dirname(SCRIPT))
        import rulings_check
        rows, gaps = rulings_check.rulings(os.path.join(self.root, INC))
        self.assertEqual(len(rows), 4)
        self.assertEqual(len(gaps), 1, gaps)
        self.assertIn("Severity 'Major' is not one of", gaps[0])


    def test_cells_are_whole_values_not_prefixes_or_suffixes(self):
        """E3-5 (F8): an id, a stage, a severity, a ruling and a header word are whole values: garbage around them is a gap."""
        for old, new, needle in (("| F-1 |", "| F-1x |", "Id 'F-1x' is not"), ("| F-1 |", "| xF-1 |", "Id 'xF-1' is not"),
                                 ("| R-GAUGE-004/1 |", "| R-GAUGE-004/1x |", "is not F-<digits>"),
                                 ("| F-3 | E5 |", "| F-3 | E5x |", "Stage 'E5x' is not one of"),
                                 ("| F-3 | E5 |", "| F-3 | xE5 |", "Stage 'xE5' is not one of"),
                                 ("| MAJOR |", "| MAJORx |", "Severity 'MAJORx' is not one of"),
                                 ("| MAJOR |", "| xMAJOR |", "Severity 'xMAJOR' is not one of"),
                                 ("| rejected |", "| rejectedx |", "Ruling 'rejectedx' is not"),
                                 ("| rejected |", "| xrejected |", "Ruling 'xrejected' is not"),
                                 ("| Where |", "| Where x |", "the header is not")):
            with self.subTest(new=new):
                self.edit(old, new)
                self.bad(needle)

    def test_no_findings_line_is_the_whole_line(self):
        """E3-5 (F8): `E3: no findings.` with words before or after it is not the line."""
        for line in ("E3: no findings. None.", "Note E3: no findings."):
            with self.subTest(line=line):
                self.edit("E3: no findings.", line, NONE)
                self.bad("no E3 row and no line")


if __name__ == '__main__':
    unittest.main()
