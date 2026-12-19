"""The wired-check and option cases of the stage chain, split from test_stage_chain.py to keep each module short."""

import os
import shutil
import subprocess
import tempfile
import toy_full  # noqa: E402
import unittest

from test_stage_chain import ALL_BUT_END, Base, CORE, INC, PLAN


class WiredChecksFail(Base):
    def fails(self, stage, prior, check, edit, *needles):
        self.make(prior)
        edit()
        code, out, _ = self.run_stage(stage)
        self.assertEqual(code, 1, out)
        self.assert_fail_line(out, check, *needles)
        return out

    def test_e0_plan(self):
        """E0-4 / F2: orders `1, 3` over two rows, and a missing cell, each fail E0-plan with the gap line."""
        row = "| inc-2 | US-2 | A second increment | 3 | none |\n"
        self.fails("E0", (), "E0-plan", lambda: self.edit(PLAN, lambda t: t.replace("| 1 | none |\n", "| 1 | none |\n" + row, 1)), "PLAN  ")
        self.fails("E0", (), "E0-plan", lambda: self.edit(PLAN, lambda t: t.replace("| 1 | none |", "| 1 |  |")), "PLAN  ")

    def test_e1_plan(self):
        """E0-4 / F2: an increment that is not a row of the plan fails E1-plan; E1-req-lint still passes (one check, not all)."""
        out = self.fails("E1", ("E0",), "E1-plan", lambda: self.edit(PLAN, lambda t: t.replace("| inc-1 |", "| inc-9 |")),
                         "increment 'inc-1' is not a row")
        self.assertRegex(out, r"(?m)^PASS E1-req-lint ")

    def test_e2_graph_node_without_example(self):
        """E2-6 / F7: a requirement whose node has no example line fails E2-graph naming the requirement."""
        drop = lambda t: t.replace("examples: (T-3) last `5` -> held `5`\n", "")
        self.fails("E2", ("E0", "E1"), "E2-graph", lambda: self.edit(INC + "graph.md", drop), "R-GAUGE-003 has no node with an example")

    def test_e2_graph_line_the_lint_does_not_read(self):
        """E2-5 / F6: a line the Code-Wire lint does not read in a node fails E2-graph (any line fails)."""
        add = lambda t: t.replace("module: gaugekit/dial.py\n", "module: gaugekit/dial.py\nthis line is not a key\n")
        self.fails("E2", ("E0", "E1"), "E2-graph", lambda: self.edit(INC + "graph.md", add), "not read")

    def test_e2_without_the_checkout_is_a_usage_error(self):
        """E2-3, E2-5, E2-6 / F5: no `--arg codewire=` is exit 2 and prints no PASS (nothing runs); a folder with no lint is a failing
        E2-graph that says so on its own line."""
        self.make(("E0", "E1"))
        code, out, err = toy_full.stage(self.root, self.t, "E2", None)
        self.assertEqual(code, 2, out + err)
        self.assertNotIn("PASS", out)
        self.assertIn("codewire", err)
        empty = tempfile.TemporaryDirectory()
        self.addCleanup(empty.cleanup)
        code, out, _ = toy_full.stage(self.root, self.t, "E2", empty.name)
        self.assertEqual(code, 1, out)
        self.assert_fail_line(out, "E2-graph", "no Code-Wire lint at")

    def test_e5_suite_reddened_after_e4_fails_e5(self):
        """E5-3 / F12 (R-3): E4 passed, then a late fix reddens the suite: E5 fails on E5-suite (its own run of the command), never
        PASS on the E4 record alone."""
        self.make(CORE)
        self.edit("tests/test_dial.py", lambda t: t.replace("(90), 90)", "(90), 91)"))
        code, out, _ = self.run_stage("E5")
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL E5-suite ")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)

    def test_end_suite_reddened_after_e5_fails_end(self):
        """R-3 (part): E5 passed, then a committed batch-end correction reddens the suite: END fails on END-suite, which reruns the
        suite of every listed increment (before the check END-suite existed, the same edit one stage later passed)."""
        self.make(ALL_BUT_END)
        self.edit("tests/test_dial.py", lambda t: t.replace("(90), 90)", "(90), 91)"))
        code, out, _ = self.run_stage("END")
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL END-suite ")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)

    def test_e3_rulings(self):
        """E3-5 / F8: an E3 finding with an empty ruling fails E3-rulings."""
        table = ("# Rulings, increment 1\n\n| Id | Stage | Severity | Ruling | Where |\n|---|---|---|---|---|\n"
                 "| F-1 | E3 | MINOR |  |  |\n")
        self.fails("E3", ("E0", "E1", "E2"), "E3-rulings", lambda: self.write(INC + "03-rulings.md", table), "RULING  ")

    def test_e4_suite_a_failing_test(self):
        """E4-4 / F12: a test that fails fails E4-suite (the suite runs and exits non-zero)."""
        self.fails("E4", ("E0", "E1", "E2"), "E4-suite", lambda: self.edit("tests/test_dial.py", lambda t: t.replace("(90), 90)", "(90), 91)")),
                   "SUITE  ")

    def test_e4_trace_requirement_no_test_names(self):
        """REC-1 / E4-2: a requirement no test names fails E4-trace with the TEST line."""
        self.fails("E4", ("E0", "E1", "E2"), "E4-trace", lambda: self.edit("tests/test_gauges.py", lambda t: t.replace("r_gauge_002", "other")),
                   "TEST  ", "R-GAUGE-002")

    def test_result_column_fails_e4_cases_and_e5_cases(self):
        """REC-2 / F1: a Result column in a case file fails E4-cases and E5-cases (a result comes from the test run, never typed)."""
        text = ("# Cases\n\n| Case | Objective | Result |\n|---|---|---|\n" + "".join(f"| {i}/1 | Verify {i} | pass |\n" for i in toy_full.toy.IDS))
        put = lambda: self.write(INC + "02-test-cases-core.md", text)
        self.fails("E4", ("E0", "E1", "E2"), "E4-cases", put, "CASES  ", "not a case column")
        self.fails("E5", CORE, "E5-cases", put, "CASES  ", "not a case column")

    def test_e4_mutants_typed_line(self):
        """E4-2, E4-6 / F10, F11: a typed line `5/5 killed` appended to the runner's transcript fails E4-mutants."""
        add = lambda: self.edit(INC + "evidence/mutants.txt", lambda t: t + "5/5 killed\n")
        self.fails("E4", ("E0", "E1", "E2"), "E4-mutants", add, "MUTANT  ", "a line the mutant runner does not write")

    def test_e4_mutants_survivor_without_a_ruling(self):
        """E4-6 / F11: a SURVIVED negative control with no ruling fails E4-mutants naming the control; ruled `equivalent` at stage E4
        in 03-rulings.md it passes (the twin)."""
        survive = lambda: self.edit(INC + "evidence/mutants.txt", lambda t: t.replace("R-GAUGE-004: KILLED", "R-GAUGE-004: SURVIVED"))
        self.fails("E4", ("E0", "E1", "E2"), "E4-mutants", survive, "MUTANT  ", "R-GAUGE-004")
        ruled = ("# Rulings, increment 1\n\nE3: no findings.\n\n| Id | Stage | Severity | Ruling | Where |\n|---|---|---|---|---|\n"
                 "| R-GAUGE-004 | E4 | MINOR | equivalent |  |\n")
        self.write(INC + "03-rulings.md", ruled)
        self.assertEqual(self.run_stage("E4")[0], 0)

    def test_e5_valid_record_edited_after_its_commit(self):
        """REC-3 / F1: a record edited after its commit fails E5-valid with `differs from its commit`."""
        self.fails("E5", CORE, "E5-valid", lambda: self.edit(INC + "04-validation.md", lambda t: t.replace("PASS, no open", "PASS, one open")),
                   "differs from its commit")


class OptionsReachTheChecks(Base):
    """Oracle-control additions: an argument or a flag dropped from one argv of checks.json must show."""

    def test_end_trace_reads_the_corrections_record(self):
        """END-3 / F21: a changed source file that no requirement names fails END-trace (twin); the same file named in
        05-corrections.md passes it, so the END argv carries --fixes."""
        self.make(ALL_BUT_END)
        self.write("gaugekit/extra.py", "def extra():\n    return 1\n")
        toy_full.commit(self.root, "extra gauge")  # END-tree refuses an uncommitted file; END-trace is the check under test
        code, out, _ = self.run_stage("END")
        self.assertEqual(code, 1, out)
        self.assert_fail_line(out, "END-trace", "SLICE", "gaugekit/extra.py")
        self.write(".dev-flow/05-corrections.md", "Added the extra gauge in `gaugekit/extra.py`.\n")
        toy_full.commit(self.root, "corrections")
        code, out, _ = self.run_stage("END")
        self.assertEqual(code, 0, out)

    def test_tests_argument_reaches_the_trace_of_e4_and_end(self):
        """E4-4, END-3 / F21: `--arg tests=<folder>` is the folder E4-trace and END-trace read: a folder that is not there fails both
        (a dropped --tests would read the default `tests` and pass)."""
        for stage, prior, check in (("E4", ("E0", "E1", "E2"), "E4-trace"), ("END", ALL_BUT_END, "END-trace")):
            with self.subTest(stage=stage):
                self.make(prior)
                code, out, _ = self.run_stage(stage, "--arg", "tests=no-such-tests")
                self.assertEqual(code, 1, out)
                self.assertIn("checks 0 ran \u00b7 0 pass \u00b7 0 fail \u00b7 input {tests} is missing", out)
                self.write("other-tests/test_other.py", "def test_nothing():\n    pass\n")
                code, out, _ = self.run_stage(stage, "--arg", "tests=other-tests")
                self.assertEqual(code, 1, out)
                self.assert_fail_line(out, check, "TEST  ")

    def test_canon_argument_reaches_the_end_trace(self):
        """END-3 / F21: `--arg canon=<file>` is the canon END-trace reads: a canon that is not there fails it."""
        self.make(ALL_BUT_END)
        code, out, _ = self.run_stage("END", "--arg", "canon=NoSuchCanon.md")
        self.assertEqual(code, 1, out)
        self.assert_fail_line(out, "END-trace")

    def test_the_whole_chain_runs_on_a_batch_with_another_name(self):
        """F5: the batch folder is an argument, never a literal: the toy moved to `alt-batch` passes E0 to END (a check wired to
        `.dev-flow` would look in a folder that is not there). The folder is copied with one line changed, not moved: a moved or byte-identical folder has no base (DF-1)."""
        self.make()
        git = list(toy_full.toy.GIT)
        shutil.copytree(os.path.join(self.root, ".dev-flow"), os.path.join(self.root, "alt-batch"))
        with open(os.path.join(self.root, "alt-batch", "inc-1", "01-requirements.md"), "a", encoding="utf-8", newline="\n") as f:
            f.write("\nA note that makes the copy differ by one line.\n")
        with open(os.path.join(self.root, "gaugekit", "dial.py"), "a", encoding="utf-8", newline="\n") as f:
            f.write("# the slice needs one changed source file after the copied requirements\n")
        for argv in (git + ["add", "-A"], git + ["commit", "-q", "-m", "another batch folder"]):
            subprocess.run(argv, cwd=self.root, capture_output=True, text=True, encoding="utf-8", env=toy_full.toy.isolated_env(), check=True)
        self.t = dict(self.t, batch="alt-batch")
        for stage in toy_full.STAGES:
            with self.subTest(stage=stage):
                code, out, err = toy_full.stage_commit(self.root, self.t, stage, self.cw)
                self.assertEqual((code, err), (0, ""), out)
                self.assertTrue(out.splitlines()[-1].endswith("· PASS"), out)


if __name__ == '__main__':
    unittest.main()
