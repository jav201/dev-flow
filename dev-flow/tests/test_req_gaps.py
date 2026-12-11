"""req_lint: rules of J-4, F, G, H and A that the suite did not pin (each test kills a named surviving mutant of the round-4
tester's run). Each known-bad file is the toy plus ONE asserted edit; each has its known-good twin."""
import unittest

from lintbase import CTL4, REQ, ST4, THR4, Lint, rep

ROW1 = "| R-GAUGE-001 | The system shall render the needle at the reading angle. [US-1] | >= 1 | a mutant that fixes the angle at zero |"
ST5 = "- **Statement:** Where a widget has a label, the system shall show the label."


class BlockGaps(Lint):
    def test_a_rule_closes_the_block(self):
        """J-4 (U-3 class): a thematic break closes a requirement block; fields after it belong to no requirement (kills R03)."""
        text = rep(REQ, ST4 + "\n", ST4 + "\n***\n")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, THR4)}", "outside a requirement")
        self.ok(rep(REQ, ST4 + "\n" + THR4 + "\n" + CTL4 + "\n", ST4 + "\n" + THR4 + "\n" + CTL4 + "\n\n***\n"))

    def test_refused_definition_line_closes_the_block(self):
        """J-9: a refused line that trace_check reads as a definition closes the block; the fields after it are not
        credited to the requirement before it (kills R05)."""
        text = rep(REQ, THR4 + "\n" + CTL4 + "\n", "\n**R-GAUGE-009** <b>bench</b>\n" + THR4 + "\n" + CTL4 + "\n")
        out = self.bad(text, "PARSE", f"req.md:{self.lineno(text, THR4)}", "outside a requirement")
        self.assertTrue(self.finds(out, "E1-9", "R-GAUGE-004", "no pass threshold field"), out)

    def test_shall_on_a_wrapped_statement_line_is_inside_the_statement(self):
        """PARSE `shall` audit: a statement continuation line is part of the statement (kills R11)."""
        self.ok(rep(REQ, ST4, "- **Statement:** If a reading is out of range, then the system\n  shall mark the gauge invalid."))

    def test_other_fields_outside_a_requirement_are_allowed(self):
        """PARSE (section A): only a statement, threshold or control field outside a block is a finding; a story or any
        other label there is not (kills R18)."""
        self.ok(rep(REQ, "## Requirements\n", "- **Story:** US-1\n- **Owner:** the bench team\n\n## Requirements\n"))
        text = rep(REQ, "## Requirements\n", "- **Pass threshold:** >= 1\n\n## Requirements\n")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '>= 1')}", "outside a requirement")

    def test_definition_in_a_fence_is_not_read(self):
        """J-4 / F-R3: a definition inside a fenced block (kind code) is not registered; the by-line audit names it, even
        for a withdrawn id that would otherwise pass unseen (kills R01)."""
        text = rep(REQ, "## Slice\n", "```\n- **R-GAUGE-009 — Withdrawn**\n```\n\n## Slice\n")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'R-GAUGE-009')}", "R-GAUGE-009 is defined on a line the lint did not read")


class TableGaps(Lint):
    def test_shall_in_the_id_cell_is_outside_the_statement(self):
        """PARSE: `shall` in a requirement row is allowed in the statement cell only, the id cell included (kills R22)."""
        text = rep(REQ, "| R-GAUGE-001 |", "| R-GAUGE-001 shall |")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'R-GAUGE-001 shall')}", "'shall' in the id cell")

    def test_requirement_row_makes_a_requirement_table(self):
        """Section A: a table whose data row starts with a requirement id is a requirement table even when its header holds
        no signal word, so its header vocabulary is checked (kills R24)."""
        text = rep(REQ, "## Slice\n", "| Id | Story | Remarks |\n|---|---|---|\n| R-GAUGE-009 | US-1 | bench only |\n\n## Slice\n")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '| Id | Story | Remarks |')}", "unknown table column(s): 'Remarks'")

    def test_table_with_a_refused_head_is_not_read(self):
        """J-9: a table whose head is refused is not read; its requirement rows are reported by the by-line audit (kills R28)."""
        text = rep(REQ, "## Slice\n", "Bench table:\n| Id | Requirement | Pass threshold | Negative control |\n|---|---|---|---|\n"
                   "| R-GAUGE-009 | The system shall log the bench. [US-1] | >= 1 | a mutant that skips the log |\n\n## Slice\n")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'R-GAUGE-009')}", "R-GAUGE-009 is defined on a line the lint did not read")

    def test_dashed_body_row_is_a_row_without_an_id(self):
        """J-2 / PARSE: only the second line of a table is its delimiter; a later dashed row is a data row (kills D28)."""
        text = rep(REQ, ROW1 + "\n", ROW1 + "\n|---|---|---|---|\n")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, ROW1) + 1}", "does not start with a requirement or US- id")


class RuleGaps(Lint):
    def test_slice_heading_needs_the_whole_word(self):
        """E1-12: the slice heading holds the WORD `slice`; `Slices` is another word (kills R58)."""
        self.bad(rep(REQ, "## Slice\n", "## Slices\n"), "E1-12", "req.md:1", "no heading holds the word 'slice'")

    def test_every_listed_source_extension_is_a_file_name(self):
        """E1-6: each listed extension makes a source file name (kills L24 and its siblings)."""
        for ext in "py js ts tsx jsx c h cc cpp hpp rs go java kt rb cs sh ps1".split():
            with self.subTest(ext=ext):
                text = rep(REQ, ST4, ST4[:-1] + f" as gaugekit/marks.{ext} does.")
                self.bad(text, "E1-6", "R-GAUGE-004", "source file name")

    def test_repeated_field_gives_no_follow_on_noise(self):
        """Section A: a requirement with a repeated checked field gets its PARSE line and is not linted further (kills L56)."""
        text = rep(REQ, ST5, ST5 + "\n- **Statement:** The system shall show the label and the system shall log it.")
        out = self.bad(text, "PARSE", "R-GAUGE-005", "field 'statement' repeated")
        self.assertFalse([x for x in out.splitlines() if x.startswith("FAIL E1-") and " R-GAUGE-005:" in x], out)


if __name__ == "__main__":
    unittest.main()
