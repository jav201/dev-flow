"""The pure rules behind the importer selection (R-H060-030, R-H060-051): module names, the import keys and strings read from a parse
tree, and the reach to a fixed point. The examples are those of the graph (T-317 to T-337); no git and no file system."""
import sys
import unittest

import kept_check_base as kb

sys.path.insert(0, kb.SCRIPTS)
import kept_rules  # noqa: E402


class ModuleNames(unittest.TestCase):
    def test_r_h060_030_names_of_a_module_file(self):
        """R-H060-030 (T-330, T-331): a path gives its dotted name and each dotted tail."""
        self.assertEqual(kept_rules.module_names("src/dial.py"), {"src.dial", "dial"})
        self.assertEqual(kept_rules.module_names("dev-flow/scripts/scan_check.py"),
                         {"dev-flow.scripts.scan_check", "scripts.scan_check", "scan_check"})

    def test_r_h060_030_names_of_a_package_file(self):
        """R-H060-030 (T-332): src/knobs/__init__.py is named src.knobs and knobs, never __init__."""
        self.assertEqual(kept_rules.module_names("src/knobs/__init__.py"), {"src.knobs", "knobs"})


class ImportKeys(unittest.TestCase):
    def keys(self, text, path="tests/test_dial.py"):
        imports, strings, tree, fault = kept_rules.parse_source(text.encode("utf-8"), path)
        return imports, strings, fault

    def test_r_h060_030_9_a_dotted_import_gives_each_head(self):
        """R-H060-030/9 (T-317, T-318): import src.dial and from src import dial give src and src.dial."""
        self.assertEqual(self.keys("import src.dial\n")[0], {"src", "src.dial"})
        self.assertEqual(self.keys("from src import dial\n")[0], {"src", "src.dial"})

    def test_r_h060_030_8_a_relative_import_is_resolved_from_the_folder_of_the_file(self):
        """R-H060-030/8 (T-319, T-320): relative imports of tests/unit/test_box.py are made absolute from tests/unit."""
        path = "tests/unit/test_box.py"
        self.assertEqual(self.keys("from .helpers import box\n", path)[0], {"tests", "tests.unit", "tests.unit.helpers", "tests.unit.helpers.box"})
        self.assertEqual(self.keys("from .. import box\n", path)[0], {"tests", "tests.box"})

    def test_r_h060_030_an_import_inside_a_function_body(self):
        """R-H060-030 (T-321): an import anywhere in the file counts."""
        self.assertIn("src.knob", self.keys("def f():\n    import src.knob\n")[0])

    def test_r_h060_030_strings_keep_the_text_after_the_last_separator(self):
        """R-H060-030 (T-322, T-323): a string constant gives the part after its last slash or backslash."""
        self.assertEqual(self.keys('RUN = os.path.join(HERE, "scripts/dial.py")\n')[1], {"dial.py"})
        self.assertIn("dial.py", self.keys("X = 'sub" + chr(92) + "dial.py'\n")[1])

    def test_r_h060_051_a_source_that_does_not_parse_has_a_fault(self):
        """R-H060-051 (T-324, T-327, T-328): a syntax error, a NUL byte and an unknown coding line: fault `does not parse`, no keys."""
        for text in ("x = (\n", "x = 1" + chr(0) + "\n", "# -*- coding: klingon -*-\n"):
            imports, strings, fault = self.keys(text)
            self.assertEqual((imports, strings, fault), (set(), set(), "does not parse"), text)

    def test_r_h060_051_a_source_nested_too_deep_has_a_fault(self):
        """R-H060-051 (T-325, T-326): chained attributes (recursion) and minus signs (memory): `nests too deep to be parsed`."""
        for text in ("x = a" + ".b" * 200000 + "\n", "x = " + "-" * 100000 + "1\n"):
            self.assertEqual(self.keys(text)[2], "nests too deep to be parsed")


class Reach(unittest.TestCase):
    def reached(self, changed, found):
        return kept_rules.importers(changed, found, "tests")

    def test_r_h060_030_1_two_steps(self):
        """R-H060-030/1 (T-334): a source module between the changed one and the test file carries the reach."""
        found = {"src/dial.py": (set(), set(), set(), {}), "src/panel.py": ({"src.dial"}, set(), set(), {}),
                 "tests/test_panel.py": ({"src.panel"}, set(), set(), {})}
        self.assertEqual(self.reached(["src/dial.py"], found), ["tests/test_panel.py"])

    def test_r_h060_030_2_a_helper_of_the_tests_folder(self):
        """R-H060-030/2 (T-335): tests/helpers.py carries the reach and is no test file."""
        found = {"src/dial.py": (set(), set(), set(), {}), "tests/helpers.py": ({"dial"}, set(), set(), {}),
                 "tests/test_face.py": ({"helpers"}, set(), set(), {})}
        self.assertEqual(self.reached(["src/dial.py"], found), ["tests/test_face.py"])

    def test_r_h060_030_3_a_string(self):
        """R-H060-030/3 (T-336): a test file with the string dial.py and no import is reached."""
        found = {"src/dial.py": (set(), set(), set(), {}), "tests/test_cli.py": (set(), {"dial.py"}, set(), {})}
        self.assertEqual(self.reached(["src/dial.py"], found), ["tests/test_cli.py"])

    def test_r_h060_030_11_a_test_file_that_imports_something_else(self):
        """R-H060-030/11 (T-337): tests/test_knob.py imports src.knob alone: not reached."""
        found = {"src/dial.py": (set(), set(), set(), {}), "tests/test_knob.py": ({"src.knob"}, set(), set(), {})}
        self.assertEqual(self.reached(["src/dial.py"], found), [])

    def test_r_h060_030_15_a_dotted_name_string_and_16_the_init_base_name(self):
        """R-H060-030/15, /16: the string src.dial names the module; the string __init__.py names no package file."""
        found = {"src/dial.py": (set(), set(), set(), {}), "src/knobs/__init__.py": (set(), set(), set(), {}),
                 "tests/test_dyn.py": (set(), {"src.dial"}, set(), {}), "tests/test_init.py": (set(), {"__init__.py"}, set(), {})}
        self.assertEqual(self.reached(["src/dial.py", "src/knobs/__init__.py"], found), ["tests/test_dyn.py"])


if __name__ == "__main__":
    unittest.main()
