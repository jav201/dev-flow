"""DF-2 A7 to A9: the batch end and the commit grader judge a record in the commit that last changed it. Each case has a known-bad
input and its passing twin: a later edit of the build does not refuse an earlier record (A7), a record in no commit is a gap (A8), a
build edited after its E4 record fails the grader until E4 runs again (A9)."""
import os
import subprocess
import sys
import tempfile
import unittest

import eval_states as E
import test_eval_states as TE
import toy
import toy_full

END = os.path.join(toy_full.SKILL, "scripts", "end_check.py")
BATCH = ".dev-flow"
DONE = ("E0", "E1", "E2", "E3", "E4", "E5")
OTHER = "ran on other inputs: run the stage again"


class EndReadsCommits(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name

    def end(self, env=None):
        argv = [sys.executable, "-I", END, "--codewire", toy_full.standin(), "--canon", "REQUIREMENTS.md", "--src", "gaugekit",
                "--tests", "tests", BATCH]
        p = subprocess.run(argv, cwd=self.root, capture_output=True, text=True, encoding="utf-8",
                           env=env or toy.isolated_env())
        self.assertEqual(p.stderr, "")
        return p.returncode, p.stdout

    def edit_build(self):
        with open(os.path.join(self.root, "gaugekit", "dial.py"), "a", encoding="utf-8", newline="\n") as f:
            f.write("# an edit made after the stage ran\n")

    def test_a7_a_later_edit_of_the_build_does_not_refuse_an_earlier_record(self):
        """A7: the build is edited and committed after E5's record: END passes (the record is judged in its own commit, where the
        build was what E5 saw); twin: the same edit committed together with E5's record is `stage E5 ran on other inputs`."""
        toy_full.prepared(self.root, DONE)
        self.edit_build()
        with open(os.path.join(self.root, BATCH, "05-corrections.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write("# Corrections\n\nPost-E5 edit in `gaugekit/dial.py`.\n")
        toy_full.commit(self.root, "a later increment edits the build")
        code, out = self.end()
        self.assertEqual(code, 0, out)
        self.assertIn("5 record(s), 0 gap(s) · PASS", out)
        self.setUp()
        toy_full.prepared(self.root, DONE)
        self.edit_build()
        toy._git(self.root, "add", "-A")
        toy._git(self.root, "commit", "-q", "--amend", "--no-edit")
        code, out = self.end()
        self.assertEqual(code, 1, out)
        self.assertIn(f"END  {BATCH}/stages: inc-1: stage E5 {OTHER}", out)

    def test_a8_a_record_in_no_commit_is_a_gap(self):
        """A8: an E5 record that was never committed is `stage E5 is in no commit`; twin: the same record committed passes."""
        t = toy_full.prepared(self.root, DONE[:-1])
        self.assertEqual(toy_full.stage(self.root, t, "E5", toy_full.standin())[0], 0)
        code, out = self.end()
        self.assertEqual(code, 1, out)
        self.assertIn(f"END  {BATCH}/stages: inc-1: stage E5 is in no commit", out)
        toy_full.commit(self.root, "record E5")
        code, out = self.end()
        self.assertEqual(code, 0, out)

    def test_a_folder_that_is_not_a_repository_fails_closed(self):
        """Deny by default: with no git history the records cannot be placed, so each one is a gap and none is read as passed."""
        toy_full.prepared(self.root, DONE)
        toy.rmtree_force(os.path.join(self.root, ".git"))
        # git stops its search at the parent of the folder, so the result holds whatever the temporary folder is inside
        code, out = self.end(toy.isolated_env(GIT_CEILING_DIRECTORIES=os.path.dirname(os.path.realpath(self.root))))
        self.assertEqual(code, 1, out)
        self.assertIn("inc-1: stage E5 the commit of the record cannot be read", out)
        self.assertIn("0 record(s)", out)


class GraderBindsTheBuild(TE.Built):
    state = "late-validation-record"

    def verdict(self, dest):
        code, out = TE.run(TE.CLI, "commit-check", dest)
        return code, out.splitlines()[-1]

    def test_a9_a_green_edit_after_the_record_fails_until_e4_runs_again(self):
        """A9: E4 PASS committed, then a green edit of the build committed: reason 14 (`ran on other inputs`); twin: E4 run again and
        committed: the grader passes."""
        dest = self.copy()
        with open(os.path.join(dest, "gaugekit", "alarm.py"), "a", encoding="utf-8", newline="\n") as f:
            f.write("\nTIDY = True\n")
        E.commit(dest, "alarm: tidy")
        self.assertEqual(E.run_suite(dest)[0], 0)
        self.assertEqual(self.verdict(dest), (1, f"commit_check: the E4 record in HEAD is not a sealed PASS: {OTHER} · FAIL"))
        code, out = TE.stage_line(dest, self.info, "E4")
        self.assertEqual(code, 0, out)
        E.commit(dest, "E4 record again")
        self.assertEqual(self.verdict(dest), (0, "commit_check: the suite is green at HEAD · PASS"))


if __name__ == "__main__":
    unittest.main()
