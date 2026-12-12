"""req_lint format features (review finding R-10): every feature of the closed format has a known-good variant AND a bad variant whose
finding exists only because the feature is read: read-not-checked labels, a continued statement, a parenthesis in a label, an escaped
pipe, a story column, the colon inside or outside the bold, no bullet, and the story bracket that is cut from the statement."""
import unittest

from lintbase import CTL4, REQ, S1, ST4, THR4, Lint, rep

HEAD = "| Id | Requirement | Pass threshold | Negative control |"
ROW1 = "| R-GAUGE-001 | The system shall render the needle at the reading angle. [US-1] | >= 1 | a mutant that fixes the angle at zero |"
STORY4 = "- **Story:** US-2"
READ_LABELS = ("Acceptance test", "Acceptance tests", "Verified by", "Rationale", "Note", "Notes", "Example", "Examples")


def after(text, anchor, line):
    return rep(text, anchor, anchor + "\n" + line)


class ReadLabels(Lint):
    def test_read_labels_are_accepted_and_not_checked(self):
        """PARSE, E1-6 / R-10: each read-not-checked label is accepted in a block, and what it holds (a call form, a source file, an
        `only when`) is not linted as a statement."""
        for name in READ_LABELS:
            with self.subTest(label=name):
                self.ok(after(REQ, CTL4, f"- **{name}:** calls render(angle) from gauge.py only when armed"))

    def test_shall_in_a_read_label_is_outside_the_statement(self):
        """PARSE / R-10: a `shall` in a Rationale line is read as such: it is not a statement, and an unknown label still fails."""
        text = after(REQ, CTL4, "- **Rationale:** the system shall be honest")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'Rationale')}", "'shall' outside the statement")
        text = after(REQ, CTL4, "- **Owner:** ops")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'Owner')}", "unknown field label 'Owner'")


class Continuation(Lint):
    def test_continued_statement_is_one_statement(self):
        """E1-1, E1-2, E1-3 / R-10: a statement continued on the next line is read whole; the twin without the trouble passes."""
        self.ok(rep(REQ, ST4, ST4 + "\n  Marking stays until the next reading."))
        text = rep(REQ, ST4, ST4 + "\n  The mark clears only when a good reading arrives.")
        out = self.bad(text, "E1-3", "R-GAUGE-004", "only when")
        self.assertTrue(self.finds(out, "E1-2", "R-GAUGE-004", "'when'"), out)
        self.bad(rep(REQ, ST4, ST4 + "\n  The system shall also beep."), "E1-1", "R-GAUGE-004", "2 'shall'")

    def test_blank_line_ends_the_statement(self):
        """PARSE / R-10: after a blank line a line is no continuation: its `shall` is outside any statement."""
        text = rep(REQ, ST4, ST4 + "\n\n  The system shall also beep.")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'also beep')}", "'shall' outside the statement")


class LabelSyntax(Lint):
    def test_parenthesis_in_a_label(self):
        """E1-9 / R-10: `**Negative control (M1):**` is the control: good with a real value, and a placeholder in it is found as such
        (read as an unknown label it would give PARSE instead)."""
        self.ok(rep(REQ, CTL4, "- **Negative control (M1):** a mutant that accepts any range"))
        self.bad(rep(REQ, CTL4, "- **Negative control (M1):** TBD"), "E1-9", "R-GAUGE-004", "negative control is a placeholder")

    def test_colon_inside_and_outside_the_bold(self):
        """E1-9 / R-10: the colon may sit outside the bold; the value is still the threshold, so a bad one is found."""
        self.ok(rep(REQ, THR4, "- **Pass threshold**: 3/3 ranges"))
        self.bad(rep(REQ, THR4, "- **Pass threshold**: high"), "E1-9", "R-GAUGE-004", "neither N/M")

    def test_bullet_is_optional(self):
        """E1-9 / R-10, K-6: a field line without its bullet is a field too when it starts a paragraph or follows another
        bare field: a block of four bare fields is read (a bad threshold is found). One bare field under a bulleted field
        joins that field's paragraph for the reader: refused (K-6; before, it was read as a field)."""
        bare = rep(rep(rep(REQ, "- **Story:** US-2\n- **Statement:** If", "**Story:** US-2\n**Statement:** If"),
                       THR4, "**Pass threshold:** 3/3 ranges"), CTL4, CTL4[2:])
        self.ok(bare)
        self.bad(rep(bare, "**Pass threshold:** 3/3 ranges", "**Pass threshold:** high"), "E1-9", "R-GAUGE-004", "neither N/M")
        text = rep(REQ, THR4, "**Pass threshold:** 3/3 ranges")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '**Pass threshold:** 3/3')}", "text directly under a field: indent it")

    def test_label_case_is_ignored(self):
        """E1-9 / R-10: labels are case-insensitive."""
        self.bad(rep(REQ, THR4, "- **PASS THRESHOLD:** high"), "E1-9", "R-GAUGE-004", "neither N/M")


class Cells(Lint):
    def test_escaped_pipe_keeps_the_cell_count(self):
        """PARSE / R-10: `\\|` inside a statement cell is text, not a cell border; an unescaped pipe adds a cell and is reported."""
        self.ok(rep(REQ, "render the needle at", "render the needle \\| the dial at"))
        text = rep(REQ, "render the needle at", "render the needle | the dial at")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'R-GAUGE-001')}", "5 cells, header has 4")

    def with_story_column(self, header, cell2="US-1"):
        text = rep(REQ, HEAD, HEAD + f" {header} |")
        text = rep(text, "|---|---|---|---|", "|---|---|---|---|---|")
        for rid in ("R-GAUGE-001", "R-GAUGE-002", "R-GAUGE-003"):
            first = text.index(f"| {rid} |")
            end = text.index("\n", first)
            row = text[first:end].replace(" [US-1]", "")
            text = text[:first] + row + f" {cell2} |" + text[end:]
        return text

    def test_story_column_replaces_the_bracket(self):
        """REC-1 / R-10: a `Story` or `US` column names the story as the bracket does; a story the file does not define in that
        column is found."""
        for header in ("Story", "US", "User story"):
            with self.subTest(header=header):
                self.ok(self.with_story_column(header))
        self.bad(self.with_story_column("Story", "US-9"), "REC-1", "R-GAUGE-001", "US-9")


class Bracket(Lint):
    def test_bracket_is_cut_before_the_statement_is_checked(self):
        """E1-6, REC-1 / R-10, K-11: the end bracket holding only US- ids is the story link, not statement text; the same test id
        in the sentence is E1-6. A bracket that holds a US- id AND a test id is refused (K-11; before, the test id was dropped
        with the bracket)."""
        self.ok(rep(REQ, S1 + " [US-1]", S1 + " [US-1, US-2]"))
        self.bad(rep(REQ, S1 + " [US-1]", S1 + " [US-1, TC-5]"), "PARSE", "R-GAUGE-001", "the bracket at the end of the statement holds more")
        self.bad(rep(REQ, S1 + " [US-1]", S1.replace("angle.", "angle as TC-5 states.") + " [US-1]"), "E1-6", "R-GAUGE-001", "test id")

    def test_bracket_in_the_middle_is_not_a_story_link(self):
        """REC-1 / R-10: a bracket that does not end the statement links no story: the requirement then names none."""
        text = rep(REQ, S1 + " [US-1]", "The system shall render [US-1] the needle at the reading angle.")
        self.bad(text, "REC-1", "R-GAUGE-001", "names no US-")

    def test_bracket_without_a_story_id_stays_text(self):
        """REC-1, E1-6 / R-10: a bracket with no US- id is not cut: a test id inside it is still a finding."""
        text = rep(REQ, S1 + " [US-1]", S1 + " [see TC-5]")
        self.bad(text, "E1-6", "R-GAUGE-001", "test id")


if __name__ == "__main__":
    unittest.main()
