"""md_lines: refusals of J-1, J-2, J-3 that the suite did not pin (each test kills a named surviving mutant of the
round-4 tester's run). Every known-bad input has its known-good neighbour one edit away."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, os.pardir, "scripts"))
import md_lines as M  # noqa: E402
from test_md_lines import Grammar  # noqa: E402


class CharactersGaps(Grammar):
    def test_second_trailing_cr_is_refused(self):
        """J-1: ONE trailing CR is dropped; a second one is a refused character (kills D01)."""
        lines, finds = self.load("# Gauges\r\r\n\nThe gauge reads.\n")
        self.assertEqual(finds, [(1, "character U+000D (invisible or combining): remove it")])
        self.assertEqual(lines[0].text, "# Gauges")
        self.placed("# Gauges\r\n\r\nThe gauge reads.\r\n")

    def test_form_feed_is_refused_like_any_control(self):
        """G-2 / J-1: only the tab is exempt among controls; a form feed is a finding (kills D05)."""
        lines, finds = self.load("# Gauges\n\nThe gauge\x0c reads.\n")
        self.assertEqual(finds, [(3, "character U+000C (invisible or combining): remove it")])
        self.assertEqual(lines[2].text, "The gauge reads.")


class BlockGaps(Grammar):
    def test_tab_after_hash_is_a_heading_form_refusal(self):
        """J-2 rule 4: `#<tab>Title` is not `#{1,6} \\S`; the refusal names the heading form (kills D19)."""
        self.refused("#\tGauges\n", 1, "heading form")
        self.placed("# Gauges\n")

    def test_table_after_a_rule_is_refused(self):
        """J-2 rule 5: a table head must follow a blank line, a heading or the start; a rule is none (kills D21). Adjusted for
        K-7: the message is `a table starts after a blank line or a heading`."""
        self.refused("***\n| a | b |\n|---|---|\n| 1 | 2 |\n", 2, "a table starts after a blank line or a heading")
        self.placed("***\n\n| a | b |\n|---|---|\n| 1 | 2 |\n")

    def test_indented_line_under_a_heading_is_refused(self):
        """J-2 rule 2: an indented line continues only a field, cont, text or quote line (kills D32)."""
        self.refused("# Gauges\n  the dial reads\n", 2, "indented line that continues nothing")
        self.placed("# Gauges\nthe dial reads\n")

    def test_underline_with_trailing_spaces_is_still_an_underline(self):
        """J-2 rule 7: `--- ` under text is a setext underline (trailing spaces allowed), refused; after a blank line a rule
        (kills D36). Adjusted for K-4: `=== ` is refused in both places, with K-4's message."""
        self.refused("The gauge reads.\n--- \n", 2, "underline directly under text")
        self.placed("The gauge reads.\n\n--- \n")
        for text in ("The gauge reads.\n=== \n", "The gauge reads.\n\n=== \n"):
            with self.subTest(text=text):
                self.refused(text, text.count("\n"), "a line of only '=' or '-' : remove it")

    def test_underscores_make_a_rule(self):
        """J-2 rule 7: three or more `_` alone on the line are a rule (a rule closes a requirement block) (kills D37)."""
        lines = self.placed("# Gauges\n\n___\n")
        self.assertEqual(lines[2].kind, "rule")

    def test_two_stars_are_no_rule(self):
        """J-2 rule 7: `* *` is a list item whose content starts another list item, refused; `* * *` is a rule (kills D38)."""
        self.refused("# Gauges\n\n* *\n", 3, "a block starts inside a list item")
        self.assertEqual(self.placed("# Gauges\n\n* * *\n")[2].kind, "rule")

    def test_field_form_has_one_colon_and_a_bullet_marker(self):
        """J-2 rule 9: ONE colon; the optional marker is `-`, `*` or `+`, never a number (kills D40, D41)."""
        for line in ("- **Notes:**: read on the bench.", "1. **Notes:** read on the bench."):
            with self.subTest(line=line):
                lines = self.placed(f"# Gauges\n\n{line}\n")
                self.assertEqual(lines[2].kind, "text")
        self.assertEqual(self.placed("# Gauges\n\n- **Notes:** read on the bench.\n")[2].kind, "field")


class ContentGaps(Grammar):
    def test_task_box_followed_by_a_colon_is_refused(self):
        """J-2 content rule: `[ ] ` is a task box only when what follows is not `:` (kills D56)."""
        self.refused("# Gauges\n\n- [ ] : check the dial\n", 3, "a line that starts with '['")
        self.placed("# Gauges\n\n- [ ] check the dial\n")


class PlainTextGaps(Grammar):
    def test_escaped_pipe_is_a_backslash_outside_a_row(self):
        """J-3: `\\|` is allowed in a row only; in text it is a backslash outside a code span (kills D66)."""
        self.refused("# Gauges\n\nRanges a \\| b are read.\n", 3, "backslash outside a code span")
        self.placed("# Gauges\n\n| a | b |\n|---|---|\n| x \\| y | z |\n")


class HelperGaps(unittest.TestCase):
    def test_cells_keep_an_escaped_last_pipe(self):
        """J-2 rule 5: a row that ends with `\\|` has no closing pipe; the escaped pipe is cell text (kills D29)."""
        self.assertEqual(M.cells("| a | b \\|"), ["a", "b |"])
        self.assertEqual(M.cells("| a | b |"), ["a", "b"])


if __name__ == "__main__":
    unittest.main()
