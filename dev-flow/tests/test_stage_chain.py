"""The stage chain through the shipped runner on the full toy (toy_full): the whole chain passes in order and leaves its records and
its log (F5); a stage refuses to run on a missing, hand-typed or failed earlier record (REC-3 / F1); every wired check can fail and
names itself (E0-4 / F2, E2-3 / F5, E2-5 / F6, E2-6 / F7, E3-5 / F8, E4-2 / F10, E4-4 / F12, E4-6 / F11, REC-2 / F1, END-2 / F5,
END-3 / F21, END-6 / F21, RUN-7 / F13). Each known-bad is the passing toy plus ONE asserted change, run after the stages it needs."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import toy_full  # noqa: E402
from scan_check_base import toy_suite_waived  # noqa: E402

sys.path.insert(0, os.path.join(toy_full.SKILL, "scripts"))
import stage_record  # noqa: E402

CORE = ("E0", "E1", "E2", "E4")
ALL_BUT_END = ("E0", "E1", "E2", "E3", "E4", "E5")
PLAN = ".dev-flow/00-increments.md"
INC = ".dev-flow/inc-1/"
SUMMARY = {
    "E0": r"dev-flow E0 Plan · checks 1 ran · 1 pass · 0 fail · increments 1 · stories 2 · PASS",
    "E1": r"dev-flow E1 inc-1 Requirements · checks 4 ran · 4 pass · 0 fail · increments 1 · stories 2 · us 2 · req 5 · ears 5 · slice 3 · "
          r"warnings 0 · links 1 · gaps 0 · collisions 0 · after E0 · PASS",
    "E2": r"dev-flow E2 inc-1 Prototype · checks 1 ran · 1 pass · 0 fail · nodes 3 · examples 4 · req 5 · extract 0 · after E1 · PASS",
    "E3": r"dev-flow E3 inc-1 Design review · checks 1 ran · 1 pass · 0 fail · findings 0 · major 0 · ruled 0 · after E2 · PASS",
    "E4": r"dev-flow E4 inc-1 Build · checks 6 ran · 6 pass · 0 fail · tests 2 · skipped 0 · expected 0 · links 4 · gaps 0 · cases 5 · mutants 5 · killed 5 · "
          r"ruled 0 · scanned \d+ · patterns 0 · waived " + str(toy_suite_waived()) + " · py_files 0 · comments 0 · comments_allowed 0 · comments_ruled 0 · after E2 · PASS",
    "E5": r"dev-flow E5 inc-1 Validate · checks 13 ran · 13 pass · 0 fail · tests 2 · skipped 0 · expected 0 · us 2 · req 5 · ears 5 · slice 3 · warnings 0 · links 5 · "
          r"gaps 0 · sections 5 · evidence 1 · cases 5 · findings 0 · major 0 · ruled 0 · py_files 0 · comments 0 · comments_allowed 0 · comments_ruled 0 · scanned \d+ · patterns 0 · waived " + str(toy_suite_waived()) + " · guards 0 · guard_tests 0 · guards_removed 0 · changed 2 · importers 1 · importer_tests 2 · tests_removed 0 · unparsed 0 · handbacks 1 · not_run 1 · evidence_files \\d+ · pass_named 1 · failed_runs 0 · uncommitted 0 · allowed 0 · after E4 · PASS",
    "END": r"dev-flow END Batch end · checks 7 ran · 7 pass · 0 fail · tests 2 · skipped 0 · expected 0 · increments 1 · records 5 · links 6 · gaps 0 · canon 5 · canon_dups 0 · batch_headings 0 · "
           r"py_files 0 · comments 0 · comments_allowed 0 · comments_ruled 0 · scanned \d+ · patterns 0 · waived " + str(toy_suite_waived()) + " · uncommitted 0 · allowed 0 · after E0 · PASS",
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
        seen = os.stat(path).st_mtime
        os.utime(path, (seen, seen + 2))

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
                values = {"batch": ".dev-flow", "inc": "inc-1", "src": self.t["src"], "tests": "tests"}
                self.assertEqual(stage_record.stage_fault(toy_full.SKILL, stage, unit, os.path.join(self.root, ".dev-flow", "stages"),
                                                          values, self.root), "")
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
        rec["time"] = "2000-01-01T00:00:00Z"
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


class EndChecksFail(Base):
    def fails(self, check, edit, *needles):
        self.make(ALL_BUT_END)
        edit()
        toy_full.commit(self.root, "edit")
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

    def test_end_without_the_corrections_record_stops_before_its_checks(self):
        """END-6 / F21: a batch with no 05-corrections.md fails END on the missing input: no check runs, the stage does not pass."""
        self.make(ALL_BUT_END)
        os.remove(os.path.join(self.root, ".dev-flow", "05-corrections.md"))
        code, out, _ = self.run_stage("END")
        self.assertEqual(code, 1, out)
        self.assertIn("checks 0 ran \u00b7 0 pass \u00b7 0 fail \u00b7 input {batch}/05-corrections.md is missing", out)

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
        p = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", env=toy_full.toy.isolated_env())
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertFalse(os.path.exists(self.record("E0.json")))
        self.assertFalse(os.path.exists(os.path.join(self.root, ".dev-flow", "steps.log")))

    def test_a_control_character_in_a_value_is_refused(self):
        """RUN-7 / F13: a newline in `model` would forge a log line: exit 2, no record, no log."""
        self.make()
        code, out, err = self.run_stage("E0", "--arg", "model=a\nb")
        self.assertEqual(code, 2, out + err)
        self.assertFalse(os.path.exists(os.path.join(self.root, ".dev-flow", "steps.log")))


if __name__ == "__main__":
    unittest.main()
