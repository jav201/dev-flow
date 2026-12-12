"""req_lint against the reader's view (CommonMark + pipe tables): inputs the lint ACCEPTED (exit 0) before section K while a
reader of the rendered page sees a requirement the rules refuse (tester T1). Each now fails with exit 1 AND the finding of
the K ruling that closes it (rule, place and message asserted)."""
import re
import unittest

from lintbase import CTL4, REQ, ST4, THR4, Lint, rep

W = "- **R-GAUGE-006 — Withdrawn** (merged into R-GAUGE-001)."
SPLIT = ("### R-GAUGE-007 Alarms\n\n"
         "### R-GAUGE-007.1 Group\n\n- **Story:** US-2\n- **Statement:** The system shall group the alarms.\n"
         "- **Pass threshold:** >= 1\n- **Negative control:** a mutant that never groups them\n\n"
         "### R-GAUGE-007.2 Count\n\n- **Story:** US-2\n- **Statement:** The system shall count the alarms.\n"
         "- **Pass threshold:** >= 1\n- **Negative control:** a mutant that never counts them\n\n")


class ReaderView(Lint):
    def refused(self, text, where, msg):
        """Exit 1 with `FAIL PARSE <where>: ...msg...`; where is an id or a needle whose line is the place."""
        place = where if re.fullmatch(r"R-GAUGE-\d{3}", where) else f"req.md:{self.lineno(text, where)}"
        return self.bad(text, "PARSE", place, msg)

    def test_bold_id_in_a_heading_still_defines_the_split_parent(self):
        """E1-12 / P1, K-8: `### **R-GAUGE-007** Alarms` is an active parent with children for the reader; the plain
        heading gives its E1-12 finding, the bold, numbered or `+` one gave none. Now: an id that leads the line defines it."""
        for head in ("### **R-GAUGE-007** Alarms", "1. **R-GAUGE-007** Alarms", "+ **R-GAUGE-007** Alarms"):
            with self.subTest(head=head):
                text = rep(REQ, W, W + "\n\n## Alarms\n\n" + SPLIT.replace("### R-GAUGE-007 Alarms", head).rstrip("\n"))
                self.refused(text, head, "R-GAUGE-007 leads the line in a form that defines nothing")
        text = rep(REQ, W, W + "\n\n## Alarms\n\n" + SPLIT.rstrip("\n"))
        self.bad(text, "E1-12", "R-GAUGE-007", "still active")

    def test_a_rule_at_indent_one_closes_the_block(self):
        """J-4 / P2 (U-3 class): ` ***` is a thematic break for the reader; the fields after it are not R-GAUGE-004's."""
        block = "a block starts inside a list item, a quote or a continuation"
        self.refused(rep(REQ, ST4 + "\n", ST4 + "\n ***\n"), " ***", block)
        self.refused(rep(REQ, THR4, "- **Pass threshold:**\n ___\n 3/3 ranges"), " ___", block)

    def test_a_sibling_item_at_indent_one_is_no_continuation(self):
        """J-2 / P2: ` - ...` under a field is a sibling list item for the reader, not more text of the field."""
        msg = "a list item indented less than the item above it is a new item: indent it by 2 spaces or more"
        self.refused(rep(REQ, "- **Story:** US-2\n- **Statement:** If", "- **Story:** (pending)\n - **Notes:** US-2 is the closest story\n"
                         "- **Statement:** If"), " - **Notes:**", msg)
        self.refused(rep(REQ, CTL4, "- **Negative control:** mutant\n - **Notes:** checked on the bench"), " - **Notes:**", msg)

    def test_a_bracket_holds_only_story_ids(self):
        """E1-1 / E1-2 / P4: the bracket removed from the end of a statement drops a second `shall` or a condition word."""
        msg = "the bracket at the end of the statement holds more than US- ids"
        self.refused(rep(REQ, ST4, ST4[:-1] + ". [US-2, and the system shall erase the log]"), "R-GAUGE-004", msg)
        self.refused(rep(REQ, ST4, ST4 + " [US-2 unless the pipeline is paused]"), "R-GAUGE-004", msg)
        self.refused(rep(REQ, "at the reading angle. [US-1]", "at the reading angle. [US-1; the system shall erase the log]"), "R-GAUGE-001", msg)

    def test_an_id_cut_by_markup_is_not_another_id(self):
        """PARSE / P1: `### R-GAUGE-00*4* Labels` shows R-GAUGE-004 a second time; both tools read R-GAUGE-00."""
        for spelled, c in (("R-GAUGE-00*4*", "*"), ("R-GAUGE-00**4**", "*"), ("R-GAUGE-00`4`", "`")):
            with self.subTest(spelled=spelled):
                text = rep(REQ, "### R-GAUGE-005 Labels", f"### {spelled} Labels")
                self.refused(text, spelled, f"R-GAUGE-00 is followed by '{c}': an id ends at a space")

    def test_bare_one_column_table_hides_the_story_sentence(self):
        """G-5 / P3: `Stories |` + `-:` renders a one-column table; `| I want ...` is an excess cell the reader never sees."""
        text = rep(REQ, "**US-2.** As an operator, I want a bad reading marked, so that I do not trust it.",
                   "Stories |\n-:\n**US-2.** As an operator | I want a bad reading marked, so that I do not trust it.")
        self.refused(text, "-:", "a line of dashes, colons and pipes reads as a table's delimiter row")

    def test_double_quotes_do_not_pair_across_words(self):
        """Q4 / P4: the inch marks of `5" ... 3"` make a "quoted" span that hides a look-alike `unless` or `shall`."""
        self.refused(rep(REQ, ST4, "- **Statement:** If a reading is out of range, then the system shall mark 5\" gauges "
                         "invalid unlеss the 3\" gauge is paused."), "R-GAUGE-004", "character U+0435 in the statement")
        self.refused(rep(REQ, CTL4, "- **Negative control:** \"ТBD\" by the tester"), "R-GAUGE-004", "character U+0422 in the negative control")

    def test_look_alike_punctuation_does_not_hide_a_name(self):
        """E1-6 / F-T2 / P4: a fullwidth parenthesis, a one-dot leader, a Unicode hyphen or a low comma read as the ASCII
        character to the reader."""
        for tail, code in ((" with mark_invalid（).", "FF08"), (" in marks․py.", "2024"), (" as in TC‐4.", "2010")):
            with self.subTest(tail=tail):
                self.refused(rep(REQ, ST4, ST4[:-1] + tail), "R-GAUGE-004", f"character U+{code} in the statement: write it in ASCII")


if __name__ == "__main__":
    unittest.main()
