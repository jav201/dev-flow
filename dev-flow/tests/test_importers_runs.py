"""How the tests check runs the importer test files it selected (R-H060-030/6, /7, /17, R-H060-055, R-H060-056, R-H060-057): the file_argv
of the toy suite is a stand-in runner that logs each call (name and working folder), so a test sees the commands the check ran, in
which order, from which folder, and what the check printed about them."""
import os
import unittest

import importers_base as ib
from importers_base import SUITE_FILE, test_text

CONTROL = "test_devflow_control_{}.py"
SHARED = "tests/legacy/test_dial.py"
IGNORED = f"TESTS  {SUITE_FILE}: file_argv ran 12 test(s) for a test file that does not exist, so it does not run the file it is given"
CANNOT = "TESTS  {}: {{file}} cannot name this test file alone (its base name is shared or holds *, ? or [): write {{path}} in file_argv"


class Runs(ib.ImporterRepo):
    BASE_FILES = {"tests/test_devflow_control_0.py": test_text()}

    def test_r_h060_030_6_each_importer_runs_in_its_own_command_in_path_order(self):
        """R-H060-030/6: two new test files and test_dial.py reach dial: one control run, then one run per file, in path order."""
        self.touch("src/dial.py")
        self.write("tests/test_two.py", test_text(["import dial"], tests=2))
        self.write("tests/test_one.py", test_text(["import dial"]))
        self.stub_suite("ok")
        code, lines = self.run_tests()
        self.assertEqual(self.call_names(), [CONTROL.format(1), "test_dial.py", "test_one.py", "test_two.py"])
        self.assertEqual((code, ib.sb.counts(lines)["importer_tests"]), (0, 3))

    def test_r_h060_030_7_a_module_of_the_tests_folder_that_is_no_test_file_never_runs(self):
        """R-H060-030/7: helper.py and check_dial.py import the changed dial and reach it, but their names do not start with test."""
        self.touch("src/dial.py")
        self.write("tests/helper.py", "import dial\n")
        self.write("tests/check_dial.py", "import dial\n")
        self.stub_suite("ok")
        self.run_tests()
        self.assertEqual(self.call_names(), [CONTROL.format(1), "test_dial.py"])

    def test_r_h060_030_17_a_path_command_runs_from_the_top_level(self):
        """R-H060-030/17: run from the subfolder src, the {path} command and its control run have the repository top level as working folder."""
        self.touch("src/dial.py")
        self.stub_suite("ok", "{path}")
        code, lines = self.from_folder("src")
        self.assertEqual(self.call_names(), [f"tests/{CONTROL.format(1)}", "tests/test_dial.py"])
        self.assertEqual({c["cwd"] for c in self.calls()}, {os.path.realpath(self.root)})
        self.assertEqual(code, 0, lines)

    def test_r_h060_056_1_a_control_run_comes_first(self):
        """R-H060-056/1: the first call is the control run, with a name no test file has."""
        self.touch("src/dial.py")
        self.stub_suite("ok")
        self.run_tests()
        self.assertEqual(self.call_names()[0], CONTROL.format(1))
        self.assertEqual(len(self.calls()), 2)

    def test_r_h060_056_2_the_control_name_is_that_of_no_python_file_of_the_tests_folder(self):
        """R-H060-056/2: tests/test_devflow_control_0.py exists, so the control names test_devflow_control_1.py (in the tests folder under {path})."""
        self.touch("src/dial.py")
        self.stub_suite("ok")
        self.run_tests()
        self.assertEqual(self.call_names()[0], CONTROL.format(1))
        os.remove(os.path.join(self.root, "tools", "calls.log"))
        self.stub_suite("ok", "{path}")
        self.run_tests()
        self.assertEqual(self.call_names()[0], f"tests/{CONTROL.format(1)}")

    def test_r_h060_056_3_no_control_run_when_no_test_file_is_reached(self):
        """R-H060-056/3: a change that no test file reaches makes no run at all, the control run included."""
        self.write("src/lonely.py", "VALUE = 1\n")
        self.stub_suite("ok")
        code, _ = self.run_tests()
        self.assertEqual((code, self.calls()), (0, []))

    def test_r_h060_057_1_a_control_that_counts_tests_stops_the_importers(self):
        """R-H060-057/1: file_argv that ignores its placeholder ran 12 tests for a file that does not exist: that gap, no importer run."""
        self.touch("src/dial.py")
        self.stub_suite("ignore")
        code, lines = self.run_tests()
        self.assertEqual(code, 1)
        self.assertEqual(self.suite_gaps(lines), [IGNORED])
        self.assertEqual(self.call_names(), [CONTROL.format(1)])

    def test_r_h060_057_2_a_control_that_counts_nothing_and_fails_is_no_gap(self):
        """R-H060-057/2: the control exits 5 and counts 0 tests (NO TESTS RAN): no gap, and the importer runs (T-595)."""
        self.touch("src/dial.py")
        self.stub_suite("nocount")
        code, lines = self.run_tests()
        self.assertEqual((code, [x for x in lines if x.startswith("TESTS")]), (0, []))
        self.assertEqual(self.call_names(), [CONTROL.format(1), "test_dial.py"])

    def test_r_h060_057_3_no_importer_runs_after_a_control_that_counted_tests(self):
        """R-H060-057/3: two importers, a control run that counted tests: one call only, importer_tests 0."""
        self.touch("src/dial.py")
        self.write("tests/test_two.py", test_text(["import dial"]))
        self.stub_suite("ignore")
        _, lines = self.run_tests()
        self.assertEqual(self.call_names(), [CONTROL.format(1)])
        self.assertEqual(ib.sb.counts(lines)["importer_tests"], 0)


class SharedNames(ib.ImporterRepo):
    BASE_FILES = {SHARED: test_text()}

    def test_r_h060_055_1_a_shared_base_name_cannot_be_named_by_file(self):
        """R-H060-055/1: tests/legacy/test_dial.py has the base name of tests/test_dial.py: the gap, and no run (no importer is left)."""
        self.touch("src/dial.py")
        self.stub_suite("ok")
        code, lines = self.run_tests()
        self.assertEqual(code, 1)
        self.assertEqual([x for x in lines if x.startswith("TESTS")], [CANNOT.format("tests/test_dial.py")])
        self.assertEqual(self.calls(), [])

    def test_r_h060_055_2_a_base_name_with_a_pattern_character(self):
        """R-H060-055/2: test_[1].py, test_a*.py and test_?.py reach dial: each is a gap and none runs under {file}."""
        names = ["test_[1].py"] if os.name == "nt" else ["test_[1].py", "test_a*.py", "test_?.py"]  # Windows refuses * and ? in a file name
        for name in names:
            self.write(f"tests/{name}", test_text(["import dial"]))
        self.stub_suite("ok")
        _, lines = self.run_tests()
        self.assertEqual([x for x in lines if x.startswith("TESTS")], [CANNOT.format(f"tests/{n}") for n in sorted(names)])
        self.assertEqual(self.calls(), [])

    def test_r_h060_055_3_a_shared_base_name_is_no_gap_under_path(self):
        """R-H060-055/3: with {path} the same files run: control run, then tests/test_dial.py by its path (T-593)."""
        self.touch("src/dial.py")
        self.stub_suite("ok", "{path}")
        code, lines = self.run_tests()
        self.assertEqual((code, [x for x in lines if x.startswith("TESTS")]), (0, []))
        self.assertEqual(self.call_names(), [f"tests/{CONTROL.format(0)}", "tests/test_dial.py"])

    def test_r_h060_055_4_a_unique_base_name_runs_beside_a_shared_one(self):
        """R-H060-055/4: test_unique.py runs, only the shared test_dial.py is a gap."""
        self.touch("src/dial.py")
        self.write("tests/test_unique.py", test_text(["import dial"]))
        self.stub_suite("ok")
        _, lines = self.run_tests()
        self.assertEqual([x for x in lines if x.startswith("TESTS")], [CANNOT.format("tests/test_dial.py")])
        self.assertEqual(self.call_names(), [CONTROL.format(0), "test_unique.py"])
        self.assertEqual(ib.sb.counts(lines)["importer_tests"], 1)


if __name__ == "__main__":
    unittest.main()
