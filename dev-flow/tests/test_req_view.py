"""One view of the file (G-1), the closed place of a withdrawn mark (G-4) and the closed story form (G-5). The lint and trace_check.parse must
read the same ids; each disagreement is a PARSE line. Known-bad = the toy plus ONE asserted edit; every family has a known-good twin."""
import re
import sys
import unittest

import test_stage_checks as S
from lintbase import CTL1, REQ, Lint, rep

BOM = "﻿"
BLOCK = re.compile(r"(?s)### R-GAUGE-004 Invalid marks\n.*?\n\n(?=### R-GAUGE-005)")
ROW = "| hold_reading | gaugekit/pipeline.py | R-GAUGE-003 |"
STORY_LINES = re.compile(r"(?m)^\*\*US-\d\.\*\*.*\n\n")


def block_first_with_bom(text):
    """The block of R-GAUGE-004 moved to the top of the file, a byte-order mark directly before its heading."""
    m = BLOCK.search(text)
    assert m
    return BOM + m.group(0) + text[:m.start()] + text[m.end():]


class OneView(Lint):
    def test_bom_before_a_block_requirement_is_two_findings(self):
        """PARSE / G-1: a byte-order mark before `### R-GAUGE-004` hides the heading from trace_check (it reads the raw line) while the
        lint strips it and defines the id: the character AND `read differently by trace_check.py` naming the id are both reported."""
        text = block_first_with_bom(REQ)
        out = self.bad(text, "PARSE", "req.md:1", "character U+FEFF (invisible or combining)")
        self.assertTrue(self.finds(out, "PARSE", "R-GAUGE-004", "read differently by trace_check.py (requirement defined, by the lint only)"), out)

    def test_a_us_id_only_trace_check_defines(self):
        """PARSE / G-1: a slice-table row that starts with `US-3` is a story definition for trace_check and nothing for the lint; the id is
        reported as `user story defined, by trace_check.py only`."""
        text = rep(REQ, ROW, "| US-3 | gaugekit/pipeline.py | R-GAUGE-003 |")
        self.bad(text, "PARSE", "US-3", "read differently by trace_check.py (user story defined, by trace_check.py only)")

    def test_the_toy_is_read_the_same_by_both(self):
        """PARSE / G-1: the twin: the unedited toy has no `read differently` line."""
        self.assertNotIn("read differently", self.ok(REQ))

    def test_a_defined_story_without_the_story_form_is_still_one_definition(self):
        """PARSE / G-1: a `US-` heading that carries no story sentence is a definition for both tools (no `read differently` line);
        REC-1 is what rejects its text, so the two findings never merge."""
        text = STORY_LINES.sub("### US-1 Follow the reading\n\n", REQ, count=1)
        out = self.bad(text, "REC-1", "R-GAUGE-001", "names US-1, which the file does not define")
        self.assertNotIn("read differently", out)


class BomStage(S.Toy, unittest.TestCase):
    def runner(self, stage, *extra):
        return self.sh([sys.executable, "-X", "utf8", "-I", S.RUNNER, "--skill", S.SKILL, "--stage", stage, "--workdir", self.root,
                        "--arg", "req=" + self.req, *extra])

    def test_bom_hidden_requirement_fails_e5_with_no_case_and_no_test(self):
        """PARSE / G-1 (stage): R-GAUGE-004 moved to the top behind a byte-order mark, its case row and its test removed: E5 FAILS on
        E5-req-lint with both PARSE lines; the twin without the mark passes the lint but fails E5-trace (case and test missing)."""
        self.edit(self.req, block_first_with_bom)
        self.edit(self.inc + "/02-test-cases-core.md", lambda t: t.replace("| R-GAUGE-004/1 | Verify R-GAUGE-004 |\n", ""))
        self.edit("tests/test_gauges.py", lambda t: t.replace("def test_r_gauge_004():\n    pass\n\n", ""))
        self.sh(list(S.toy.GIT) + ["commit", "-qam", "drop case and test"])
        code, out, _ = self.runner("E5", "--arg", "base=" + self.t["base"], "--arg", "src=" + self.t["src"])
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL E5-req-lint")
        self.assertRegex(out, r"(?m)^\s*FAIL PARSE R-GAUGE-004: read differently by trace_check.py")
        self.assertRegex(out, r"(?m)^\s*FAIL PARSE \S+:1: character U\+FEFF")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)

    def test_same_removal_without_the_mark_is_caught_by_the_trace(self):
        """CASE, TEST / G-1 (stage): the twin: the same removal with the requirement left in place reaches E5-trace, which names the
        missing case and test; this is the gap the byte-order mark used to hide."""
        self.edit(self.inc + "/02-test-cases-core.md", lambda t: t.replace("| R-GAUGE-004/1 | Verify R-GAUGE-004 |\n", ""))
        self.edit("tests/test_gauges.py", lambda t: t.replace("def test_r_gauge_004():\n    pass\n\n", ""))
        self.sh(list(S.toy.GIT) + ["commit", "-qam", "drop case and test"])
        code, out, _ = self.runner("E5", "--arg", "base=" + self.t["base"], "--arg", "src=" + self.t["src"])
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL E5-trace")
        self.assertRegex(out, r"(?m)^\s*CASE\s+R-GAUGE-004 has no test case")
        self.assertRegex(out, r"(?m)^\s*TEST\s+R-GAUGE-004 is named by no file")
        self.assertRegex(out, r"(?m)^PASS E5-req-lint")


class WithdrawnPlace(Lint):
    def test_mark_in_the_control_cell_does_not_withdraw(self):
        """PARSE / G-4: `- withdrawn` inside a control cell withdraws the requirement for trace_check only; the lint keeps it active
        (5 active) and says so with `read differently ... (withdrawn, by trace_check.py only)`."""
        text = rep(REQ, CTL1, "a mutant that keeps a reading - withdrawn or not")
        out = self.bad(text, "PARSE", "R-GAUGE-001", "read differently by trace_check.py (withdrawn, by trace_check.py only)")
        self.assertEqual(self.counts(out)["req"], 5)

    def test_mark_in_the_statement_or_threshold_cell_does_not_withdraw(self):
        """PARSE / G-4: the same mark in a statement cell or a threshold cell: the mark counts only in the id cell."""
        for rid, old, new in (("R-GAUGE-002", "update the dial.", "update the dial - withdrawn."),
                              ("R-GAUGE-001", "| >= 1 | a mutant that fixes", "| >= 1 - withdrawn | a mutant that fixes")):
            with self.subTest(cell=new):
                self.bad(rep(REQ, old, new), "PARSE", rid, "read differently by trace_check.py (withdrawn, by trace_check.py only)")

    def test_mark_in_the_id_cell_or_heading_withdraws_for_both(self):
        """PARSE / G-4: the twins: `R-GAUGE-002 - Withdrawn` in the id cell and `### R-GAUGE-004 - Withdrawn` on a heading withdraw
        the requirement for both tools: no PARSE line, one active requirement fewer in the COUNTS each."""
        for old, new in (("| R-GAUGE-002 |", "| R-GAUGE-002 — Withdrawn |"), ("### R-GAUGE-004 Invalid marks", "### R-GAUGE-004 — Withdrawn")):
            with self.subTest(place=new):
                out = self.ok(rep(REQ, old, new))
                self.assertNotIn("PARSE", out)
                self.assertEqual(self.counts(out)["req"], 4)


class WithdrawnStage(S.Toy, unittest.TestCase):
    def test_e1_fails_through_the_runner(self):
        """PARSE / G-4 (stage): the control-cell mark makes the stage E1 FAIL on E1-req-lint (E1-trace alone sees four active and
        passes); a word in a cell must not be able to withdraw a requirement."""
        self.edit(self.req, lambda t: t.replace(CTL1, "a mutant that keeps a reading - withdrawn or not"))
        code, out, _ = self.sh([sys.executable, "-X", "utf8", "-I", S.RUNNER, "--skill", S.SKILL, "--stage", "E1", "--workdir", self.root,
                                "--arg", "req=" + self.req])
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL E1-req-lint")
        self.assertRegex(out, r"(?m)^PASS E1-trace")
        self.assertRegex(out, r"(?m)^\s*FAIL PARSE R-GAUGE-001: read differently by trace_check.py \(withdrawn, by trace_check.py only\)")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)


US = ("As an operator, I want the dial to follow the reading", "As a reader, I want a bad reading marked")


def two(fmt):
    return "\n\n".join(fmt(i + 1, t) for i, t in enumerate(US)) + "\n\n"


class StoryForm(Lint):
    def swap(self, stories):
        text = STORY_LINES.sub("", REQ)
        self.assertNotEqual(text, REQ)
        return rep(text, "## Requirements", stories + "## Requirements")

    def test_a_table_of_story_status_defines_none(self):
        """REC-1 / G-5: both story definitions replaced by a table `| Story | Req | Status |` with `| US-1 | R-GAUGE-001 | covered by
        tests |` rows: the ids are named, no sentence is, so the file defines no user story."""
        rows = "| Story | Req | Status |\n|---|---|---|\n| US-1 | R-GAUGE-001 | covered by tests |\n| US-2 | R-GAUGE-004 | covered by tests |\n\n"
        self.bad(self.swap(rows), "REC-1", "req.md:1", "the file defines no user story")

    def test_a_bold_lead_without_the_story_form_defines_none(self):
        """REC-1 / G-5: `**US-1.** Sort the gauges by load` carries words but no `As a ... I want`; a half form (`As a` alone, `I want`
        alone) is no story either."""
        for sentence in ("Sort the gauges by load", "As a reader, sort the gauges by load", "I want the gauges sorted by load"):
            with self.subTest(sentence=sentence):
                self.bad(self.swap(two(lambda i, t: f"**US-{i}.** {sentence}")), "REC-1", "req.md:1", "the file defines no user story")

    def test_each_story_shape_with_the_form_defines_one(self):
        """REC-1 / G-5: the twins: a bold lead, a bullet with a bold colon lead, a heading and a story table row, each holding `As a` or
        `As an` and then `I want`, define both stories (us 2), also in upper case."""
        shapes = {"bold lead": lambda i, t: f"**US-{i}.** {t}", "bullet bold colon": lambda i, t: f"- **US-{i}:** {t}",
                  "heading": lambda i, t: f"### US-{i} {t}", "upper case": lambda i, t: f"**US-{i}.** {t.upper()}"}
        for name, fmt in shapes.items():
            with self.subTest(shape=name):
                self.assertEqual(self.counts(self.ok(self.swap(two(fmt))))["us"], 2)
        rows = "| Story | Text |\n|---|---|\n" + "\n".join(f"| US-{i + 1} | {t} |" for i, t in enumerate(US)) + "\n\n"
        self.assertEqual(self.counts(self.ok(self.swap(rows)))["us"], 2)

    def test_the_form_in_one_story_only(self):
        """REC-1 / G-5: one story with the form and one without: the formless one is undefined, and the requirements naming it fail
        (`names US-2, which the file does not define`), the others do not."""
        text = rep(REQ, "I want a bad reading marked", "a bad reading to be marked")
        out = self.bad(text, "REC-1", "R-GAUGE-004", "names US-2, which the file does not define")
        self.assertEqual(self.counts(out)["us"], 1)
        self.assertEqual(len(self.finds(out, "REC-1", "R-GAUGE-00", "names US-1")), 0, out)


if __name__ == "__main__":
    unittest.main()
