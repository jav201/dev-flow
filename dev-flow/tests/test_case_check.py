"""case_check.py (REC-2, F1): the good case files pass with their exact counts; every rule of a case table has a known-bad file made
by ONE asserted edit of the good one, and the check must print a CASES line naming the subject and exit 1."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, os.pardir, "scripts", "case_check.py")
INC = ".dev-flow/inc-1"
CORE = "02-test-cases-core.md"
EDGE = "02-test-cases-edge.md"
NOT_EXACT = "the header is not exactly Case | Example | Test | Full or partial"

GOOD_CORE = """\
# Cases, core

| Case | Example | Test | Full or partial |
|---|---|---|---|
| R-GAUGE-001/1 | angle 90 | test_needle_angle | full |
| R-GAUGE-002/1 | reading 5 | test_dial_update | partial |
| R-GAUGE-003/1 | pipeline paused | test_hold_reading | full |
"""
GOOD_EDGE = """\
# Cases, edge

| Case | Example | Test | Full or partial |
|---|---|---|---|
| R-GAUGE-004/1 | reading 999 | `test_mark_invalid` | full |
| R-GAUGE-005/2 | label set | test_label_shown | partial |
"""


class CaseBase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        os.makedirs(os.path.join(self.root, INC))
        self.write(CORE, GOOD_CORE)
        self.write(EDGE, GOOD_EDGE)

    def write(self, name, text):
        with open(os.path.join(self.root, INC, name), "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def edit(self, old, new, name=CORE):
        good = GOOD_CORE if name == CORE else GOOD_EDGE
        self.assertIn(old, good)
        text = good.replace(old, new, 1)
        self.assertNotEqual(text, good, "the edit changed nothing")
        self.write(name, text)

    def run_check(self, *args):
        argv = [sys.executable, "-I", SCRIPT] + (list(args) if args else [INC])
        p = subprocess.run(argv, cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout, p.stderr

    def bad(self, *needles):
        code, out, _ = self.run_check()
        self.assertEqual(code, 1, out)
        lines = [x for x in out.splitlines() if x.startswith("CASES  ") and all(n in x for n in needles)]
        self.assertTrue(lines, f"no CASES line holding {needles} in:\n{out}")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        return out


class Good(CaseBase):
    def test_good_files_pass_with_exact_counts(self):
        """REC-2 (F1): the good case files pass, COUNTS and the last line are exact."""
        code, out, _ = self.run_check()
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        self.assertEqual(json.loads(lines[-2][7:]), {"cases": 5})
        self.assertEqual(lines[-1], "case_check: 5 case(s) in 2 file(s), 0 gap(s) · PASS")


class Outside(CaseBase):
    def test_case_named_outside_the_tables_is_a_gap(self):
        """R-8 (REC-2): a list line, a paragraph or a heading that names a case id is a gap: a result comes from the run."""
        for text in ("- R-GAUGE-001/1 passed\n", "R-GAUGE-001/1 is covered by the dial test.\n", "## R-GAUGE-001/1\n",
                     "see `R-GAUGE-002/1` here\n"):
            with self.subTest(text=text):
                self.write(CORE, GOOD_CORE + "\n" + text)
                self.bad(f"{CORE}:", "a requirement is named outside the case tables")

    def test_gap_names_the_line_of_the_text(self):
        """R-8: the gap carries the number of the offending line."""
        self.write(CORE, GOOD_CORE + "\n- R-GAUGE-003/1 passed\n")
        n = len(GOOD_CORE.split("\n")) + 1
        self.bad(f"{CORE}:{n}:", "named outside the case tables")

    def test_requirement_id_without_a_number_is_a_gap(self):
        """R-8 (round 2): `- R-GAUGE-003: not_run`, `- R-GAUGE-001 case 1: PASS` and `- R-GAUGE-001/ 1: PASS` typed a result beside a
        requirement id and passed; any requirement id outside the tables is a gap, with or without `/<n>`."""
        for text in ("- R-GAUGE-003: not_run\n", "- R-GAUGE-001 case 1: PASS\n", "- R-GAUGE-001/ 1: PASS\n",
                     "## R-GAUGE-001\n", "These cases cover R-GAUGE-001 and R-GAUGE-002.\n"):
            with self.subTest(text=text):
                self.write(CORE, GOOD_CORE + "\n" + text)
                self.bad(f"{CORE}:", "a requirement is named outside the case tables")

    def test_free_text_naming_no_requirement_id_passes(self):
        """R-8: a case file may carry free text that names no requirement id."""
        self.write(CORE, GOOD_CORE + "\nThese cases cover the dial and the gauge; the run decides.\n")
        code, out, _ = self.run_check()
        self.assertEqual(code, 0, out)

    def test_same_id_inside_a_table_row_is_not_a_gap(self):
        """R-8: the good files name case ids in their table rows and pass."""
        code, out, _ = self.run_check()
        self.assertEqual(code, 0, out)


class Usage(CaseBase):
    def test_no_argument_is_a_usage_error(self):
        """REC-2: no folder argument exits 2."""
        p = subprocess.run([sys.executable, "-I", SCRIPT], cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 2)

    def test_option_is_a_usage_error(self):
        """REC-2: an option the check does not take exits 2."""
        self.assertEqual(self.run_check("--all")[0], 2)

    def test_no_case_file_is_a_gap(self):
        """REC-2 (F1): a folder with no 02-test-cases*.md fails, never passes on nothing."""
        os.remove(os.path.join(self.root, INC, CORE))
        os.remove(os.path.join(self.root, INC, EDGE))
        self.bad("holds no 02-test-cases")

    def test_no_data_row_is_a_gap(self):
        """REC-2 (F1): case files whose tables hold no data row fail."""
        self.write(CORE, "\n".join(GOOD_CORE.split("\n")[:4]) + "\n")
        self.write(EDGE, "\n".join(GOOD_EDGE.split("\n")[:4]) + "\n")
        self.bad("hold no data row")


class Columns(CaseBase):
    def test_result_column_empty(self):
        """REC-2 (F1): a typed `Result` column is refused even when every cell of it is empty."""
        text = "\n".join(ln + (" Result |" if i == 2 else "---|" if i == 3 else "  |") if ln.startswith("|") else ln
                          for i, ln in enumerate(GOOD_CORE.split("\n")))
        self.assertNotEqual(text, GOOD_CORE)
        self.write(CORE, text)
        self.bad("column 'Result' is not a case column", "never from a typed column (REC-2)")

    def test_result_column_filled(self):
        """REC-2 (F1): a typed `Result` column filled with PASS is refused: a result comes from the test run."""
        text = "\n".join(ln + (" Result |" if i == 2 else "---|" if i == 3 else " PASS |") if ln.startswith("|") else ln
                          for i, ln in enumerate(GOOD_CORE.split("\n")))
        self.assertNotEqual(text, GOOD_CORE)
        self.write(CORE, text)
        self.bad("column 'Result' is not a case column", "never from a typed column (REC-2)")

    def test_result_column_in_the_second_file(self):
        """REC-2 (F1): the column rule holds for every file, not only the first."""
        self.edit("| Example | Test |", "| Example | Result |", EDGE)
        self.bad(EDGE, "column 'Result' is not a case column")

    def test_column_twice(self):
        """R-14 (DF-2): a column twice is the one gap `the header is not exactly ...`."""
        self.edit("| Example | Test | Full or partial |", "| Example | Example | Full or partial |")
        self.bad(NOT_EXACT)

    def test_case_column_missing(self):
        """R-14 (DF-2): the `Case` column is part of the four, so a header without it is not exactly the four."""
        self.edit("| Case | Example | Test |", "| Test | Example | Full or partial |", EDGE)
        self.bad(EDGE, NOT_EXACT)

    def test_header_with_the_case_column_alone(self):
        """R-14 (DF-2): `| Case |` alone used to PASS; it is now the exact-header gap."""
        self.write(EDGE, "# Cases, edge\n\n| Case |\n|---|\n| R-GAUGE-004/1 |\n")
        self.bad(EDGE, NOT_EXACT)

    def test_objective_column_is_refused(self):
        """R-14 (DF-2): `Objective` is dropped: the card asks for four columns."""
        self.edit("| Example |", "| Objective |", EDGE)
        self.bad(EDGE, "column 'Objective' is not a case column")

    def test_four_known_columns_in_another_order(self):
        """R-14 (DF-2): the four names in another order are the exact-header gap."""
        self.edit("| Example | Test |", "| Test | Example |", EDGE)
        self.bad(EDGE, NOT_EXACT)

    def test_five_columns_with_result(self):
        """R-14 (DF-2): the four plus `Result` is refused for the typed column; the four alone is the twin that passes."""
        self.write(EDGE, GOOD_EDGE.replace("| Full or partial |", "| Full or partial | Result |").replace("|---|---|---|---|", "|---|---|---|---|---|")
                   .replace("| full |", "| full |  |").replace("| partial |", "| partial |  |"))
        self.bad(EDGE, "column 'Result' is not a case column")
        self.write(EDGE, GOOD_EDGE)
        code, out, _ = self.run_check()
        self.assertEqual((code, out.splitlines()[-1].endswith("· PASS")), (0, True), out)


class Rows(CaseBase):
    def test_case_id_not_a_requirement(self):
        """REC-2 (F1): a case whose id is a story id (US-1/1) is not <requirement id>/<n>."""
        self.edit("R-GAUGE-001/1", "US-1/1")
        self.bad("case 'US-1/1'", "is not <requirement id>/<n>")

    def test_case_without_number(self):
        """REC-2 (F1): a case with no /<n> is a gap."""
        self.edit("R-GAUGE-002/1", "R-GAUGE-002")
        self.bad("case 'R-GAUGE-002'", "is not <requirement id>/<n>")

    def test_case_number_not_digits(self):
        """REC-2 (F1): the case number is ASCII digits."""
        self.edit("R-GAUGE-005/2", "R-GAUGE-005/b", EDGE)
        self.bad("case 'R-GAUGE-005/b'")

    def test_full_or_partial_other_word(self):
        """REC-2 (F1): `full or partial` is exactly full or partial; `Full` and `pass` are not."""
        self.edit("| full |", "| Full |")
        self.bad("case 'R-GAUGE-001/1'", "is not exactly full or partial")

    def test_test_cell_with_space(self):
        """REC-2 (F1): a test cell holds no space."""
        self.edit("test_dial_update", "test dial update")
        self.bad("case 'R-GAUGE-002/1'", "cell 'test' holds a space")

    def test_empty_cell(self):
        """REC-2 (F1): no cell of a row is empty."""
        self.edit("| angle 90 |", "|  |")
        self.bad("case 'R-GAUGE-001/1'", "cell 'example' is empty")

    def test_empty_test_cell_in_the_second_file(self):
        """REC-2 (F1): an empty test cell is a gap in any file."""
        self.edit("| `test_mark_invalid` |", "|  |", EDGE)
        self.bad(EDGE, "cell 'test' is empty")


class Reader(CaseBase):
    def test_tab_is_a_reader_finding(self):
        """REC-2 (F1): a tab in a cell is a reader finding, so a gap of this check."""
        self.edit("reading 5", "reading\t5")
        self.bad("tab: use spaces")

    def test_html_comment_is_a_reader_finding(self):
        """REC-2 (F1): an HTML comment is a reader finding, so a gap."""
        self.write(EDGE, GOOD_EDGE + "\n<!-- hidden -->\n")
        self.bad(EDGE, "tag, a comment")


if __name__ == "__main__":
    unittest.main()
