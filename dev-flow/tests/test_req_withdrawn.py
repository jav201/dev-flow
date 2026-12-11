"""req_lint / trace_check: the one position of the withdrawn mark (H-2, G-1; F21, a requirement dropped from the lint by a word).
Each file is the toy's requirements file plus ONE asserted edit that moves a requirement's id line and breaks its statement
(`The gauge must label.`), so "withdrawn" is proved by the lint NOT reporting the broken statement."""
import os
import sys
import unittest

from lintbase import REQ, SCRIPTS, Lint, rep

sys.path.insert(0, SCRIPTS)
import trace_check as T  # noqa: E402

BROKEN5 = "- **Statement:** Where a widget has a label, the system shall show the label."
ROW2 = "| R-GAUGE-002 | When a reading arrives, the system shall update the dial. [US-1] |"
HEAD5 = "### R-GAUGE-005 Labels"
DASHES = (("em", "—"), ("en", "–"), ("hyphen", "-"))


def broken5(text):
    return rep(text, BROKEN5, "- **Statement:** The gauge must label.")


def at_heading(line):
    """R-GAUGE-005's heading line becomes `line` and its statement is broken."""
    return lambda: broken5(rep(REQ, HEAD5, line))


def at_row(cell):
    """R-GAUGE-002's table row gets `cell` as its id cell and a broken statement."""
    return lambda: rep(REQ, ROW2, f"| {cell} | The dial updates. [US-1] |")


FORMS = {
    "table id cell": (at_row, "R-GAUGE-002 {d} Withdrawn", "R-GAUGE-002"),
    "heading": (at_heading, "### R-GAUGE-005 {d} Withdrawn", "R-GAUGE-005"),
    "bold bullet": (at_heading, "- **R-GAUGE-005 {d} Withdrawn** (merged into R-GAUGE-001).", "R-GAUGE-005"),
    "bold id then mark": (at_heading, "**R-GAUGE-005** {d} withdrawn", "R-GAUGE-005"),
    "bold mark in a table": (at_row, "R-GAUGE-002 {d} **Withdrawn**", "R-GAUGE-002"),
}


def trace_view(path):
    """The requirement ids trace_check.parse reads as withdrawn in this file."""
    return {g for g in T.parse([path])[1] if g.startswith(T.REQ)}


class ValidPosition(Lint):
    def test_mark_directly_after_the_id_withdraws_for_both_tools(self):
        """Withdrawn / H-2: in each of the five valid forms, with the em dash and the hyphen, the requirement is not linted (its
        broken statement is not reported, exit 0, no PARSE line), is counted as withdrawn, and trace_check.parse reads it as
        withdrawn too. Missing check: a lint that accepted only the em dash, or only the heading form, would report a finding on
        a valid file. The en dash was a valid dash here until M-7: a definition line holds only the closed alphabet, and the en
        dash (a look-alike of the hyphen) is outside it, so each en-dash form is now a finding on its line."""
        for form, (make, template, rid) in FORMS.items():
            for dname, dash in DASHES:
                with self.subTest(form=form, dash=dname):
                    text = make(template.format(d=dash))()
                    if dname == "en":
                        self.bad(text, "PARSE", f"req.md:{self.lineno(text, dash)}", "character U+2013 in the definition line")
                        continue
                    code, out = self.run_lint(text)
                    self.assertEqual(code, 0, out)
                    self.assertNotIn("PARSE", out)
                    self.assertNotIn(rid + ":", out)
                    self.assertEqual(self.counts(out)["req"], 4)
                    self.assertIn("4 active requirements (2 withdrawn)", out)
                    path = os.path.join(self.dir, "req.md")
                    self.assertIn(rid, trace_view(path))

    def test_the_toy_bullet_form_is_the_valid_position(self):
        """Withdrawn / H-2: the toy's own `- **R-GAUGE-006 — Withdrawn** (merged ...)` is read as withdrawn by both tools (the
        baseline every other test here moves away from)."""
        self.ok(REQ)
        self.assertIn("R-GAUGE-006", trace_view(os.path.join(self.dir, "req.md")))


class WrongPosition(Lint):
    def read_differently(self, text, rid):
        out = self.bad(text, "PARSE", rid, "read differently by trace_check.py (withdrawn, by trace_check.py only)")
        self.assertTrue(self.finds(out, "E1-1", rid, "0 'shall'"), "the requirement must be linted as active:\n" + out)
        self.assertEqual(self.counts(out)["req"], 5)

    def test_mark_after_a_title_inside_a_tag_or_in_another_cell(self):
        """Withdrawn / H-2, G-1 (F21): the mark after a title (also in a bold lead) and inside a code span each leave the
        requirement active for the lint (its broken statement is reported) while trace_check.parse reads it as withdrawn; the
        disagreement is a PARSE finding with exit 1. Missing check: a word in a title or a code span would drop a requirement.
        (A `<span hidden>` is refused by the grammar first: test_mark_inside_a_hidden_span_is_refused.)"""
        cases = {
            "after a title": (at_heading("### R-GAUGE-005 Labels — Withdrawn"), "R-GAUGE-005"),
            "after a title, en dash": (at_heading("### R-GAUGE-005 Labels – Withdrawn"), "R-GAUGE-005"),
            "inside a code span": (at_heading("### R-GAUGE-005 Labels `— Withdrawn`"), "R-GAUGE-005"),
            "bold lead after a title": (at_heading("- **R-GAUGE-005 Labels — Withdrawn**"), "R-GAUGE-005"),
        }
        for kind, (make, rid) in cases.items():
            with self.subTest(kind=kind):
                self.read_differently(make(), rid)

    def test_mark_inside_a_hidden_span_is_refused(self):
        """Withdrawn / J-3, G-1: `<span hidden>— Withdrawn</span>` on the heading is refused where it stands (a tag); the lint does
        not read the refused heading, so trace_check's definition of R-GAUGE-005 is reported, and the fields under it are not
        credited to R-GAUGE-004 (they are outside any requirement). Before the grammar the heading was read with its tag."""
        text = at_heading("### R-GAUGE-005 Labels <span hidden>— Withdrawn</span>")()
        out = self.bad(text, "PARSE", f"req.md:{self.lineno(text, '<span')}", "reads as a tag, a comment or a link")
        self.assertTrue(self.finds(out, "PARSE", "R-GAUGE-005", "requirement defined, by trace_check.py only"), out)
        self.assertTrue(self.finds(out, "PARSE", "req.md", "field 'Statement' outside a requirement"), out)
        self.assertFalse(self.finds(out, "PARSE", "R-GAUGE-004"), out)

    def test_mark_in_a_control_cell(self):
        """Withdrawn / H-2, G-1 (F21): the mark at the end of a negative-control cell of a table row (a cell, not the id cell)."""
        text = rep(REQ, "| a mutant that skips the update |", "| a mutant that skips the update — Withdrawn |")
        out = self.bad(text, "PARSE", "R-GAUGE-002", "read differently by trace_check.py (withdrawn, by trace_check.py only)")
        self.assertEqual(self.counts(out)["req"], 5)

    def test_word_without_a_dash_withdraws_nothing_in_either_tool(self):
        """Withdrawn / H-2 (none): `### R-GAUGE-005 withdrawn` (no dash) is a mark neither tool accepts: no PARSE line, and the lint
        lints the requirement as active (its broken statement is reported, 5 active). The contract requires the dash."""
        code, out = self.run_lint(at_heading("### R-GAUGE-005 withdrawn")())
        self.assertEqual(code, 1, out)
        self.assertNotIn("PARSE", out)
        self.assertTrue(self.finds(out, "E1-1", "R-GAUGE-005", "0 'shall'"), out)
        self.assertEqual(self.counts(out)["req"], 5)
        self.assertNotIn("R-GAUGE-005", trace_view(os.path.join(self.dir, "req.md")))

    def test_a_longer_word_is_not_the_mark(self):
        """Withdrawn / H-2 (none): `### R-GAUGE-005 — Withdrawnish` is not the word `withdrawn`: neither tool withdraws it (no PARSE
        line, 5 active, the broken statement reported). A lint without the word boundary would withdraw it and disagree."""
        code, out = self.run_lint(at_heading("### R-GAUGE-005 — Withdrawnish")())
        self.assertEqual(code, 1, out)
        self.assertNotIn("PARSE", out)
        self.assertTrue(self.finds(out, "E1-1", "R-GAUGE-005", "0 'shall'"), out)
        self.assertEqual(self.counts(out)["req"], 5)

    def test_no_space_before_a_hyphen_fails_closed(self):
        """Withdrawn / H-2, G-1 (pins current behaviour): `**R-GAUGE-005**-withdrawn` is a mark for the lint but not for trace_check
        (it needs whitespace before a hyphen); the two readings differ, so the file fails with a PARSE line, never silently."""
        text = at_heading("**R-GAUGE-005**-withdrawn")()
        self.bad(text, "PARSE", "R-GAUGE-005", "read differently by trace_check.py (withdrawn, by the lint only)")


if __name__ == "__main__":
    unittest.main()
