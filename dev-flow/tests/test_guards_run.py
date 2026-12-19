"""The guards check runs each guard of .dev-flow/guards.json (R-H060-026) and says why one fails (R-H060-027). Guards are one-line
Python programs that print their count; a guard that must show it ran writes its name to ran.log in its working folder."""
import errno
import os
import subprocess
import time
import unittest

from guards_base import DOT, GuardsRepo, PY, line_guard, marker, summary_of, unittest_guard

STDERR_RUN = "import sys; sys.stderr.write('Ran 3 tests in 0.001s\\n\\nOK\\n')"
STDOUT_RUN = "print('Ran 3 tests in 0.001s'); print(); print('OK')"
LOUD = ("import sys; print('\\n'.join('out %d' % i for i in range(1, 20))); print('TESTS 2'); sys.exit(1)")


class Run(GuardsRepo):
    def test_a_guard_runs_as_an_argument_list_with_no_shell(self):
        """R-H060-026/1: a shell would turn a program name with a space or an argument with a semicolon into other commands."""
        spaced = {"name": "spaced", "argv": ["echo TESTS 1"], "form": "line", "stream": "stdout"}
        self.ready(spaced)
        code, gaps = self.gap_lines()
        self.assertEqual(code, 1)
        self.assertEqual(len(gaps), 1, gaps)
        self.assertTrue(gaps[0].startswith("GUARD  spaced: the suite cannot start: "), gaps)
        sneaky = {"name": "sneaky", "argv": [PY, "-I", "-B", "-c", "print('TESTS 1')", "x; touch shell-marker"], "form": "line",
                  "stream": "stdout"}
        self.put(sneaky)
        self.assertEqual(self.gap_lines(), (0, []))
        self.assertFalse(os.path.exists(os.path.join(self.root, "shell-marker")))

    def test_a_guard_runs_from_the_repository_top_level(self):
        """R-H060-026/2: a path in a guard is a path from the top level, so the working folder of the check must not move it."""
        code = "import os; print('TESTS 1' if os.path.isdir('.git') and os.path.isdir('src') else 'TESTS 0')"
        self.ready(line_guard("here", code))
        self.assertEqual(self.gap_lines(), (0, []), "from the top level")
        got, lines, err = self.check_from("src")
        self.assertEqual((got, err, lines[:-2]), (0, "", []), "from a subfolder")
        self.assertEqual(self.counts()["guard_tests"], 1)

    def test_the_count_is_read_from_the_form_and_stream_the_guard_declares(self):
        """R-H060-026/3: output the guard writes on the other stream, or in another form, counts nothing."""
        self.ready(unittest_guard("quiet", STDERR_RUN, stream="stdout"))
        code, gaps = self.gap_lines()
        self.assertEqual(code, 1)
        self.assertEqual(len(gaps), 1, gaps)
        self.assertTrue(gaps[0].startswith("GUARD  quiet: the suite output shows no count of tests run in the unittest form"), gaps)
        self.put(unittest_guard("loud", STDOUT_RUN, stream="stderr"))
        code, gaps = self.gap_lines()
        self.assertEqual(code, 1)
        self.assertTrue(gaps[0].startswith("GUARD  loud: the suite output shows no count of tests run in the unittest form"), gaps)

    def test_a_guard_counts_in_the_stream_and_form_it_declares(self):
        """R-H060-026/3 (twin): the same words on the declared stream count, 3 tests, in each form."""
        pytest_run = {"name": "py", "argv": [PY, "-I", "-B", "-c", "print('=== 2 passed in 0.01s ===')"], "form": "pytest",
                      "stream": "stdout"}
        self.ready(unittest_guard("err", STDERR_RUN), unittest_guard("out", STDOUT_RUN, stream="stdout"), pytest_run)
        self.assertEqual(self.gap_lines(), (0, []))
        self.assertEqual(self.counts(), {"guards": 3, "guard_tests": 8, "guards_removed": 0})

    def test_an_empty_guards_list_runs_no_guard_and_passes(self):
        """R-H060-026/4: a repository with no law guard says so with an empty list; failing it would force a dummy guard."""
        self.ready()
        code, lines, err = self.guards()
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(lines, ['COUNTS {"guards": 0, "guard_tests": 0, "guards_removed": 0}',
                                 f"guards_check: 0 guard(s), 0 test(s), 0 removed, 0 gap(s) {DOT} PASS"])

    def test_every_guard_runs_in_the_order_of_the_file(self):
        """R-H060-026/5: a check that ran the first guard alone would let a broken second guard through."""
        self.ready(marker("zeta", 3), marker("alpha", 4), marker("mid", 5))
        self.assertEqual(self.gap_lines(), (0, []))
        self.assertEqual(self.ran(), ["zeta", "alpha", "mid"])
        self.assertEqual(self.counts(), {"guards": 3, "guard_tests": 12, "guards_removed": 0})
        self.assertEqual(summary_of(self.last.stdout.split("\n")[:-1]), f"guards_check: 3 guard(s), 12 test(s), 0 removed, 0 gap(s) {DOT} PASS")

    def test_a_guard_reads_a_closed_standard_input(self):
        """R-H060-026/6: a guard that waits for input would hang the stage; with the input closed it reads the end of file at once."""
        reads = line_guard("reader", "import sys; sys.stdin.read(); print('TESTS 1')")
        self.ready(reads)
        started = time.monotonic()
        code, lines = self.guards_open_stdin("--timeout", "20")
        self.assertEqual((code, lines[:-2]), (0, []), lines)
        self.assertLess(time.monotonic() - started, 15)


class Faults(GuardsRepo):
    def test_a_guard_that_exits_with_code_1_is_a_gap_with_its_last_15_lines(self):
        """R-H060-027/1: a failing guard fails the stage, and the operator reads why from its last lines without running it again."""
        self.ready(line_guard("loud", LOUD))
        code, gaps = self.gap_lines()
        shown = [f"out {i}" for i in range(1, 20)] + ["TESTS 2"]
        self.assertEqual(code, 1)
        self.assertEqual(gaps, ["GUARD  loud: the suite exited 1"] + ["    " + x for x in shown[-15:]])

    def test_a_guard_that_counts_no_test_is_a_gap(self):
        """R-H060-027/2: a guard whose runner found nothing to run protects nothing."""
        self.ready(unittest_guard("empty", "import sys; sys.stderr.write('Ran 0 tests in 0.000s\\n\\nOK\\n')"))
        code, gaps = self.gap_lines()
        self.assertEqual(code, 1)
        self.assertEqual(gaps, ["GUARD  empty: the suite output shows no count of tests run in the unittest form, or the count is 0"])

    def test_a_guard_past_its_time_limit_is_a_gap(self):
        """R-H060-027/3: a timeout is never a pass."""
        self.ready(line_guard("slow", "import time; time.sleep(60); print('TESTS 1')"))
        started = time.monotonic()
        code, gaps = self.gap_lines("--timeout", "1")
        self.assertEqual((code, gaps), (1, ["GUARD  slow: the suite timed out after 1 s"]))
        self.assertLess(time.monotonic() - started, 30)

    def test_a_failing_guard_does_not_stop_the_guards_after_it(self):
        """R-H060-027/4: one run shows every broken guard; a check that stopped at the first would need one run per fault."""
        self.ready(line_guard("bad-one", "import sys; print('TESTS 1'); sys.exit(1)"), marker("good", 2),
                   line_guard("bad-two", "import sys; print('TESTS 1'); sys.exit(2)"))
        code, gaps = self.gap_lines()
        self.assertEqual(code, 1)
        self.assertEqual([x for x in gaps if not x.startswith(" ")], ["GUARD  bad-one: the suite exited 1", "GUARD  bad-two: the suite exited 2"])
        self.assertEqual(self.ran(), ["good"])

    def test_a_guard_whose_program_does_not_exist_is_a_gap(self):
        """R-H060-027/5: a typo in a guard would otherwise read as a guard that passes."""
        self.ready({"name": "ghost", "argv": ["no-such-program-of-h2"], "form": "line", "stream": "stdout"})
        code, gaps = self.gap_lines()
        try:  # the text the platform gives for the same fault: the suite check prints it as is (Windows words it otherwise)
            subprocess.run(["no-such-program-of-h2"], stdin=subprocess.DEVNULL, capture_output=True)
            said = os.strerror(errno.ENOENT)
        except OSError as e:
            said = e.strerror
        self.assertEqual((code, gaps), (1, [f"GUARD  ghost: the suite cannot start: {said}"]))


if __name__ == "__main__":
    unittest.main()
