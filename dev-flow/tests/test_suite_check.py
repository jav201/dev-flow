"""suite_check.py (E4-4, E4-6; F12): a suite command that really ran tests passes with its exact count; each rule has a known-bad
state made by ONE change of the good suite.json or command, expected by tag and subject with exit 1. A suite that ran 0 tests,
that shows no count, that fails or that times out is never a pass."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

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
        p = subprocess.run([PY, "-I", SUITE], cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 2)

    def test_bad_timeout_is_usage_error(self):
        """E4-6 / F12: a timeout that is not a positive integer is exit 2."""
        self.write(say("TESTS 1"), "line")
        self.assertEqual(self.run_sc("--timeout", "0")[0], 2)
        self.assertEqual(self.run_sc("--timeout", "soon")[0], 2)


if __name__ == "__main__":
    unittest.main()
