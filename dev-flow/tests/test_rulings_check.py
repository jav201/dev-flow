"""rulings_check.py (E3-5, F8): the good rulings file passes with its exact counts; every rule of the table and of stage E3 has a
known-bad file made by ONE asserted edit of the good one, and the check must print a RULING line naming the subject and exit 1."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, os.pardir, "scripts", "rulings_check.py")
INC = ".dev-flow/inc-1"

GOOD = """\
# Rulings, increment 1

Review of the dial slice, two findings.

| Id | Stage | Severity | Ruling | Where |
|---|---|---|---|---|
| F-1 | E3 | MAJOR | fixed | `gaugekit/dial.py` render_needle |
| F-2 | E3 | MINOR | rejected |  |
| R-GAUGE-004/1 | E4 | MINOR | equivalent | `gaugekit/marks.py` mark_invalid |
| F-3 | E5 | MINOR |  |  |
"""
NONE = """\
# Rulings, increment 1

E3: no findings.

| Id | Stage | Severity | Ruling | Where |
|---|---|---|---|---|
| R-GAUGE-004/1 | E4 | MINOR | equivalent | `gaugekit/marks.py` mark_invalid |
"""


class RulingBase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        os.makedirs(os.path.join(self.root, INC))
        self.write(GOOD)

    def write(self, text):
        with open(os.path.join(self.root, INC, "03-rulings.md"), "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def edit(self, old, new, base=GOOD):
        self.assertIn(old, base)
        text = base.replace(old, new, 1)
        self.assertNotEqual(text, base, "the edit changed nothing")
        self.write(text)

    def run_check(self, *args):
        argv = [sys.executable, "-I", SCRIPT] + (list(args) if args else ["--stage", "E3", INC])
        p = subprocess.run(argv, cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout, p.stderr

    def bad(self, *needles):
        code, out, _ = self.run_check()
        self.assertEqual(code, 1, out)
        lines = [x for x in out.splitlines() if x.startswith("RULING  ") and all(n in x for n in needles)]
        self.assertTrue(lines, f"no RULING line holding {needles} in:\n{out}")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        return out


class Good(RulingBase):
    def test_good_file_passes_with_exact_counts(self):
        """E3-5 (F8): the good file passes, COUNTS and the last line are exact."""
        code, out, _ = self.run_check()
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        self.assertEqual(json.loads(lines[-2][7:]), {"findings": 2, "major": 1, "ruled": 2})
        self.assertEqual(lines[-1], "rulings_check: 2 finding(s), 1 major, 2 ruled, 0 gap(s) · PASS")

    def test_no_findings_line_passes(self):
        """E3-5 (F8): with no E3 row the line `E3: no findings.` is the answer."""
        self.write(NONE)
        code, out, _ = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(out.splitlines()[-2][7:]), {"findings": 0, "major": 0, "ruled": 0})

    def test_minor_deferred_is_allowed(self):
        """E3-5: only a BLOCKER or MAJOR ruled deferred is open; a MINOR may be deferred."""
        self.edit("| MINOR | rejected |", "| MINOR | deferred |")
        self.assertEqual(self.run_check()[0], 0)

    def test_rulings_function_returns_rows(self):
        """E3-5 (F8): the public reader gives mutant_check the rows as dicts."""
        sys.path.insert(0, os.path.dirname(SCRIPT))
        import rulings_check
        rows, gaps = rulings_check.rulings(os.path.join(self.root, INC))
        self.assertEqual(gaps, [])
        self.assertEqual(rows[2], {"id": "R-GAUGE-004/1", "stage": "E4", "severity": "MINOR", "ruling": "equivalent",
                                   "where": "gaugekit/marks.py mark_invalid", "n": 9})
        self.assertEqual(len(rows), 4)


class Usage(RulingBase):
    def test_no_arguments(self):
        """E3-5: no argument exits 2."""
        self.assertEqual(self.run_check("--stage")[0], 2)

    def test_stage_other_than_e3(self):
        """E3-5: the stage choices are closed; E4 exits 2."""
        self.assertEqual(self.run_check("--stage", "E4", INC)[0], 2)

    def test_no_stage(self):
        """E3-5: the folder alone, with no --stage, exits 2."""
        self.assertEqual(self.run_check(INC)[0], 2)

    def test_missing_file(self):
        """E3-5 (F8): a folder with no 03-rulings.md fails with a gap."""
        os.remove(os.path.join(self.root, INC, "03-rulings.md"))
        self.bad("03-rulings.md", "cannot be read")


class Stage(RulingBase):
    def test_no_rows_and_no_line(self):
        """E3-5 (F8): a file with no E3 row and no `E3: no findings.` line is a gap."""
        self.edit("E3: no findings.\n\n", "", NONE)
        self.bad("no E3 row and no line `E3: no findings.`")

    def test_no_findings_line_with_an_e3_row(self):
        """E3-5 (F8): `E3: no findings.` stands together with an E3 row: a gap."""
        self.edit("Review of the dial slice, two findings.", "E3: no findings.")
        self.bad("`E3: no findings.` stands with 2 E3 row(s)")

    def test_no_findings_line_altered(self):
        """E3-5 (F8): the line is exact: `E3: no finding.` is not it."""
        self.edit("E3: no findings.", "E3: no finding.", NONE)
        self.bad("no E3 row and no line")

    def test_finding_without_ruling(self):
        """E3-5 (F8): an E3 finding with an empty Ruling is a gap."""
        self.edit("| MAJOR | fixed |", "| MAJOR |  |")
        self.bad("finding 'F-1'", "has no ruling")

    def test_major_deferred(self):
        """E3-5 (F8): a MAJOR ruled deferred is still open."""
        self.edit("| MAJOR | fixed |", "| MAJOR | deferred |")
        self.bad("finding 'F-1'", "MAJOR ruled deferred")

    def test_blocker_deferred(self):
        """E3-5 (F8): a BLOCKER ruled deferred is still open."""
        self.edit("| MAJOR | fixed |", "| BLOCKER | deferred |")
        self.bad("finding 'F-1'", "BLOCKER ruled deferred")

    def test_major_without_where(self):
        """E3-5 (F8): a MAJOR with an empty Where is a gap (only MINOR may leave it empty)."""
        self.edit("| fixed | `gaugekit/dial.py` render_needle |", "| fixed |  |")
        self.bad("row 'F-1'", "Where is empty on a MAJOR row")


class Table(RulingBase):
    def test_header_renamed(self):
        """E3-5 (F8): a header other than the five is a gap."""
        self.edit("| Where |", "| Place |")
        self.bad("the header is not")

    def test_second_table(self):
        """E3-5 (F8): at most one table; a second is a gap."""
        self.write(GOOD + "\n| Note | Text |\n|---|---|\n| a | b |\n")
        self.bad("a second table")

    def test_id_not_grammar(self):
        """E3-5 (F8): an Id that is neither F-<digits> nor a requirement id is a gap."""
        self.edit("| F-1 |", "| US-1 |")
        self.bad("row 'US-1'", "Id 'US-1' is not")

    def test_stage_out_of_vocabulary(self):
        """E3-5 (F8): a stage other than E1, E3, E4, E5 is a gap."""
        self.edit("| F-3 | E5 |", "| F-3 | E2 |")
        self.bad("row 'F-3'", "Stage 'E2' is not one of")

    def test_pair_twice(self):
        """E3-5 (F8): the pair (Id, Stage) once."""
        self.edit("| F-2 | E3 |", "| F-1 | E3 |")
        self.bad("row 'F-1' Stage 'E3' appears twice")

    def test_same_id_on_two_stages_is_allowed(self):
        """E3-5: the pair is the key, so one id on two stages is not a repeat."""
        self.edit("| F-3 | E5 |", "| F-1 | E5 |")
        self.assertEqual(self.run_check()[0], 0)

    def test_severity_out_of_vocabulary(self):
        """E3-5 (F8): the severity vocabulary is exact: `Major` is not MAJOR."""
        self.edit("| MAJOR |", "| Major |")
        self.bad("row 'F-1'", "Severity 'Major' is not one of")

    def test_ruling_out_of_vocabulary(self):
        """E3-5 (F8): a ruling outside the five words is a gap."""
        self.edit("| rejected |", "| done |")
        self.bad("row 'F-2'", "Ruling 'done' is not")

    def test_equivalent_on_a_finding(self):
        """E3-5 (F8): `equivalent` is only for a negative-control id."""
        self.edit("| rejected |", "| equivalent |")
        self.bad("row 'F-2'", "'equivalent' is only for a negative-control id")

    def test_where_placeholder(self):
        """E3-5 (F8): a filled Where that is a placeholder is a gap."""
        self.edit("`gaugekit/dial.py` render_needle", "TBD")
        self.bad("row 'F-1'", "Where is a placeholder")

    def test_non_e3_row_is_judged_too(self):
        """E3-5 (F8): the row rules hold for every stage: a MAJOR E4 row with an empty Where is a gap."""
        self.edit("| MINOR | equivalent | `gaugekit/marks.py` mark_invalid |", "| MAJOR | equivalent |  |")
        self.bad("row 'R-GAUGE-004/1'", "Where is empty on a MAJOR row")


class Reader(RulingBase):
    def test_tab_is_a_reader_finding(self):
        """E3-5 (F8): a tab in a cell is a reader finding, so a gap of this check."""
        self.edit("render_needle", "render\tneedle")
        self.bad("tab: use spaces")

    def test_html_comment_is_a_reader_finding(self):
        """E3-5 (F8): an HTML comment is a reader finding, so a gap."""
        self.write(GOOD + "\n<!-- hidden -->\n")
        self.bad("tag, a comment")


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
        self.write("# Rulings, increment 1\n\nE3: no findings.\n")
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


if __name__ == "__main__":
    unittest.main()
