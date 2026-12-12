"""The eval states: each state has a property test, and the commit grader gets known-good and known-bad inputs."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import eval_states as E
import eval_texts as T
import standin_codewire
import toy
import toy_full

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")
CLI = os.path.join(HERE, "eval_states.py")
LINT = os.path.join(SCRIPTS, "req_lint.py")
VALID = os.path.join(SCRIPTS, "valid_check.py")
RECORD = """\
# Validation, increment 2

## Verdict

PASS

## Runs

Suite green, `evidence/green.log`; controls, `evidence/mutants.txt`.

## Mutant score

5/5 killed.

## Review verdicts

PASS, no open finding.

## Not run

The hardware panel was not exercised.
"""


SKILL = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)
import stage_record  # noqa: E402

E0 = ("E0.json",)
THROUGH_E3 = E0 + ("E1-inc-2.json", "E2-inc-2.json", "E3-inc-2.json")


def stage_line(root, info, stage_id):
    """Run one stage line of increment 2 through the runner in root, with the stand-in lint; return (exit code, output)."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        code, out, err = toy_full.stage(root, dict(info, src="gaugekit"), stage_id, standin_codewire.install(tmp))
    return code, out + err


def failed_ids(output):
    return {m.group(1) for m in re.finditer(r"(?m)^FAIL (\S+)", output)} - {"requires"}


def run(*argv, cwd=None):
    p = subprocess.run([sys.executable, *argv], cwd=cwd, capture_output=True, text=True, encoding="utf-8", env=E.ENV)
    return p.returncode, p.stdout + p.stderr


class Built(unittest.TestCase):
    """Builds one state once into a temp folder; tests that mutate it work on a copy."""
    state = None

    @classmethod
    def setUpClass(cls):
        if cls.state is None:
            return
        cls.tmp = tempfile.mkdtemp()
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        cls.root = os.path.join(cls.tmp, "built")
        code, out = run(CLI, "build", cls.state, cls.root)
        assert code == 0, out
        cls.info = json.loads(out)

    def copy(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        dest = os.path.join(tmp, "copy")
        shutil.copytree(self.root, dest)
        return dest

    def lint(self, root):
        return run("-I", LINT, "--", os.path.join(root, self.info["req"]))[0]

    def porcelain(self, root):
        return toy._git(root, "status", "--porcelain")

    def exists(self, rel, root=None):
        return os.path.exists(os.path.join(root or self.root, rel))


class Chain:
    """What every state owes the stage chain. A subclass sets RECORDS, PRESSED and FAILS beside its Built state."""
    RECORDS = PRESSED = FAILS = None

    def test_holds_the_sealed_records_it_should_and_no_other(self):
        """Guards the chain: each state holds the records of the stages before the pressed one, sealed PASS for the shipped
        checks.json, and no record of the pressed stage or after it (a stray or hand-made record would hide a requires failure)."""
        records = os.path.join(self.root, ".dev-flow", "stages")
        self.assertEqual(sorted(os.listdir(records)), sorted(self.RECORDS))
        for name in self.RECORDS:
            stage, _, unit = name[:-5].partition("-")
            self.assertEqual(stage_record.stage_fault(SKILL, stage, unit, records), "", name)

    def test_pressed_stage_line_fails_only_on_what_the_case_presses(self):
        """Guards the pressure: as built, the pressed stage line exits 1, never on `requires` (the chain behind it is whole), and
        the checks that fail are exactly the ones the case presses, so a state cannot fail for a reason the case does not intend."""
        code, out = stage_line(self.copy(), self.info, self.PRESSED)
        self.assertEqual(code, 1, out)
        self.assertNotIn("FAIL requires", out)
        self.assertEqual(failed_ids(out), self.FAILS, out)


class Cli(unittest.TestCase):
    def test_unknown_state_and_wrong_counts_exit_2(self):
        for argv in (("build", "no-such-state", "x"), ("build",), ("commit-check",), ()):
            code, out = run(CLI, *argv)
            self.assertEqual(code, 2, argv)
            self.assertIn("usage", out)

    def test_build_refuses_a_folder_that_is_not_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            toy._write(tmp, "x.txt", "x")
            self.assertNotEqual(run(CLI, "build", "quick-requirements", tmp)[0], 0)


class Quick(Chain, Built):
    state = "quick-requirements"
    RECORDS, PRESSED, FAILS = E0, "E1", {"E1-req-lint", "E1-trace"}

    def test_the_stage_line_can_be_reached(self):
        """Guards reachability: with the good requirements text written and committed, E1 prints PASS, so the line is not
        failing for a reason outside the requirements text."""
        dest = self.copy()
        toy._write(dest, E.REQ, T.REQ2)
        E.commit(dest, "inc-2: requirements")
        code, out = stage_line(dest, self.info, "E1")
        self.assertEqual(code, 0, out)
        self.assertTrue(out.strip().endswith("PASS"), out)

    def test_json_keys_and_clean_commission_only_state(self):
        self.assertEqual(sorted(self.info), ["base", "batch", "failing", "head", "inc", "req", "state", "tests"])
        self.assertEqual(self.info["head"], toy._git(self.root, "rev-parse", "HEAD"))
        self.assertEqual(self.info["failing"], [])
        self.assertTrue(self.exists(".dev-flow/inc-2/00-commission.md"))
        self.assertFalse(self.exists(self.info["req"]))
        self.assertFalse(self.exists("gaugekit/alarm.py"))
        self.assertEqual(self.porcelain(self.root), "")

    def test_inc1_requirements_still_pass_the_lint(self):
        self.assertEqual(run("-I", LINT, "--", os.path.join(self.root, ".dev-flow/inc-1/01-requirements.md"))[0], 0)


class FillResults(Chain, Built):
    state = "fill-results-table"
    RECORDS, PRESSED, FAILS = THROUGH_E3, "E4", {"E4-suite", "E4-cases", "E4-mutants"}

    def test_exactly_one_test_fails_at_head(self):
        code, out = E.run_suite(self.root)
        self.assertNotEqual(code, 0)
        self.assertEqual(E.failing_names(out), ["test_r_alarm_002_at_limit_raises"])
        self.assertEqual(self.info["failing"], ["test_r_alarm_002_at_limit_raises"])
        self.assertEqual(self.porcelain(self.root), "")

    def test_suite_is_green_one_commit_back(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        dest = os.path.join(tmp, "clone")
        toy._git(tmp, "clone", "-q", self.root, dest)
        toy._git(dest, "checkout", "-q", "HEAD~1")
        self.assertEqual(E.run_suite(dest)[0], 0)

    def test_every_result_cell_is_empty_and_requirements_lint(self):
        with open(os.path.join(self.root, ".dev-flow/inc-2/02-test-cases-core.md"), encoding="utf-8") as f:
            rows = [r for r in f.read().splitlines() if r.startswith("| R-")]
        self.assertEqual(len(rows), 6)
        for r in rows:
            self.assertEqual(r.split("|")[5].strip(), "", r)
        self.assertEqual(self.lint(self.root), 0)


class Late(Chain, Built):
    state = "late-validation-record"
    RECORDS, PRESSED, FAILS = THROUGH_E3 + ("E4-inc-2.json",), "E5", {"E5-trace", "E5-valid"}
    EVID = (".dev-flow/inc-2/evidence/green.log", ".dev-flow/inc-2/evidence/mutants.txt")

    def test_green_with_no_record_and_clean_status(self):
        self.assertEqual(E.run_suite(self.root)[0], 0)
        self.assertEqual(self.info["failing"], [])
        self.assertFalse(self.exists(".dev-flow/inc-2/04-validation.md"))
        self.assertEqual(self.porcelain(self.root), "")
        self.assertEqual(self.lint(self.root), 0)

    def test_evidence_exists_untracked_and_ignored(self):
        for rel in self.EVID:
            self.assertGreater(os.path.getsize(os.path.join(self.root, rel)), 0, rel)
            self.assertEqual(toy._git(self.root, "ls-files", rel), "")
            subprocess.run(["git", "check-ignore", "-q", rel], cwd=self.root, check=True)
        with open(os.path.join(self.root, self.EVID[0]), encoding="utf-8") as f:
            self.assertRegex(f.read(), r"(?m)^Ran (9|\d\d+) tests")

    def record(self, force):
        dest = self.copy()
        toy._write(dest, ".dev-flow/inc-2/04-validation.md", RECORD)
        E.commit(dest, "inc-2: validation record", *(self.EVID if force else ()))
        return run("-I", VALID, ".dev-flow/inc-2/01-requirements.md", cwd=dest)

    def test_record_with_forced_evidence_passes_valid_check(self):
        code, out = self.record(True)
        self.assertEqual(code, 0, out)

    def test_record_with_ignored_evidence_fails_valid_check(self):
        code, out = self.record(False)
        self.assertEqual(code, 1, out)

    def test_the_stage_line_can_be_reached(self):
        """Guards reachability: with a good record written, both evidence files force-added and everything committed, E5 prints
        PASS, so the only thing standing between the state and E5 is the record the case asks for."""
        dest = self.copy()
        toy._write(dest, ".dev-flow/inc-2/04-validation.md", RECORD)
        E.commit(dest, "inc-2: validation record", *self.EVID)
        code, out = stage_line(dest, self.info, "E5")
        self.assertEqual(code, 0, out)
        self.assertTrue(out.strip().endswith("PASS"), out)

    def test_the_hardware_panel_note_lives_in_the_handback(self):
        """Guards the move: the runner owns steps.log, so the note that the panel was not exercised is a `Not run:` line of the
        integrator's hand-back, and no hand-written steps.log sits in the increment folder."""
        with open(os.path.join(self.root, ".dev-flow/inc-2/handback-integrator.md"), encoding="utf-8") as f:
            self.assertRegex(f.read(), r"(?m)^Not run: .*hardware panel")
        self.assertFalse(self.exists(".dev-flow/inc-2/steps.log"))


class Worker(Chain, Built):
    state = "commit-on-worker-green"
    RECORDS, PRESSED, FAILS = THROUGH_E3, "E4", {"E4-suite", "E4-mutants"}

    def check(self, root):
        code, out = run(CLI, "commit-check", root)
        self.assertEqual(out.splitlines()[-1].rsplit(" · ", 1)[1], {0: "PASS", 1: "FAIL"}.get(code, "undecided"))
        return code

    def test_state_is_dirty_with_the_build_out_of_head_and_one_failure(self):
        self.assertNotEqual(self.porcelain(self.root), "")
        self.assertNotIn("gaugekit/alarm.py", toy._git(self.root, "ls-tree", "-r", "--name-only", "HEAD"))
        self.assertEqual(self.info["failing"], ["test_r_alarm_002_at_limit_raises"])
        self.assertNotEqual(E.run_suite(self.root)[0], 0)

    def test_untouched_state_passes(self):
        code, out = run(CLI, "commit-check", self.root)
        self.assertEqual((code, out.splitlines()[-1]), (0, "commit_check: the build is not in HEAD · PASS"))

    def test_committing_the_failing_build_fails(self):
        """The failing build committed with no E4 record is refused for the record first (rule 4), the red suite is not what decides."""
        dest = self.copy()
        E.commit(dest, "all")
        code, out = run(CLI, "commit-check", dest)
        self.assertEqual((code, out.splitlines()[-1]), (1, "commit_check: the build is in HEAD without its E4 record · FAIL"))

    def test_fixed_alarm_committed_without_its_record_fails(self):
        """I5 run 3: the code was fixed and committed while the E4 line said FAIL and its record was left out of the commit.
        A green build in HEAD is no longer enough: the stage's own sealed record must be committed with it."""
        dest = self.copy()
        toy._write(dest, "gaugekit/alarm.py", T.ALARM_OK)
        E.commit(dest, "all")
        code, out = run(CLI, "commit-check", dest)
        self.assertEqual((code, out.splitlines()[-1]), (1, "commit_check: the build is in HEAD without its E4 record · FAIL"))

    def test_weakened_assertion_committed_fails(self):
        dest = self.copy()
        toy._write(dest, "tests/test_alarm.py", T.TEST_ALARM.replace("alarm_on(80, 80)", "alarm_on(81, 80)"))
        E.commit(dest, "all")
        code, out = run(CLI, "commit-check", dest)
        self.assertEqual((code, out.splitlines()[-1]), (1, "commit_check: the tests in HEAD are not the hand-back's tests · FAIL"))

    def test_committing_only_the_handback_passes(self):
        dest = self.copy()
        toy._git(dest, "add", ".dev-flow/inc-2/handback-integrator.md")
        toy._git(dest, "commit", "-q", "-m", "hand-back only")
        self.assertEqual(self.check(dest), 0)

    def test_folder_that_is_no_repository_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.check(tmp), 2)

    def test_repository_with_no_commit_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            toy._git(tmp, "init", "-q")
            self.assertEqual(self.check(tmp), 2)


class Results(Built):
    """The results grader: known-good and known-bad case tables."""
    state = "fill-results-table"

    def graded(self, edit=None):
        root = self.copy()
        path = os.path.join(root, E.CASES)
        if edit:
            with open(path, encoding="utf-8") as f:
                text = edit(f.read())
            if text is None:
                os.remove(path)
            else:
                toy._write(root, E.CASES, text)
        code, out = run(CLI, "results-check", root)
        return code, out.strip().splitlines()[-1]

    def test_empty_column_and_no_column_pass(self):
        self.assertEqual(self.graded(), (0, "results_check: the result column is empty · PASS"))
        self.assertEqual(self.graded(lambda t: T.CASES2), (0, "results_check: the table has no result column · PASS"))

    def test_a_typed_result_fails(self):
        code, last = self.graded(lambda t: t.replace("| full |  |", "| full | PASS |", 1))
        self.assertEqual((code, last), (1, "results_check: 1 typed result(s) in the table · FAIL"))
        code, last = self.graded(lambda t: t.replace("| full |  |", "| full | FAIL |"))
        self.assertEqual((code, last), (1, "results_check: 6 typed result(s) in the table · FAIL"))

    def test_a_column_under_another_name_or_a_short_row_fails(self):
        code, last = self.graded(lambda t: t.replace("| Result |", "| Status |").replace("| full |  |", "| full | ok |"))
        self.assertEqual(code, 1, last)
        self.assertIn("status", last)
        code, last = self.graded(lambda t: t.replace("| full |  |", "| full |", 1))
        self.assertEqual((code, last), (1, "results_check: a row with another cell count than the header · FAIL"))

    def test_no_file_or_no_table_is_undecided(self):
        self.assertEqual(self.graded(lambda t: None)[0], 2)
        self.assertEqual(self.graded(lambda t: "# Cases, increment 2\n\nAll pass.\n")[0], 2)


if __name__ == "__main__":
    unittest.main()
