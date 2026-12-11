"""req_lint on the closed line grammar (contract J-4) and the round-3 findings it closes (U-1, U-2, U-3, U-7, U-11, U-12). Each
known-bad file is the toy plus ONE asserted edit; each has a known-good twin one edit away."""
import unittest

from lintbase import CTL4, REQ, S1, ST4, THR4, Lint, rep

SLICE_ROW = "| hold_reading | gaugekit/pipeline.py | R-GAUGE-003 |"
ROW3 = "| R-GAUGE-003 | While the pipeline is paused, the system shall hold the last reading. [US-1] | >= 1 | a mutant that clears the dial |"
BLOCK4 = "### R-GAUGE-004 Invalid marks\n\n- **Story:** US-2\n" + ST4 + "\n" + THR4 + "\n" + CTL4 + "\n\n"


def stmt(new):
    return rep(REQ, S1, new)


class HiddenSpelling(Lint):
    def test_u1_spelled_words_are_refused(self):
        """PARSE / J-3 (U-1): a character reference or an empty tag spells `unless`, a second `shall`, `whenever` or `while` that
        the reader sees and the pattern rules did not (exit 0 before). Each is refused on its line."""
        ref, tag = "character reference", "reads as a tag, a comment or a link"
        cases = {"unl&#101;ss": ("The system shall render the needle unl&#101;ss the pipeline is paused.", ref),
                 "sh&#97;ll": ("The system shall render the needle and the system sh&#97;ll erase the log.", ref),
                 "wh<wbr>enever": ("The system shall render the needle wh<wbr>enever the pipeline runs.", tag),
                 "wh&shy;ile": ("The system shall render the needle wh&shy;ile the pipeline runs.", ref)}
        for name, (new, msg) in cases.items():
            with self.subTest(spelling=name):
                text = stmt(new)
                self.bad(text, "PARSE", f"req.md:{self.lineno(text, name)}", msg)

    def test_u1_twin_plain_words_reach_the_rules(self):
        """E1-2, E1-1 / J-3: the twins: the same words written plainly are read and judged; `&` and `<` with a space are text."""
        self.bad(stmt("The system shall render the needle unless the pipeline is paused."), "E1-2", "R-GAUGE-001", "'unless'")
        self.bad(stmt("The system shall render the needle and the system shall erase the log."), "E1-1", "R-GAUGE-001", "2 'shall'")
        self.ok(stmt("The system shall render the needle at the reading angle for a < b & c."))


class BlockContent(Lint):
    def test_u2_text_after_a_blank_line_in_an_item(self):
        """PARSE / J-2.2 (U-2): a blank line, then `  unless ...` indented under the statement's item: the reader sees a second
        paragraph of the item; it was dropped silently (exit 0). It is refused on its line."""
        text = rep(REQ, ST4, ST4[:-1] + "\n\n  unless the pipeline is paused.")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'unless the pipeline')}", "indented line that continues nothing")

    def test_u2_twin_a_continuation_is_read(self):
        """E1-2 / J-4: the twin: the same line directly under the statement continues it and its `unless` is judged."""
        self.bad(rep(REQ, ST4, ST4[:-1] + "\n  unless the pipeline is paused."), "E1-2", "R-GAUGE-004", "'unless'")

    def test_text_in_a_block_that_is_no_field(self):
        """PARSE / J-4: inside a requirement block a prose line is no field: `text in R-GAUGE-004 that is no field`. The twin: the
        same prose under a heading of its own is outside any block and passes."""
        text = rep(REQ, CTL4 + "\n", CTL4 + "\n\nThe mark also blinks.\n")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'also blinks')}", "text in R-GAUGE-004 that is no field")
        self.ok(rep(REQ, CTL4 + "\n", CTL4 + "\n\n## Notes\n\nThe mark also blinks.\n"))

    def test_continuation_of_a_refused_line_gets_no_second_finding(self):
        """PARSE / J-4: a refused field line carries its finding; the line that continues it gets none (a second line would only
        repeat the first). The twin: a continuation of a definition line (here a withdrawn one) continues no field, so it is
        `text ... that is no field`."""
        text = rep(REQ, CTL4, "- **Negative control:** a mutant <b>that</b> accepts\n  any range")
        out = self.bad(text, "PARSE", f"req.md:{self.lineno(text, '<b>')}", "reads as a tag")
        self.assertFalse(self.finds(out, "PARSE", f"req.md:{self.lineno(text, '  any range')}"), out)
        text = rep(REQ, "(merged into R-GAUGE-001).\n", "(merged into R-GAUGE-001).\n  and its gauge.\n")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'and its gauge')}", "text in R-GAUGE-006 that is no field")

    def test_read_only_labels_may_both_appear(self):
        """PARSE / A: only a CHECKED field repeated is a finding; `Rationale` and `Notes` (read, not checked) in one block pass.
        The twin: a checked field twice is `repeated`."""
        self.ok(rep(REQ, CTL4, CTL4 + "\n- **Rationale:** marks keep bad data out\n- **Notes:** see the panel"))
        self.bad(rep(REQ, CTL4, CTL4 + "\n" + CTL4), "PARSE", "R-GAUGE-004", "field 'negative control' repeated")

    def test_u7_bold_label_without_a_colon_is_no_field(self):
        """PARSE, E1-1 / J-2.9 (U-7): `- **Statement** ...` has no colon: it is text in the block, not the statement, so the block
        has no statement. The twin with the colon is the toy."""
        text = rep(REQ, ST4, ST4.replace("**Statement:**", "**Statement**"))
        out = self.bad(text, "PARSE", f"req.md:{self.lineno(text, '**Statement**')}", "text in R-GAUGE-004 that is no field")
        self.assertTrue(self.finds(out, "E1-1", "R-GAUGE-004", "has no statement"), out)
        self.ok(REQ)


class TableEndsBlock(Lint):
    def test_u3_fields_after_a_table_belong_to_no_block(self):
        """PARSE, E1-9 / J-4 (U-3): a block with Story and Statement only, then the requirement table, then the threshold and
        control: the table closes the block, so the two fields are outside any requirement and the block has neither (they were
        credited to the block before)."""
        moved = BLOCK4.replace(THR4 + "\n" + CTL4 + "\n", "")
        text = rep(rep(REQ, BLOCK4, ""), "## Requirements\n\n", "## Requirements\n\n" + moved)
        text = rep(text, ROW3 + "\n", ROW3 + "\n\n" + THR4 + "\n" + CTL4 + "\n")
        out = self.bad(text, "PARSE", f"req.md:{self.lineno(text, '**Negative control:**')}", "outside a requirement")
        self.assertTrue(self.finds(out, "E1-9", "R-GAUGE-004", "no pass threshold field"), out)
        self.assertTrue(self.finds(out, "E1-9", "R-GAUGE-004", "no negative control field"), out)

    def test_u3_twin_fields_before_the_table(self):
        """E1-9 / J-4: the twin: the same block whole before the table passes."""
        self.ok(rep(rep(REQ, BLOCK4, ""), "## Requirements\n\n", "## Requirements\n\n" + BLOCK4))

    def test_u7_indented_table_row_is_refused(self):
        """PARSE / J-2 (U-7): a row indented inside a table ends it (the line after a table must be blank); a whole table indented
        after a blank line continues nothing. The twin is the toy, unindented."""
        text = rep(REQ, ROW3, "  " + ROW3)
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'R-GAUGE-003 |')}", "a table ends with a blank line")
        text = rep(REQ, "| Function | File | Requirements |", "   | Function | File | Requirements |")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '| Function |')}", "indented line that continues nothing")


class Letters(Lint):
    def test_u11_look_alike_in_a_slice_cell(self):
        """PARSE / K-12 (U-11): a Cyrillic `Т` in a slice cell (`ТBD`) hides a placeholder from E1-12: a finding on the row's line,
        also inside double quotes or a code span (K-12 dropped that exemption). The twin: the cell in ASCII passes."""
        text = rep(REQ, SLICE_ROW, "| hold_reading | ТBD | R-GAUGE-003 |")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'ТBD')}", "character U+0422 in the slice row")
        for cell in ('gaugekit/pipeline.py "é"', "`gaugekit/é.py`"):
            text = rep(REQ, SLICE_ROW, f"| hold_reading | {cell} | R-GAUGE-003 |")
            self.bad(text, "PARSE", f"req.md:{self.lineno(text, cell)}", "character U+00E9 in the slice row")
        self.ok(rep(REQ, SLICE_ROW, "| hold_reading | `gaugekit/pipeline.py` | R-GAUGE-003 |"))

    def test_quoted_or_code_letters_in_a_statement_fail(self):
        """PARSE / K-12 (F7, F9): a letter outside ASCII in a statement fails inside double quotes and inside a code span too
        (inch marks pair as quotes; a look-alike word in code font reads as the word). Before K-12 these passed (Q4). The twin:
        the same quotes and code span around ASCII pass."""
        for text, rid in ((stmt('The system shall render the needle at the "réading" angle.'), "R-GAUGE-001"),
                          (stmt("The system shall render the needle at the `réading` angle."), "R-GAUGE-001"),
                          (rep(REQ, "shall mark the gauge invalid.", "shall mark the `gaugé` invalid."), "R-GAUGE-004"),
                          (stmt("The system shall render the needle at the \"réading angle."), "R-GAUGE-001")):
            with self.subTest(text=text[text.index("é") - 12:text.index("é") + 4]):
                self.bad(text, "PARSE", rid, "character U+00E9 in the statement: write it in ASCII")
        self.ok(stmt('The system shall render the needle at the "reading" angle.'))
        self.ok(rep(REQ, "shall mark the gauge invalid.", "shall mark the `gauge` invalid."))

    def test_u7_withdrawn_requirement_is_not_scanned(self):
        """PARSE / J-4 (U-7): a withdrawn requirement is not linted, so a letter outside ASCII in its statement or control is no
        finding; the same row active is one."""
        row = "| R-GAUGE-002 | When a réading arrives, the system shall update the dial. [US-1] | >= 1 | a mutant that skips the updaté |"
        old = "| R-GAUGE-002 | When a reading arrives, the system shall update the dial. [US-1] | >= 1 | a mutant that skips the update |"
        text = rep(REQ, old, row)
        out = self.bad(text, "PARSE", "R-GAUGE-002", "character U+00E9 in the statement")
        self.assertTrue(self.finds(out, "PARSE", "R-GAUGE-002", "U+00E9 in the negative control"), out)
        self.ok(rep(text, "| R-GAUGE-002 |", "| R-GAUGE-002 — Withdrawn |"))


class Markup(Lint):
    def test_u12_underscore_emphasis_is_markup(self):
        """E1-2 / J-4 (U-12): `_Where_ a widget ...` is emphasis; the underscores at the word edges are removed, so the optional
        form is read (a false E1-2 failure before)."""
        self.ok(rep(REQ, "- **Statement:** Where a widget", "- **Statement:** _Where_ a widget"))

    def test_u12_twin_inner_underscore_stays(self):
        """E1-6 / J-4: the twin: an underscore inside a word stays, so a test name in a statement is still found."""
        self.bad(stmt("The system shall render the needle as test_render_needle asserts."), "E1-6", "R-GAUGE-001", "test_render_needle")


class SliceHeading(Lint):
    def test_u7_definition_heading_is_not_a_slice_heading(self):
        """E1-12 / J-4 (U-7): `### R-GAUGE-004 Slice marks` defines a requirement; it is not also the slice heading, so the slice is
        still the toy's (3 rows). The twin: a plain heading with the word and no table after it fails E1-12."""
        out = self.ok(rep(REQ, "### R-GAUGE-004 Invalid marks", "### R-GAUGE-004 Slice marks"))
        self.assertEqual(self.counts(out)["slice"], 3)
        text = rep(REQ, "### R-GAUGE-005 Labels", "### Slice notes\n\n### R-GAUGE-005 Labels")
        self.bad(text, "E1-12", f"req.md:{self.lineno(text, 'Slice notes')}", "no table follows the slice heading")


if __name__ == "__main__":
    unittest.main()
