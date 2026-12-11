"""Tests that kill the mutants of tester T1's second pass that the lint-side suite let live (rulings K-1 .. K-11).
Each test names the mutant it kills and what the reader sees. Two are ruling-conformance only (K4c, K10b): the mutant
matches the renderer there, so the test holds the closed form of the ruling, not a reader difference."""
import unittest

from lintbase import REQ, ST4, THR4, Lint, rep

W = "- **R-GAUGE-006 — Withdrawn** (merged into R-GAUGE-001)."
BLOCK = "a block starts inside a list item, a quote or a continuation"


class GrammarSurvivors(Lint):
    def test_underline_with_trailing_spaces_in_a_continuation_is_refused(self):
        """D36: `  == ` under a field item is a setext underline for the reader (the threshold becomes a heading); the
        trailing space must not turn it into text."""
        text = rep(REQ, THR4, THR4 + "\n  == ")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '  == ')}", BLOCK)

    def test_dash_rule_with_inner_space_in_a_continuation_is_refused(self):
        """K1b (K-1): `  -- -` under a field is a thematic break inside the item; UNDERLINE does not match it, only the
        dash-rule form does."""
        text = rep(REQ, THR4, THR4 + "\n  -- -")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '  -- -')}", BLOCK)

    def test_two_dashes_with_a_space_are_no_rule(self):
        """K4d (K-4): `- -` after a blank line is a list item holding an empty item for the reader, never a rule."""
        text = rep(REQ, W + "\n\n## Slice", W + "\n\n- -\n\n## Slice")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '- -')}", BLOCK)

    def test_dash_rule_directly_under_a_heading_is_refused(self):
        """K4c (K-4, ruling conformance): a `---` rule only after a blank line or as the first line. The renderer shows a
        rule here too, so the mutant changes no reading; the test holds the ruling's closed form."""
        text = rep(REQ, "## Slice\n", "## Slice\n---\n")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '## Slice') + 1}", "underline directly under text")


class LintSurvivors(Lint):
    def test_plus_item_field_shaped_id_does_not_define(self):
        """K8e (K-8): `+ **R-GAUGE-007:** Alarms` is a field-shaped line; its id leads the line behind a `+` marker and
        trace_check does not read it as a definition."""
        text = rep(REQ, W + "\n", W + "\n\n## Alarms\n\n+ **R-GAUGE-007:** Alarms\n")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '+ **R-GAUGE-007')}", "leads the line in a form that defines nothing")

    def test_id_cell_closed_by_a_pipe_without_a_space(self):
        """K9f (K-9): `| R-GAUGE-001|` ends the id at the pipe (spaces before it allowed, none required)."""
        self.ok(rep(REQ, "| R-GAUGE-001 |", "| R-GAUGE-001|"))

    def test_field_shaped_definition_under_another_bare_field_is_mid_paragraph(self):
        """K10d (K-10): `**Owner:** ...` then `**R-GAUGE-007:** Alarms` is one paragraph for the reader; the definition
        is in its middle."""
        text = rep(REQ, W + "\n", W + "\n\n## Alarms\n\n**Owner:** the bench team\n**R-GAUGE-007:** Alarms\n")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '**R-GAUGE-007:**')}", "defined in the middle of a paragraph")

    def test_definition_on_the_first_line_starts_a_paragraph(self):
        """K10e (K-10): the start of the file counts as a blank line above."""
        self.ok("**US-9.** As an operator, I want a spare dial, so that I can swap it.\n\n" + REQ)

    def test_definition_directly_after_a_fence_is_refused(self):
        """K10b (K-10, ruling conformance): only a blank line, a heading, a rule or the start of the file may stand
        above a bold-lead definition. The renderer starts a paragraph after a closing fence, so the mutant changes no
        reading; the test holds the closed list."""
        text = rep(REQ, W + "\n", W + "\n\n## Alarms\n\n```\ngauge\n```\n**US-9.** As an operator, I want a spare dial.\n")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '**US-9.**')}", "defined in the middle of a paragraph")

    def test_bracket_without_a_story_id_is_statement_text(self):
        """K11c / R45 (K-11): a final bracket with no US- id is statement text, never the story-bracket finding."""
        self.ok(rep(REQ, ST4, ST4 + " [low or high]"))

    def test_story_field_may_mention_other_ids(self):
        """R62 (REC-1): only US- ids of the Story field are stories; a requirement id there is no undefined story."""
        self.ok(rep(REQ, "- **Story:** US-2\n- **Statement:** If", "- **Story:** US-2 (see R-GAUGE-001)\n- **Statement:** If"))


if __name__ == "__main__":
    unittest.main()
