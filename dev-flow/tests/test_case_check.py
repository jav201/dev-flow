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

GOOD_CORE = """\
# Cases, core

| Case | Example | Objective | Test | Full or partial |
|---|---|---|---|---|
| R-GAUGE-001/1 | angle 90 | The needle sits at the reading angle | test_needle_angle | full |
| R-GAUGE-002/1 | reading 5 | The dial updates on a reading | test_dial_update | partial |
| R-GAUGE-003/1 | pipeline paused | The last reading is held | test_hold_reading | full |
"""
GOOD_EDGE = """\
# Cases, edge

| Case | Objective | Test |
|---|---|---|
| R-GAUGE-004/1 | An out-of-range reading is marked | `test_mark_invalid` |
| R-GAUGE-005/2 | A labelled widget shows its label | test_label_shown |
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
        p = subprocess.run([sys.executable, "-I", SCRIPT], cwd=self.root, capture_output=True, text=True)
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
        self.edit("| Test |", "| Result |", EDGE)
        self.bad(EDGE, "column 'Result' is not a case column")

    def test_column_twice(self):
        """REC-2 (F1): a case column at most once."""
        self.edit("| Objective | Test | Full or partial |", "| Objective | Objective | Full or partial |")
        self.bad("column 'objective' appears twice")

    def test_case_column_missing(self):
        """REC-2 (F1): the `case` column is required."""
        self.edit("| Case | Objective | Test |", "| Example | Objective | Test |", EDGE)
        self.bad("the table has no `case` column")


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
        self.edit("The dial updates", "The dial\tupdates")
        self.bad("tab: use spaces")

    def test_html_comment_is_a_reader_finding(self):
        """REC-2 (F1): an HTML comment is a reader finding, so a gap."""
        self.write(EDGE, GOOD_EDGE + "\n<!-- hidden -->\n")
        self.bad(EDGE, "tag, a comment")


class Hardened(CaseBase):
    """Counterexamples found by mutating case_check.py: each fails on a named mutant and passes on the real code."""

    def counts(self, out):
        return json.loads(out.splitlines()[-2][7:])

    def test_other_typed_columns_are_refused(self):
        """REC-2 (F1): the case columns are a closed set: Status, Verdict, Outcome, Notes, Id are not in it."""
        for word in ("Status", "Verdict", "Outcome", "Notes", "Id", "Pass"):
            with self.subTest(column=word):
                self.edit("| Objective |", f"| {word} |", EDGE)
                self.bad(EDGE, f"column '{word}' is not a case column")

    def test_cells_under_a_refused_column_are_still_judged(self):
        """REC-2 (F1): a typed Result column with empty cells also reports each empty cell, `unknown` for the column."""
        text = "\n".join(ln + (" Result |" if i == 2 else "---|" if i == 3 else "  |") if ln.startswith("|") else ln
                          for i, ln in enumerate(GOOD_CORE.split("\n")))
        self.write(CORE, text)
        self.bad("case 'R-GAUGE-001/1'", "cell 'unknown' is empty")

    def test_every_requirement_prefix_is_a_case_id(self):
        """REC-2 (F1): the case id is an HLR-, LLR- or R- id; a test or story id (TC-, AT-, US-) is not."""
        for good in ("HLR-GAUGE-001/1", "LLR-GAUGE-003/2"):
            with self.subTest(good=good):
                self.edit("R-GAUGE-005/2", good, EDGE)
                code, out, _ = self.run_check()
                self.assertEqual(code, 0, out)
        for bad in ("TC-GAUGE-001/1", "AT-GAUGE-001/1"):
            with self.subTest(bad=bad):
                self.edit("R-GAUGE-005/2", bad, EDGE)
                self.bad(f"case '{bad}'", "is not <requirement id>/<n>")

    def test_case_number_is_not_empty(self):
        """REC-2 (F1): `R-GAUGE-002/` has a slash and no number: a gap."""
        self.edit("R-GAUGE-002/1", "R-GAUGE-002/")
        self.bad("case 'R-GAUGE-002/'", "is not <requirement id>/<n>")

    def test_case_id_is_read_in_both_readings(self):
        """REC-2 (F1): `R-GAUGE-**1**/1` reads `R-GAUGE-1/1` and `R-GAUGE- 1 /1`; the second is not an id, so it is a gap."""
        self.edit("R-GAUGE-001/1", "R-GAUGE-**1**/1")
        self.bad("R-GAUGE-1/1", "is not <requirement id>/<n>")

    def test_full_or_partial_takes_no_third_word(self):
        """REC-2 (F1): `n/a`, `yes` and `done` are not `full` or `partial`."""
        for word in ("n/a", "yes", "done"):
            with self.subTest(word=word):
                self.edit("| full |", f"| {word} |")
                self.bad("case 'R-GAUGE-001/1'", "is not exactly full or partial")

    def test_a_file_named_without_a_suffix_is_read(self):
        """REC-2 (F1): `02-test-cases.md` is a case file as much as `02-test-cases-core.md`."""
        for name in (CORE, EDGE):
            os.remove(os.path.join(self.root, INC, name))
        self.write("02-test-cases.md", GOOD_CORE)
        code, out, _ = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.counts(out), {"cases": 3})
        self.assertIn("in 1 file(s)", out.splitlines()[-1])

    def test_folder_name_with_glob_characters(self):
        """REC-2 (F1): a folder named `inc[1]` is a folder, not a glob pattern: its case files are found."""
        odd = os.path.join(self.root, ".dev-flow", "inc[1]")
        os.makedirs(odd)
        for name, text in ((CORE, GOOD_CORE), (EDGE, GOOD_EDGE)):
            with open(os.path.join(odd, name), "w", encoding="utf-8", newline="") as f:
                f.write(text)
        code, out, _ = self.run_check(".dev-flow/inc[1]")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.counts(out), {"cases": 5})

    def test_two_folders_are_a_usage_error(self):
        """REC-2: exactly one folder argument; two exit 2."""
        self.assertEqual(self.run_check(INC, INC)[0], 2)

    def test_file_that_is_not_utf8(self):
        """REC-2 (F1): a case file that is not UTF-8 is a gap (exit 1), not a traceback."""
        with open(os.path.join(self.root, INC, EDGE), "wb") as f:
            f.write(GOOD_EDGE.encode("utf-8") + b"\xff\xfe\n")
        code, out, err = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertNotIn("Traceback", err)
        self.assertIn(f"{EDGE}: is not valid UTF-8", out)
        self.assertEqual(self.counts(out), {"cases": 3})

    def test_second_table_of_a_file_is_a_case_table_too(self):
        """REC-2 (F1): every table of a file is judged, not only the first: a Result column in the second is refused."""
        self.write(EDGE, GOOD_EDGE + "\n| Case | Result |\n|---|---|\n| R-GAUGE-004/3 | PASS |\n")
        self.bad(EDGE, "column 'Result' is not a case column")
        self.assertEqual(self.counts(self.run_check()[1]), {"cases": 6})

    def test_rows_the_reader_refused_are_not_cases(self):
        """REC-2 (F1): a file whose only rows have the wrong cell count holds no data row: the reader's finding AND the empty count."""
        os.remove(os.path.join(self.root, INC, CORE))
        self.write(EDGE, "# Cases, edge\n\n| Case | Objective | Test |\n|---|---|---|\n| R-GAUGE-004/1 | An out-of-range reading |\n")
        code, out, _ = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("row has 2 cells, header has 3", out)
        self.assertIn("hold no data row", out)
        self.assertEqual(self.counts(out), {"cases": 0})

    def test_counts_do_not_depend_on_the_gaps(self):
        """REC-2 (F1): COUNTS cases is the number of data rows even when rows carry gaps."""
        self.edit("| angle 90 |", "|  |")
        code, out, _ = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertEqual(self.counts(out), {"cases": 5})
        self.assertIn("case_check: 5 case(s) in 2 file(s), 1 gap(s) · FAIL", out)


    def test_cells_are_whole_values_not_prefixes_or_suffixes(self):
        """REC-2 (F1): a case id, a `full or partial` word and a column header are whole values: garbage around them is a gap."""
        for old, new, needle in (("R-GAUGE-001/1", "R-GAUGE-001/1x", "is not <requirement id>/<n>"),
                                 ("R-GAUGE-001/1", "xR-GAUGE-001/1", "is not <requirement id>/<n>"),
                                 ("R-GAUGE-001/1", "R-GAUGE-001/1 b", "is not <requirement id>/<n>"),
                                 ("| full |", "| fullx |", "is not exactly full or partial"),
                                 ("| full |", "| xfull |", "is not exactly full or partial"),
                                 ("| full |", "| full partial |", "is not exactly full or partial")):
            with self.subTest(new=new):
                self.edit(old, new)
                self.bad(needle)
        for head in ("Case notes", "xtest", "Test run"):
            with self.subTest(head=head):
                self.edit("| Test |", f"| {head} |", EDGE)
                self.bad(EDGE, f"column '{head}' is not a case column")

    def test_files_are_read_in_name_order(self):
        """REC-2 (F1): the gaps come file by file in name order, whatever order the directory lists."""
        for name in os.listdir(os.path.join(self.root, INC)):
            os.remove(os.path.join(self.root, INC, name))
        names = ["g", "c", "h", "a", "e", "b", "f", "d"]
        for n in names:
            self.write(f"02-test-cases-{n}.md", GOOD_EDGE.replace("R-GAUGE-004/1", f"US-{n}/1"))
        code, out, _ = self.run_check()
        self.assertEqual(code, 1, out)
        seen = [x.split("02-test-cases-")[1][0] for x in out.splitlines() if x.startswith("CASES  ")]
        self.assertEqual(seen, sorted(seen))
        self.assertEqual(len(set(seen)), 8, out)


if __name__ == "__main__":
    unittest.main()
