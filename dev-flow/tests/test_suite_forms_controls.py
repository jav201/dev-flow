"""suite_check.py (review R-4), oracle controls: each test below fails on a one-change mutant of suite_check.py that the first test
file lets live. The count is read from ONE form that suite.json declares; the argv is never read; an output the form cannot place is a gap with a
repair, never a count from another form."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, SCRIPTS)
import suite_check  # noqa: E402

SUITE = os.path.join(SCRIPTS, "suite_check.py")
PY = sys.executable


def prints(text, stream="stdout", code=0):
    """A command that writes `text` (no added newline) to the stream and exits with the code; its extra argv is inert."""
    return [PY, "-c", f"import sys; sys.{stream}.write({text!r}); sys.exit({code})"]


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        os.makedirs(os.path.join(self.root, ".dev-flow", "inc-1"))

    def stand_in(self, module, body):
        with open(os.path.join(self.root, module + ".py"), "w", encoding="utf-8") as f:
            f.write(body)

    def run_cmd(self, argv, form):
        with open(os.path.join(self.root, ".dev-flow", "inc-1", "suite.json"), "w", encoding="utf-8") as f:
            json.dump({"argv": argv, "form": form}, f)
        p = subprocess.run([PY, "-I", SUITE, ".dev-flow/inc-1"], cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout

    def gap(self, argv, form, *needles, counts=None):
        code, out = self.run_cmd(argv, form)
        self.assertEqual(code, 1, out)
        lines = [x for x in out.splitlines() if x.startswith("SUITE  ") and all(n in x for n in needles)]
        self.assertTrue(lines, f"no SUITE line holding {needles} in:\n{out}")
        if counts is not None:
            self.assertIn("COUNTS " + json.dumps(counts), out)
        return out

    def passes(self, argv, form, tests, skipped=0, expected=0):
        code, out = self.run_cmd(argv, form)
        self.assertEqual(code, 0, out)
        self.assertIn("COUNTS " + json.dumps({"tests": tests, "skipped": skipped, "expected": expected}), out)

    def pytest_cmd(self, stdout_text="", stderr_text=""):
        self.stand_in("pytest", f"import sys\nsys.stdout.write({stdout_text!r})\nsys.stderr.write({stderr_text!r})\n")
        return [PY, "-m", "pytest"]


class FormKey(Base):
    def test_the_form_is_declared_not_read_from_the_argv(self):
        """R-4: the same real unittest output passes under `unittest` whatever the argv looks like, and under `line` it is a gap."""
        text = "Ran 2 tests in 0.1s\n\nOK\n"
        for argv in (prints(text), prints(text) + ["-m", "tox"], prints(text) + ["-munittest"]):
            with self.subTest(argv=argv):
                self.passes(argv, "unittest", 2)
        self.gap(prints(text) + ["-m", "unittest"], "line", "the declared form is `line`")

    def test_pytest_by_name_is_not_a_declaration(self):
        """R-4: a command named `pytest` declared `line` is read as `line`: the base name chooses nothing."""
        self.stand_in("pytest", "print('5 passed in 0.5s')\n")
        self.gap([PY, "-m", "pytest"], "line", "the declared form is `line`")

    def test_form_is_case_and_space_exact(self):
        """R-4: `Unittest`, `unittest ` and `PYTEST` are not the words: the gap, whatever the command prints."""
        for form in ("Unittest", "unittest ", "PYTEST", "Line"):
            with self.subTest(form=form):
                self.gap(prints("TESTS 1\n"), form, '"unittest", "pytest", "line"')

    def test_form_of_another_type_is_a_gap(self):
        """R-4: `null`, a number, a list and a boolean are not strings: the gap naming the three words."""
        for form in (None, 3, ["unittest"], True, {"unittest": 1}):
            with self.subTest(form=form):
                self.gap(prints("TESTS 1\n"), form, '"unittest", "pytest", "line"')


class UnitTestForm(Base):
    def test_last_run_across_stdout_and_stderr_counts(self):
        """R-4: a `Ran 9 tests` / `OK` printed on stdout before the real all-expected-failure result on stderr is not the count."""
        code = ("import sys; print('Ran 9 tests in 0.1s'); print(); print('OK'); sys.stdout.flush(); "
                "sys.stderr.write('Ran 2 tests in 0.0s\\n\\nOK (expected failures=2)\\n')")
        self.gap([PY, "-c", code], "unittest", "no test passed", counts={"tests": 0, "skipped": 0, "expected": 2})

    def test_status_belongs_to_the_last_run(self):
        """R-4: a status line of an earlier run is not the status of a last run that printed none: that last run is a gap."""
        text = "Ran 3 tests in 0.1s\n\nOK (skipped=3)\nRan 3 tests in 0.1s\n"
        self.gap(prints(text), "unittest", "not unittest's status line")

    def test_first_status_line_after_the_run_counts(self):
        """R-4: of two status lines after the last `Ran`, the FIRST is the status: a later `OK` (an exit hook) changes nothing."""
        text = "Ran 5 tests in 0.1s\n\nOK (skipped=1)\nOK (skipped=2)\n"
        self.passes(prints(text), "unittest", 4, 1)
        self.gap(prints("Ran 2 tests in 0.1s\n\nOK (expected failures=2)\nOK\n"), "unittest", "no test passed",
                 counts={"tests": 0, "skipped": 0, "expected": 2})

    def test_skipped_cannot_exceed_the_run(self):
        """R-4: `skipped=5` over `Ran 1 test` cannot show 5 skipped tests: counts stay inside the run and the gap is raised."""
        text = "Ran 1 test in 0.1s\n\nOK (skipped=5)\n"
        self.gap(prints(text), "unittest", "every test was skipped", counts={"tests": 0, "skipped": 1, "expected": 0})

    def test_expected_failures_leave_room_after_skipped(self):
        """R-4: `skipped=2, expected failures=2` over `Ran 2 tests` is two skipped and none expected: nothing is counted twice."""
        text = "Ran 2 tests in 0.1s\n\nOK (skipped=2, expected failures=2)\n"
        self.gap(prints(text), "unittest", "every test was skipped", counts={"tests": 0, "skipped": 2, "expected": 0})

    def test_multi_digit_count_is_read_whole(self):
        """R-4: `Ran 12 tests` counts 12, not a one-digit prefix."""
        self.passes(prints("Ran 12 tests in 0.1s\n\nOK\n"), "unittest", 12)

    def test_ran_line_needs_its_timing(self):
        """R-4: `Ran 3 tests` with no ` in <time>` is prose, not unittest's line: no run shows."""
        self.gap(prints("Ran 3 tests\n\nOK\n"), "unittest", "no count of tests run", "unittest")

    def test_status_must_start_and_end_its_line(self):
        """R-4: `OK (skipped=3)` inside prose, or followed by more text, or indented, is not the status line: a gap."""
        for tail in ("see OK (skipped=3)\n", "OK (skipped=3) extra\n", " OK (skipped=3)\n"):
            with self.subTest(tail=tail):
                self.gap(prints("Ran 3 tests in 0.1s\n\n" + tail), "unittest", "not unittest's status line")

    def test_status_keys_are_whole_words(self):
        """R-4: `xskipped=2` and `xexpected failures=2` are not the keys `skipped=` and `expected failures=`."""
        text = "Ran 3 tests in 0.1s\n\nFAILED (xskipped=2, xexpected failures=1)\n"
        code, out = self.run_cmd(prints(text, code=1), "unittest")
        self.assertIn('COUNTS {"tests": 3, "skipped": 0, "expected": 0}', out)


class PytestForm(Base):
    def test_summary_on_stderr_alone_is_a_gap(self):
        """R-4: pytest's count is read from stdout only: a summary printed on stderr, with stdout empty or other, is no count."""
        for out_text in ("", "collected\n"):
            with self.subTest(stdout=out_text):
                self.gap(self.pytest_cmd(out_text, "5 passed in 0.5s\n"), "pytest", "pytest", "last line of stdout", counts={"tests": 0, "skipped": 0, "expected": 0})

    def test_line_after_the_summary_is_a_gap(self):
        """R-4: a non-empty line after the summary line on stdout means the summary is not the last line: no count."""
        self.gap(self.pytest_cmd("5 passed in 0.5s\nbye\n"), "pytest", "pytest", "last line of stdout")

    def test_stderr_after_the_summary_does_not_hide_it(self):
        """R-4: a stderr line written after the summary does not move the summary away from the last line of stdout."""
        self.passes(self.pytest_cmd("5 passed in 0.5s\n", "warning: gauge drift\n"), "pytest", 5)

    def test_blank_and_padded_lines_around_the_summary(self):
        """R-4: blank lines after the summary and trailing spaces on it do not change the count."""
        self.passes(self.pytest_cmd("5 passed in 0.5s   \n\n   \n"), "pytest", 5)

    def test_leading_space_is_not_a_summary(self):
        """R-4: the summary is a whole line: one that starts with a space is another line."""
        self.gap(self.pytest_cmd(" 5 passed in 0.5s\n"), "pytest", "last line of stdout")

    def test_text_after_the_summary_on_its_line_is_a_gap(self):
        """R-4: `5 passed in 0.5s extra` is not the summary shape, and neither is a timing without its `s`."""
        for line in ("5 passed in 0.5s extra", "5 passed in 0.5", "5 passed in s"):
            with self.subTest(line=line):
                self.gap(self.pytest_cmd(line + "\n"), "pytest", "last line of stdout")

    def test_the_word_must_be_exactly_passed(self):
        """R-4: `5 PASSED` is a summary shape whose word is not `passed`: it counts 0 and says the count is 0."""
        self.gap(self.pytest_cmd("5 PASSED in 0.5s\n"), "pytest", "pytest form, or the count is 0")

    def test_colour_codes_with_several_parameters_are_removed(self):
        """R-4: a colour code such as ESC[1;32m and a bare reset ESC[m do not hide the summary."""
        self.passes(self.pytest_cmd("\x1b[1;32m==== 4 passed in 0.5s ====\x1b[m\n"), "pytest", 4)


class LineForm(Base):
    def test_one_count_on_each_stream_is_two_lines(self):
        """R-4: `TESTS 2` once on stdout and once on stderr is two count lines: a gap that says so."""
        code = "import sys; print('TESTS 2'); sys.stderr.write('TESTS 2\\n')"
        self.gap([PY, "-c", code], "line", "`TESTS <n>` is printed 2 times", counts={"tests": 0, "skipped": 0, "expected": 0})

    def test_the_count_line_on_stderr_is_read(self):
        """R-4: a wrapper that prints its one `TESTS <n>` on stderr is counted."""
        self.passes(prints("TESTS 3\n", "stderr"), "line", 3)

    def test_count_line_among_other_lines_and_with_many_digits(self):
        """R-4: one `TESTS 12` among other lines is the count, whole."""
        self.passes(prints("noise\nTESTS 12\nmore noise\n"), "line", 12)

    def test_zero_count_names_the_form(self):
        """R-4: `TESTS 0` is no test run: the gap names the line form."""
        self.gap(prints("TESTS 0\n"), "line", "line form, or the count is 0")

    def test_missing_count_gives_the_repair_for_the_declared_line_form(self):
        """R-4: a `line` suite with no count line is told to print `TESTS <n>` or to declare the form of the runner it runs."""
        self.gap(prints("==== 12 passed in 0.5s ====\n"), "line", "line form", "the declared form is `line`", "`TESTS <n>`",
                 "declares that form instead")

    def test_gap_of_the_form_is_reported_with_a_failing_exit(self):
        """R-4: a suite that exits 1 and shows no count gets BOTH the exit gap and the no-count gap of its form."""
        out = self.gap(prints("nothing\n", code=1), "line", "the suite exited 1")
        self.assertIn("in the line form: the declared form is `line`", out)


class RawBase(Base):
    def run_raw(self, raw):
        """Write `raw` as the whole suite.json and run the check on it; -> (exit code, stdout, stderr)."""
        with open(os.path.join(self.root, ".dev-flow", "inc-1", "suite.json"), "w", encoding="utf-8") as f:
            f.write(raw)
        p = subprocess.run([PY, "-I", SUITE, ".dev-flow/inc-1"], cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout, p.stderr

    def marker_cmd(self):
        """-> (argv, marker path): the command writes the marker file when it runs and prints one count line."""
        marker = os.path.join(self.root, "ran.txt")
        return [PY, "-c", f"open({marker!r}, 'w').write('x'); print('TESTS 1')"], marker

    def refused(self, raw, *needles):
        code, out, err = self.run_raw(raw)
        self.assertEqual(code, 1, out + err)
        self.assertNotIn("Traceback", err)
        self.assertTrue([x for x in out.splitlines() if x.startswith("SUITE  ") and all(n in x for n in needles)], out)


class SuiteFileShape(RawBase):
    def test_a_list_holding_the_two_key_names_is_not_the_object(self):
        """R-4: `["argv", "form"]` has the two names but is not an object: a gap, never a crash, and a bare number is the same."""
        for raw in ('["argv", "form"]', "5", '"argv"'):
            with self.subTest(raw=raw):
                self.refused(raw, "exactly the keys")

    def test_form_alone_without_argv_is_a_gap_and_nothing_runs(self):
        """R-4: `{"form": "unittest"}` names no command: a gap that says so, and no command is started."""
        argv, marker = self.marker_cmd()
        self.refused(json.dumps({"form": "unittest"}), "exactly the keys")
        self.refused(json.dumps({"argv": argv}), "exactly the keys")
        self.assertFalse(os.path.exists(marker))

    def test_both_wrong_reports_the_argv_first(self):
        """R-4: with an empty argv and a form that is no word, the gap names the argv: the command is the first thing to repair."""
        self.refused(json.dumps({"argv": [], "form": "nose"}), "non-empty strings")

    def test_a_repeated_key_with_a_wrong_last_value_is_a_gap_and_nothing_runs(self):
        """R-4: a `form` written twice whose last value is no word is refused naming the three words; the command is not started."""
        argv, marker = self.marker_cmd()
        raw = '{"argv": %s, "form": "line", "form": "nose"}' % json.dumps(argv)
        self.refused(raw, '"unittest", "pytest", "line"')
        self.assertFalse(os.path.exists(marker))

    def test_a_repeated_key_reads_its_last_value(self):
        """R-4: JSON parsing keeps the last of two `form` keys, so the count is read from that one and from no other form."""
        argv, marker = self.marker_cmd()
        raw = '{"argv": %s, "form": "unittest", "form": "line"}' % json.dumps(argv)
        code, out, _ = self.run_raw(raw)
        self.assertEqual(code, 0, out)
        self.assertIn('COUNTS {"tests": 1, "skipped": 0, "expected": 0}', out)
        raw = '{"argv": %s, "form": "line", "form": "unittest"}' % json.dumps(argv)
        code, out, _ = self.run_raw(raw)
        self.assertEqual(code, 1, out)
        self.assertTrue(os.path.exists(marker))

    def test_a_form_with_a_space_or_capital_is_refused_and_nothing_runs(self):
        """R-4: `unittest ` and `Unittest` are no words: the command is not even started."""
        argv, marker = self.marker_cmd()
        for form in ("unittest ", "Unittest", " line"):
            with self.subTest(form=form):
                self.refused(json.dumps({"argv": argv, "form": form}), '"unittest", "pytest", "line"')
                self.assertFalse(os.path.exists(marker))


class StatusLineShape(Base):
    def test_status_on_the_ran_line_is_not_a_status_line(self):
        """R-4: `Ran 2 tests in 0.001s OK` is one line: the words after the timing are no status, and nothing follows."""
        self.gap(prints("Ran 2 tests in 0.001s OK\n"), "unittest", "not unittest's status line", counts={"tests": 0, "skipped": 0, "expected": 0})

    def test_blank_and_padded_lines_between_ran_and_the_status(self):
        """R-4: blank lines and trailing spaces between `Ran` and its status, and after it, still leave the status readable."""
        self.passes(prints("Ran 3 tests in 0.001s   \n\n   \n\nOK (skipped=1)   \n"), "unittest", 2, 1)

    def test_failed_status_read_for_its_skipped_item_even_with_exit_zero(self):
        """R-4: `FAILED (failures=1, skipped=1)` right after `Ran` gives its skipped item; a fake exit 0 makes it no pass of its own."""
        text = "Ran 3 tests in 0.1s\n\nFAILED (failures=1, skipped=1)\n"
        self.passes(prints(text), "unittest", 2, 1)

    def test_a_line_that_is_no_status_counts_nothing(self):
        """R-4: when the line after `Ran` is no status, the gap carries zero tests: the run size is not a count."""
        self.gap(prints("Ran 3 tests in 0.1s\n\nnoise\nOK\n"), "unittest", "not unittest's status line",
                 counts={"tests": 0, "skipped": 0, "expected": 0})

    def test_one_group_only_in_a_status_line(self):
        """R-4: `OK (skipped=1) (skipped=1)` is not unittest's shape: a second parenthesis group makes the line no status."""
        self.gap(prints("Ran 3 tests in 0.1s\n\nOK (skipped=1) (skipped=1)\n"), "unittest", "not unittest's status line")


if __name__ == "__main__":
    unittest.main()
