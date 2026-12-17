"""Batch tan commit 1, T2 plan section & table structure tests: R-TAN-005 and R-TAN-006."""
import json
import re
import sys
import unittest

from tan_fixtures import (ASSUMPTIONS_DELIM, ASSUMPTIONS_HEADER, PLAN_HEAD, PLAN_WHERE, ROW_FALSE, ROW_PATH,
                          ROW_TRUE, SCRIPTS, PlanCase, lineno, make_plan)


class ReadbackTests(PlanCase):
    """R-TAN-005: Increment plan Read-back section."""

    def test_r_tan_005_missing_readback(self):
        """R-TAN-005/1 (T-5): omitting `## Read-back` fails with the exact missing-section gap."""
        text = make_plan(readback_heading=None)
        self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}: missing section Read-back")

    def test_r_tan_005_prose_starting_with_placeholder_word_passes(self):
        """R-TAN-005/2 (T-59): whole-value placeholder test only; prose starting with None or To be passes."""
        for prose in ("None of the existing checks change, and three are added.",
                      "To be clear, this increment adds three checks to the skill."):
            with self.subTest(prose=prose):
                self.assert_plan_pass(make_plan(readback=prose))

    def test_r_tan_005_four_alpha_words_fails(self):
        """R-TAN-005/3 (T-60): Read-back with only 4 alphabetic words fails the 5-word floor."""
        text = make_plan(readback="Adds three stage checks.")
        code, out, err = self.check_plan(text)
        self.assertEqual((code, err), (1, ""), out)
        self.assertRegex(out, rf"(?m)^PLAN  {re.escape(PLAN_WHERE)}:\d+: Read-back holds no plain-text line of at least 5 alphabetic words$")

    def test_r_tan_005_duplicate_readback(self):
        """R-TAN-005: repeating `## Read-back` fails naming the duplicate heading line."""
        text = make_plan(readback="This increment adds three binary stage checks.\n\n## Read-back\n\nSecond read-back line with five words.")
        dup_line = [n for n, ln in enumerate(text.splitlines(), 1) if ln == "## Read-back"][1]
        self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{dup_line}: duplicate section Read-back")

    def test_r_tan_005_whole_value_placeholder_fails(self):
        """R-TAN-005: a plain-text line under Read-back whose whole reading is a placeholder word fails."""
        for bad in ("TBD.", "todo", "none.", "N/A", "- pending."):
            with self.subTest(line=bad):
                body = f"This increment adds three binary stage checks.\n\n{bad}"
                text = make_plan(readback=body)
                line = lineno(text, bad)
                self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{line}: Read-back is a placeholder")

    def test_r_tan_005_empty_and_digit_padded_body_fail(self):
        """R-TAN-005: an empty Read-back body or 4 alphabetic words padded with digits fails."""
        for body in ("", "1 2 3 Adds three stage checks."):
            with self.subTest(body=body):
                text = make_plan(readback=body)
                code, out, err = self.check_plan(text)
                self.assertEqual((code, err), (1, ""), out)
                self.assertRegex(out, rf"(?m)^PLAN  {re.escape(PLAN_WHERE)}:\d+: Read-back holds no plain-text line of at least 5 alphabetic words$")

    def test_r_tan_005_valid_readback_boundaries_pass(self):
        """R-TAN-005 (T-1, T-4, T-61): 5 alphabetic words, 7 words, case-insensitive heading, and code-span placeholder pass."""
        cases = (
            ("## Read-back", "This increment adds three binary stage checks."),
            ("## Read-back", "Adds three binary stage checks."),
            ("## read-back", "Output prints `TBD` when five words appear."),
        )
        for heading, body in cases:
            with self.subTest(heading=heading, body=body):
                self.assert_plan_pass(make_plan(readback=body, readback_heading=heading))


class AssumptionsStructureTests(PlanCase):
    """R-TAN-006: Increment plan Assumptions table structure."""

    def test_r_tan_006_missing_assumptions_heading(self):
        """R-TAN-006/1: omitting `## Assumptions` while keeping a second table fails with missing section Assumptions."""
        text = make_plan(assumptions_heading=None)
        self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}: missing section Assumptions")

    def test_r_tan_006_duplicate_assumptions_heading(self):
        """R-TAN-006/2 (T-3): repeating `## Assumptions` fails naming the duplicate heading line."""
        text = make_plan(extra_end="## Assumptions\n\nExtra note under repeated heading.")
        dup_line = [n for n, ln in enumerate(text.splitlines(), 1) if ln == "## Assumptions"][1]
        self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{dup_line}: duplicate section Assumptions")

    def test_r_tan_006_missing_assumptions_table(self):
        """R-TAN-006/3: `## Assumptions` without a second table fails with missing the Assumptions table."""
        text = make_plan(assumptions_header=None, rows=[])
        self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}: missing the Assumptions table")

    def test_r_tan_006_table_not_directly_under_assumptions(self):
        """R-TAN-006/4 (T-21, T-68): second table before `## Assumptions` or with prose before it fails."""
        before_heading = (
            PLAN_HEAD
            + "\n## Read-back\n\nThis increment adds three binary stage checks.\n\n"
            + f"{ASSUMPTIONS_HEADER}\n{ASSUMPTIONS_DELIM}\n{ROW_TRUE}\n{ROW_FALSE}\n{ROW_PATH}\n\n"
            + "## Assumptions\n"
        )
        with_prose = make_plan(extra_before_table="Every premise below was probed before requirements.")
        for label, text in (("before-heading", before_heading), ("prose-between", with_prose)):
            with self.subTest(case=label):
                code, out, err = self.check_plan(text)
                self.assertEqual((code, err), (1, ""), out)
                self.assertRegex(out, rf"(?m)^PLAN  {re.escape(PLAN_WHERE)}:\d+: the Assumptions table must stand directly under Assumptions$")

    def test_r_tan_006_wrong_assumptions_header(self):
        """R-TAN-006/5: renamed or 4-column Assumptions header fails with exact header gap and no crash."""
        renamed = make_plan(assumptions_header="| Premise | Probe | Observed output | Verdict | Ruling |")
        short = make_plan(
            assumptions_header="| Assumption | Probe | Observed output | Verdict |",
            rows=[
                "| Stage E5 lacks rulings | `grep E5 dev-flow/checks.json` | 5 checks listed | TRUE |",
                "| Skill fits under L4 | `wc -c dev-flow/SKILL.md` | 9975 bytes | FALSE |",
                "| Plan reader checks two tables | dev-flow/scripts/plan_check.py:127 | Line 127 rejects extra | TRUE |",
            ],
        )
        for label, text, needle in (("renamed", renamed, "| Premise |"), ("short-4col", short, "| Assumption | Probe | Observed output | Verdict |")):
            with self.subTest(case=label):
                line = lineno(text, needle)
                self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{line}: the header is not Assumption | Probe | Observed output | Verdict | Ruling")

    def test_r_tan_006_fewer_than_three_rows(self):
        """R-TAN-006/6 (T-19): Assumptions table with 2 rows or 0 rows fails the minimum of 3 rows."""
        for count, rows in ((2, [ROW_TRUE, ROW_FALSE]), (0, [])):
            with self.subTest(rows=count):
                text = make_plan(rows=rows)
                line = lineno(text, ASSUMPTIONS_HEADER)
                self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{line}: the Assumptions table holds {count} row(s), needs at least 3")

    def test_r_tan_006_third_table_fails(self):
        """R-TAN-006/7 (T-20): a third table in 00-increments.md fails with the exact third-table gap."""
        extra = "| Note | Text |\n|---|---|\n| a | b |"
        text = make_plan(extra_end=extra)
        line = lineno(text, "| Note | Text |")
        self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{line}: a third table: the file holds exactly two")

    def test_r_tan_006_valid_two_table_plan_passes(self):
        """R-TAN-006 (T-18, T-22): valid two-table plan with 3 assumption rows and case-insensitive header passes CLI and increments()."""
        text = make_plan(assumptions_header="| assumption | PROBE | observed output | Verdict | ruling |")
        out = self.assert_plan_pass(text)
        lines = out.splitlines()
        self.assertEqual(json.loads(lines[-2][7:]), {"increments": 2, "stories": 3})
        self.assertEqual(lines[-1], "plan_check: 2 increment(s), 3 stor(ies), 0 gap(s) · PASS")
        sys.path.insert(0, SCRIPTS)
        import plan_check  # noqa: E402
        rows, gaps = plan_check.increments(self.batch)
        self.assertEqual(gaps, [])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["name"], "inc-1")


if __name__ == "__main__":
    unittest.main()
