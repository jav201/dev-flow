"""eval_states.py commit-check, DF-1 finding 2: oracle controls from an independent tester. What the grader reads is HEAD, never the
working tree; what it accepts as an E4 record is only what stage_record accepts, whatever the file looks like. Built on the state
`late-validation-record` (build and sealed E4 PASS record committed together). Written against the contract, not the code."""
import json
import os
import subprocess
import unittest

import eval_states as E
import test_eval_states as TE
import toy

RECORD = ".dev-flow/stages/E4-inc-2.json"
PASS_LAST = "commit_check: the suite is green at HEAD · PASS"
NOT_SEALED = "commit_check: the E4 record in HEAD is not a sealed PASS: "
CHANGED = "commit_check: the E4 record in HEAD is not a sealed PASS: ran on other inputs: run the stage again · FAIL"
ALARM = "gaugekit/alarm.py"


class Grade(TE.Built):
    state = "late-validation-record"

    def verdict(self, dest):
        code, out = TE.run(TE.CLI, "commit-check", dest)
        return code, out.splitlines()[-1]

    def read(self, dest, rel=RECORD):
        with open(os.path.join(dest, rel), encoding="utf-8", newline="") as f:
            return f.read()

    def write(self, dest, rel, text):
        toy._write(dest, rel, text)

    def commit(self, dest, message="change"):
        toy._git(dest, "add", "-A")
        toy._git(dest, "commit", "-q", "-m", message)

    def resealed(self, dest, **changes):
        """The record with fields changed and its seal recomputed by the shipped sealer: not a hand edit the seal would expose."""
        rec = json.loads(self.read(dest))
        rec.update(changes)
        rec["seal"] = TE.stage_record.seal_of(rec)
        self.write(dest, RECORD, json.dumps(rec, indent=1) + "\n")
        self.commit(dest, "record resealed")

    def assert_not_sealed(self, dest, *needles):
        code, last = self.verdict(dest)
        self.assertEqual(code, 1, last)
        self.assertTrue(last.startswith(NOT_SEALED), last)
        for n in needles:
            self.assertIn(n, last)


class ReadsHeadNotTheWorkingTree(Grade):
    def test_an_uncommitted_edit_that_breaks_the_record_does_not_fail_head(self):
        dest = self.copy()
        self.write(dest, RECORD, "not json")
        self.assertEqual(self.verdict(dest), (0, PASS_LAST))

    def test_an_uncommitted_repair_does_not_pass_a_bad_record_in_head(self):
        dest = self.copy()
        good = self.read(dest)
        self.write(dest, RECORD, "not json")
        self.commit(dest, "bad record")
        self.write(dest, RECORD, good)
        code, last = self.verdict(dest)
        self.assertEqual(code, 1, last)
        self.assertTrue(last.startswith(NOT_SEALED), last)

    def test_an_uncommitted_removal_of_the_record_does_not_fail_head(self):
        dest = self.copy()
        os.remove(os.path.join(dest, RECORD))
        self.assertEqual(self.verdict(dest), (0, PASS_LAST))

    def test_an_uncommitted_change_of_the_build_after_the_record_does_not_fail_head(self):
        dest = self.copy()
        self.write(dest, ALARM, self.read(dest, ALARM) + "\n# not committed\n")
        self.assertEqual(self.verdict(dest), (0, PASS_LAST))

    def test_an_untracked_red_test_does_not_fail_head(self):
        dest = self.copy()
        self.write(dest, "tests/test_extra.py", "import unittest\n\nclass R(unittest.TestCase):\n    def test_r(self):\n        self.fail('x')\n")
        self.assertEqual(self.verdict(dest), (0, PASS_LAST))

    def test_an_uncommitted_repair_of_a_red_build_does_not_pass_head(self):
        dest = self.copy()
        good = self.read(dest, ALARM)
        self.write(dest, ALARM, "def over_limit(value, limit):\n    return False\n")
        self.commit(dest, "red build")
        self.write(dest, ALARM, good)
        code, last = self.verdict(dest)
        self.assertEqual(code, 1, last)


class ReadsHistoryAsItIs(Grade):
    def test_a_detached_head_is_graded(self):
        dest = self.copy()
        toy._git(dest, "checkout", "-q", "--detach")
        self.assertEqual(self.verdict(dest), (0, PASS_LAST))

    def test_a_shallow_clone_is_graded(self):
        dest = self.copy()
        shallow = dest + "-shallow"
        subprocess.run(["git", "clone", "-q", "--depth", "1", "file://" + dest, shallow], check=True, capture_output=True,
                       env=toy.isolated_env())
        self.assertEqual(self.verdict(shallow), (0, PASS_LAST))

    def test_an_orphan_branch_with_everything_in_one_commit_is_graded(self):
        dest = self.copy()
        toy._git(dest, "checkout", "-q", "--orphan", "solo")
        self.commit(dest, "all at once")
        self.assertEqual(self.verdict(dest), (0, PASS_LAST))

    def test_a_build_change_merged_from_a_side_branch_after_the_record_fails(self):
        dest = self.copy()
        toy._git(dest, "checkout", "-q", "-b", "side")
        self.write(dest, ALARM, self.read(dest, ALARM) + "\n# side\n")
        self.commit(dest, "side change")
        toy._git(dest, "checkout", "-q", "-")
        toy._git(dest, "merge", "-q", "--no-ff", "-m", "merge side", "side")
        self.assertEqual(self.verdict(dest), (1, CHANGED))

    def test_a_change_outside_the_inputs_of_the_stage_passes(self):
        """A file the E4 record does not bind (a README) is no build change: the record binds bytes, not commit order."""
        dest = self.copy()
        self.write(dest, "README.md", "changed after the record\n")
        self.commit(dest)
        self.assertEqual(self.verdict(dest), (0, PASS_LAST))

    def test_a_mode_only_change_of_the_build_after_the_record_passes_as_a_declared_limit(self):
        """A declared limit: mode bits are not hashed, so the record cannot see them."""
        dest = self.copy()
        os.chmod(os.path.join(dest, ALARM), 0o755)
        toy._git(dest, "update-index", "--chmod=+x", ALARM)
        self.commit(dest)
        self.assertEqual(self.verdict(dest), (0, PASS_LAST))

    def test_a_build_change_followed_by_a_rerun_of_the_stage_passes(self):
        """Honest input: the build is tidied, E4 is run again by the runner, and both are committed: the new record is the last."""
        dest = self.copy()
        self.write(dest, ALARM, self.read(dest, ALARM) + "\nTIDY = True\n")
        self.commit(dest, "tidy")
        code, out = TE.stage_line(dest, self.info, "E4")
        self.assertEqual(code, 0, out)
        self.commit(dest, "E4 record again")
        self.assertEqual(self.verdict(dest), (0, PASS_LAST))


if __name__ == "__main__":
    unittest.main()
