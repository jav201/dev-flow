"""suite_check.py (E4-4, E4-6; F12): a suite command that really ran tests passes with its exact count; each rule has a known-bad
state made by ONE change of the good suite.json or command, expected by tag and subject with exit 1. A suite that ran 0 tests,
that shows no count, that fails or that times out is never a pass."""
import contextlib
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import test_stage_checks as S

sys.path.insert(0, os.path.join(S.SKILL, "scripts"))
import suite_check  # noqa: E402

SUITE = os.path.join(S.SKILL, "scripts", "suite_check.py")
PY = sys.executable


def say(text, code=0):
    return [PY, "-c", f"import sys; print({text!r}); sys.exit({code})"]


def unit(text, code=0):
    """A command that prints the given lines on stderr, as unittest's own runner does."""
    return [PY, "-c", f"import sys; sys.stderr.write({text!r} + '\\n'); sys.exit({code})"]


def stream_of(form):
    """The stream a real runner of the form writes its result to (the declaration the tests below make)."""
    return "stderr" if form == "unittest" else "stdout"


class SuiteBase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.folder = os.path.join(self.root, ".dev-flow", "inc-1")
        os.makedirs(self.folder)

    def write(self, argv=None, form="unittest", raw=None, stream=None):
        with open(os.path.join(self.folder, "suite.json"), "w", encoding="utf-8") as f:
            f.write(raw if raw is not None else json.dumps({"argv": argv, "form": form, "stream": stream or stream_of(form)}))

    def run_sc(self, *extra):
        p = subprocess.run([PY, "-I", SUITE, ".dev-flow/inc-1", *extra], cwd=self.root, capture_output=True, text=True,
                           encoding="utf-8")
        return p.returncode, p.stdout, p.stderr

    def bad(self, *needles, extra=()):
        code, out, _ = self.run_sc(*extra)
        self.assertEqual(code, 1, out)
        lines = [x for x in out.splitlines() if x.startswith("SUITE  ") and all(n in x for n in needles)]
        self.assertTrue(lines, f"no SUITE line holding {needles} in:\n{out}")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        return out

    def good(self, argv, tests, skipped=0, expected=0, form="unittest"):
        self.write(argv, form)
        code, out, _ = self.run_sc()
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        self.assertEqual(json.loads(lines[-2][7:]), {"tests": tests, "skipped": skipped, "expected": expected})
        self.assertEqual(lines[-1], f"suite_check: {tests} test(s), 0 gap(s) · PASS")


class GoodForms(SuiteBase):
    def test_unittest_form_passes(self):
        """E4-4 / F12: `Ran <n> tests in` passes with its count."""
        self.good(unit("Ran 7 tests in 0.2s\n\nOK"), 7)

    def test_unittest_single_test_form_passes(self):
        """E4-4 / F12: `Ran 1 test in` (singular) passes."""
        self.good(unit("Ran 1 test in 0.1s\n\nOK"), 1)

    def test_pytest_form_passes(self):
        """E4-4 / F12: pytest's summary line passes with its count (R-4: read only when suite.json declares pytest)."""
        with open(os.path.join(self.root, "pytest.py"), "w", encoding="utf-8") as f:
            f.write("print('==== 12 passed in 0.5s ====')\n")
        self.good([PY, "-m", "pytest"], 12, form="pytest")

    def test_exact_form_passes(self):
        """E4-4 / F12: a line exactly `TESTS <n>` passes."""
        self.good(say("TESTS 4"), 4, form="line")


class Skipped(SuiteBase):
    def test_skipped_tests_are_not_counted(self):
        """R-4: `Ran 3 tests` with `OK (skipped=1)` counts 2, passes, and COUNTS shows skipped."""
        self.good(unit("Ran 3 tests in 0.1s\n\nOK (skipped=1)"), 2, 1)

    def test_all_skipped_is_a_gap(self):
        """R-4: a suite whose every test is skipped ran nothing: the gap `every test was skipped`, tests 0."""
        self.write(unit("Ran 2 tests in 0.0s\n\nOK (skipped=2)"))
        out = self.bad("every test was skipped")
        self.assertIn('COUNTS {"tests": 0, "skipped": 2, "expected": 0}', out)

    def test_failed_with_skips_is_still_a_failure(self):
        """R-4: `FAILED (failures=1, skipped=1)` stays a failure of the suite, with its exit gap and the FAILED gap, no count."""
        self.write(unit("Ran 3 tests in 0.1s\n\nFAILED (failures=1, skipped=1)", 1))
        out = self.bad("the suite exited 1")
        self.assertIn("status line is `FAILED`", out)
        self.assertIn('COUNTS {"tests": 0, "skipped": 0, "expected": 0}', out)

    def test_expected_failures_are_subtracted(self):
        """R-4: a test expected to fail proves nothing about the code: it leaves the count with the skipped ones."""
        self.good(unit("Ran 3 tests in 0.1s\n\nOK (skipped=1, expected failures=1)"), 1, 1, 1)
        self.good(unit("Ran 3 tests in 0.1s\n\nOK (expected failures=1)"), 2, 0, 1)


class BadSuiteFile(SuiteBase):
    def test_missing_suite_json(self):
        """E4-6 / F12: no suite.json is a gap."""
        self.bad("suite.json", "cannot be read")

    def test_not_json(self):
        """E4-6 / F12: a suite.json that is not JSON is a gap."""
        self.write(raw="argv: [x]")
        self.bad("suite.json", "is not UTF-8 JSON")

    def test_second_key(self):
        """E4-6 / F12: exactly the keys argv and form: a third key is a gap (a typed result would hide there)."""
        self.write(raw=json.dumps({"argv": say("TESTS 1"), "form": "line", "stream": "stdout", "tests": 9}))
        self.bad("exactly the keys")

    def test_not_an_object(self):
        """E4-6 / F12: a JSON list is not the form."""
        self.write(raw="[]")
        self.bad("exactly the keys")

    def test_empty_argv(self):
        """E4-6 / F12: an empty argv runs nothing: a gap."""
        self.write([])
        self.bad("one or more non-empty strings")

    def test_empty_string_in_argv(self):
        """E4-6 / F12: an empty string inside argv is a gap."""
        self.write([PY, ""])
        self.bad("non-empty strings")

    def test_argv_as_string(self):
        """E4-6 / F12: argv must be a list, never a shell line."""
        self.write(raw=json.dumps({"argv": "python -m unittest", "form": "unittest", "stream": "stderr"}))
        self.bad("non-empty strings")


class BadRun(SuiteBase):
    def test_command_exits_one(self):
        """E4-4 / F12: a failing suite is a gap, and its last lines follow indented by four spaces."""
        self.write(unit("Ran 3 tests in 0.1s\nFAILED (failures=1)", 1))
        out = self.bad("the suite exited 1")
        self.assertIn("\n    FAILED (failures=1)", out)

    def test_zero_tests_run(self):
        """E4-4 / F12: exit 0 with `Ran 0 tests` is not a pass."""
        self.write(unit("Ran 0 tests in 0.0s\n\nOK"))
        self.bad("no count of tests run")

    def test_output_without_count(self):
        """E4-4 / F12: exit 0 and no count in a closed form is not a pass."""
        self.write(say("all fine"), "line")
        self.bad("no count of tests run")

    def test_command_cannot_start(self):
        """E4-4 / F12: a command that does not exist is a gap, not a crash."""
        self.write([os.path.join(self.root, "no-such-command")])
        self.bad("cannot start")

    def test_timeout_is_a_gap(self):
        """E4-4 / F12: a command that outlasts --timeout is a gap, never a pass."""
        self.write([PY, "-c", "import time; time.sleep(30)"])
        self.bad("timed out after 1 s", extra=("--timeout", "1"))

    def test_count_in_prose_is_not_the_exact_form(self):
        """E4-4 / F12: `TESTS 5` inside a longer line is not the closed form."""
        self.write(say("see TESTS 5 here"), "line")
        self.bad("no count of tests run")


class Usage(SuiteBase):
    def test_no_folder_is_usage_error(self):
        """E4-6 / F12: no argument is exit 2."""
        p = subprocess.run([PY, "-I", SUITE], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)

    def test_bad_timeout_is_usage_error(self):
        """E4-6 / F12: a timeout that is not a positive integer is exit 2."""
        self.write(say("TESTS 1"), "line")
        self.assertEqual(self.run_sc("--timeout", "0")[0], 2)
        self.assertEqual(self.run_sc("--timeout", "soon")[0], 2)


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
        self.write([PY, "-c", "import sys\nfor i in range(1, 21): print(f'L{i}')\nsys.exit(1)"], "line")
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
                             stderr=subprocess.PIPE, text=True)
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
                self.bad('"unittest", "pytest", "line"')

    def test_a_missing_form_is_a_gap(self):
        """R-4: no key `form` is no declaration: the gap, and the suite is not run."""
        self.write(raw=json.dumps({"argv": say("TESTS 1")}))
        self.bad("exactly the keys")

    def test_a_third_key_is_a_gap(self):
        """R-4: a key besides argv and form is refused, as before."""
        self.write(raw=json.dumps({"argv": say("TESTS 1"), "form": "line", "stream": "stdout", "note": "x"}))
        self.bad("exactly the keys")


ATEXIT_CODE = ("import atexit\nimport sys\n\ndef gauge():\n    atexit.register(lambda: sys.stderr.write('OK\\n'))\n")


class Amendment1(PerCommandBase):
    """R-4, round 2: suite.json DECLARES the form; the argv is never read, and unittest's status is the first line after `Ran`."""

    def test_b7_a_later_ok_does_not_replace_the_status(self):
        """R-4: an `OK` that an exit hook prints after the real `OK (expected failures=1)` must not turn an expected failure into a pass."""
        self.stand_in("widget", ATEXIT_CODE)
        self.stand_in("t0", NEEDLE_TEST)
        self.write([PY, "-m", "unittest", "t0.py"], "unittest")
        out = self.bad("no test passed")
        self.assertIn('COUNTS {"tests": 0, "skipped": 0, "expected": 1}', out)

    def test_b8_the_spelling_of_the_argv_does_not_choose_the_form(self):
        """R-4: `-munittest`, `-Im unittest` and a shell line really run unittest: a printed `TESTS 1` is still no count."""
        self.needle_unittest("TESTS 1")
        cases = [[PY, "-munittest", "t0.py"], [PY, "-Im", "unittest", "discover", "-s", ".", "-p", "t0.py"]]
        if os.name != "nt":
            cases.append(["sh", "-c", f"{PY} -m unittest t0.py"])
        for argv in cases:
            with self.subTest(argv=argv):
                self.write(argv, "unittest")
                out = self.bad("no test passed")
                self.assertIn('COUNTS {"tests": 0, "skipped": 0, "expected": 1}', out)

    def test_b9_a_form_that_is_not_one_of_the_three_words_is_a_gap_and_nothing_runs(self):
        """R-4: another word or a non-string form is refused naming the three words, and the command is not run."""
        ran = os.path.join(self.root, "ran.txt")
        argv = [PY, "-c", f"open({ran!r}, 'w').write('x'); print('TESTS 1')"]
        for data in ({"argv": argv, "form": "nose", "stream": "stderr"}, {"argv": argv, "form": ["unittest"], "stream": "stderr"}):
            with self.subTest(data=list(data.values())[1:]):
                self.write(raw=json.dumps(data))
                self.bad("unittest", "pytest", "line")
                self.assertFalse(os.path.exists(ran))

    def test_b10_the_line_after_ran_must_be_a_status_line(self):
        """R-4: when something other than unittest's status follows `Ran`, an `OK` further down is not unittest's verdict."""
        self.write(unit("Ran 3 tests in 0.1s\nnoise\nOK"), "unittest")
        self.bad("not unittest's status line")

    def test_g6_the_spelling_of_the_argv_does_not_matter_when_the_form_is_declared(self):
        """R-4: a real green suite passes whether its argv says `-m unittest` or `-munittest`: the declaration decides."""
        self.stand_in("t0", GREEN_FILE)
        for argv in ([PY, "-m", "unittest", "t0.py"], [PY, "-munittest", "t0.py"]):
            with self.subTest(argv=argv):
                self.write(argv, "unittest")
                code, out, _ = self.run_sc()
                self.assertEqual(code, 0, out)
                self.assertIn('COUNTS {"tests": 2, "skipped": 0, "expected": 0}', out)


class Batch(SuiteBase):
    """R-3 (part): --batch runs the suite of every increment of the plan, so the batch end reruns it."""
    PLAN = ("# Plan\n\n| Increment | Stories | Scope | Order | Shared interfaces |\n|---|---|---|---|---|\n"
            "| inc-1 | US-1 | The dial follows the reading | 1 | none |\n| inc-2 | US-2 | The alarm marks a reading | 2 | none |\n")

    def setUp(self):
        super().setUp()
        with open(os.path.join(self.root, ".dev-flow", "00-increments.md"), "w", encoding="utf-8") as f:
            f.write(self.PLAN)
        self.count = os.path.join(self.root, "count.txt")

    def suite(self, inc, argv, form="line", stream=None):
        os.makedirs(os.path.join(self.root, ".dev-flow", inc), exist_ok=True)
        with open(os.path.join(self.root, ".dev-flow", inc, "suite.json"), "w", encoding="utf-8") as f:
            json.dump({"argv": argv, "form": form, "stream": stream or stream_of(form)}, f)

    def counting(self, tests=2, code=0):
        script = (f"import sys; open({self.count!r}, 'a').write('x'); print('TESTS {tests}'); sys.exit({code})")
        return [PY, "-c", script]

    def run_batch(self, *extra):
        p = subprocess.run([PY, "-I", SUITE, "--batch", ".dev-flow", *extra], cwd=self.root, capture_output=True, text=True,
                           encoding="utf-8")
        return p.returncode, p.stdout, p.stderr

    def test_same_command_of_two_increments_runs_once(self):
        """R-3: two increments with the same argv run it once; COUNTS sum over the distinct commands."""
        for inc in ("inc-1", "inc-2"):
            self.suite(inc, self.counting())
        code, out, _ = self.run_batch()
        self.assertEqual(code, 0, out)
        with open(self.count, encoding="utf-8") as f:
            self.assertEqual(f.read(), "x")
        self.assertEqual(out.splitlines()[-1], "suite_check: 2 test(s), 0 gap(s) · PASS")

    def test_same_argv_with_another_form_is_not_run(self):
        """DF-1: one argv has one declaration in a batch; two declarations are a gap at both paths and it does not run."""
        script = ("import sys; open(%r, 'a').write('x'); print('TESTS 2'); print('Ran 2 tests in 0.1s'); print(); print('OK')" % self.count)
        self.suite("inc-1", [PY, "-c", script], "line")
        self.suite("inc-2", [PY, "-c", script], "unittest")
        code, out, _ = self.run_batch()
        self.assertEqual(code, 1, out)
        self.assertFalse(os.path.exists(self.count))

    def test_two_different_commands_both_run_and_add_up(self):
        """R-3: distinct commands both run; the counts are summed."""
        self.suite("inc-1", self.counting(2))
        self.suite("inc-2", self.counting(3))
        code, out, _ = self.run_batch()
        self.assertEqual(code, 0, out)
        self.assertIn('COUNTS {"tests": 5, "skipped": 0, "expected": 0}', out)

    def test_listed_increment_without_suite_json_is_a_gap(self):
        """R-3: a listed increment with no suite.json is a gap, not a skip."""
        self.suite("inc-1", self.counting())
        code, out, _ = self.run_batch()
        self.assertEqual(code, 1, out)
        self.assertIn("inc-2/suite.json: cannot be read", out)

    def test_red_suite_is_a_gap(self):
        """R-3: a suite that exits 1 in the batch is a gap."""
        self.suite("inc-1", self.counting())
        self.suite("inc-2", self.counting(3, 1))
        code, out, _ = self.run_batch()
        self.assertEqual(code, 1, out)
        self.assertIn("the suite exited 1", out)

    def test_batch_without_a_plan_is_a_gap(self):
        """R-3: a batch whose plan cannot be read is a gap, never a pass on nothing."""
        os.remove(os.path.join(self.root, ".dev-flow", "00-increments.md"))
        code, out, _ = self.run_batch()
        self.assertEqual(code, 1, out)
        self.assertIn("00-increments.md", out)

    def test_batch_and_folder_together_are_a_usage_error(self):
        """R-3: --batch with the increment folder is a usage error (exit 2); so is neither."""
        for extra in ([".dev-flow/inc-1", "--batch", ".dev-flow"], []):
            with self.subTest(extra=extra):
                p = subprocess.run([PY, "-I", SUITE, *extra], cwd=self.root, capture_output=True, text=True)
                self.assertEqual(p.returncode, 2, p.stdout)


if __name__ == "__main__":
    unittest.main()
