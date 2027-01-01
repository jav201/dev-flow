"""suite_check.py, DF-1 (finding 1; E4-4, E4-6): suite.json declares the output STREAM the count is read from. Each row of the DF-1
table is one test: a known-bad input that the declared stream or the file shape must refuse, and the known-good input beside it.
The race of a code thread that prints a status line on the declared stream while the runner writes is a declared limit, not a test."""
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
XFAIL_RESULT = "Ran 1 test in 0.0s\n\nOK (expected failures=1)\n"
GREEN_RESULT = "Ran 1 test in 0.0s\n\nOK\n"
PLAN = ("# Plan\n\n| Increment | Stories | Scope | Order | Shared interfaces |\n|---|---|---|---|---|\n"
        "| inc-1 | US-1 | The dial follows the reading | 1 | none |\n| inc-2 | US-2 | The alarm marks a reading | 2 | none |\n"
        "\n## Read-back\n\nThis plan sets out the gauge kit increments and verifies its premises.\n"
        "\n## Assumptions\n\n| Assumption | Probe | Observed output | Verdict | Ruling |\n|---|---|---|---|---|\n"
        "| Gauge package exposes dial helper | `gaugekit/dial.py:1` | Line 1 defines `render_needle` | TRUE | n/a |\n"
        "| Pipeline keeps the last reading | `gaugekit/pipeline.py:1` | Line 1 defines `hold_reading` | TRUE | n/a |\n"
        "| Marks module flags bad values | `gaugekit/marks.py:1` | Line 1 defines `mark_invalid` | TRUE | n/a |\n")
GREEN_FILE = "import unittest\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        pass\n    def test_b(self):\n        pass\n"


def writes(**streams):
    """A command that writes the given text to each named stream (stdout=..., stderr=...), stdout flushed first."""
    # one line: an argument holding a newline is refused (control characters of argv, ruling R2)
    code = "import sys; " + "; ".join(f"sys.{k}.write({v!r}); sys.{k}.flush()" for k, v in streams.items())
    return [PY, "-c", code]


class StreamBase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.marker = os.path.join(self.root, "ran.txt")

    def put(self, inc, raw):
        os.makedirs(os.path.join(self.root, ".dev-flow", inc), exist_ok=True)
        with open(os.path.join(self.root, ".dev-flow", inc, "suite.json"), "w", encoding="utf-8") as f:
            f.write(raw if isinstance(raw, str) else json.dumps(raw))

    def run_sc(self, *args):
        p = subprocess.run([PY, "-I", SUITE, *args], cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout

    def declared(self, argv, form, stream, inc="inc-1"):
        self.put(inc, {"argv": argv, "form": form, "stream": stream})
        return self.run_sc(f".dev-flow/{inc}")

    def passes(self, argv, form, stream, tests):
        code, out = self.declared(argv, form, stream)
        self.assertEqual(code, 0, out)
        self.assertIn(f'COUNTS {{"tests": {tests},', out)

    def fails(self, argv, form, stream, *needles):
        code, out = self.declared(argv, form, stream)
        self.assertEqual(code, 1, out)
        self.assertTrue([x for x in out.splitlines() if x.startswith("SUITE  ") and all(n in x for n in needles)], out)
        return out

    def marker_cmd(self):
        return [PY, "-c", f"open({self.marker!r}, 'w').write('x'); print('TESTS 1')"]

    def refused(self, raw, *needles):
        self.put("inc-1", raw)
        code, out = self.run_sc(".dev-flow/inc-1")
        self.assertEqual(code, 1, out)
        self.assertTrue([x for x in out.splitlines() if x.startswith("SUITE  ") and all(n in x for n in needles)], out)
        self.assertFalse(os.path.exists(self.marker), "a refused declaration must not run the command")


class UnittestStream(StreamBase):
    """Only the declared stream is read for the count; the other one never is."""

    def test_s8_inner_green_runner_on_stderr_is_not_read_when_stdout_is_declared(self):
        """DF-1 s8: the runner on stdout reports an expected failure; a green inner runner on stderr must not make it a pass."""
        argv = writes(stdout=XFAIL_RESULT, stderr=GREEN_RESULT)
        self.fails(argv, "unittest", "stdout", "no test passed")

    def test_s8_a_wrongly_named_stream_is_read_as_declared(self):
        """DF-1 s8 (declared limit): the declaration is trusted, so naming stderr reads the inner runner's green result."""
        self.passes(writes(stdout=XFAIL_RESULT, stderr=GREEN_RESULT), "unittest", "stderr", 1)

    def test_u7b_inner_and_outer_runner_on_stderr_read_the_last(self):
        """DF-1 u7b: two runners on stderr: the last `Ran` is the outer expected-failure result, so no test passed."""
        self.fails(writes(stderr=GREEN_RESULT + XFAIL_RESULT), "unittest", "stderr", "no test passed")

    def test_u2_a_result_printed_on_stdout_by_the_code_is_not_the_count(self):
        """DF-1 u2: the code prints `Ran 9`/`OK` on stdout, the runner's real result is on stderr: stdout is not read."""
        argv = writes(stdout="Ran 9 tests in 0.1s\n\nOK\n", stderr=XFAIL_RESULT)
        self.fails(argv, "unittest", "stderr", "no test passed")

    def test_s4a_a_status_line_on_the_other_stream_is_not_read(self):
        """DF-1 s4a (stdout half): a thread of the code printing `OK` on stdout in a loop does not touch a stderr declaration."""
        argv = writes(stdout="OK\n" * 500, stderr=XFAIL_RESULT)
        self.fails(argv, "unittest", "stderr", "no test passed")

    def test_g1_real_green_unittest_on_stderr_passes_and_on_stdout_is_a_gap(self):
        """DF-1 g1: a real unittest run writes its result to stderr: declared so it passes, declared stdout it shows no `Ran` line."""
        with open(os.path.join(self.root, "t0.py"), "w", encoding="utf-8") as f:
            f.write(GREEN_FILE)
        argv = [PY, "-m", "unittest", "t0.py"]
        self.passes(argv, "unittest", "stderr", 2)
        self.fails(argv, "unittest", "stdout", "no line `Ran <n> tests in`")


class PytestAndLineStream(StreamBase):
    def test_g2_real_pytest_shape_on_stdout_passes(self):
        """DF-1 g2: the pytest summary on stdout is the count."""
        self.passes(writes(stdout="==== 5 passed in 0.5s ====\n"), "pytest", "stdout", 5)

    def test_pytest_on_stderr_is_not_a_pair(self):
        """DF-1: pytest reads stdout only, so `pytest` + `stderr` is a gap and the command is not run."""
        raw = {"argv": self.marker_cmd(), "form": "pytest", "stream": "stderr"}
        self.refused(raw, '"stream" must be "stdout" or "stderr" ("stdout" for the pytest form)')

    def test_g3_wrapper_line_on_its_declared_stream_passes_and_on_the_other_is_a_gap(self):
        """DF-1 g3: `TESTS 4` on stdout passes as line/stdout; declared line/stderr the wrapper text gap is given."""
        argv = writes(stdout="TESTS 4\n")
        self.passes(argv, "line", "stdout", 4)
        self.fails(argv, "line", "stderr", "the declared form is `line`")

    def test_a_count_line_of_the_code_on_the_other_stream_is_not_counted(self):
        """DF-1: the wrapper prints `TESTS 3` on stdout while the code prints `TESTS 1` on stderr: stdout is declared, so the count is 3."""
        self.passes(writes(stdout="TESTS 3\n", stderr="TESTS 1\n"), "line", "stdout", 3)
        self.passes(writes(stdout="TESTS 3\n", stderr="TESTS 1\n"), "line", "stderr", 1)


class SuiteFileGrammar(StreamBase):
    def test_a_key_written_twice_is_a_gap_and_nothing_runs(self):
        """DF-1 j2, j3 and `stream`: a key written twice is refused naming it, even when both values are good."""
        argv = json.dumps(self.marker_cmd())
        for key, text in (("form", f'{{"argv": {argv}, "form": "unittest", "form": "line", "stream": "stdout"}}'),
                          ("argv", f'{{"argv": {argv}, "argv": {argv}, "form": "line", "stream": "stdout"}}'),
                          ("stream", f'{{"argv": {argv}, "form": "line", "stream": "stderr", "stream": "stdout"}}')):
            with self.subTest(key=key):
                self.refused(text, f'writes the key "{key}" twice')

    def test_a_repeated_key_inside_a_nested_object_is_a_gap(self):
        """DF-1: the refusal is for any object of the file, not only the top one."""
        argv = json.dumps(self.marker_cmd())
        self.refused(f'{{"argv": {argv}, "form": "line", "stream": "stdout", "extra": {{"k": 1, "k": 2}}}}', 'writes the key "k" twice')

    def test_a_missing_or_third_key_is_a_gap(self):
        """DF-1: exactly the keys argv, form and stream."""
        argv = self.marker_cmd()
        self.refused({"argv": argv, "form": "line"}, 'exactly the keys "argv", "form" and "stream"')
        self.refused({"argv": argv, "form": "line", "stream": "stdout", "note": "x"}, 'exactly the keys "argv", "form" and "stream"')

    def test_a_stream_that_is_not_the_word_is_a_gap_and_nothing_runs(self):
        """DF-1: `STDERR`, a padded word, null, a list and `both` are no stream."""
        for stream in ("STDERR", " stderr", None, ["stderr"], "both", ""):
            with self.subTest(stream=stream):
                self.refused({"argv": self.marker_cmd(), "form": "line", "stream": stream}, '"stream" must be "stdout" or "stderr"')

    def test_the_closed_pairs(self):
        """DF-1: exactly unittest+stdout, unittest+stderr, pytest+stdout, line+stdout, line+stderr are declarable."""
        accepted = set()
        for form in suite_check.FORMS:
            for stream in ("stdout", "stderr"):
                self.put("inc-1", {"argv": [PY], "form": form, "stream": stream})
                got, _ = suite_check.read_suite(os.path.join(self.root, ".dev-flow", "inc-1", "suite.json"))
                if got:
                    accepted.add((form, stream))
        self.assertEqual(accepted, {("unittest", "stdout"), ("unittest", "stderr"), ("pytest", "stdout"),
                                    ("cargo", "stdout"), ("cargo", "stderr"), ("line", "stdout"), ("line", "stderr")})

    def test_the_key_file_argv_is_allowed_and_never_run_by_the_suite_check(self):
        """a fourth key `file_argv` with one placeholder is read; the suite check runs `argv` only."""
        other = os.path.join(self.root, "file-argv-ran.txt")
        file_argv = [PY, "-c", f"open({other!r}, 'w').write('x')", "{file}"]
        self.put("inc-1", {"argv": [PY, "-c", "print('TESTS 1')"], "form": "line", "stream": "stdout", "file_argv": file_argv})
        code, out = self.run_sc(".dev-flow/inc-1")
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.exists(other), "the suite check ran file_argv")
        got, err = suite_check.read_suite(os.path.join(self.root, ".dev-flow", "inc-1", "suite.json"))
        self.assertEqual((got, err), (([PY, "-c", "print('TESTS 1')"], "line", "stdout"), ""))

    def test_a_file_argv_out_of_form_is_a_gap_and_nothing_runs(self):
        """a list of non-empty strings with no control character and one placeholder, written once, or it is refused."""
        cmd = self.marker_cmd()
        for bad in ("{file}", [], [PY, ""], [PY, "-m", "unittest"], [PY, "{file}", "{file}"], [PY, "{file}", "{path}"],
                    [PY, "bad\x07{file}"], [PY, "{file}\x7f"], [PY, None, "{file}"], None):
            with self.subTest(file_argv=repr(bad)):
                self.refused({"argv": cmd, "form": "line", "stream": "stdout", "file_argv": bad},
                             '"file_argv" must be a list of non-empty strings with no control character and one placeholder')
                self.assertFalse(os.path.exists(self.marker))

    def test_a_file_argv_with_path_is_in_form_and_the_key_set_message_names_it(self):
        """`{path}` is the other placeholder; a third key is refused with the old text first, then the file_argv clause."""
        self.put("inc-1", {"argv": [PY], "form": "line", "stream": "stdout", "file_argv": [PY, "-m", "unittest", "{path}"]})
        got, err = suite_check.read_suite(os.path.join(self.root, ".dev-flow", "inc-1", "suite.json"))
        self.assertEqual(err, "")
        self.refused({"argv": self.marker_cmd(), "form": "line", "stream": "stdout", "note": "x"},
                     'exactly the keys "argv", "form" and "stream", and the key "file_argv" if any')

    def test_a_control_character_in_an_argv_item_is_a_gap_and_a_c1_character_is_not(self):
        """Ruling R2: U+0000 to U+001F and U+007F in `argv` are refused; U+0085 passes."""
        for ch in ("\x01", "\x1f", "\x7f", "\n"):
            with self.subTest(ch=repr(ch)):
                self.refused({"argv": [PY, "-c", "x" + ch], "form": "line", "stream": "stdout"},
                             '"argv" must be a list of one or more non-empty strings with no control character')
        self.put("inc-1", {"argv": [PY, "x\x85"], "form": "line", "stream": "stdout"})
        got, err = suite_check.read_suite(os.path.join(self.root, ".dev-flow", "inc-1", "suite.json"))
        self.assertEqual(err, "")

    def test_a_bom_before_the_object_is_still_refused(self):
        """DF-1 (kept limit): a UTF-8 BOM is `is not UTF-8 JSON`."""
        self.refused("﻿" + json.dumps({"argv": self.marker_cmd(), "form": "line", "stream": "stdout"}), "is not UTF-8 JSON")


class BatchDeclarations(StreamBase):
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.root, ".dev-flow"))
        with open(os.path.join(self.root, ".dev-flow", "00-increments.md"), "w", encoding="utf-8") as f:
            f.write(PLAN)

    def counting(self):
        script = f"import sys; open({self.marker!r}, 'a').write('x'); print('TESTS 2'); sys.stderr.write('TESTS 2\\n')"
        return [PY, "-c", script]

    def test_one_argv_with_two_declarations_is_a_gap_at_both_paths_and_not_run(self):
        """DF-1: one argv declared line/stdout in inc-1 and line/stderr in inc-2 names the other path in each gap and does not run."""
        self.put("inc-1", {"argv": self.counting(), "form": "line", "stream": "stdout"})
        self.put("inc-2", {"argv": self.counting(), "form": "line", "stream": "stderr"})
        code, out = self.run_sc("--batch", ".dev-flow")
        self.assertEqual(code, 1, out)
        gaps = [x for x in out.splitlines() if x.startswith("SUITE  ")]
        self.assertEqual(len(gaps), 2, out)
        self.assertIn(".dev-flow/inc-1/suite.json:", gaps[0])
        self.assertIn(".dev-flow/inc-2/suite.json", gaps[0])
        self.assertIn(".dev-flow/inc-2/suite.json:", gaps[1])
        self.assertIn(".dev-flow/inc-1/suite.json", gaps[1])
        self.assertFalse(os.path.exists(self.marker))

    def test_one_argv_with_the_same_pair_runs_once(self):
        """DF-1: two increments declaring the same argv with the same pair run it once and the count is not doubled."""
        for inc in ("inc-1", "inc-2"):
            self.put(inc, {"argv": self.counting(), "form": "line", "stream": "stdout"})
        code, out = self.run_sc("--batch", ".dev-flow")
        self.assertEqual(code, 0, out)
        with open(self.marker, encoding="utf-8") as f:
            self.assertEqual(f.read(), "x")
        self.assertEqual(out.splitlines()[-1], "suite_check: 2 test(s), 0 gap(s) · PASS")


class FailedRunsAreNoPass(StreamBase):
    """DF-1 F4: a status or summary that reports a failure is no pass, whatever the exit code the command returns."""

    def test_unittest_failed_status_with_exit_zero_is_a_gap(self):
        self.fails(writes(stderr="Ran 3 tests in 0.1s\n\nFAILED (failures=3)\n"), "unittest", "stderr", "status line is `FAILED`")

    def test_unittest_ok_status_with_exit_zero_passes(self):
        self.passes(writes(stderr="Ran 3 tests in 0.1s\n\nOK (skipped=1)\n"), "unittest", "stderr", 2)

    def test_unittest_ok_status_with_a_non_zero_exit_stays_a_fail(self):
        code = "import sys; sys.stderr.write('Ran 3 tests in 0.1s\\n\\nOK\\n'); sys.exit(1)"
        self.fails([PY, "-c", code], "unittest", "stderr", "the suite exited 1")

    def test_unittest_without_a_status_line_is_a_gap(self):
        self.fails(writes(stderr="Ran 3 tests in 0.1s\n"), "unittest", "stderr", "not unittest's status line")

    def test_pytest_failed_or_error_items_with_exit_zero_are_a_gap(self):
        for line in ("1 failed, 2 passed in 0.3s", "2 passed, 1 error in 0.3s", "2 passed, 2 errors in 0.3s"):
            with self.subTest(line=line):
                self.fails(writes(stdout=line + "\n"), "pytest", "stdout", "failed or error item")

    def test_pytest_green_with_exit_zero_passes(self):
        self.passes(writes(stdout="2 passed, 1 skipped in 0.3s\n"), "pytest", "stdout", 2)


if __name__ == "__main__":
    unittest.main()
