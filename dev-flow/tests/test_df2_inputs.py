"""DF-2 A1 to A6: a stage record binds the files its stage declares in `inputs`. Each case has a known-bad input and its passing twin:
an edit of a declared file refuses the next stage (A1 to A4), a missing transcript at E4 does not hide the other checks (A5), and
`batch`, `src` and `tests` must be plain relative paths (A6)."""
import os
import unittest

import toy_full
from test_stage_chain import ALL_BUT_END, Base, CORE, INC, PLAN

OTHER_INPUTS = r"(?m)^FAIL requires {need} — .*ran on other inputs: run the stage again"
PASSED = r"(?m)^PASS requires {need} — "
CASES = INC + "02-test-cases-core.md"


def more(text):
    return text + "\n"


class EditRefusesTheNextStage(Base):
    def refused(self, stage, need, out):
        self.assertRegex(out, OTHER_INPUTS.format(need=need), f"{stage}: {out}")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)

    def test_a1_one_byte_of_the_build_refuses_e5(self):
        """A1: E5 after one byte of gaugekit/dial.py changed fails on `requires E4 ... ran on other inputs`; twin: a case file or a README
        edited after E4 leaves E4's record valid (E4's inputs do not name them)."""
        self.make(CORE)
        self.edit("gaugekit/dial.py", lambda t: t + "#")
        code, out, _ = self.run_stage("E5")
        self.assertEqual(code, 1, out)
        self.refused("E5", "E4", out)
        self.make(CORE)
        self.edit(CASES, more)
        self.write("README.md", "A note on the gauge kit.\n")
        code, out, _ = self.run_stage("E5")
        self.assertRegex(out, PASSED.format(need="E4"))
        self.assertNotRegex(out, r"(?m)^FAIL requires ")

    def test_a2_an_edited_graph_refuses_e3_and_edited_rulings_do_not(self):
        """A2: E3 after graph.md edited fails on `requires E2`; twin: after 03-rulings.md edited (an input of E3, not of E2) E3 runs."""
        self.make(("E0", "E1", "E2"))
        self.edit(INC + "graph.md", more)
        code, out, _ = self.run_stage("E3")
        self.assertEqual(code, 1, out)
        self.refused("E3", "E2", out)
        self.make(("E0", "E1", "E2"))
        self.edit(INC + "03-rulings.md", more)
        code, out, _ = self.run_stage("E3")
        self.assertEqual(code, 0, out)
        self.assertRegex(out, PASSED.format(need="E2"))

    def test_a3_edited_requirements_refuse_e2_until_e1_runs_again(self):
        """A3: E2 after the requirements were edited fails on `requires E1`; twin: after E1 ran again on the edited file E2 passes."""
        self.make(("E0", "E1"))
        self.edit(INC + "01-requirements.md", more)
        code, out, _ = self.run_stage("E2")
        self.assertEqual(code, 1, out)
        self.refused("E2", "E1", out)
        self.assertEqual(self.run_stage("E1")[0], 0)
        code, out, _ = self.run_stage("E2")
        self.assertEqual(code, 0, out)

    def test_a4_an_edited_plan_refuses_e1_until_e0_runs_again(self):
        """A4: E1 after the plan was edited fails on `requires E0`; twin: after E0 ran again E1 passes."""
        self.make(("E0",))
        self.edit(PLAN, more)
        code, out, _ = self.run_stage("E1")
        self.assertEqual(code, 1, out)
        self.refused("E1", "E0", out)
        self.assertEqual(self.run_stage("E0")[0], 0)
        code, out, _ = self.run_stage("E1")
        self.assertEqual(code, 0, out)


class TranscriptAtE4(Base):
    def test_a5_no_transcript_still_runs_all_four_checks(self):
        """A5: E4 on a build with no evidence/mutants.txt runs its four checks and E4-mutants fails (the transcript is not an input, so
        the suite and the trace are still shown); twin: with the transcript E4 passes."""
        self.make(("E0", "E1", "E2"))
        os.remove(os.path.join(self.root, INC, "evidence", "mutants.txt"))
        code, out, _ = self.run_stage("E4")
        self.assertEqual(code, 1, out)
        self.assertIn("checks 4 ran", out)
        self.assert_fail_line(out, "E4-mutants")
        self.assertRegex(out, r"(?m)^PASS E4-suite ")
        self.make(("E0", "E1", "E2"))
        code, out, _ = self.run_stage("E4")
        self.assertEqual(code, 0, out)
        self.assertIn("checks 4 ran", out)


class PlainPaths(Base):
    BAD = (("src", "gaugekit/"), ("src", "./gaugekit"), ("src", "."), ("tests", "gaugekit/tests"))

    def test_a6_a_path_that_is_not_plain_is_a_usage_error(self):
        """A6: `src=gaugekit/`, `src=./gaugekit`, `src=.` and `tests=gaugekit/tests` (inside src) are exit 2 with nothing written (no
        record, no log line); twin: `src=gaugekit` runs."""
        self.make(("E0", "E1", "E2"))
        records = os.path.join(self.root, ".dev-flow", "stages")
        log = os.path.join(self.root, ".dev-flow", "steps.log")
        with open(log, encoding="utf-8") as f:
            before = sorted(os.listdir(records)), f.read()
        for key, value in self.BAD:
            with self.subTest(**{key: value}):
                t = dict(self.t, src=value) if key == "src" else self.t
                extra = ("--arg", f"tests={value}") if key == "tests" else ()
                code, out, err = toy_full.stage(self.root, t, "E4", self.cw, *extra)
                self.assertEqual(code, 2, out + err)
                self.assertNotIn("PASS", out)
                self.assertEqual(sorted(os.listdir(records)), before[0])
                with open(log, encoding="utf-8") as f:
                    self.assertEqual(f.read(), before[1])
        self.assertEqual(self.run_stage("E4")[0], 0)


if __name__ == "__main__":
    unittest.main()
