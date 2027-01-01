"""The per-command form cases of suite_check.py, split from test_suite_check.py to keep each module short."""

import contextlib
import io
import json
import os
import signal
import subprocess
import unittest
from unittest import mock

from test_suite_check import PY, SUITE, SuiteBase, say, suite_check, unit


class Hardening(SuiteBase):
    """Oracle-control additions: each test below fails on a one-line mutant of suite_check.py that the tests above let live."""

    def test_count_forms_are_whole_lines_or_words(self):
        """E4-4 / F12: a count form inside prose is not a count: `Ran 9 tests in` or `TESTS 5` that does not start its line, `TESTS 5`
        that does not end it, a pytest summary with a glued word (R-4: each read only by its own command)."""
        with open(os.path.join(self.root, "pytest.py"), "w", encoding="utf-8") as f:
            f.write("import sys\nprint(sys.argv[1])\n")
        for text, argv, form in (("see Ran 9 tests in 0.1s", unit("see Ran 9 tests in 0.1s\n\nOK"), "unittest"),
                                 ("see TESTS 5", say("see TESTS 5"), "line"), ("TESTS 5 here", say("TESTS 5 here"), "line"),
                                 ("abc5 passed in 0.5s", [PY, "-m", "pytest", "abc5 passed in 0.5s"], "pytest"),
                                 ("5 passedX in 0.5s", [PY, "-m", "pytest", "5 passedX in 0.5s"], "pytest")):
            with self.subTest(text=text):
                self.write(argv, form)
                self.bad("no count of tests run")

    def test_unittest_count_on_stderr_is_read(self):
        """E4-4 / F12: unittest prints `Ran <n> tests in` on stderr: the count is read there."""
        self.good([PY, "-c", "import sys; sys.stderr.write('Ran 3 tests in 0.1s\\n\\nOK\\n')"], 3)

    @unittest.skipUnless(hasattr(signal, "SIGKILL"), "needs POSIX signals")
    def test_a_suite_killed_by_a_signal_is_a_gap(self):
        """E4-4 / F12: a suite that prints a count and is then killed (a negative exit code) is a gap, never a pass."""
        self.write([PY, "-c", "import os, signal, sys; print('TESTS 3'); sys.stdout.flush(); os.kill(os.getpid(), signal.SIGKILL)"], "line")
        self.bad("the suite exited -")

    def test_failing_suite_shows_its_last_15_lines_and_both_gaps(self):
        """E4-4, E4-6 / F12: a suite that prints 20 lines, no count, and exits 1 gives both gaps, the last 15 lines (L6 to L20) and
        not the 16th from the end, and a summary that counts the two gaps, not the tail lines."""
        self.write([PY, "-c", "import sys; [print(f'L{i}') for i in range(1, 21)]; sys.exit(1)"], "line")
        out = self.bad("the suite exited 1")
        self.bad("no count of tests run")
        lines = out.splitlines()
        self.assertEqual([x for x in lines if x.startswith("    ")], [f"    L{i}" for i in range(6, 21)])
        self.assertEqual(lines[-1], "suite_check: 0 test(s), 2 gap(s) · FAIL")

    def test_suite_runs_with_stdin_closed(self):
        """E4-4 / F12: the suite's stdin is closed: a suite that reads stdin to the end finishes although the caller keeps its own
        stdin open (an inherited stdin would hang it)."""
        self.write([PY, "-c", "import sys; sys.stdin.read(); print('TESTS 1')"], "line")
        p = subprocess.Popen([PY, "-I", SUITE, ".dev-flow/inc-1"], cwd=self.root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, encoding="utf-8")
        for pipe in (p.stdin, p.stdout, p.stderr):
            self.addCleanup(pipe.close)
        self.addCleanup(p.kill)
        self.assertEqual(p.wait(timeout=30), 0, p.stdout.read())

    def test_default_timeout_is_540_seconds(self):
        """E4-6 / F12: with no --timeout the suite is given 540 s."""
        self.write(say("TESTS 1"), "line")
        seen = {}

        def fake(argv, **kw):
            seen.update(kw)
            return subprocess.CompletedProcess(argv, 0, "TESTS 1\n", "")
        with mock.patch.object(suite_check.subprocess, "run", fake), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(suite_check.main([self.folder]), 0)
        self.assertEqual(seen["timeout"], 540)


SKIP_FILE = ("import unittest\n\nclass T(unittest.TestCase):\n    @unittest.skip('rig missing')\n    def test_a(self):\n        pass\n"
             "    @unittest.skip('rig missing')\n    def test_b(self):\n        pass\n")


EXPECTED_FILE = ("import unittest\n\nclass T(unittest.TestCase):\n    @unittest.expectedFailure\n    def test_a(self):\n"
                 "        self.fail('broken')\n    @unittest.expectedFailure\n    def test_b(self):\n        self.fail('broken')\n")


MIXED_FILE = ("import unittest\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        pass\n    @unittest.skip('rig missing')\n"
              "    def test_b(self):\n        pass\n    @unittest.expectedFailure\n    def test_c(self):\n        self.fail('broken')\n")


GREEN_FILE = "import unittest\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        pass\n    def test_b(self):\n        pass\n"


class RealUnittest(SuiteBase):
    """R-4 / NEW-2: the wording of unittest itself, from real runs of small test files."""

    def unittest_cmd(self, *sources):
        for i, text in enumerate(sources):
            with open(os.path.join(self.root, f"t{i}.py"), "w", encoding="utf-8") as f:
                f.write(text)
        script = "; ".join(f"subprocess.run([sys.executable, '-m', 'unittest', 't{i}.py'])" for i in range(len(sources)))
        return [PY, "-c", "import subprocess, sys; " + script]

    def test_only_expected_failures_is_a_gap(self):
        """R-4: `OK (expected failures=2)` over `Ran 2 tests` ran no test that passed: the gap, tests 0."""
        self.write(self.unittest_cmd(EXPECTED_FILE))
        out = self.bad("no test passed")
        self.assertIn('COUNTS {"tests": 0, "skipped": 0, "expected": 2}', out)

    def test_skipped_and_expected_failures_are_both_subtracted(self):
        """R-4: `OK (skipped=1, expected failures=1)` over `Ran 3 tests` counts 1 and passes."""
        self.write(self.unittest_cmd(MIXED_FILE))
        self.good(self.unittest_cmd(MIXED_FILE), 1, 1, 1)

    def test_two_runs_count_the_last(self):
        """NEW-2: the first run all skipped, the last `Ran 2 tests` / `OK`: tests 2 (it was refused as every test skipped)."""
        self.good(self.unittest_cmd(SKIP_FILE, GREEN_FILE), 2)

    def test_last_run_all_skipped_is_a_gap(self):
        """NEW-2: two runs whose LAST is all skipped: the gap, whatever the first run passed."""
        self.write(self.unittest_cmd(GREEN_FILE, SKIP_FILE))
        out = self.bad("no test passed")
        self.assertIn('COUNTS {"tests": 0, "skipped": 2, "expected": 0}', out)


NEEDLE_CODE = "def gauge():\n    print({line!r})\n"


NEEDLE_TEST = ("import unittest\nimport widget\n\nclass T(unittest.TestCase):\n    @unittest.expectedFailure\n    def test_a(self):\n"
               "        widget.gauge()\n        self.fail('broken')\n")


class PerCommandBase(SuiteBase):
    """Stand-ins for the runners, written into the folder the suite runs from (no real pytest is needed)."""

    def stand_in(self, module, body):
        with open(os.path.join(self.root, module + ".py"), "w", encoding="utf-8") as f:
            f.write(body)

    def pytest_says(self, *lines):
        """The argv of a stand-in `-m pytest` that prints the lines; the caller declares the pytest form."""
        self.stand_in("pytest", "".join(f"print({x!r})\n" for x in lines))
        return [PY, "-m", "pytest"]

    def needle_unittest(self, printed):
        self.stand_in("widget", NEEDLE_CODE.format(line=printed))
        self.stand_in("t0", NEEDLE_TEST)
        return [PY, "-m", "unittest", "t0.py"]


class OneFormPerCommand(PerCommandBase):
    """R-4: suite.json declares the one form the count is read from; a line printed by the suite's own code is never a count."""
    def test_b1_printed_passed_line_does_not_count(self):
        """R-4: a suite whose every test is an expected failure and whose code prints `needle: 1 passed` ran no passing test."""
        self.write(self.needle_unittest("needle: 1 passed"))
        out = self.bad("no test passed")
        self.assertIn('COUNTS {"tests": 0, "skipped": 0, "expected": 1}', out)

    def test_b2_printed_exact_line_does_not_count_in_unittest_form(self):
        """R-4: a printed line exactly `TESTS 1` is not read when the declared form is unittest: the expected failure leaves 0."""
        self.write(self.needle_unittest("TESTS 1"))
        out = self.bad("no test passed")
        self.assertIn('COUNTS {"tests": 0, "skipped": 0, "expected": 1}', out)

    def test_b3_two_count_lines_are_a_gap(self):
        """R-4: the count line is printed once: `TESTS 3` and `TESTS 1` together cannot be told apart, so they are a gap."""
        self.write(say("TESTS 3\nTESTS 1"), "line")
        out = self.bad("no count of tests run")
        self.assertIn('COUNTS {"tests": 0,', out)

    def test_b4_pytest_reads_only_its_summary_line(self):
        """R-4: a `1 passed` line above the summary `2 xfailed in 0.01s` is output of the suite, not the count: no test passed."""
        self.write(self.pytest_says("1 passed", "2 xfailed in 0.01s"), "pytest")
        out = self.bad("no test passed")
        self.assertIn('COUNTS {"tests": 0, "skipped": 0, "expected": 2}', out)

    def test_b5_pytest_look_alike_from_another_command_is_a_gap(self):
        """R-4: a suite declared `line` gets no pytest reading of a pytest-looking line: it must print `TESTS <n>`."""
        self.write(say("==== 12 passed in 0.5s ===="), "line")
        self.bad("the declared form is `line`", "`TESTS <n>`")

    def test_b6_unittest_without_a_ran_line_is_a_gap(self):
        """R-4: a suite declared unittest whose output holds only `TESTS 4` shows no run: deny, never read another form."""
        self.write(say("TESTS 4"), "unittest")
        out = self.bad("no count of tests run", "unittest")
        self.assertIn('COUNTS {"tests": 0,', out)

    def test_pytest_last_line_must_be_a_summary(self):
        """R-4: pytest output that ends with something else than the summary line has no count to read."""
        self.write(self.pytest_says("12 passed in 0.5s", "done"), "pytest")
        self.bad("no count of tests run", "pytest")


class KnownGoodForms(PerCommandBase):
    def test_g2_pytest_summary_shapes_pass(self):
        """R-4: the real shapes of pytest's last line give their exact count: bar, quiet, with warnings and h:mm:ss, with colour."""
        cases = (("==== 12 passed in 0.5s ====", 12, 0, 0), ("3 passed, 1 skipped, 2 xfailed in 0.12s", 3, 1, 2),
                 ("=== 5 passed, 2 warnings in 62.50s (0:01:02) ===", 5, 0, 0),
                 ("\x1b[32m\x1b[1m==== 4 passed\x1b[0m\x1b[32m in 0.5s\x1b[0m\x1b[32m ====\x1b[0m", 4, 0, 0),
                 ("1 xpassed in 0.3s", 0, 0, 0))
        for line, tests, skipped, expected in cases:
            with self.subTest(line=line):
                if tests:
                    self.good(self.pytest_says("noise", line), tests, skipped, expected, form="pytest")
                else:
                    self.write(self.pytest_says(line), "pytest")
                    self.bad("no count of tests run")

    def test_g3_line_form_with_one_count_line_passes(self):
        """R-4: a wrapper that prints one line `TESTS 4` and is declared `line` passes with 4."""
        self.good(say("TESTS 4"), 4, form="line")


class FormKey(SuiteBase):
    def test_each_of_the_three_words_is_accepted(self):
        """R-4: `unittest`, `pytest` and `line` are the declarable forms: each passes a command that really prints its count."""
        with open(os.path.join(self.root, "pytest.py"), "w", encoding="utf-8") as f:
            f.write("print('2 passed in 0.1s')\n")
        for argv, form in ((unit("Ran 2 tests in 0.1s\n\nOK"), "unittest"), ([PY, "-m", "pytest"], "pytest"), (say("TESTS 2"), "line")):
            with self.subTest(form=form):
                self.good(argv, 2, form=form)

    def test_b9_other_values_are_a_gap_naming_the_three_words(self):
        """R-4: a form in another case, an empty string, null or a number is no form: the gap names the three words."""
        for form in ("Unittest", "", None, 1, "unittest ", "nose"):
            with self.subTest(form=form):
                self.write(say("TESTS 1"), form)
                self.bad('"unittest", "pytest", "cargo", "line"')

    def test_a_missing_form_is_a_gap(self):
        """R-4: no key `form` is no declaration: the gap, and the suite is not run."""
        self.write(raw=json.dumps({"argv": say("TESTS 1")}))
        self.bad("exactly the keys")

    def test_a_third_key_is_a_gap(self):
        """R-4: a key besides argv and form is refused, as before."""
        self.write(raw=json.dumps({"argv": say("TESTS 1"), "form": "line", "stream": "stdout", "note": "x"}))
        self.bad("exactly the keys")


if __name__ == '__main__':
    unittest.main()
