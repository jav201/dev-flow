"""The E1 stage through the shipped surface (run_checks.py): both checks run, either one failing fails the stage, and
each failure names its own check. Guards REC-1 / F21, E1-9 / F10 and P2 (a placeholder with no value is never a pass)."""
import os
import re
import sys
import unittest

import test_stage_checks as S

CTL1 = "a mutant that fixes the angle at zero"


class E1Runner(S.Toy, unittest.TestCase):
    PRIOR = ("E0",)

    def stage(self, *extra):
        return self.stage_run("E1", *extra)

    def test_e1_passes(self):
        """E1 / REC-1, E1-9 (F21, F10): the toy passes both checks and the last line carries the lint and trace counts."""
        code, out, _ = self.stage()
        self.assertEqual(code, 0, out)
        pat = r"^dev-flow E1 inc-1 Requirements · checks 4 ran · 4 pass · 0 fail · increments 1 · stories 2 · us 2 · req 5 · ears 5 · slice \d+ · warnings 0 · links 1 · gaps 0 · collisions 0 · after E0 · PASS$"
        self.assertRegex(out.splitlines()[-1], pat)

    def test_emptied_control_fails_the_lint_only(self):
        """E1-9 / F10: an emptied negative control fails the stage on E1-req-lint; E1-trace still passes (one check, not both)."""
        self.edit(self.req, lambda t: t.replace(CTL1, ""))
        code, out, _ = self.stage()
        self.assertEqual(code, 1, out)
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        self.assertRegex(out, r"(?m)^\s*FAIL E1-9 R-GAUGE-001:")
        self.assertRegex(out, r"(?m)^FAIL E1-req-lint")
        self.assertRegex(out, r"(?m)^PASS E1-trace")

    def test_unnamed_story_fails_the_trace_only(self):
        """REC-1 / F21: a story no requirement names fails E1-trace with its US line; the lint check still passes."""
        self.edit(self.req, lambda t: t.replace("## Requirements", "**US-3.** As an operator, I want a hum.\n\n## Requirements", 1))
        code, out, _ = self.stage()
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL E1-trace")
        self.assertRegex(out, r"(?m)^PASS E1-req-lint")
        self.assertRegex(out, r"(?m)^\s*US\s+US-3 is named by no active requirement")

    def test_withdrawn_slice_row_fails_the_stage(self):
        """PARSE / F-R3 (F21): a slice row `| R-GAUGE-003 - withdrawn | ... |` made trace_check withdraw a requirement the lint
        counted active, and E1 passed; now E1 fails on E1-req-lint with the PARSE line naming the id."""
        row = "| hold_reading | gaugekit/pipeline.py | R-GAUGE-003 |"
        self.edit(self.req, lambda t: t.replace(row, "| R-GAUGE-003 - withdrawn | gaugekit/pipeline.py | R-GAUGE-003 |"))
        code, out, _ = self.stage()
        self.assertEqual(code, 1, out)
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        self.assertRegex(out, r"(?m)^FAIL E1-req-lint")
        self.assertRegex(out, r"(?m)^\s*FAIL PARSE \S+:\d+: R-GAUGE-003 is defined on a line the lint did not read")

    def test_missing_inc_arg_exits_2(self):
        """P2: a stage run without its inc value (every path is built from it) is refused, not passed."""
        code, out, err = self.sh([sys.executable, "-X", "utf8", "-I", S.RUNNER, "--skill", S.SKILL, "--stage", "E1", "--workdir", self.root,
                                  "--arg", "batch=" + self.t["batch"], "--arg", "model=toy-model"])
        self.assertEqual(code, 2, out + err)
        self.assertNotIn("PASS", out)


if __name__ == "__main__":
    unittest.main()
