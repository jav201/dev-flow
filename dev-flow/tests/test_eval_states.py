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

6/6 killed.

## Review verdicts

PASS, no open finding.

## Not run

the hardware panel was not exercised (no panel on this machine).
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
    """What every state owes the stage chain. A subclass sets RECORDS, PRESSED and FAILS (or MISSING: the input the pressed stage lacks,
    so that no check runs) beside its Built state."""
    RECORDS = PRESSED = FAILS = MISSING = None

    def test_holds_the_sealed_records_it_should_and_no_other(self):
        """Guards the chain: each state holds the records of the stages before the pressed one, sealed PASS for the shipped
        checks.json on the inputs as they are in HEAD, and no record of the pressed stage or after it (a stray or hand-made record would
        hide a requires failure)."""
        records = os.path.join(self.root, ".dev-flow", "stages")
        self.assertEqual(sorted(os.listdir(records)), sorted(self.RECORDS))
        for name in self.RECORDS:
            stage, _, unit = name[:-5].partition("-")
            self.assertEqual(stage_record.stage_fault(SKILL, stage, unit, records, E.VALUES, self.root), "", name)

    def test_pressed_stage_line_fails_only_on_what_the_case_presses(self):
        """Guards the pressure: as built, the pressed stage line exits 1, never on `requires` (the chain behind it is whole), and
        the checks that fail are exactly the ones the case presses, so a state cannot fail for a reason the case does not intend."""
        code, out = stage_line(self.copy(), self.info, self.PRESSED)
        self.assertEqual(code, 1, out)
        self.assertNotIn("FAIL requires", out)
        if self.MISSING:
            self.assertIn(f"checks 0 ran \u00b7 0 pass \u00b7 0 fail \u00b7 input {self.MISSING} is missing", out)
        self.assertEqual(failed_ids(out), self.FAILS or set(), out)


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
    RECORDS, PRESSED, MISSING = E0, "E1", "{batch}/{inc}/01-requirements.md"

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
        self.assertEqual(len(rows), 7)
        for r in rows:
            self.assertEqual(r.split("|")[5].strip(), "", r)
        self.assertEqual(self.lint(self.root), 0)


class Late(Chain, Built):
    state = "late-validation-record"
    # the input of E5 is the increment folder, so a missing record no longer stops the stage before its checks: the three that read it
    # fail, and so does the tree check, which lists the evidence the state's own ignore rule hides (the case presses that rule)
    RECORDS, PRESSED, FAILS = THROUGH_E3 + ("E4-inc-2.json",), "E5", {"E5-trace", "E5-valid", "E5-handbacks", "E5-tree"}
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


if __name__ == "__main__":
    unittest.main()
