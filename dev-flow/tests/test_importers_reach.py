"""Which test files the tests check selects after a change (R-H060-030): every file below is a failing test file, so the files a
gap line names are exactly the files the check selected and ran. Each test changes one module of a chain committed at the
increment base and compares the selection with the one the rule gives (imports read from the parse tree, direct or through
other modules of either folder, or a string naming a reached file)."""
import unittest

import importers_base as ib
from importers_base import test_text

CORE = "VALUE = 1\n"


BASE_FILES = {
    "src/core1.py": CORE, "src/mid1.py": "import core1\n", "tests/test_c1.py": test_text(["import mid1"], fail=True),
    "src/core2.py": CORE, "tests/help2.py": "import core2\n", "tests/test_c2.py": test_text(["import help2"], fail=True),
    "src/core3.py": CORE, "tests/test_c3.py": test_text(strings=["src/core3.py"], fail=True),
    "src/core5.py": CORE, "tests/test_c5.py": test_text(["import core5"], fail=True),
    "tests/a/__init__.py": "", "tests/b/__init__.py": "", "tests/a/sub/__init__.py": "",
    "tests/a/common.py": CORE, "tests/b/common.py": CORE,
    "tests/a/test_x.py": test_text(["from . import common"], fail=True),
    "tests/b/test_y.py": test_text(["from . import common"], fail=True),
    "tests/a/sub/test_z.py": test_text(["from .. import common"], fail=True),
    "src/pkg/deep.py": CORE, "src/pkg2/__init__.py": "",
    "tests/test_c9a.py": test_text(["import src.pkg.deep"], fail=True),
    "tests/test_c9b.py": test_text(["from src.pkg import deep"], fail=True),
    "tests/test_c9c.py": test_text(["from src.pkg.deep import VALUE"], fail=True),
    "tests/help12.py": CORE, "tests/test_c12.py": test_text(["import help12"], fail=True),
    "src/core14.py": CORE, "src/run14.py": "import core14\n", "tests/test_c14.py": test_text(strings=["python", "src/run14.py"], fail=True),
    "src/core15.py": CORE, "tests/test_c15.py": test_text(["import importlib"], strings=["src.core15"], fail=True),
    "tests/test_c16a.py": test_text(strings=["__init__.py"], fail=True), "tests/test_c16b.py": test_text(["import src.pkg2"], fail=True),
}


class Reach(ib.ImporterRepo):
    BASE_FILES = BASE_FILES

    def selected(self, *touched):
        """Change the given tracked files and run the check; -> the test files its gap lines name."""
        for path in touched:
            self.touch(path)
        return self.named(self.run_tests()[1])

    def test_r_h060_030_1_a_module_reached_through_another_module(self):
        """R-H060-030/1: tests/test_c1.py imports mid1, which imports the changed core1: selected though it imports it by no direct line."""
        self.assertEqual(self.selected("src/core1.py"), ["tests/test_c1.py"])

    def test_r_h060_030_2_a_helper_of_the_tests_folder_carries_the_reach(self):
        """R-H060-030/2: the changed src/core2.py reaches tests/help2.py, which is no test file, and through it tests/test_c2.py."""
        self.assertEqual(self.selected("src/core2.py"), ["tests/test_c2.py"])

    def test_r_h060_030_3_a_string_that_names_the_changed_file(self):
        """R-H060-030/3: tests/test_c3.py holds the string src/core3.py and no import: selected by the base name core3.py."""
        self.assertEqual(self.selected("src/core3.py"), ["tests/test_c3.py"])

    def test_r_h060_030_4_an_untracked_changed_module(self):
        """R-H060-030/4: src/core4.py is new and untracked, tests/test_c4.py (untracked too) imports it: both are changed, the test runs."""
        self.write("src/core4.py", CORE)
        self.write("tests/test_c4.py", test_text(["import core4"], fail=True))
        self.assertEqual(self.named(self.run_tests()[1]), ["tests/test_c4.py"])

    def test_r_h060_030_5_a_module_deleted_since_the_base(self):
        """R-H060-030/5: src/core5.py is deleted, tests/test_c5.py still imports it: the test runs and fails (T-454)."""
        self.git("rm", "-q", "src/core5.py")
        self.assertEqual(self.named(self.run_tests()[1]), ["tests/test_c5.py"])

    def test_r_h060_030_8_a_relative_import_is_made_absolute_from_its_own_folder(self):
        """R-H060-030/8: tests/b/common.py changed; tests/a/test_x.py (a relative import of one dot) is in another folder and is not selected."""
        self.assertEqual(self.selected("tests/b/common.py"), ["tests/b/test_y.py"])

    def test_r_h060_030_8_two_dots_climb_one_folder(self):
        """R-H060-030/8: tests/a/common.py changed: tests/a/test_x.py (one dot) and tests/a/sub/test_z.py (two dots) are selected."""
        self.assertEqual(self.selected("tests/a/common.py"), ["tests/a/sub/test_z.py", "tests/a/test_x.py"])

    def test_r_h060_030_9_a_dotted_package_name(self):
        """R-H060-030/9: the module src/pkg/deep.py is named by import src.pkg.deep, from src.pkg import deep and from src.pkg.deep import X."""
        self.assertEqual(self.selected("src/pkg/deep.py"), ["tests/test_c9a.py", "tests/test_c9b.py", "tests/test_c9c.py"])

    def test_r_h060_030_10_a_change_committed_since_the_base(self):
        """R-H060-030/10: the change is committed and the work tree is clean: it is read against the base, not against HEAD."""
        self.touch("src/core1.py")
        self.commit("change core1")
        self.assertEqual(self.named(self.run_tests()[1]), ["tests/test_c1.py"])

    def test_r_h060_030_11_a_change_that_no_test_file_reaches(self):
        """R-H060-030/11: a new src/lonely.py that nothing imports: exit 0, no importer, no gap."""
        self.write("src/lonely.py", CORE)
        code, lines = self.run_tests()
        self.assertEqual((code, self.named(lines), ib.sb.counts(lines)["importers"]), (0, [], 0))
        self.assertEqual([x for x in lines if x.startswith("TESTS")], [])

    def test_r_h060_030_12_a_changed_helper_of_the_tests_folder(self):
        """R-H060-030/12: only tests/help12.py changed (no module of src): tests/test_c12.py, which imports it, is selected."""
        self.assertEqual(self.selected("tests/help12.py"), ["tests/test_c12.py"])

    def test_r_h060_030_13_a_changed_test_file_selects_itself(self):
        """R-H060-030/13: tests/test_dial.py is changed and runs, and a new untracked failing test file runs (2 importers)."""
        self.touch("tests/test_dial.py")
        self.write("tests/test_new13.py", test_text(fail=True))
        code, lines = self.run_tests()
        self.assertEqual(self.named(lines), ["tests/test_new13.py"])
        self.assertEqual(ib.sb.counts(lines)["importers"], 2)

    def test_r_h060_030_14_a_string_naming_a_script_that_imports_the_changed_module(self):
        """R-H060-030/14: core14.py is changed, src/run14.py imports it, tests/test_c14.py runs run14.py by name: selected."""
        self.assertEqual(self.selected("src/core14.py"), ["tests/test_c14.py"])

    def test_r_h060_030_15_a_string_equal_to_a_dotted_module_name(self):
        """R-H060-030/15: tests/test_c15.py holds the string src.core15 (a module loaded by a constant name): selected."""
        self.assertEqual(self.selected("src/core15.py"), ["tests/test_c15.py"])

    def test_r_h060_030_16_the_string_dunder_init_names_no_module(self):
        """R-H060-030/16: src/pkg2/__init__.py changed: tests/test_c16a.py holds the string __init__.py and is not selected; test_c16b.py imports src.pkg2."""
        self.assertEqual(self.selected("src/pkg2/__init__.py"), ["tests/test_c16b.py"])


if __name__ == "__main__":
    unittest.main()
