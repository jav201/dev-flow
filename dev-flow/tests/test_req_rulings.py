"""req_lint review rulings, closed forms: F-R1 (E1-2, one condition), F-R3 (PARSE, every definition line read), F-R6 (REC-1, a story
carries text) and F-R13 (format characters). Each known-bad file is the toy plus ONE asserted edit; each has a good twin."""
import re
import subprocess
import sys
import unittest

import test_stage_checks as S
from lintbase import REQ, SCRIPTS, S1, Lint, rep

ZW = "\u200b"
ZWJ = "\u200d"
BOM = "\ufeff"
ROW = "| hold_reading | gaugekit/pipeline.py | R-GAUGE-003 |"
BAD_ROW = "| R-GAUGE-003 - withdrawn | gaugekit/pipeline.py | R-GAUGE-003 |"
STORIES = re.compile(r"(?m)^\*\*US-\d\.\*\*.*\n\n")


def stmt(new):
    return rep(REQ, S1, new)


class SecondCondition(Lint):
    def test_second_condition_in_each_position(self):
        """E1-2 / F-R1: a second condition (when, while, if, unless) after the first word is one requirement too many; a check
        that looked only for a keyword after a comma let the first, third and fourth through."""
        cases = {"when": "The system shall render the needle when it is added and if it is armed.",
                 "while": "When a reading arrives and while paused, the system shall render the needle.",
                 "if": "The system shall render the needle only if armed.",
                 "unless": "The system shall render the needle unless paused."}
        for word, text in cases.items():
            with self.subTest(word=word):
                self.bad(stmt(text), "E1-2", "R-GAUGE-001", f"a second condition ('{word}')")

    def test_second_condition_in_any_case(self):
        """E1-2 / F-R1: the keyword is read in any case."""
        self.bad(stmt("The system shall render the needle UNLESS paused."), "E1-2", "R-GAUGE-001", "second condition ('unless')")

    def test_where_after_a_comma_is_a_second_condition(self):
        """E1-2 / F-T2: `, where` before `the system shall` is a second condition; a check that read only the leading `Where`
        passed a requirement that carries two optional-feature conditions."""
        self.bad(stmt("Where a label exists, where a font is set, the system shall render the needle."), "E1-2", "R-GAUGE-001",
                 "a second condition ('where')")

    def test_relative_where_stays_allowed(self):
        """E1-2 / F-T2: the twins: a relative `where` with no comma before it (inside a `When` clause, after the verb, even after a comma that follows `the system shall`) and the
        leading `Where ...,` of the optional form pass; a check that fired on every `where` would block them."""
        for text in ("When the row where the cursor sits is deleted, the system shall remove the row.",
                     "The system shall show the row where the cursor is.",
                     "Where a label exists, the system shall render the needle.",
                     "The system shall show the row, where the cursor is."):
            with self.subTest(statement=text):
                self.ok(stmt(text))

    def test_conditions_that_are_not_second(self):
        """E1-2 / F-R1, G-6: the five forms, a relative `where` after the verb, and words that merely hold a keyword inside pass
        (`whenever` moved to the failing list of test_req_words by G-6)."""
        for text in ("The system shall render the needle where the angle is stored.",
                     "Where a label exists, the system shall render the verified needle.",
                     "If a reading fails, then the system shall render the needle."):
            with self.subTest(statement=text):
                self.ok(stmt(text))


class DefinitionNet(Lint):
    def test_slice_row_starting_with_a_withdrawn_id(self):
        """PARSE / F-R3: a slice row that starts with a requirement id and carries `- withdrawn` makes trace_check withdraw that
        requirement while the lint still counts it active; the line is reported with the id, and (G-1) the id is reported as read
        differently by trace_check.py, naming the withdrawn state."""
        text = rep(REQ, ROW, BAD_ROW)
        n = self.lineno(text, BAD_ROW)
        out = self.bad(text, "PARSE", f"req.md:{n}", "R-GAUGE-003 is defined on a line the lint did not read")
        self.assertTrue(self.finds(out, "PARSE", "R-GAUGE-003", "read differently by trace_check.py (withdrawn, by trace_check.py only)"), out)

    def test_slice_row_naming_ids_later_is_not_a_definition(self):
        """PARSE / F-R3: the twin: the toy's slice rows name ids in the last cell and define nothing."""
        self.ok(REQ)

    def test_headerless_first_row(self):
        """PARSE / F-R3, J-2.5: the first row of a table with no header is refused by the grammar (no delimiter row under it); its
        requirement id is defined by trace_check on a line the lint did not read."""
        head = "| Id | Requirement | Pass threshold | Negative control |\n|---|---|---|---|\n"
        text = rep(REQ, head, "")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '| R-GAUGE-001 |')}", "R-GAUGE-001 is defined on a line the lint did not read")


class StoryText(Lint):
    def only_trace_row(self):
        text = STORIES.sub("", REQ)
        self.assertNotEqual(text, REQ)
        return rep(text, "## Slice", "## Trace\n\n| Story | Requirement |\n|---|---|\n| US-1 | R-GAUGE-001 |\n\n## Slice")

    def test_trace_row_defines_no_story(self):
        """REC-1 / F-R6: a trace-table row `| US-1 | R-... |` carries no text, so it defines no story; counting it let a file with no
        user story pass."""
        self.bad(self.only_trace_row(), "REC-1", "req.md:1", "the file defines no user story")

    def test_trace_table_rows_in_a_plain_table_define_no_story(self):
        """REC-1 / F-R6: the same row in a table that is no requirement table (header `Story | Covered by`) defines no story; a story
        table row that carries text does."""
        text = STORIES.sub("", REQ)
        plain = rep(text, "## Slice", "## Trace\n\n| Story | Covered by |\n|---|---|\n| US-1 | R-GAUGE-001 |\n| US-2 | R-GAUGE-004 |\n\n## Slice")
        self.bad(plain, "REC-1", "req.md:1", "the file defines no user story")
        rows = "| US-1 | As an operator, I want the dial to follow the reading |\n| US-2 | As an operator, I want a bad reading marked |\n"
        full = rep(text, "## Slice", "## Trace\n\n| Story | Text |\n|---|---|\n" + rows + "\n## Slice")
        self.assertEqual(self.counts(self.ok(full))["us"], 2)

    def test_heading_story_needs_the_story_form(self):
        """REC-1 / G-5 (replaces the 3-word test of F-R6): a story heading with 3 words but no `As a ... I want` defines no story
        (was known-good under F-R6); the twin with the story sentence defines one."""
        words = STORIES.sub("### US-1 Follow the reading\n\n", REQ, count=1)
        self.assertNotEqual(words, REQ)
        self.bad(words, "REC-1", "R-GAUGE-001", "names US-1, which the file does not define")
        form = rep(words, "### US-1 Follow the reading", "### US-1 As an operator, I want to follow the reading")
        self.assertEqual(self.counts(self.ok(form))["us"], 2)


class FormatChars(Lint):
    def test_zero_width_space_inside_a_second_shall(self):
        """E1-1 / F-R13, F-T3: a zero-width space inside the second `shall` hid it from the count (1 instead of 2); the count is
        still 2 (the character is stripped for the other rules) and the character itself is a PARSE line."""
        text = stmt(f"The system shall render the needle and the system sha{ZW}ll hold it.")
        self.bad(text, "E1-1", "R-GAUGE-001", "2 'shall'")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'sha' + ZW)}", "U+200B")

    def test_byte_order_mark_at_the_start_is_a_finding(self):
        """PARSE / G-2 (replaces the exemption of F-T3): a byte-order mark at the very start is no longer silent; exit 1 with ONE
        PARSE line on line 1 naming U+FEFF, and the twin without it passes."""
        out = self.bad(BOM + REQ, "PARSE", "req.md:1", "character U+FEFF (invisible or combining): remove it")
        self.assertEqual([x for x in out.splitlines() if x.startswith("FAIL")], [x for x in out.splitlines() if x.startswith("FAIL PARSE")])
        self.assertEqual(len(self.finds(out, "PARSE", "req.md")), 1, out)
        self.assertEqual(self.counts(self.ok(REQ))["us"], 2)

    def test_byte_order_mark_mid_file_is_a_finding(self):
        """PARSE / F-T3: a byte-order mark anywhere else is an invisible character in a line; reported with its line and U+FEFF."""
        text = rep(REQ, "**US-2.**", BOM + "**US-2.**")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'US-2.')}", "U+FEFF", "(invisible or combining): remove it")

    def test_zero_width_space_inside_a_story_id(self):
        """PARSE / F-T3: a story id broken by a zero-width space is invisible to trace_check and defined for the lint; the line
        is reported, naming U+200B."""
        text = rep(REQ, "**US-2.**", f"**US{ZW}-2.**")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'US' + ZW)}", "U+200B")

    def test_zero_width_space_inside_a_requirement_id(self):
        """PARSE / F-T3: the same inside a table requirement id; exit 1 with the PARSE line on that row."""
        text = rep(REQ, "| R-GAUGE-002 |", f"| R-GAUGE{ZW}-002 |")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'GAUGE' + ZW)}", "U+200B")

    def test_zero_width_joiner_in_prose(self):
        """PARSE / F-T3: any Cf character is a finding, not only the zero-width space; a joiner in a plain sentence is U+200D."""
        text = rep(REQ, "update the dial", f"update the{ZWJ} dial")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, ZWJ)}", "U+200D")

    def test_one_line_per_affected_line(self):
        """PARSE / F-T3: two affected lines give two PARSE lines (one each), never one summary line."""
        text = rep(rep(REQ, "update the dial", f"update the{ZWJ} dial"), "**US-2.**", f"**US{ZW}-2.**")
        code, out = self.run_lint(text)
        self.assertEqual(code, 1, out)
        self.assertEqual(len([x for x in out.splitlines() if x.startswith("FAIL PARSE req.md:") and "(invisible or combining)" in x]), 2, out)


class Agreement(Lint):
    def probe(self, text):
        self.run_lint(text)
        return subprocess.run([sys.executable, "-I", S.TRACE, "--req", "req.md", "--stage", "E1"], cwd=self.dir,
                              capture_output=True, text=True, encoding="utf-8")

    def test_the_two_tools_agree_on_the_withdrawn_set(self):
        """PARSE / F-R3, stage: with the withdrawn slice row the tools disagree on how many requirements are active (trace_check
        4, lint 5); the lint says so instead of passing. Without the row both say 5."""
        bad = self.probe(rep(REQ, ROW, BAD_ROW))
        self.assertIn("4 active requirements (2 withdrawn)", bad.stdout)
        self.assertEqual(self.counts(self.run_lint(rep(REQ, ROW, BAD_ROW))[1])["req"], 5)
        self.assertIn("5 active requirements (1 withdrawn)", self.probe(REQ).stdout)


if __name__ == "__main__":
    unittest.main()
