"""R-H060-076 (pytest items of one or two words in the suite): the suite check reads pytest's summary line with items such as
`2 subtests passed`, fails the run on a failed subtest, and counts as tests only the items worded exactly `passed`.

Why it matters: with pytest-subtests the summary line carries two-word items; a reader of one-word items refuses the line as no
summary (a green run reads as a gap) or, fixed halfway, reads `1 subtest failed` as nothing and passes a red run. Each test runs
the shipped `suite_check.py` on a command that prints the summary line, and asserts the COUNTS line and the gap message.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SUITE = os.path.join(os.path.dirname(HERE), "scripts", "suite_check.py")
FAILED_FAULT = "pytest's summary line reports 1 failed or error item(s): a failed run is no pass whatever the exit code"
NOT_SUMMARY = "the last line of stdout is not pytest's summary line"


class Summary(unittest.TestCase):
    """One `suite_check.py` run on a command that prints one summary line as pytest does."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        os.makedirs(os.path.join(self.root, ".dev-flow", "inc-1"))

    def run_summary(self, text):
        """-> (exit code, standard output) of the check on a pytest-form command whose last line is `text`."""
        argv = [sys.executable, "-c", f"import sys; sys.stdout.write({'.. [100%]' + chr(10) + text + chr(10)!r})"]
        with open(os.path.join(self.root, ".dev-flow", "inc-1", "suite.json"), "w", encoding="utf-8") as f:
            json.dump({"argv": argv, "form": "pytest", "stream": "stdout"}, f)
        run = subprocess.run([sys.executable, "-I", "-B", SUITE, ".dev-flow/inc-1"], cwd=self.root, capture_output=True,
                             text=True, encoding="utf-8")
        return run.returncode, run.stdout

    def counted(self, text, tests, skipped=0, expected=0):
        code, out = self.run_summary(text)
        self.assertEqual(code, 0, out)
        self.assertIn("COUNTS " + json.dumps({"tests": tests, "skipped": skipped, "expected": expected}), out)

    def refused(self, text, message):
        code, out = self.run_summary(text)
        self.assertEqual(code, 1, out)
        gaps = [x for x in out.splitlines() if x.startswith("SUITE  ")]
        self.assertEqual(len(gaps), 1, out)
        self.assertTrue(gaps[0].endswith(message), gaps)

    def test_a_summary_with_a_two_word_passing_item_is_read_as_a_summary(self):
        """R-H060-076/1, example T-866: `= 2 passed, 2 subtests passed in 0.12s =` is a summary line, not a gap."""
        self.counted("= 2 passed, 2 subtests passed in 0.12s =", 2)

    def test_a_failed_subtest_fails_the_run(self):
        """R-H060-076/2, example T-867: `1 subtest failed` fails the run whatever the exit code."""
        self.refused("= 2 passed, 1 subtest failed in 0.12s =", FAILED_FAULT)
        self.refused("= 2 passed, 1 subtest error in 0.12s =", FAILED_FAULT)
        self.refused("= 2 passed, 3 errors in 0.12s =", FAILED_FAULT.replace("1 failed", "3 failed"))

    def test_subtests_are_not_counted_among_the_tests(self):
        """R-H060-076/3: `2 subtests passed` adds nothing to the tests; `1 subtest skipped` nothing to the skipped."""
        self.counted("= 3 passed, 4 subtests passed, 1 skipped, 2 subtests skipped, 1 xfailed in 0.50s =", 3, 1, 1)

    def test_an_item_of_three_words_is_no_summary_line(self):
        """R-H060-076/4, example T-868: `1 big subtest failed` makes the line no summary; the gap is that, not a failed run."""
        self.refused("= 2 passed, 1 big subtest failed in 0.12s =", NOT_SUMMARY)

    def test_a_subtest_expected_failure_does_not_fail_the_run(self):
        """R-H060-076/5: `1 subtest xfailed` is no failed item and is no expected failure either: the run passes with 2 tests."""
        self.counted("= 2 passed, 1 subtest xfailed in 0.12s =", 2)

    def test_the_summary_is_the_whole_last_line(self):
        """A summary tail after other text on the line is not the summary (T-868): the gap is the not-a-summary one."""
        self.refused("result: 1 failed, 2 passed in 0.10s", NOT_SUMMARY)

    def test_one_word_summaries_read_as_before(self):
        """The unchanged cases (T-822, T-823): `2 passed, 1 skipped` and a plain `1 failed`."""
        self.counted("= 2 passed, 1 skipped in 0.10s =", 2, 1, 0)
        self.refused("= 1 failed, 1 passed in 0.10s =", FAILED_FAULT)
