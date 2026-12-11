"""req_lint closed forms of E1-9 and E1-12 (F-R7, F-R8, F-R9): the threshold grammar, the negative-control placeholder test, split ids and
slice rows. One asserted edit on the toy each; every bad value has a good neighbour so a check that rejects everything is caught."""
import unittest

from lintbase import CTL4, REQ, THR4, Lint, rep
from test_req_measure import child, with_kids

SLICE_ROW = "| hold_reading | gaugekit/pipeline.py | R-GAUGE-003 |"


def thr(v):
    return rep(REQ, THR4, f"- **Pass threshold:** {v}")


def ctl(v):
    return rep(REQ, CTL4, f"- **Negative control:** {v}")


class Threshold(Lint):
    def test_always_true_and_bare_thresholds_fail(self):
        """E1-9 / F-R7 (F10): `>= 0` and `≥ 0` are always true, a bare number has no comparator, 0/3 and 4/3 are not N of M; each
        used to pass or got a vague message."""
        for v in (">= 0", "≥ 0", "0", "5"):
            with self.subTest(value=v):
                self.bad(thr(v), "E1-9", "R-GAUGE-004", "neither N/M")
        for v in ("0/3", "4/3"):
            with self.subTest(value=v):
                self.bad(thr(v), "E1-9", "R-GAUGE-004", "not 1 <= N <= M")

    def test_closed_form_thresholds_pass(self):
        """E1-9 / F-R7 (U-7): N/M, and each comparator (>=, <=, >, <, =, ≥, ≤) with a number and a unit, pass; `= 0 warnings` is a
        real bound, `>= 0` is not."""
        for v in ("3/3", "2/3", ">= 95 %", "= 0 warnings", "<= 200 ms", "> 0", "≤ 3", "≥ 3", "< 5", "< 200 ms"):
            with self.subTest(value=v):
                self.ok(thr(v))


class Control(Lint):
    def test_decorated_placeholders_fail(self):
        """E1-9 / F-R7: a placeholder wrapped in markup, quotes or brackets is still a placeholder (symbols are stripped first).
        (`~~TBD~~` and `<tbd>` are refused by the grammar first: test_markup_placeholders_are_refused.)"""
        for v in ("_TBD_", "(TBD)", '"TBD"', "'none'", "`TBD`", "**TBD**"):
            with self.subTest(value=v):
                self.bad(ctl(v), "E1-9", "R-GAUGE-004", "negative control is a placeholder")

    def test_markup_placeholders_are_refused(self):
        """PARSE / J-3: `~~TBD~~` (struck through) and `<tbd>` (a tag the renderer hides) are refused where they stand, before
        E1-9 reads them; the twin `\`TBD\`` is grammatical and still a placeholder."""
        for v, msg in (("~~TBD~~", "a tilde outside a code span"), ("<tbd>", "reads as a tag, a comment or a link")):
            with self.subTest(value=v):
                text = ctl(v)
                self.bad(text, "PARSE", f"req.md:{self.lineno(text, v)}", msg)
        self.bad(ctl("`TBD`"), "E1-9", "R-GAUGE-004", "negative control is a placeholder")

    def test_each_placeholder_word_fails_alone_and_before_more_words(self):
        """E1-9 / F-R7: tbd, todo, n/a, na, none and pending are placeholders, also when 3+ words follow (`none of these apply`
        is not a control); a word that only starts like one (`native`, `nothing`) is not."""
        for v in ("TBD", "todo", "n/a", "NA", "none", "Pending", "none of these apply", "N/A for now please"):
            with self.subTest(value=v):
                self.bad(ctl(v), "E1-9", "R-GAUGE-004", "negative control is a placeholder")

    def test_short_control_fails(self):
        """E1-9 / F-R7: a control of fewer than 3 words (`see above`) names no mutant."""
        self.bad(ctl("see above"), "E1-9", "R-GAUGE-004", "fewer than 3 words")

    def test_three_word_control_passes(self):
        """E1-9 / F-R7: the twin: 3 words pass, also behind a leading symbol."""
        for v in ("drops every label", '"drops every label"'):
            with self.subTest(value=v):
                self.ok(ctl(v))


class SplitIds(Lint):
    def test_non_numeric_children(self):
        """E1-12 / F-R8: children `.a` and `.b` are no numbering; an active parent also fails as still active."""
        text = rep(REQ, "| R-GAUGE-001 |", "| R-GAUGE-001 — Withdrawn |")
        text = rep(text, "\n### R-GAUGE-004", child("a") + child("b") + "\n### R-GAUGE-004")
        self.bad(text, "E1-12", "R-GAUGE-001", "non-numeric suffix")
        text = rep(REQ, "\n### R-GAUGE-004", child("a") + child("b") + "\n### R-GAUGE-004")
        out = self.bad(text, "E1-12", "R-GAUGE-001", "non-numeric suffix")
        self.assertTrue(self.finds(out, "E1-12", "R-GAUGE-001", "still active"), out)

    def test_dotted_id_without_defined_parent_is_no_split(self):
        """E1-12 / F-R8: `R-GAUGE-009.1` whose parent the file never defines is a numbering scheme, not a split; flagging it would
        block an increment that amends one child of an old split."""
        self.ok(rep(REQ, "\n### R-GAUGE-004", child(1, "R-GAUGE-009") + "\n### R-GAUGE-004"))

    def test_numeric_children_still_checked(self):
        """E1-12 / F-R8: the twin of the numeric rule survives: a withdrawn parent with .1 and .2 passes, with .1 and .3 fails."""
        self.ok(with_kids(REQ, (1, 2), True))
        self.bad(with_kids(REQ, (1, 3), True), "E1-12", "R-GAUGE-001", "children must be")


class SliceRows(Lint):
    def test_placeholder_or_empty_cell_in_each_position(self):
        """E1-12 / F-R9, G-8: a slice row with a placeholder or an empty cell in ANY position (function, file, requirements) fails
        with `cell N` naming that position and no other; testing only the first cell let `| fn | TBD | R-.. |` through."""
        for pos in (1, 2, 3):
            for value in ("TBD", "_TBD_", "", "to be decided"):
                with self.subTest(cell=pos, value=value):
                    cs = ["hold_reading", "gaugekit/pipeline.py", "R-GAUGE-003"]
                    cs[pos - 1] = value
                    row = "| " + " | ".join(cs) + " |"
                    text = rep(REQ, SLICE_ROW, row)
                    out = self.bad(text, "E1-12", f"req.md:{self.lineno(text, row)}", f"cell {pos} is empty or a placeholder")
                    self.assertEqual(len(self.finds(out, "E1-12", "req.md", "is empty or a placeholder")), 1, out)

    def test_one_cell_row(self):
        """PARSE / J-2.5: a one-cell row under a three-cell header is refused by the grammar (a renderer pads it); before, E1-12
        read it. The twin in the grammar: a one-column slice table names no file and fails E1-12 with fewer than 2 cells."""
        text = rep(REQ, SLICE_ROW, "| hold_reading |")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '| hold_reading |')}", "row has 1 cells, header has 3")
        one = "| Function |\n|---|\n| hold_reading |\n"
        text = rep(REQ, REQ[REQ.index("| Function |"):], one)
        out = self.bad(text, "E1-12", f"req.md:{self.lineno(text, '| hold_reading |')}", "fewer than 2 cells")
        self.assertNotIn("FAIL PARSE", out)

    def test_real_row_passes(self):
        """E1-12 / F-R9: the twin: the toy's own rows (function, file, ids) pass with slice 3."""
        self.assertEqual(self.counts(self.ok(REQ))["slice"], 3)


if __name__ == "__main__":
    unittest.main()
