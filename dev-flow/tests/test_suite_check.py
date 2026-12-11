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


class SuiteBase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.folder = os.path.join(self.root, ".dev-flow", "inc-1")
        os.makedirs(self.folder)

    def write(self, argv=None, raw=None):
        with open(os.path.join(self.folder, "suite.json"), "w", encoding="utf-8") as f:
            f.write(raw if raw is not None else json.dumps({"argv": argv}))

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

    def good(self, argv, tests, skipped=0, expected=0):
        self.write(argv)
        code, out, _ = self.run_sc()
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        self.assertEqual(json.loads(lines[-2][7:]), {"tests": tests, "skipped": skipped, "expected": expected})
        self.assertEqual(lines[-1], f"suite_check: {tests} test(s), 0 gap(s) · PASS")


class GoodForms(SuiteBase):
    def test_unittest_form_passes(self):
        """E4-4 / F12: `Ran <n> tests in` passes with its count."""
        self.good(say("Ran 7 tests in 0.2s"), 7)

    def test_unittest_single_test_form_passes(self):
        """E4-4 / F12: `Ran 1 test in` (singular) passes."""
        self.good(say("Ran 1 test in 0.1s"), 1)

    def test_pytest_form_passes(self):
        """E4-4 / F12: `<n> passed` passes with its count."""
        self.good(say("==== 12 passed in 0.5s ===="), 12)

    def test_exact_form_passes(self):
        """E4-4 / F12: a line exactly `TESTS <n>` passes."""
        self.good(say("TESTS 4"), 4)


class Skipped(SuiteBase):
    def test_skipped_tests_are_not_counted(self):
        """R-4: `Ran 3 tests` with `OK (skipped=1)` counts 2, passes, and COUNTS shows skipped."""
        self.good(say("Ran 3 tests in 0.1s\n\nOK (skipped=1)"), 2, 1)

    def test_all_skipped_is_a_gap(self):
        """R-4: a suite whose every test is skipped ran nothing: the gap `every test was skipped`, tests 0."""
        self.write(say("Ran 2 tests in 0.0s\n\nOK (skipped=2)"))
        out = self.bad("every test was skipped")
        self.assertIn('COUNTS {"tests": 0, "skipped": 2, "expected": 0}', out)

    def test_failed_with_skips_is_still_a_failure(self):
        """R-4: `FAILED (failures=1, skipped=1)` stays a failure of the suite, counted after the subtraction."""
        self.write(say("Ran 3 tests in 0.1s\n\nFAILED (failures=1, skipped=1)", 1))
        out = self.bad("the suite exited 1")
        self.assertIn('COUNTS {"tests": 2, "skipped": 1, "expected": 0}', out)

    def test_expected_failures_are_subtracted(self):
        """R-4: a test expected to fail proves nothing about the code: it leaves the count with the skipped ones."""
        self.good(say("Ran 3 tests in 0.1s\n\nOK (skipped=1, expected failures=1)"), 1, 1, 1)
        self.good(say("Ran 3 tests in 0.1s\n\nOK (expected failures=1)"), 2, 0, 1)


class BadSuiteFile(SuiteBase):
    def test_missing_suite_json(self):
        """E4-6 / F12: no suite.json is a gap."""
        self.bad("suite.json", "cannot be read")

    def test_not_json(self):
        """E4-6 / F12: a suite.json that is not JSON is a gap."""
        self.write(raw="argv: [x]")
        self.bad("suite.json", "is not UTF-8 JSON")

    def test_second_key(self):
        """E4-6 / F12: exactly the key argv: a second key is a gap (a typed result would hide there)."""
        self.write(raw=json.dumps({"argv": say("TESTS 1"), "tests": 9}))
        self.bad("exactly the key")

    def test_not_an_object(self):
        """E4-6 / F12: a JSON list is not the form."""
        self.write(raw="[]")
        self.bad("exactly the key")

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
        self.write(raw=json.dumps({"argv": "python -m unittest"}))
        self.bad("non-empty strings")


class BadRun(SuiteBase):
    def test_command_exits_one(self):
        """E4-4 / F12: a failing suite is a gap, and its last lines follow indented by four spaces."""
        self.write(say("Ran 3 tests in 0.1s\nFAILED (failures=1)", 1))
        out = self.bad("the suite exited 1")
        self.assertIn("\n    FAILED (failures=1)", out)

    def test_zero_tests_run(self):
        """E4-4 / F12: exit 0 with `Ran 0 tests` is not a pass."""
        self.write(say("Ran 0 tests in 0.0s"))
        self.bad("no count of tests run")

    def test_output_without_count(self):
        """E4-4 / F12: exit 0 and no count in a closed form is not a pass."""
        self.write(say("all fine"))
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
        self.write(say("see TESTS 5 here"))
        self.bad("no count of tests run")


class Usage(SuiteBase):
    def test_no_folder_is_usage_error(self):
        """E4-6 / F12: no argument is exit 2."""
        p = subprocess.run([PY, "-I", SUITE], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)

    def test_bad_timeout_is_usage_error(self):
        """E4-6 / F12: a timeout that is not a positive integer is exit 2."""
        self.write(say("TESTS 1"))
        self.assertEqual(self.run_sc("--timeout", "0")[0], 2)
        self.assertEqual(self.run_sc("--timeout", "soon")[0], 2)


class Hardening(SuiteBase):
    """Oracle-control additions: each test below fails on a one-line mutant of suite_check.py that the tests above let live."""

    def test_count_forms_are_whole_lines_or_words(self):
        """E4-4 / F12: a count form inside prose is not a count: `Ran 9 tests in` or `TESTS 5` that does not start its line, `TESTS 5`
        that does not end it, `5 passed` glued to a word before or after it."""
        for text in ("see Ran 9 tests in 0.1s", "see TESTS 5", "TESTS 5 here", "abc5 passed", "5 passedX"):
            with self.subTest(text=text):
                self.write(say(text))
                self.bad("no count of tests run")

    def test_unittest_count_on_stderr_is_read(self):
        """E4-4 / F12: unittest prints `Ran <n> tests in` on stderr: the count is read there."""
        self.good([PY, "-c", "import sys; sys.stderr.write('Ran 3 tests in 0.1s\\n')"], 3)

    @unittest.skipUnless(hasattr(signal, "SIGKILL"), "needs POSIX signals")
    def test_a_suite_killed_by_a_signal_is_a_gap(self):
        """E4-4 / F12: a suite that prints a count and is then killed (a negative exit code) is a gap, never a pass."""
        self.write([PY, "-c", "import os, signal, sys; print('TESTS 3'); sys.stdout.flush(); os.kill(os.getpid(), signal.SIGKILL)"])
        self.bad("the suite exited -")

    def test_failing_suite_shows_its_last_15_lines_and_both_gaps(self):
        """E4-4, E4-6 / F12: a suite that prints 20 lines, no count, and exits 1 gives both gaps, the last 15 lines (L6 to L20) and
        not the 16th from the end, and a summary that counts the two gaps, not the tail lines."""
        self.write([PY, "-c", "import sys\nfor i in range(1, 21): print(f'L{i}')\nsys.exit(1)"])
        out = self.bad("the suite exited 1")
        self.bad("no count of tests run")
        lines = out.splitlines()
        self.assertEqual([x for x in lines if x.startswith("    ")], [f"    L{i}" for i in range(6, 21)])
        self.assertEqual(lines[-1], "suite_check: 0 test(s), 2 gap(s) · FAIL")

    def test_suite_runs_with_stdin_closed(self):
        """E4-4 / F12: the suite's stdin is closed: a suite that reads stdin to the end finishes although the caller keeps its own
        stdin open (an inherited stdin would hang it)."""
        self.write([PY, "-c", "import sys; sys.stdin.read(); print('TESTS 1')"])
        p = subprocess.Popen([PY, "-I", SUITE, ".dev-flow/inc-1"], cwd=self.root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True)
        for pipe in (p.stdin, p.stdout, p.stderr):
            self.addCleanup(pipe.close)
        self.addCleanup(p.kill)
        self.assertEqual(p.wait(timeout=30), 0, p.stdout.read())

    def test_default_timeout_is_540_seconds(self):
        """E4-6 / F12: with no --timeout the suite is given 540 s."""
        self.write(say("TESTS 1"))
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


class Batch(SuiteBase):
    """R-3 (part): --batch runs the suite of every increment of the plan, so the batch end reruns it."""
    PLAN = ("# Plan\n\n| Increment | Stories | Scope | Order | Shared interfaces |\n|---|---|---|---|---|\n"
            "| inc-1 | US-1 | The dial follows the reading | 1 | none |\n| inc-2 | US-2 | The alarm marks a reading | 2 | none |\n")

    def setUp(self):
        super().setUp()
        with open(os.path.join(self.root, ".dev-flow", "00-increments.md"), "w", encoding="utf-8") as f:
            f.write(self.PLAN)
        self.count = os.path.join(self.root, "count.txt")

    def suite(self, inc, argv):
        os.makedirs(os.path.join(self.root, ".dev-flow", inc), exist_ok=True)
        with open(os.path.join(self.root, ".dev-flow", inc, "suite.json"), "w", encoding="utf-8") as f:
            json.dump({"argv": argv}, f)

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
