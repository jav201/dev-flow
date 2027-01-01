"""The argument lists of suite.json (R-H060-033): `argv` refuses the argument control characters, `file_argv` is a list of non-empty
strings with no control character and one placeholder written once. The same file is refused by the suite check and by the tests
check, with the same message on the read-fault line of each, and no command it declares runs. Control characters are built at run time."""
import json
import os
import subprocess
import sys
import unittest

import kept_check_base as kb
import importers_base as ib
from importers_base import SUITE_FILE

PY = [sys.executable, "-I", "-B"]
ARGV_MSG = '"argv" must be a list of one or more non-empty strings with no control character'
FILE_MSG = '"file_argv" must be a list of non-empty strings with no control character and one placeholder, {file}, {path} or {stem}, written once'
COUNT = "import sys; sys.stderr.write('Ran 1 test in 0.001s' + chr(10) * 2 + 'OK' + chr(10))"
SENTINEL = "tools/ran.txt"
MARK = "import sys; open(sys.argv[1], 'w').close()"
BAD_FILE_ARGV = {
    "none": [*PY, "-m", "unittest"],
    "two items": [*PY, "{file}", "{file}"],
    "nul": [*PY, "-p", "{file}" + chr(0)],
    "twice in one item": [*PY, "{file}{file}"],
    "both": [*PY, "{file}", "{path}"],
}


class SuiteForms(ib.ImporterRepo):
    def suite_lines(self):
        """Run the suite check on the toy increment; -> (exit code, its standard output lines)."""
        run = subprocess.run([*PY, os.path.join(kb.SCRIPTS, "suite_check.py"), kb.INC_DIR], cwd=self.root, env=self.env,
                             capture_output=True, text=True, encoding="utf-8")
        return run.returncode, run.stdout.split("\n")[:-1]

    def refuse(self, suite, message, suite_check=True):
        """The tests check (one importer) and the suite check refuse this suite.json with the message and run nothing; no marker file."""
        self.write(SUITE_FILE, json.dumps(suite))
        self.touch("src/dial.py")
        code, lines = self.run_tests()
        self.assertEqual((code, self.suite_gaps(lines)), (1, [f"TESTS  {SUITE_FILE}: {message}"]))
        self.assertEqual(self.named(lines), [])
        if suite_check:
            code, lines = self.suite_lines()
            self.assertEqual((code, lines[0]), (1, f"SUITE  {SUITE_FILE}: {message}"))
        self.assertFalse(os.path.exists(os.path.join(self.root, SENTINEL)))

    def with_file_argv(self, key):
        """A suite whose file_argv writes the marker file when it runs: a command that must not run."""
        marker = [*PY, "-c", MARK, os.path.join(self.root, SENTINEL)]
        os.makedirs(os.path.join(self.root, "tools"), exist_ok=True)
        argv = BAD_FILE_ARGV[key]
        return {"argv": kb.UNITTEST, "form": "unittest", "stream": "stderr", "file_argv": marker + argv}

    def test_r_h060_033_1_a_file_argv_with_no_placeholder(self):
        """R-H060-033/1: no {file} and no {path}: refused."""
        self.refuse(self.with_file_argv("none"), FILE_MSG)

    def test_r_h060_033_2_the_placeholder_in_two_items(self):
        """R-H060-033/2: {file} in two items: refused."""
        self.refuse(self.with_file_argv("two items"), FILE_MSG)

    def test_r_h060_033_3_an_empty_list(self):
        """R-H060-033/3: file_argv [] is refused."""
        self.refuse({"argv": kb.UNITTEST, "form": "unittest", "stream": "stderr", "file_argv": []}, FILE_MSG)

    def test_r_h060_033_4_a_nul_character_in_a_file_argv_item(self):
        """R-H060-033/4: an item that holds a NUL character: refused."""
        self.refuse(self.with_file_argv("nul"), FILE_MSG)

    def test_r_h060_033_5_a_good_file_argv_beside_argv_form_and_stream(self):
        """R-H060-033/5: the five keys of kept_check_base.suite_text are read by both checks: no gap, both pass."""
        self.touch("src/dial.py")
        code, lines = self.run_tests()
        self.assertEqual((code, [x for x in lines if x.startswith("TESTS")]), (0, []))
        code, lines = self.suite_lines()
        self.assertEqual((code, lines[-1]), (0, "suite_check: 1 test(s), 0 gap(s) · PASS"))

    def test_r_h060_033_6_the_placeholder_twice_in_one_item(self):
        """R-H060-033/6: the item {file}{file}: refused."""
        self.refuse(self.with_file_argv("twice in one item"), FILE_MSG)

    def test_r_h060_033_7_the_suite_check_refuses_a_nul_in_argv_and_runs_nothing(self):
        """R-H060-033/7: an argv item that holds a NUL character is the read-fault line of the suite check, and no command runs."""
        argv = [*PY, "-c", MARK, os.path.join(self.root, SENTINEL), "x" + chr(0)]
        self.write(SUITE_FILE, kb.suite_text(argv=argv))
        os.makedirs(os.path.join(self.root, "tools"), exist_ok=True)
        code, lines = self.suite_lines()
        self.assertEqual((code, lines[0]), (1, f"SUITE  {SUITE_FILE}: {ARGV_MSG}"))
        self.assertFalse(os.path.exists(os.path.join(self.root, SENTINEL)))

    def test_r_h060_033_8_the_suite_check_refuses_an_argv_item_with_delete(self):
        """R-H060-033/8: an argv item with U+007F is refused as well."""
        self.write(SUITE_FILE, kb.suite_text(argv=[*PY, "-c", "pass", "x" + chr(0x7F)]))
        code, lines = self.suite_lines()
        self.assertEqual((code, lines[0]), (1, f"SUITE  {SUITE_FILE}: {ARGV_MSG}"))

    def test_r_h060_033_9_the_tests_check_refuses_an_escape_in_argv(self):
        """R-H060-033/9: an argv item with U+001B in a suite.json read by the tests check with one importer (T-556); nothing runs."""
        suite = {"argv": [*PY, "-c", "pass", "x" + chr(0x1B)], "form": "unittest", "stream": "stderr", "file_argv": kb.FILE_ARGV}
        self.refuse(suite, ARGV_MSG, suite_check=False)

    def test_r_h060_033_10_u0085_is_no_argument_control_character(self):
        """R-H060-033/10: an argv item with U+0085 is accepted by both checks: the suite check runs it and passes."""
        argv = [*PY, "-c", COUNT, chr(0x85)]
        self.write(SUITE_FILE, kb.suite_text(argv=argv))
        self.touch("src/dial.py")
        code, lines = self.run_tests()
        self.assertEqual((code, self.suite_gaps(lines)), (0, []))
        code, lines = self.suite_lines()
        self.assertEqual((code, lines[-1]), (0, "suite_check: 1 test(s), 0 gap(s) · PASS"))

    def test_r_h060_033_11_both_placeholders(self):
        """R-H060-033/11: {file} in one item and {path} in another: refused."""
        self.refuse(self.with_file_argv("both"), FILE_MSG)

    def test_r_h060_033_12_a_file_argv_with_path_alone(self):
        """R-H060-033/12: file_argv holding {path} alone is read, and the importer runs through it from the top level."""
        self.write(SUITE_FILE, kb.suite_text(file_argv=kb.PATH_ARGV))
        self.touch("src/dial.py")
        code, lines = self.run_tests()
        self.assertEqual((code, self.suite_gaps(lines), ib.sb.counts(lines)["importer_tests"]), (0, [], 1))


if __name__ == "__main__":
    unittest.main()
