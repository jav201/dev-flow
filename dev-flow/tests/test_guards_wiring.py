"""Stage E5 of checks.json runs the three new checks after the scan (R-H060-044) and hashes the guards file and the increment folder
among its inputs (R-H060-045). The entries are read from the file; the stage runs through the shipped runner in a throwaway repository
whose batch is nested, so the guards file is no file of the batch."""
import json
import os
import subprocess
import tempfile
import unittest

import kept_check_base as kept
import toy_full
from guards_base import BATCH, DOT, GUARDS, GuardsRepo, INC, INC_DIR, PY

SKILL = toy_full.SKILL
NEW = ["E5-guards", "E5-tests", "E5-handbacks"]
LATER = ["E5-evidence", "E5-tree"]  # the checks of h3 that follow the three
HEAD = ["{python}", "-I", "-B"]
RECORD = f"{BATCH}/stages/E5-{INC}.json"
HANDBACK = f"{INC_DIR}/handback-implementer.md"


def load():
    with open(os.path.join(SKILL, "checks.json"), encoding="utf-8") as f:
        return json.load(f)


def stage(name="E5"):
    return load()["stages"][name]


def entry(check_id):
    found = [c for c in stage()["checks"] if c["id"] == check_id]
    assert len(found) == 1, f"{check_id} is declared {len(found)} times in stage E5"
    return found[0]


class Entries(unittest.TestCase):
    def test_e5_guards_is_a_check_of_stage_e5_after_the_scan(self):
        """R-H060-044/1: without E5-guards a broken law guard never fails the stage."""
        ids = [c["id"] for c in stage()["checks"]]
        self.assertEqual(ids[-7:], ["E5-scan", "E5-red-base"] + NEW + LATER)
        self.assertEqual(entry("E5-guards")["argv"],
                         HEAD + ["{skill}/scripts/guards_check.py", "--batch", "{batch}", "--inc", "{inc}"])

    def test_e5_tests_is_a_check_of_stage_e5_with_the_source_and_tests_folders(self):
        """R-H060-044/2, R-H060-044/5: the tests check judges the folders it is given, so it is given `--src` and `--tests`."""
        self.assertEqual(entry("E5-tests")["argv"], HEAD + ["{skill}/scripts/tests_check.py", "--batch", "{batch}", "--inc", "{inc}",
                                                           "--src", "{src}", "--tests", "{tests}"])

    def test_e5_handbacks_is_a_check_of_stage_e5(self):
        """R-H060-044/3: without E5-handbacks a Not run item of a worker never has to reach the record."""
        self.assertEqual(entry("E5-handbacks")["argv"],
                         HEAD + ["{skill}/scripts/handback_check.py", "--batch", "{batch}", "--inc", "{inc}"])

    def test_each_new_check_runs_isolated_without_bytecode_and_its_script_exists(self):
        """R-H060-044/4: without -I a check reads the interpreter's user folder, without -B it writes bytecode into the skill."""
        for check_id in NEW:
            with self.subTest(check=check_id):
                argv = entry(check_id)["argv"]
                self.assertEqual(argv[:3], HEAD)
                self.assertTrue(os.path.isfile(os.path.join(SKILL, "scripts", os.path.basename(argv[3]))), argv[3])
                self.assertTrue(entry(check_id)["proves"].strip())

    def test_stage_e5_hashes_the_guards_file_and_the_increment_folder_and_no_file_inside_it(self):
        """R-H060-045: the inputs of the stage name the guards file from the top level and the folder, which binds each hand-back."""
        inputs = stage()["inputs"]
        self.assertIn(".dev-flow/guards.json", inputs)
        self.assertIn("{batch}/{inc}", inputs)
        self.assertEqual([x for x in inputs if x.startswith("{batch}/{inc}/")], [])


class Stage(GuardsRepo):
    """Stage E5 through the shipped runner in the throwaway repository."""

    def full(self):
        """The state in which the three new checks pass: empty guards file, suite.json with file_argv, a committed hand-back whose
        Not run line the committed validation record carries."""
        self.ready()
        self.write(f"{INC_DIR}/suite.json", kept.suite_text())
        self.write(HANDBACK, kept.handback_text("implementer", kept.VALID_NOT_RUN))
        self.write(f"{INC_DIR}/04-validation.md", kept.valid_text())
        self.commit("full")

    def run_stage(self, skill=SKILL):
        argv = [PY, "-X", "utf8", "-I", toy_full.RUNNER, "--skill", skill, "--stage", "E5", "--workdir", self.root,
                "--arg", f"batch={BATCH}", "--arg", f"inc={INC}", "--arg", "model=toy-model", "--arg", "src=src", "--arg", "tests=tests"]
        run = subprocess.run(argv, cwd=self.root, env=self.env, capture_output=True, text=True, encoding="utf-8", timeout=600)
        return run.returncode, run.stdout + run.stderr

    def record(self):
        with open(os.path.join(self.root, RECORD), encoding="utf-8") as f:
            return json.load(f)

    def test_the_runner_runs_the_twelve_checks_and_the_three_new_ones_pass(self):
        """R-H060-044: run through the runner, each new check gets its arguments (a usage error would exit 2 and fail it), they run in
        the order of checks.json after the scan, and the summary names the keys of their COUNTS."""
        self.full()
        _, out = self.run_stage()
        ran = self.record()["results"]
        self.assertEqual([r["id"] for r in ran], [c["id"] for c in stage()["checks"]])
        self.assertEqual([r["id"] for r in ran][-7:], ["E5-scan", "E5-red-base"] + NEW + LATER)
        for result in ran[-5:-2]:
            self.assertEqual((result["exit"], result["passed"]), (0, True), (result, out))
        self.assertIn("checks 14 ran", out)
        for key in ("guards", "guard_tests", "guards_removed", "changed", "importers", "importer_tests", "tests_removed", "handbacks",
                    "not_run"):
            self.assertIn(f" {DOT} {key} ", out)

    def test_a_missing_guards_file_fails_the_stage_before_any_check(self):
        """R-H060-045/1: the guards file is an input of the stage, so a repository with none fails with no check run."""
        self.full()
        os.remove(os.path.join(self.root, GUARDS))
        code, out = self.run_stage()
        self.assertEqual(code, 1)
        self.assertIn("input .dev-flow/guards.json is missing", out)
        self.assertIn("checks 0 ran", out)

    def test_the_guards_file_is_an_input_from_the_top_level_and_not_from_the_batch(self):
        """R-H060-045/3: with the guards file at the top and nothing of that name under the batch, no input is missing."""
        self.full()
        self.assertFalse(os.path.exists(os.path.join(self.root, BATCH, "guards.json")))
        _, out = self.run_stage()
        self.assertNotIn(f" {DOT} input ", out)
        self.assertIn("checks 14 ran", out)

    def mini_skill(self, check_argv):
        """A skill folder whose stage E5 declares the real inputs of stage E5 and one check; -> its path."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = os.path.join(tmp.name, "mini")
        os.makedirs(os.path.join(folder, "scripts"))
        with open(os.path.join(folder, "scripts", "rewrite.py"), "w", encoding="utf-8", newline="\n") as f:
            f.write("import sys\nopen(sys.argv[1], 'a', encoding='utf-8').write('One more line.\\n')\n")
        spec = load()
        spec["stages"] = {"E5": {"title": "Validate", "unit": "{inc}", "inputs": stage()["inputs"],
                                 "checks": [{"id": "E5-mini", "proves": "a check that runs", "argv": check_argv}]}}
        with open(os.path.join(folder, "checks.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(spec, f)
        return folder

    def test_a_hand_back_changed_during_the_run_fails_the_stage(self):
        """R-H060-045/2: the increment folder is hashed before and after the checks, so a hand-back a check rewrites is seen."""
        self.full()
        skill = self.mini_skill(HEAD + ["{skill}/scripts/rewrite.py", "{batch}/{inc}/handback-implementer.md"])
        code, out = self.run_stage(skill)
        self.assertEqual(code, 1)
        self.assertIn("inputs changed during the run", out)

    def test_the_inputs_hold_when_no_hand_back_is_changed(self):
        """R-H060-045/2: twin: a check that changes nothing leaves the stage with no note about the inputs and passing."""
        self.full()
        skill = self.mini_skill(HEAD + ["-c", "pass"])
        code, out = self.run_stage(skill)
        self.assertEqual(code, 0, out)
        self.assertNotIn("inputs changed", out)
        self.assertNotIn(f" {DOT} input ", out)


if __name__ == "__main__":
    unittest.main()
