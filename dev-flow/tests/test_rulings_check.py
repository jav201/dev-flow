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

E3 builder: gemini-flash
Conductor: claude-opus-5-5
E3 reviewer: design (claude-opus-5-5)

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

E3 builder: gemini-flash
Conductor: claude-opus-5-5
E3 reviewer: design (claude-opus-5-5)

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
        want_line = GOOD.splitlines().index("| R-GAUGE-004/1 | E4 | MINOR | equivalent | `gaugekit/marks.py` mark_invalid |") + 1
        self.assertEqual(rows[2], {"id": "R-GAUGE-004/1", "stage": "E4", "severity": "MINOR", "ruling": "equivalent",
                                   "where": "gaugekit/marks.py mark_invalid", "n": want_line})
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


if __name__ == "__main__":
    unittest.main()
