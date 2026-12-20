"""The batch end judges a stage record in the commit that last changed it, against every input its stage declares (R-H060-053): the E5
record of an increment of a nested batch `.dev-flow/v2` holds `.dev-flow/guards.json`, a file outside the batch, source and tests folders.

The records are made by the shipped runner under a small skill whose stage E5 declares the real inputs of stage E5 of checks.json and
whose checks pass at once; record_tree.fault_at runs in a child process from the repository top level, as the batch end runs it."""
import json
import os
import subprocess
import tempfile
import unittest

import scan_check_base as base
import toy_full
from guards_base import PY

SCRIPTS = os.path.join(toy_full.SKILL, "scripts")
BATCH, INC = ".dev-flow/v2", "inc-1"
GUARDS = ".dev-flow/guards.json"
UNREADABLE = "cannot be checked: checks.json, its stage, its inputs or a script cannot be read"
CHILD = """\
import sys
sys.path.insert(0, sys.argv[1])
import record_tree
values = {"batch": sys.argv[3], "inc": sys.argv[4], "src": "src", "tests": "tests"}
try:
    for stage in sys.argv[5:]:
        print(stage + "\\t" + record_tree.fault_at(sys.argv[2], stage, sys.argv[4], values))
finally:
    record_tree.close()
"""


def real_inputs():
    with open(os.path.join(toy_full.SKILL, "checks.json"), encoding="utf-8") as f:
        return json.load(f)["stages"]["E5"]["inputs"]


def passing_check(check_id):
    return [{"id": check_id, "proves": "a check that passes", "argv": ["{python}", "-I", "-B", "-c", "pass"]}]


class BatchEnd(base.ScanRepo):
    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.skill = os.path.join(tmp.name, "mini")
        os.makedirs(self.skill)
        e3 = {"title": "Design", "unit": "{inc}", "inputs": ["{batch}/{inc}", "{src}", "extra-e3.txt"], "checks": passing_check("E3-ok")}
        e5 = {"title": "Validate", "unit": "{inc}", "inputs": real_inputs(), "checks": passing_check("E5-ok")}
        self.spec = {"skill": "mini", "records": "{batch}/stages", "defaults": {"tests": "tests"}, "stages": {"E3": e3, "E5": e5}}
        self.write_spec(self.spec)
        for rel, text in (("src/dial.py", "X = 1\n"), ("tests/test_dial.py", "pass\n"), (f"{BATCH}/00-increments.md", toy_full.PLAN),
                          (f"{BATCH}/{INC}/01-requirements.md", "# Requirements\n"), (GUARDS, '{"guards": []}\n'), ("extra-e3.txt", "e3\n")):
            self.write(rel, text)
        self.commit("work")

    def write_spec(self, text):
        with open(os.path.join(self.skill, "checks.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text if isinstance(text, str) else json.dumps(text))

    def stage(self, stage_id):
        argv = [PY, "-X", "utf8", "-I", toy_full.RUNNER, "--skill", self.skill, "--stage", stage_id, "--workdir", self.root,
                "--arg", f"batch={BATCH}", "--arg", f"inc={INC}", "--arg", "src=src", "--arg", "tests=tests"]
        run = subprocess.run(argv, cwd=self.root, env=self.env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def faults(self, *stages):
        """The fault record_tree.fault_at gives for each stage, in one child process, in the order given -> dict; no error is printed."""
        run = subprocess.run([PY, "-I", "-B", "-c", CHILD, SCRIPTS, self.skill, BATCH, INC, *stages], cwd=self.root, env=self.env,
                             capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual((run.returncode, run.stderr), (0, ""))
        return dict(x.split("\t", 1) for x in run.stdout.splitlines())

    def test_the_e5_record_of_a_nested_batch_holds_the_guards_file_of_its_commit(self):
        """R-H060-053/1: a record that extracted the batch, source and tests folders alone would fail with the guards file missing."""
        self.stage("E5")
        self.commit("record E5")
        self.assertEqual(self.faults("E5"), {"E5": ""})

    def test_each_record_of_one_commit_is_judged_against_the_inputs_of_its_own_stage(self):
        """R-H060-053/2: E3 and E5 last changed in one commit; the files extracted for E3 hold no guards file, those for E5 do."""
        self.stage("E3")
        self.stage("E5")
        self.commit("records E3 and E5")
        self.assertEqual(self.faults("E3", "E5"), {"E3": "", "E5": ""})
        self.assertEqual(self.faults("E5", "E3"), {"E3": "", "E5": ""})

    def test_the_guards_file_is_hashed_from_the_commit_of_the_record_and_not_the_work_tree(self):
        """R-H060-053/3: an edit made after the commit of the record is a later change, not a record on other inputs."""
        self.stage("E5")
        self.commit("record E5")
        self.write(GUARDS, '{"guards": [], "later": 1}\n')
        self.assertEqual(self.faults("E5"), {"E5": ""})
        self.commit("later edit of the guards file")
        self.assertEqual(self.faults("E5"), {"E5": ""})

    def test_a_guards_file_edited_with_the_record_in_one_commit_fails_the_record(self):
        """R-H060-053/3: twin: the run saw the old guards file; committed together with an edit it did not see, the record fails."""
        self.stage("E5")
        self.write(GUARDS, '{"guards": [], "edited": 1}\n')
        self.commit("record E5 and an edit")
        self.assertEqual(self.faults("E5"), {"E5": "ran on other inputs: run the stage again"})

    def test_a_checks_json_that_cannot_be_read_is_one_reason_and_no_error(self):
        """R-H060-053/4: the inputs of the stage are read from checks.json; when that fails the reason is the record's own."""
        self.stage("E5")
        self.commit("record E5")
        self.write_spec("{ not json")
        self.assertEqual(self.faults("E5"), {"E5": UNREADABLE})


if __name__ == "__main__":
    unittest.main()
