"""The hardened cases of case_check.py, split from test_case_check.py to keep each module short."""

import json
import os
import unittest

from test_case_check import CORE, CaseBase, EDGE, GOOD_CORE, GOOD_EDGE, INC


class Hardened(CaseBase):
    """Counterexamples found by mutating case_check.py: each fails on a named mutant and passes on the real code."""

    def counts(self, out):
        return json.loads(out.splitlines()[-2][7:])

    def test_other_typed_columns_are_refused(self):
        """REC-2 (F1): the case columns are a closed set: Status, Verdict, Outcome, Notes, Id are not in it."""
        for word in ("Status", "Verdict", "Outcome", "Notes", "Id", "Pass"):
            with self.subTest(column=word):
                self.edit("| Example |", f"| {word} |", EDGE)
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
        self.write(EDGE, "# Cases, edge\n\n| Case | Example | Test | Full or partial |\n|---|---|---|---|\n| R-GAUGE-004/1 | An out-of-range reading |\n")
        code, out, _ = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("row has 2 cells, header has 4", out)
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


if __name__ == '__main__':
    unittest.main()
