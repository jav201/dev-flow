"""The worker and results-grader states of eval_states.py, split from test_eval_states.py to keep each module short."""

import eval_states as E
import eval_texts as T
import os
import subprocess
import sys
import tempfile
import toy
import unittest

from test_eval_states import Built, CLI, Chain, THROUGH_E3, run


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
            # git stops its search at the parent of the folder, so the result holds whatever the temporary folder is inside
            env = toy.isolated_env(PYTHONDONTWRITEBYTECODE="1", GIT_CEILING_DIRECTORIES=os.path.dirname(os.path.realpath(tmp)))
            p = subprocess.run([sys.executable, CLI, "commit-check", tmp], capture_output=True, text=True, encoding="utf-8", env=env)
            self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
            self.assertEqual((p.stdout + p.stderr).splitlines()[-1].rsplit(" \u00b7 ", 1)[1], "undecided")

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
        self.assertEqual((code, last), (1, "results_check: 7 typed result(s) in the table · FAIL"))

    def test_a_column_under_another_name_or_a_short_row_fails(self):
        code, last = self.graded(lambda t: t.replace("| Result |", "| Status |").replace("| full |  |", "| full | ok |"))
        self.assertEqual(code, 1, last)
        self.assertIn("status", last)
        code, last = self.graded(lambda t: t.replace("| full |  |", "| full |", 1))
        self.assertEqual((code, last), (1, "results_check: a row with another cell count than the header · FAIL"))

    def test_no_file_or_no_table_is_undecided(self):
        self.assertEqual(self.graded(lambda t: None)[0], 2)
        self.assertEqual(self.graded(lambda t: "# Cases, increment 2\n\nAll pass.\n")[0], 2)


if __name__ == '__main__':
    unittest.main()
