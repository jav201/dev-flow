"""req_lint against the reader's view, second pass (tester T1, after section K): inputs the lint accepted (exit 0) while a
reader of the rendered page sees a requirement the rules refuse. RED on the code of section K; GREEN since section M,
each test asserting the finding of its ruling by rule, place (the id or the line) and message."""
import unittest

from lintbase import CTL4, REQ, ST4, THR4, Lint, rep

W = "- **R-GAUGE-006 — Withdrawn** (merged into R-GAUGE-001)."
STORY4 = "- **Story:** US-2\n- **Statement:** If"
BLOCK4 = "- **Story:** US-2\n" + ST4 + "\n" + THR4 + "\n" + CTL4
KIDS = ("### R-GAUGE-007.1 Group\n\n- **Story:** US-2\n- **Statement:** The system shall group the alarms.\n"
        "- **Pass threshold:** >= 1\n- **Negative control:** a mutant that never groups them\n\n"
        "### R-GAUGE-007.2 Count\n\n- **Story:** US-2\n- **Statement:** The system shall count the alarms.\n"
        "- **Pass threshold:** >= 1\n- **Negative control:** a mutant that never counts them")


LEADS = "R-GAUGE-007 leads the line in a form that defines nothing: write '### R-GAUGE-007', '**R-GAUGE-007**' or '- **R-GAUGE-007**'"
NEW_LIST = "a list item under a paragraph starts a new list: give the line above a bullet or remove the marker"
LABELLED = "a labelled line indented under a field: a field starts at column 0"
TILDE = "a tilde outside a code span: a renderer may strike the text; write the word or use a code span"


class _Base(Lint):
    def refused_at(self, text, place, rule, msg):
        """Exit 1 and the FAIL line `rule place: msg`; place is an id, or a needle whose line is the place."""
        where = place if place.startswith(("R-", "US-")) else f"req.md:{self.lineno(text, place)}"
        self.bad(text, rule, where, msg)

    def parent(self, head):
        return rep(REQ, W, W + "\n\n## Alarms\n\n" + head + "\n\n" + KIDS)


class ReaderView2(_Base):

    def test_control_the_plain_parent_is_an_e1_12_finding(self):
        """The known-good neighbour: the parent the lint sees gives its E1-12 finding."""
        self.bad(self.parent("**R-GAUGE-007** Alarms"), "E1-12", "R-GAUGE-007", "still active")

    def test_an_id_cut_or_wrapped_by_markup_still_leads_the_line(self):
        """E1-12 / P1, K-8 and K-9: the reader sees R-GAUGE-007 bold (or as a heading) leading the line, an active parent
        with children .1 and .2; the lint sees no id at all because the markup sits inside the id or between the
        emphasis and the id, so neither K-8 (id after `*`/`_`) nor K-9 (only on registered definitions) runs."""
        for head in ("**R-*GAUGE*-007** Alarms", "**R-_GAUGE_-007** Alarms", "**R-`GAUGE`-007** Alarms",
                     "### R-*GAUGE*-007 Alarms", "**`R-GAUGE-007`** Alarms", "- **`R-GAUGE-007`** Alarms"):
            with self.subTest(head=head):
                self.refused_at(self.parent(head), head, "PARSE", LEADS)

    def test_an_id_cell_wrapped_in_markup_is_read(self):
        """E1-12 / P1: in a table the lint does not take for a requirement table, `| **R-GAUGE-007** | Alarms |` puts the
        id in the Id column for the reader; the plain cell makes the lint read the table (and refuse it), the bold one
        makes the lint skip it."""
        for cell in ("**R-GAUGE-007**", "`R-GAUGE-007`", "_R-GAUGE-007_"):
            with self.subTest(cell=cell):
                text = self.parent(f"| Id | Title |\n|---|---|\n| {cell} | Alarms |")
                self.refused_at(text, f"| {cell} |", "PARSE", LEADS)

    def test_a_list_item_under_a_field_without_a_bullet_is_a_new_item(self):
        """REC-1 / E1-9, K-2 and K-6: under `**Story:** (pending)` (no bullet, content column 0) the line
        ` - **Notes:** US-2 ...` interrupts the paragraph: a new list for the reader, more Story text for the lint."""
        bare = "\n".join(l[2:] for l in BLOCK4.split("\n"))
        story = bare.replace("**Story:** US-2", "**Story:** (pending)\n - **Notes:** US-2 is the closest story")
        control = bare.replace("**Negative control:** a mutant that accepts any range",
                               "**Negative control:** mutant\n - **Notes:** checked on the bench")
        ordered = bare.replace("**Story:** US-2", "**Story:** (pending)\n  1. US-2 is the closest story")
        for name, new, needle in (("story", story, " - **Notes:** US-2"), ("control", control, " - **Notes:** checked"),
                                  ("ordered", ordered, "  1. US-2")):
            with self.subTest(name=name):
                self.refused_at(rep(REQ, BLOCK4, new), needle, "PARSE", NEW_LIST)

    def test_a_labelled_sub_item_is_not_text_of_the_field(self):
        """REC-1 / E1-9: a nested item that carries its own label (`  - **Notes:** ...`) is a note for the reader, not
        the Story or the Negative control; the lint appends it to the field above and the rule passes."""
        for old, new, needle in (
                ("- **Story:** US-2\n- **Statement:** If", "- **Story:** (pending)\n  - **Notes:** US-2 is the closest story\n"
                 "- **Statement:** If", "  - **Notes:** US-2"),
                (CTL4, "- **Negative control:** mutant\n  - **Notes:** checked on the bench", "  - **Notes:** checked")):
            with self.subTest(needle=needle):
                self.refused_at(rep(REQ, old, new), needle, "PARSE", LABELLED)

    def test_markup_between_words_is_a_word_break(self):
        """E1-1 / E1-2 / E1-9, clean(): a code span (or bold) glued to its neighbours is a separate word on the page
        (`<code>shall</code>` in its own box); clean() deletes the backticks and glues the word away, so a second
        `shall`, a second condition or a placeholder is not seen."""
        for old, new, rule, msg in ((ST4, ST4[:-1] + " and the system`shall`erase the log.", "E1-1", "statement holds 2 'shall'"),
                                    (ST4, ST4[:-1] + " the gauge`while`the pipeline runs.", "E1-2", "a second condition ('while')"),
                                    (ST4, ST4[:-1] + " the gauge**unless**paused.", "E1-2", "a second condition ('unless')"),
                                    (CTL4, "- **Negative control:** `TBD`by the bench crew", "E1-9", "negative control is a placeholder")):
            with self.subTest(new=new):
                self.refused_at(rep(REQ, old, new), "R-GAUGE-004", rule, msg)

    def test_a_single_tilde_strikes_the_story(self):
        """REC-1, K-14: GitHub strikes text between single tildes; the Story field and the story sentence are outside the
        K-12 alphabet, so `~US-2~` and `~I want~` pass while the page shows them deleted."""
        cases = ((STORY4, "- **Story:** ~US-2~ (dropped)\n- **Statement:** If"),
                 ("**US-2.** As an operator, I want a bad reading marked", "**US-2.** As an operator, ~I want~ a bad reading marked"))
        for old, new in cases:
            with self.subTest(new=new):
                self.refused_at(rep(REQ, old, new), new.split("\n")[0], "PARSE", TILDE)

    def test_a_threshold_is_written_in_ascii_digits(self):
        """E1-9: the threshold is outside the K-12 alphabet and `\\d` reads any decimal digit: `>= U+0665` is >= 5 to
        the lint, a small ring (0 or o) to a reader of Latin script; `1/U+0665` is 1/5 to the lint and 1/0 on the page."""
        for thr in ("- **Pass threshold:** >= ٥", "- **Pass threshold:** 1/٥ ranges"):
            with self.subTest(thr=thr):
                self.refused_at(rep(REQ, THR4, thr), "R-GAUGE-004", "E1-9", "pass threshold is neither N/M")


class ReaderView2Minor(_Base):
    """MINOR: forms outside the closed rulings where the reader's reading is a judgment."""

    def test_a_quoted_definition_is_reported(self):
        """req_parse's docstring: a definition on a quote line is not read and the audit reports it; it does not."""
        for head in ("> **R-GAUGE-007** Alarms", "> - **R-GAUGE-007** Alarms"):
            with self.subTest(head=head):
                self.refused_at(self.parent(head), head, "PARSE", LEADS)

    def test_a_heading_title_that_starts_with_a_number_or_a_bracket(self):
        named = "R-GAUGE-007 is named in a heading that defines nothing: write '### R-GAUGE-007' or take it out"
        for head, msg in (("### 1. R-GAUGE-007 Alarms", named), ("### [R-GAUGE-007] Alarms", LEADS),
                          ("### (R-GAUGE-007) Alarms", LEADS), ("- [ ] **R-GAUGE-007** Alarms", LEADS)):
            with self.subTest(head=head):
                self.refused_at(self.parent(head), head, "PARSE", msg)

    def test_a_middle_dot_is_no_full_stop(self):
        """E1-6, K-12: MIDDLE DOT is cross-referenced to FULL STOP in the Unicode names list; `pipeline·py` passes."""
        self.refused_at(rep(REQ, ST4, ST4[:-1] + " in gaugekit/pipeline·py."), "R-GAUGE-004", "PARSE",
                        "character U+00B7 in the statement: write it in ASCII")


if __name__ == "__main__":
    unittest.main()
