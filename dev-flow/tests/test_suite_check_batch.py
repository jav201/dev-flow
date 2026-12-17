"""The amendment and batch cases of suite_check.py, split from test_suite_check.py to keep each module short."""

import json
import os
import subprocess
import unittest

from test_suite_check_forms import GREEN_FILE, NEEDLE_TEST, PerCommandBase
from test_suite_check import PY, SUITE, SuiteBase, stream_of, unit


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
            "| inc-1 | US-1 | The dial follows the reading | 1 | none |\n| inc-2 | US-2 | The alarm marks a reading | 2 | none |\n"
            "\n## Read-back\n\nThis plan sets out the gauge kit increments and verifies its premises.\n"
            "\n## Assumptions\n\n| Assumption | Probe | Observed output | Verdict | Ruling |\n|---|---|---|---|---|\n"
            "| Gauge package exposes dial helper | `gaugekit/dial.py:1` | Line 1 defines `render_needle` | TRUE | n/a |\n"
            "| Pipeline keeps the last reading | `gaugekit/pipeline.py:1` | Line 1 defines `hold_reading` | TRUE | n/a |\n"
            "| Marks module flags bad values | `gaugekit/marks.py:1` | Line 1 defines `mark_invalid` | TRUE | n/a |\n")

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
                p = subprocess.run([PY, "-I", SUITE, *extra], cwd=self.root, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(p.returncode, 2, p.stdout)


if __name__ == '__main__':
    unittest.main()
