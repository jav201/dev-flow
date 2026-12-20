"""R-H060-062/21 and R-H060-076/6 (a count of any length in a summary line): a count is never converted to a number past 18 digits.

Why it matters: Python refuses to turn a string of more than 4300 digits into an int, so a summary item such as `1111...1 failed`
of 4301 digits ended the suite reader and the evidence check on a traceback with no verdict line. Whether a failed item counts is
decided on its digit string (a digit other than 0), so a failed run of any length is still found; a count that is needed as a number
and has more than 18 digits makes the output unreadable by the fault the reader already has. Each test runs the shipped function or
the shipped `suite_check.py` on the long count and asserts a result or a line, never an exception.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, os.pardir, "scripts"))
import suite_check as sc  # noqa: E402

SUITE = os.path.join(os.path.dirname(HERE), "scripts", "suite_check.py")
NOT_SUMMARY = "the last line of stdout is not pytest's summary line"
LONG = 4301


class Items(unittest.TestCase):
    """pytest_items on counts of 18, 19 and 4301 digits (R-H060-076/6 at pytest_items, R-H060-062/21)."""

    def test_a_failed_item_of_any_length_is_found_with_no_number(self):
        """R-H060-062/21, example T-871: a 4301-digit failed count is found; 4301 zeros or a passed count of that length is not."""
        self.assertEqual(sc.pytest_items("1" * LONG + " failed"), (None, True))
        self.assertEqual(sc.pytest_items("0" * LONG + " failed"), (None, False))
        self.assertEqual(sc.pytest_items("1" * LONG + " passed"), (None, False))

    def test_eighteen_digits_are_read_and_nineteen_are_not(self):
        """R-H060-076/6, example T-872: the limit of a readable count is 18 digits, each side."""
        self.assertEqual(sc.pytest_items("1" * 18 + " passed"), ({"passed": int("1" * 18)}, False))
        self.assertEqual(sc.pytest_items("1" * 19 + " passed"), (None, False))


class Lines(unittest.TestCase):
    """failed_run and count_pytest on the same counts (T-873, T-874)."""

    def test_a_failed_run_line_of_any_count_length(self):
        """R-H060-062/21, example T-873: a 4301-digit failed item makes a failed run; a passed item or 4301 zeros does not."""
        self.assertTrue(sc.failed_run("1" * LONG + " failed in 0.1s"))
        self.assertFalse(sc.failed_run("1" * LONG + " passed in 0.1s"))
        self.assertFalse(sc.failed_run("0" * LONG + " failed in 0.1s"))

    def test_count_pytest_reads_eighteen_digits_and_refuses_longer(self):
        """R-H060-076/6, example T-874: 18 digits are counted; 19 digits, or a 4301-digit failed count, is no summary line."""
        want = (int("1" * 18), 0, 0, "")
        self.assertEqual(sc.count_pytest("= " + "1" * 18 + " passed in 0.10s =\n"), want)
        self.assertEqual(sc.count_pytest("= " + "1" * 19 + " passed in 0.10s =\n"), (0, 0, 0, NOT_SUMMARY))
        self.assertEqual(sc.count_pytest("= " + "1" * LONG + " failed in 0.10s =\n"), (0, 0, 0, NOT_SUMMARY))

    def test_count_unittest_and_count_line_read_a_long_count_with_no_number(self):
        """The audit of every int( of suite_check.py (ruling F-14): a `Ran` count past 18 digits is no `Ran` line; a `skipped=` or
        `expected failures=` count past 18 digits exceeds any run and is capped at it; a `TESTS` count past 18 digits counts 0."""
        self.assertEqual(sc.count_unittest("Ran " + "1" * LONG + " tests in 0.1s\n\nOK\n")[::3], (0, "no line `Ran <n> tests in`"))
        self.assertEqual(sc.count_unittest("Ran 3 tests in 0.1s\n\nOK (skipped=" + "1" * LONG + ")\n"), (0, 3, 0, ""))
        self.assertEqual(sc.count_unittest("Ran 3 tests in 0.1s\n\nOK (expected failures=" + "1" * LONG + ")\n"), (0, 0, 3, ""))
        self.assertEqual(sc.count_line("TESTS " + "1" * 18 + "\n"), (int("1" * 18), 0, 0, ""))
        self.assertEqual(sc.count_line("TESTS " + "1" * LONG + "\n")[0], 0)


class Reader(unittest.TestCase):
    """The shipped `suite_check.py` on a command that prints a long count: a gap line and no traceback."""

    def run_reader(self, form, text, stream="stdout"):
        """-> (exit code, standard output, standard error) of the check on a command that prints `text` on `stream`."""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as root:
            os.makedirs(os.path.join(root, ".dev-flow", "inc-1"))
            argv = [sys.executable, "-c", f"import sys; sys.{stream}.write({text!r})"]
            with open(os.path.join(root, ".dev-flow", "inc-1", "suite.json"), "w", encoding="utf-8") as f:
                json.dump({"argv": argv, "form": form, "stream": stream}, f)
            run = subprocess.run([sys.executable, "-I", "-B", SUITE, ".dev-flow/inc-1"], cwd=root, capture_output=True,
                                 text=True, encoding="utf-8", timeout=60)
        return run.returncode, run.stdout, run.stderr

    def test_a_failed_pytest_item_of_4301_digits_is_a_gap_line_not_a_traceback(self):
        """R-H060-062/21 at the suite reader: the 4301-digit failed and passed items each end on a SUITE line and the COUNTS line."""
        for item in ("failed", "passed"):
            with self.subTest(item=item):
                code, out, err = self.run_reader("pytest", f"..\n= {'1' * LONG} {item} in 0.10s =\n")
                self.assertEqual((code, err), (1, ""), out)
                self.assertTrue(any(x.startswith("SUITE  ") and x.endswith(NOT_SUMMARY) for x in out.splitlines()), out)
                self.assertIn("COUNTS ", out)

    def test_long_counts_of_the_other_forms_are_a_gap_line_not_a_traceback(self):
        """The same for `TESTS <n>` and unittest's `Ran <n>`: a line, exit 1, empty standard error."""
        for form, stream, text in (("line", "stdout", "TESTS " + "1" * LONG + "\n"),
                                   ("unittest", "stderr", "Ran " + "1" * LONG + " tests in 0.1s\n\nOK\n")):
            with self.subTest(form=form):
                code, out, err = self.run_reader(form, text, stream)
                self.assertEqual((code, err), (1, ""), out)
                self.assertIn("SUITE  ", out)
