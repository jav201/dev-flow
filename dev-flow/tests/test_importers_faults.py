"""Faults of an importer run (R-H060-031) and of the suite.json it needs (R-H060-032): the lines the tests check prints and the runs
it makes or does not make. The runner is the stand-in of importers_base (a logged call per command) or a real unittest run."""
import os
import unittest

import kept_check_base as kb
import importers_base as ib
from importers_base import SUITE_FILE, test_text

SUITE_LINE = f"TESTS  {SUITE_FILE}: "
NO_COUNT = "the suite output shows no count of tests run in the unittest form, or the count is 0"
NO_KEY = 'has no "file_argv": add the command that runs one test file, with {file} for its base name, {stem} for its stem, or {path} for its path'
LIMIT = 1048576


class RunFaults(ib.ImporterRepo):
    def test_r_h060_031_1_a_run_that_exits_nonzero_is_a_gap_with_its_last_lines(self):
        """R-H060-031/1: exit 1, 20 output lines: the message, then the last 15 lines each indented by four spaces (T-408 shape)."""
        self.touch("src/dial.py")
        self.stub_suite("noisy")
        code, lines = self.run_tests()
        first = lines.index("TESTS  tests/test_dial.py: the suite exited 1")
        self.assertEqual(code, 1)
        self.assertEqual([x.startswith("    ") for x in lines[first + 1:first + 16]], [True] * 15)
        self.assertEqual(lines[first + 16], f"TESTS  tests/test_dial.py: {NO_COUNT}")
        self.assertIn("    noise 17", lines[first + 1:first + 16])
        self.assertNotIn("    noise 02", lines[first + 1:first + 16])

    def test_a_real_failing_test_file_is_a_gap_with_indented_lines(self):
        """R-H060-031/1: a real unittest run of a failing test file: exit 1, the message, indented output after it."""
        self.write("tests/test_bad.py", test_text(["import dial"], fail=True))
        code, lines = self.run_tests()
        at = lines.index("TESTS  tests/test_bad.py: the suite exited 1")
        self.assertEqual(code, 1)
        self.assertTrue(lines[at + 1].startswith("    "))

    def test_r_h060_031_2_a_run_that_counts_zero_tests_is_a_gap(self):
        """R-H060-031/2: exit 0, 0 tests counted: the importer is a gap."""
        self.touch("src/dial.py")
        self.stub_suite("zero")
        code, lines = self.run_tests()
        self.assertEqual((code, [x for x in lines if x.startswith("TESTS")]), (1, [f"TESTS  tests/test_dial.py: {NO_COUNT}"]))

    def test_r_h060_031_3_a_run_past_its_time_limit_is_a_gap(self):
        """R-H060-031/3: --timeout 1 and a runner that sleeps: the run is stopped and the gap says so (a timeout is never a pass)."""
        self.touch("src/dial.py")
        self.stub_suite("slow")
        code, lines = self.run_tests("--timeout", "1")
        self.assertEqual((code, [x for x in lines if x.startswith("TESTS")]), (1, ["TESTS  tests/test_dial.py: the suite timed out after 1 s"]))

    def test_r_h060_031_4_a_failing_importer_does_not_stop_the_next(self):
        """R-H060-031/4: test_a.py fails, test_b.py runs after it and passes (T-459)."""
        self.write("tests/test_a.py", test_text(["import dial"]))
        self.write("tests/test_b.py", test_text(["import dial"], tests=2))
        self.stub_suite("failfirst")
        code, lines = self.run_tests()
        self.assertEqual(self.call_names(), ["test_devflow_control_0.py", "test_a.py", "test_b.py"])
        self.assertEqual(self.named(lines), ["tests/test_a.py"])
        self.assertEqual((code, ib.sb.counts(lines)["importer_tests"]), (1, 1))


class SuiteFileFaults(ib.ImporterRepo):
    def gaps_with(self, raw=None):
        """Change dial, write the raw bytes as suite.json when given (else leave the one in place), run; -> (code, suite gap lines, lines)."""
        self.touch("src/dial.py")
        if raw is not None:
            self.write(SUITE_FILE, raw)
        code, lines = self.run_tests()
        return code, self.suite_gaps(lines), lines

    def test_r_h060_032_1_a_suite_with_no_file_argv_runs_no_importer(self):
        """R-H060-032/1: an importer and a suite.json with no file_argv: the one gap with the form to write, exit 1, nothing counted."""
        code, gaps, lines = self.gaps_with(kb.suite_text(file_argv=None))
        self.assertEqual((code, gaps), (1, [SUITE_LINE + NO_KEY]))
        self.assertEqual(ib.sb.counts(lines)["importer_tests"], 0)

    def test_r_h060_032_2_a_symbolic_link_at_suite_json(self):
        """R-H060-032/2: suite.json is a link to a good file: not read, `is not a regular file`."""
        os.rename(os.path.join(self.root, SUITE_FILE), os.path.join(self.root, "suite.real"))
        os.symlink(os.path.join(self.root, "suite.real"), os.path.join(self.root, SUITE_FILE))
        code, gaps, _ = self.gaps_with()
        self.assertEqual((code, gaps), (1, [SUITE_LINE + "is not a regular file"]))

    def test_r_h060_032_3_a_suite_of_one_byte_over_the_limit(self):
        """R-H060-032/3: a good suite.json padded to 1048577 bytes is refused, one padded to 1048576 bytes is read and passes."""
        text = kb.suite_text()
        code, gaps, _ = self.gaps_with(raw=text + " " * (LIMIT + 1 - len(text)))
        self.assertEqual((code, gaps), (1, [SUITE_LINE + "exceeds the 1048576-byte size limit"]))
        code, gaps, _ = self.gaps_with(raw=text + " " * (LIMIT - len(text)))
        self.assertEqual((code, gaps), (0, []))

    def test_r_h060_032_4_no_file_argv_is_asked_when_no_test_file_is_reached(self):
        """R-H060-032/4: a new src/lonely.py that no test reaches and a suite.json with no file_argv: exit 0, suite.json not read."""
        self.write("src/lonely.py", "VALUE = 1\n")
        self.write(SUITE_FILE, kb.suite_text(file_argv=None))
        code, lines = self.run_tests()
        self.assertEqual((code, [x for x in lines if x.startswith("TESTS")]), (0, []))

    def test_r_h060_032_5_a_missing_suite_json(self):
        """R-H060-032/5: no suite.json and an importer: `is missing`, exit 1."""
        os.remove(os.path.join(self.root, SUITE_FILE))
        code, gaps, _ = self.gaps_with()
        self.assertEqual((code, gaps), (1, [SUITE_LINE + "is missing"]))

    def test_r_h060_032_6_a_link_on_the_way_to_suite_json(self):
        """R-H060-032/6: the batch folder is a link to the folder that holds the suite.json: read through no link, `is not a regular file`."""
        link = f"{kb.BATCH}/link-v2"
        os.symlink(".", os.path.join(self.root, link))
        self.touch("src/dial.py")
        code, lines, _ = self.run_check("tests", "--batch", link, "--inc", kb.INC, "--src", kb.SRC, "--tests", kb.TESTS)
        self.assertEqual(code, 1, lines)
        self.assertIn(f"TESTS  {link}/{kb.INC}/suite.json: is not a regular file", lines)

    def test_a_suite_json_that_cannot_be_read(self):
        """R-H060-032 (message `cannot be read`): a suite.json with no read permission; skipped when this process can read it anyway."""
        path = os.path.join(self.root, SUITE_FILE)
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, 0o644)
        if os.access(path, os.R_OK):
            self.skipTest("this process reads a file with no permission")
        code, gaps, _ = self.gaps_with()
        self.assertEqual((code, gaps), (1, [SUITE_LINE + "cannot be read"]))

    def test_a_suite_json_out_of_form_is_refused_with_the_suite_check_message(self):
        """R-H060-032 (the message of the suite check for a form fault): a suite.json that is not UTF-8 JSON."""
        code, gaps, _ = self.gaps_with(raw=b"\xff")
        self.assertEqual((code, gaps), (1, [SUITE_LINE + "is not UTF-8 JSON"]))


if __name__ == "__main__":
    unittest.main()
