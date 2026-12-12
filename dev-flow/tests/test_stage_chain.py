"""The stage chain through the shipped runner on the full toy (toy_full): the whole chain passes in order and leaves its records and
its log (F5); a stage refuses to run on a missing, hand-typed or failed earlier record (REC-3 / F1); every wired check can fail and
names itself (E0-4 / F2, E2-3 / F5, E2-5 / F6, E2-6 / F7, E3-5 / F8, E4-2 / F10, E4-4 / F12, E4-6 / F11, REC-2 / F1, END-2 / F5,
END-3 / F21, END-6 / F21, RUN-7 / F13). Each known-bad is the passing toy plus ONE asserted change, run after the stages it needs."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import toy_full  # noqa: E402

sys.path.insert(0, os.path.join(toy_full.SKILL, "scripts"))
import stage_record  # noqa: E402

CORE = ("E0", "E1", "E2", "E4")
ALL_BUT_END = ("E0", "E1", "E2", "E3", "E4", "E5")
PLAN = ".dev-flow/00-increments.md"
INC = ".dev-flow/inc-1/"
SUMMARY = {
    "E0": r"dev-flow E0 Plan · checks 1 ran · 1 pass · 0 fail · increments 1 · stories 2 · PASS",
    "E1": r"dev-flow E1 inc-1 Requirements · checks 3 ran · 3 pass · 0 fail · increments 1 · stories 2 · us 2 · req 5 · ears 5 · slice 3 · "
          r"warnings 0 · links 1 · gaps 0 · after E0 · PASS",
    "E2": r"dev-flow E2 inc-1 Prototype · checks 1 ran · 1 pass · 0 fail · nodes 3 · examples 4 · req 5 · extract 0 · after E1 · PASS",
    "E3": r"dev-flow E3 inc-1 Design review · checks 1 ran · 1 pass · 0 fail · findings 0 · major 0 · ruled 0 · after E2 · PASS",
    "E4": r"dev-flow E4 inc-1 Build · checks 4 ran · 4 pass · 0 fail · tests 2 · skipped 0 · expected 0 · links 4 · gaps 0 · cases 5 · mutants 5 · killed 5 · "
          r"ruled 0 · after E2 · PASS",
    "E5": r"dev-flow E5 inc-1 Validate · checks 5 ran · 5 pass · 0 fail · tests 2 · skipped 0 · expected 0 · us 2 · req 5 · ears 5 · slice 3 · warnings 0 · links 5 · "
          r"gaps 0 · sections 5 · evidence 1 · cases 5 · after E4 · PASS",
    "END": r"dev-flow END Batch end · checks 3 ran · 3 pass · 0 fail · tests 2 · skipped 0 · expected 0 · increments 1 · records 5 · links 6 · gaps 0 · after E0 · PASS",
}
RECORDS = {"E0": "E0.json", "E1": "E1-inc-1.json", "E2": "E2-inc-1.json", "E3": "E3-inc-1.json", "E4": "E4-inc-1.json",
           "E5": "E5-inc-1.json", "END": "END.json"}


class Base(unittest.TestCase):
    def make(self, prior=()):
        """A fresh full toy in a temp folder with the stages `prior` already run and passed."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.t = toy_full.prepared(self.root, prior)
        self.cw = toy_full.standin()

    def run_stage(self, stage, *extra):
        return toy_full.stage(self.root, self.t, stage, self.cw, *extra)

    def edit(self, rel, fn):
        path = os.path.join(self.root, rel)
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        new = fn(text)
        self.assertNotEqual(new, text, f"the edit changed nothing in {rel}")
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(new)

    def write(self, rel, text):
        toy_full.toy._write(self.root, rel, text)

    def record(self, name):
        return os.path.join(self.root, ".dev-flow", "stages", name)

    def assert_fail_line(self, out, check, *needles):
        self.assertRegex(out, rf"(?m)^FAIL {re.escape(check)} ")
        for n in needles:
            self.assertIn(n, out)
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)


class WholeChain(Base):
    def test_the_whole_chain_passes_in_order(self):
        """F5: E0, E1, E2, E3, E4, E5, END pass in this order on the full toy; each summary line is the exact line the contract gives,
        each stage left its sealed record under .dev-flow/stages, and steps.log holds one line per run ending with the model."""
        self.make()
        results = toy_full.run_all(self.root, self.t, self.cw)
        for stage, (code, out, err) in zip(toy_full.STAGES, results):
            with self.subTest(stage=stage):
                self.assertEqual((code, err), (0, ""), out)
                self.assertRegex(out.splitlines()[-1], "^" + SUMMARY[stage] + "$")
                self.assertTrue(os.path.isfile(self.record(RECORDS[stage])))
                unit = "" if stage in ("E0", "END") else "inc-1"
                self.assertEqual(stage_record.stage_fault(toy_full.SKILL, stage, unit, os.path.join(self.root, ".dev-flow", "stages")), "")
        self.assertEqual(sorted(os.listdir(os.path.join(self.root, ".dev-flow", "stages"))), sorted(RECORDS.values()))
        with open(os.path.join(self.root, ".dev-flow", "steps.log"), encoding="utf-8") as f:
            lines = f.read().splitlines()
        self.assertEqual(len(lines), 7)
        for line, stage in zip(lines, toy_full.STAGES):
            self.assertRegex(line, rf"^\d{{4}}-\d\d-\d\dT\d\d:\d\d:\d\dZ · dev-flow {stage} .* · PASS · model toy-model$")


class Requires(Base):
    def test_e1_without_e0_fails_and_still_runs_its_checks(self):
        """REC-3 / F1: E1 on a batch where E0 never ran fails on `requires E0` with the reason, the stage exits 1, and its own checks
        still run (the reader sees everything in one run)."""
        self.make()
        code, out, _ = self.run_stage("E1")
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL requires E0 — ")
        self.assertRegex(out.splitlines()[-1], r"· E0 has no PASS record · FAIL$")
        self.assertRegex(out, r"(?m)^PASS E1-plan ")
        self.assertRegex(out, r"(?m)^PASS E1-trace ")

    def test_a_hand_typed_record_is_refused_with_the_seal_reason(self):
        """REC-3 / F1: an E0.json that is valid JSON, has every key and says PASS but was not written by the runner (its seal is the
        old one, a field was typed) is refused by E1 with `its seal does not match its content`."""
        self.make(("E0",))
        path = self.record("E0.json")
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
        rec["commit"] = "0" * 40
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps(rec, indent=1) + "\n")
        code, out, _ = self.run_stage("E1")
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL requires E0 — .*its seal does not match its content")
        self.assertRegex(out.splitlines()[-1], r"· E0 has no PASS record · FAIL$")

    def test_a_failing_rerun_of_e0_stops_the_next_e1(self):
        """REC-3 / F1: the twin passes (E1 after a PASS record of E0); after E0 is run again on a broken list its FAIL record replaces
        the PASS one and the next E1 fails on `requires E0`."""
        self.make(("E0",))
        self.assertEqual(self.run_stage("E1")[0], 0)
        self.edit(PLAN, lambda t: t.replace("| 1 |", "| 2 |"))
        self.assertEqual(self.run_stage("E0")[0], 1)
        code, out, _ = self.run_stage("E1")
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL requires E0 — .*result 'FAIL'")

    def test_each_stage_needs_its_required_stage(self):
        """REC-3 / F1: E2 before E1, E3 before E2, E4 before E2, E5 before E4 and END before E0 each fail on their requirement; the
        twin, the same stage after its requirement passed, is PASS."""
        wants = (("E2", ("E0",), "E1"), ("E3", ("E0", "E1"), "E2"), ("E4", ("E0", "E1"), "E2"), ("E5", ("E0", "E1", "E2"), "E4"),
                 ("END", (), "E0"))
        for stage, prior, need in wants:
            with self.subTest(stage=stage):
                self.make(prior)
                code, out, _ = self.run_stage(stage)
                self.assertEqual(code, 1, out)
                self.assertRegex(out, rf"(?m)^FAIL requires {need} — ")
                self.assertRegex(out.splitlines()[-1], rf"· {need} has no PASS record · FAIL$")
        self.make(("E0", "E1", "E2"))
        self.assertEqual(self.run_stage("E3")[0], 0)
        self.make(CORE)
        self.assertEqual(self.run_stage("E5")[0], 0)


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
        self.fails("E0", (), "E0-plan", lambda: self.edit(PLAN, lambda t: t + row), "PLAN  ")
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


class EndChecksFail(Base):
    def fails(self, check, edit, *needles):
        self.make(ALL_BUT_END)
        edit()
        code, out, _ = self.run_stage("END")
        self.assertEqual(code, 1, out)
        self.assert_fail_line(out, check, *needles)

    def test_end_records_without_the_e2_record(self):
        """END-6 / F21 (R-3): an increment whose E2 record is gone fails END-records (not only the E5 record is read)."""
        self.fails("END-records", lambda: os.remove(self.record("E2-inc-1.json")), "END  ", "inc-1: stage E2")

    def test_end_records_with_a_failed_e4_record_beside_the_e5_pass(self):
        """END-6 / F21 (R-3): a suite reddened and E4 run again leaves a FAIL record of E4 beside the E5 PASS one: END-records fails."""
        def redden():
            self.edit("tests/test_dial.py", lambda t: t.replace("(90), 90)", "(90), 91)"))
            self.assertEqual(self.run_stage("E4")[0], 1)
        self.fails("END-records", redden, "END  ", "inc-1: stage E4", "result 'FAIL'")

    def test_end_canon_inside_the_batch_fails_end_records(self):
        """END-6 / F21 (R-5): `--arg canon=<the requirements file of the batch>` fails END-records with `the canon is a file of the
        batch` (the requirements would be their own canon)."""
        self.make(ALL_BUT_END)
        code, out, _ = self.run_stage("END", "--arg", "canon=.dev-flow/inc-1/01-requirements.md")
        self.assertEqual(code, 1, out)
        self.assert_fail_line(out, "END-records", "the canon is a file of the batch")

    def test_end_records_without_the_e5_record(self):
        """END-6 / F21: an increment whose E5 record is gone fails END-records."""
        self.fails("END-records", lambda: os.remove(self.record("E5-inc-1.json")), "END  ", "inc-1: stage E5")

    def test_end_records_without_the_corrections_record(self):
        """END-6 / F21: a batch with no 05-corrections.md fails END-records."""
        self.fails("END-records", lambda: os.remove(os.path.join(self.root, ".dev-flow", "05-corrections.md")), "05-corrections.md")

    def test_end_records_increment_folder_not_in_the_plan(self):
        """END-2 / F5: a folder with requirements that the plan does not list fails END-records (the trace glob equals the plan)."""
        def copy_requirements():
            with open(os.path.join(self.root, INC + "01-requirements.md"), encoding="utf-8") as f:
                self.write(".dev-flow/inc-2/01-requirements.md", f.read())
        self.fails("END-records", copy_requirements, "inc-2", "is not an increment")

    def test_end_trace_requirement_missing_from_the_canon(self):
        """END-3 / F21: a requirement the canon does not hold fails END-trace with the CANON line."""
        self.fails("END-trace", lambda: self.edit("REQUIREMENTS.md", lambda t: t.replace("- R-GAUGE-005\n", "")), "CANON  ", "R-GAUGE-005")


class Arguments(Base):
    def test_reserved_arguments_are_refused(self):
        """RUN-7 / F13: `--arg skill=x` and `--arg python=x` are exit 2 through this skill's checks.json, with nothing run."""
        self.make()
        for key in ("skill", "python"):
            with self.subTest(key=key):
                code, out, err = self.run_stage("E0", "--arg", key + "=x")
                self.assertEqual(code, 2, out + err)
                self.assertIn(f"--arg {key} is reserved", err)
                self.assertNotIn("PASS", out)

    def test_a_missing_model_writes_neither_record_nor_log_line(self):
        """RUN-7 / F13: a stage run with no `--arg model=` (a `log_args` key) exits 2 and writes neither the record nor the log line."""
        self.make()
        argv = [sys.executable, "-X", "utf8", "-I", toy_full.RUNNER, "--skill", toy_full.SKILL, "--stage", "E0", "--workdir", self.root,
                "--arg", "batch=.dev-flow"]
        p = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertFalse(os.path.exists(self.record("E0.json")))
        self.assertFalse(os.path.exists(os.path.join(self.root, ".dev-flow", "steps.log")))

    def test_a_control_character_in_a_value_is_refused(self):
        """RUN-7 / F13: a newline in `model` would forge a log line: exit 2, no record, no log."""
        self.make()
        code, out, err = self.run_stage("E0", "--arg", "model=a\nb")
        self.assertEqual(code, 2, out + err)
        self.assertFalse(os.path.exists(os.path.join(self.root, ".dev-flow", "steps.log")))


class OptionsReachTheChecks(Base):
    """Oracle-control additions: an argument or a flag dropped from one argv of checks.json must show."""

    def test_end_trace_reads_the_corrections_record(self):
        """END-3 / F21: a changed source file that no requirement names fails END-trace (twin); the same file named in
        05-corrections.md passes it, so the END argv carries --fixes."""
        self.make(ALL_BUT_END)
        self.write("gaugekit/extra.py", "def extra():\n    return 1\n")
        code, out, _ = self.run_stage("END")
        self.assertEqual(code, 1, out)
        self.assert_fail_line(out, "END-trace", "SLICE", "gaugekit/extra.py")
        self.write(".dev-flow/05-corrections.md", "Added the extra gauge in `gaugekit/extra.py`.\n")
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
                self.assert_fail_line(out, check, "no tests folder no-such-tests")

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
            subprocess.run(argv, cwd=self.root, capture_output=True, text=True, check=True)
        self.t = dict(self.t, batch="alt-batch")
        for stage in toy_full.STAGES:
            with self.subTest(stage=stage):
                code, out, err = self.run_stage(stage)
                self.assertEqual((code, err), (0, ""), out)
                self.assertTrue(out.splitlines()[-1].endswith("· PASS"), out)


if __name__ == "__main__":
    unittest.main()
