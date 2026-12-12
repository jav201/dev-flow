"""DF-2 tester controls for the four case columns, run through the shipped script on a folder (not through its helpers). Each case is a
known-bad table and the good table beside it: markup and letter case in the header are read away, a fifth cell, a missing cell, an
`Objective` column or a typed result is a gap that says why, and the cells of a row are exactly full or partial, not empty, no space."""
import os
import subprocess
import sys
import tempfile
import unittest

import toy_full

CASE_CHECK = os.path.join(toy_full.SKILL, "scripts", "case_check.py")
HEAD = "| Case | Example | Test | Full or partial |\n|---|---|---|---|\n"
ROW = "| LLR-1/1 | a gauge reads 3 | test_reads | full |\n"
REC2 = "a result comes from the test run, never from a typed column (REC-2)"
NOT_EXACT = "the header is not exactly Case | Example | Test | Full or partial"


def table(text):
    """-> (exit code, the CASES gap lines) of case_check on a folder holding one case file with `text`."""
    with tempfile.TemporaryDirectory() as folder:
        with open(os.path.join(folder, "02-test-cases.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        p = subprocess.run([sys.executable, "-I", "-B", CASE_CHECK, folder], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, [x for x in p.stdout.splitlines() if x.startswith("CASES")]


class FourColumns(unittest.TestCase):
    def bad(self, text, *needles):
        code, gaps = table(text)
        self.assertEqual(code, 1, gaps)
        joined = "\n".join(gaps)
        for needle in needles:
            self.assertIn(needle, joined)

    def test_the_good_table_and_its_read_away_spellings_pass(self):
        """Twin: the four columns in order pass; so do markup around a header cell, capital letters and `Full Or Partial`."""
        for head in (HEAD, "| **Case** | _Example_ | `Test` | Full or partial |\n|---|---|---|---|\n",
                     "| CASE | EXAMPLE | TEST | FULL OR PARTIAL |\n|---|---|---|---|\n", "| Case | Example | Test | Full Or Partial |\n|---|---|---|---|\n"):
            with self.subTest(head=head.splitlines()[0]):
                self.assertEqual(table(head + ROW), (0, []))

    def test_a_fifth_column_is_refused_with_the_rec2_text(self):
        """`Result` as a fifth header cell is a gap that carries the REC-2 sentence; `Objective` is refused the same way."""
        self.bad(HEAD.replace("partial |", "partial | Result |").replace("---|---|---|---|", "---|---|---|---|---|")
                 + ROW.replace("full |", "full | PASS |"), "column 'Result' is not a case column", REC2)
        self.bad("| Case | Objective | Example | Test | Full or partial |\n|---|---|---|---|---|\n| LLR-1/1 | o | a | test_a | full |\n",
                 "column 'Objective' is not a case column", REC2)

    def test_a_header_that_is_not_exactly_the_four_is_one_gap(self):
        """Swapped order, `Case` twice and `Case` alone are each `the header is not exactly ...`; the typed-result gap is not used."""
        for head, row in (("| Case | Test | Example | Full or partial |", "| LLR-1/1 | test_a | a | full |"),
                          ("| Case | Case | Test | Full or partial |", "| LLR-1/1 | LLR-1/1 | test_a | full |"),
                          ("| Case |", "| LLR-1/1 |"), ("| Case | Example | Test |", "| LLR-1/1 | a | test_a |")):
            with self.subTest(head=head):
                cells = head.count("|") - 1
                self.bad(f"{head}\n|{'---|' * cells}\n{row}\n", NOT_EXACT)

    def test_a_row_of_another_width_than_the_header_is_a_gap(self):
        """Four header cells with a five-cell row, and with a three-cell row, each say how many cells each has."""
        self.bad(HEAD + "| LLR-1/1 | a | test_a | full | PASS |\n", "row has 5 cells, header has 4")
        self.bad(HEAD + "| LLR-1/1 | a | test_a |\n", "row has 3 cells, header has 4")

    def test_the_cells_of_a_row(self):
        """`Full`, `FULL`, an empty `Example`, a `Test` with a space and an invisible character are each a gap naming the cell; twin: the
        row with `partial` passes."""
        self.assertEqual(table(HEAD + ROW.replace("full", "partial")), (0, []))
        for old, new, needle in (("full", "Full", "cell 'full or partial' is not exactly full or partial"),
                                 ("full", "FULL", "cell 'full or partial' is not exactly full or partial"),
                                 ("a gauge reads 3", " ", "cell 'example' is empty"),
                                 ("test_reads", "test reads", "cell 'test' holds a space"),
                                 ("full", "fu​ll", "U+200B")):
            with self.subTest(new=new):
                self.bad(HEAD + ROW.replace(old, new), needle)

    def test_a_test_cell_with_a_no_break_space_is_a_gap(self):
        """A `Test` cell with U+00A0 is the gap `holds a space` (white space of any kind, not only the ASCII space); twin: the cell without."""
        self.assertEqual(table(HEAD + ROW), (0, []))
        self.bad(HEAD + ROW.replace("test_reads", "test\u00a0reads"), "cell 'test' holds a space")


if __name__ == "__main__":
    unittest.main()
