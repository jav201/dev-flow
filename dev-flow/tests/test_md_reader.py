"""md_lines: the rulings K-1 to K-7 (tester T1, rendering oracle). Each refusal has a known-bad input whose finding is asserted
by line number and message, and a known-good neighbour one edit away."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_md_lines import FIELD, Grammar  # noqa: E402

BLOCK = "a block starts inside a list item, a quote or a continuation"


class RuleInside(Grammar):
    def test_k1_rule_inside_a_continuation(self):
        """K-1 (F2): ` ***`, `  ___` or `  - - -` under a field is a thematic break for the reader (the fields after it leave the
        item); it is refused, not read as more text of the field. The neighbour: text there continues the field."""
        cases = [(FIELD + "\n ***\n", 2, FIELD + "\n more\n"), (FIELD + "\n  ___\n", 2, FIELD + "\n  _a_\n"),
                 ("- x\n  * * *\n", 2, "- x\n  * y\n"), ("> ***\n", 1, "> **a**\n")]
        self.pairs(cases, BLOCK)


class ItemIndent(Grammar):
    def test_k2_item_indented_less_than_the_item_above(self):
        """K-2 (F3): ` - **Notes:** ...` under `- **Story:** ...` is a sibling item for the reader, never text of the Story field:
        refused with the column to reach; at that column it is a nested item and continues the field."""
        self.pairs([(FIELD + "\n - **Notes:** US-1 is close\n", 2, FIELD + "\n  - **Notes:** US-1 is close\n")],
                   "a list item indented less than the item above it is a new item: indent it by 2 spaces or more")
        self.pairs([("1. widgets\n  - gauges\n", 2, "1. widgets\n   - gauges\n"), ("10) widgets\n   + gauges\n", 2, "10) widgets\n    + gauges\n")],
                   "a list item indented less than the item above it is a new item: indent it by")
        self.refused("1. widgets\n  more\n  - gauges\n", 3, "a list item indented less than the item above it is a new item: indent it by 3")

    def test_k2_text_without_a_marker_has_column_zero(self):
        """K-2, M-3: under a line with no list marker the content column is 0, and before M-3 any indented item continued it.
        A reader sees a new list there (a list item interrupts a paragraph), so since M-3 it is refused; the twin with a
        bullet on the line above is a nested item and passes."""
        self.refused("widgets\n - gauges\n", 2,
                     "a list item under a paragraph starts a new list: give the line above a bullet or remove the marker")
        self.placed("- widgets\n  - gauges\n")


class DelimiterShapes(Grammar):
    def test_k3_dashes_colons_and_pipes(self):
        """K-3 (F6, F14): a line of only `-`, `:`, `|` and spaces with a `-` and a `:` or `|` reads as a delimiter row (a one-column
        table under `Stories |` or `## Slice |`): refused at column 0, in a continuation and in a quote. Neighbours: a rule, a
        dash of prose."""
        msg = "a line of dashes, colons and pipes reads as a table's delimiter row"
        cases = [("Stories |\n-:\n", 2, "Stories\n\n---\n"), ("# Slice |\n:-\n", 2, "# Slice\n\n---\n"), ("# A\n\n-|\n", 3, "# A\n\n- a\n"),
                 ("# A\n\n---|\n", 3, "# A\n\n---\n"), (FIELD + "\n  -:\n", 2, FIELD + "\n  - a\n"), ("> :-:\n", 1, "> a: b\n"),
                 ("# A\n\n- :\n", 3, "# A\n\n- a:\n")]
        self.pairs(cases, msg)


class Rules(Grammar):
    def test_k4_lines_of_equals_or_one_or_two_dashes(self):
        """K-4 (F10): a line of only `=`, or of one or two `-`, is refused wherever it stands (it underlines text, or it is an
        empty item, or plain text the reader sees as a mark); three `-` after a blank line is a rule."""
        msg = "a line of only '=' or '-' : remove it or write a rule '---' after a blank line"
        cases = [("# A\n\n===\n", 3, "# A\n\n---\n"), ("Slice\n===\n", 2, "Slice\n\n---\n"), ("# A\n\n--\n", 3, "# A\n\n---\n"),
                 ("# A\n\n-\n", 3, "# A\n\n- a\n"), ("--\n**R-G-1** Dial\n", 1, "---\n\n**R-G-1** Dial\n"), ("= \n", 1, "a\n")]
        self.pairs(cases, msg)

    def test_k4_what_a_rule_is(self):
        """K-4: `***` and `___` are rules anywhere at column 0 (under text too); three `-` only after a blank line."""
        kinds = [ln.kind for ln in self.placed("text\n***\n\n_ _ _\n\n---\n")]
        self.assertEqual(kinds, ["text", "rule", "blank", "rule", "blank", "rule"])
        self.refused("text\n---\n", 2, "underline directly under text")


class MarkerSpaces(Grammar):
    def test_k5_marker_and_five_spaces(self):
        """K-5 (F13): a list marker followed by five or more spaces starts a code block in the item (the reader sees code, not a
        field): refused on a field, a text line, a continuation and a quote; four spaces are fine."""
        msg = "a list marker followed by five or more spaces starts a code block"
        cases = [("-     **Story:** US-1\n", 1, "-    **Story:** US-1\n"), ("1.      widgets\n", 1, "1.    widgets\n"),
                 (FIELD + "\n  -      x\n", 2, FIELD + "\n  -    x\n"), (">  *     x\n", 1, ">  *    x\n")]
        self.pairs(cases, msg)


class BareField(Grammar):
    def test_k6_bare_field_starts_a_paragraph(self):
        """K-6 (F11): `**Pass threshold:** ...` with no bullet under a bulleted field or under text joins that paragraph for the
        reader: refused. After a blank line, a heading, a rule, the start, or another bare field (or its continuation), it is a
        field."""
        msg = "text directly under a field: indent it to continue the field"
        cases = [(FIELD + "\n**Story:** US-1\n", 2, FIELD + "\n- **Story:** US-1\n"),
                 ("widgets\n**Story:** US-1\n", 2, "widgets\n\n**Story:** US-1\n")]
        self.pairs(cases, msg)
        kinds = [ln.kind for ln in self.placed("# A\n**Story:** US-1\n**Statement:** x\n  more\n**Notes:** y\n\n---\n**Notes:** z\n")]
        self.assertEqual(kinds, ["heading", "field", "field", "cont", "field", "blank", "rule", "field"])


class Messages(Grammar):
    def test_k7_messages(self):
        """K-7: the table-start and rule-10 refusals name their repair."""
        self.refused("x\n| a |\n|---|\n", 2, "a table starts after a blank line or a heading: put a blank line before it")
        self.refused(FIELD + "\nmore\n", 2, "text directly under a field: indent it to continue the field")
        self.placed("x\n\n| a |\n|---|\n")


if __name__ == "__main__":
    unittest.main()
