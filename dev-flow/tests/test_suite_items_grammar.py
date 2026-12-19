"""The item grammar and the failed-run line of the suite check (R-H060-062 and R-H060-076, nodes T-816 to T-821, T-863 to T-865).

Why it matters: the evidence check and the suite check read a run through one grammar; a failed run in a form the grammar does not
parse is a false green. These tests call the functions the two checks share (`suite_check.pytest_items`, `suite_check.failed_run`)
on the examples of the graph, the boundary cases on each side, and a line of a million characters that must stay linear.
"""
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import suite_check  # noqa: E402

ESC = chr(27)


class Items(unittest.TestCase):
    """suite_check.pytest_items: the items of a run of ITEM and the failed count."""

    def test_the_counts_of_a_repeated_word_add_up(self):
        """T-816."""
        self.assertEqual(suite_check.pytest_items("1 failed, 2 passed, 1 failed"), ({"failed": 2, "passed": 2}, True))

    def test_one_word_items(self):
        """T-817."""
        self.assertEqual(suite_check.pytest_items("3 passed"), ({"passed": 3}, False))

    def test_two_word_items_keep_their_words_and_fail_on_the_last_word(self):
        """T-818: `subtest failed` fails, `subtest xfailed` does not."""
        want = ({"passed": 2, "subtest failed": 1, "subtest xfailed": 1}, True)
        self.assertEqual(suite_check.pytest_items("2 passed, 1 subtest failed, 1 subtest xfailed"), want)

    def test_error_and_errors_fail_and_a_zero_count_does_not(self):
        """T-863."""
        self.assertEqual(suite_check.pytest_items("0 failed, 2 errors"), ({"failed": 0, "errors": 2}, True))
        self.assertEqual(suite_check.pytest_items("1 error"), ({"error": 1}, True))
        self.assertEqual(suite_check.pytest_items("0 failed, 0 errors, 0 error"), ({"failed": 0, "errors": 0, "error": 0}, False))


class FailedRun(unittest.TestCase):
    """suite_check.failed_run: the one decision on a line."""

    def check(self, lines, want):
        for line in lines:
            with self.subTest(line=line):
                self.assertIs(suite_check.failed_run(line), want)

    def test_status_lines_in_every_dress_are_failed_runs(self):
        """T-819."""
        self.check(["FAILED (failures=1)", "FAILED", "  FAILED (errors=2)  ", ESC + "[31mFAILED (failures=1)" + ESC + "[0m",
                    "\ufeffFAILED (failures=1)", "FAI\ufeffLED (failures=1)"], True)

    def test_summary_tails_with_a_failed_item_are_failed_runs(self):
        """T-820, T-864."""
        self.check(["= 1 failed, 3 passed in 0.20s =", ESC + "[31m= 2 errors in 1.02s =" + ESC + "[0m", "1 error in 0.50s",
                    "= 2 passed, 1 subtest failed in 0.12s =", "result: 1 failed, 2 passed in 0.10s", "1 failed in 0.10s"], True)

    def test_lines_that_only_look_like_a_failed_run_are_not(self):
        """T-821, T-864."""
        self.check(["OK (skipped=1)", "FAILED: see the log", "case_x ... FAILED", "= 3 passed, 1 xfailed in 0.10s =",
                    "= 0 failed, 3 passed in 0.10s =", "", "run x1 failed in 0.10s", "1 failed in 0.10sec",
                    "= 2 passed, 1 subtest xfailed in 0.12s =", "= 2 passed, 1 big subtest failed in 0.12s =",
                    "step\u200bFAILED (failures=1)", "\u200bFAILED (failures=1)"], False)

    def test_a_million_characters_of_items_with_no_time_stay_linear(self):
        """T-865: no summary tail, so False, and within 5 s (a start from every position is quadratic)."""
        line = ("1 passed, " * 104858)[:1048576]
        start = time.monotonic()
        self.assertIs(suite_check.failed_run(line), False)
        self.assertLess(time.monotonic() - start, 5)

    def test_a_long_run_of_items_with_a_failed_item_and_a_time_is_found(self):
        """The same long line with a failed item and a time at the end is a failed run, also within 5 s."""
        line = "1 passed, " * 50000 + "1 failed in 0.10s"
        start = time.monotonic()
        self.assertIs(suite_check.failed_run(line), True)
        self.assertLess(time.monotonic() - start, 5)
