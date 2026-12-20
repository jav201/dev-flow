"""R-H060-037: a Python file of the source or tests folder that is added, changed or untracked since the base and cannot be judged
(a link, over 1048576 bytes, a syntax error, nested too deep, a NUL byte), or a test file over that size at the base, is one gap line;
the other files are still judged, and an unchanged test file over the size at the base is no gap.
"""
import os

import scan_check_base as sb
import kept_support as sup

LIMIT = 1048576
SIZE = "exceeds the 1048576-byte size limit"
BIG = b"#" * (LIMIT + 1)
BIG_TEST = "tests/test_big.py"


def line(path, fault):
    return f"TESTS  {path}: {fault}"


class Unjudged(sup.TestsRepo):
    def judge(self, files):
        """Write each file (path -> str or bytes) into the work tree and run the tests check; -> (exit code, its TESTS lines, all lines)."""
        for rel, data in files.items():
            self.write(rel, data)
        self.arrange()
        return self.run_gaps()

    def test_a_file_reached_through_a_symbolic_link_is_not_parsed(self):  # R-H060-037/1
        os.symlink("test_dial.py", os.path.join(self.root, "tests", "test_link.py"))
        self.arrange()
        self.assertIn(line("tests/test_link.py", "is not a regular file"), self.run_gaps()[1])

    def test_a_file_of_one_byte_over_the_limit_is_not_read(self):  # R-H060-037/2
        self.assertIn(line("src/big.py", SIZE), self.judge({"src/big.py": BIG})[1])

    def test_a_syntax_error_is_a_line_not_a_crash(self):  # R-H060-037/3
        code, found, _ = self.judge({"src/panel.py": "def (\n"})  # a tracked file changed since the base
        self.assertIn(line("src/panel.py", "does not parse"), found)
        self.assertEqual(code, 1)

    def test_a_chain_of_attribute_reads_nests_too_deep(self):  # R-H060-037/4
        found = self.judge({"src/deep.py": "x = a" + ".b" * 200000 + "\n"})[1]
        self.assertIn(line("src/deep.py", "nests too deep to be parsed"), found)

    def test_a_run_of_unary_minus_signs_nests_too_deep(self):  # R-H060-037/5: the parser raises a memory error
        found = self.judge({"src/neg.py": "x = " + "-" * 100000 + "1\n"})[1]
        self.assertIn(line("src/neg.py", "nests too deep to be parsed"), found)

    def test_every_file_is_judged_not_the_first_that_fails(self):  # R-H060-037/6
        files = {"tests/test_bad1.py": "def (\n", "src/bad2.py": "x = (\n", "src/big.py": BIG}
        found = self.judge(files)[1]
        for path, fault in (("tests/test_bad1.py", "does not parse"), ("src/bad2.py", "does not parse"), ("src/big.py", SIZE)):
            self.assertIn(line(path, fault), found)

    def test_a_nul_byte_in_a_source_is_a_line(self):  # R-H060-037/8
        found = self.judge({"src/nul.py": b"x = 1\x00\n"})[1]
        self.assertIn(line("src/nul.py", "does not parse"), found)

    def test_an_untracked_file_that_does_not_parse_is_judged_not_skipped(self):  # R-H060-037/9
        _, found, lines = self.judge({"tests/test_new.py": "def (\n"})
        self.assertIn(line("tests/test_new.py", "does not parse"), found)
        self.assertEqual(sb.counts(lines)["unparsed"], 0)  # a changed file is a gap, never counted as an unchanged one


class UnderLinkedFolder(sup.TestsRepo):
    def extra_base(self):
        return {"tests/unit/test_box.py": "import unittest\n\n\nclass Box(unittest.TestCase):\n    def test_box(self):\n        pass\n"}

    def test_a_python_file_under_a_folder_replaced_by_a_link_is_not_parsed(self):  # R-H060-037/11
        os.rename(os.path.join(self.root, "tests", "unit"), os.path.join(self.root, "tests", "unit_real"))
        os.symlink("unit_real", os.path.join(self.root, "tests", "unit"))
        self.arrange()
        self.assertIn(line("tests/unit/test_box.py", "is not a regular file"), self.run_gaps()[1])


class BigAtTheBase(sup.TestsRepo):
    def extra_base(self):
        return {BIG_TEST: BIG}  # a test file over the limit in the base commit

    def test_a_test_file_over_the_limit_at_the_base_that_is_deleted(self):  # R-H060-037/7
        os.remove(os.path.join(self.root, BIG_TEST))
        self.arrange()
        code, found, _ = self.run_gaps()
        self.assertIn(f"TESTS  {BIG_TEST} at the increment base: {SIZE}", found)
        self.assertEqual(code, 1)

    def test_an_unchanged_test_file_over_the_limit_at_the_base_is_no_gap(self):  # R-H060-037/10
        self.arrange()
        code, found, lines = self.run_gaps()
        self.assertEqual((code, found), (0, []))
        self.assertEqual(sb.counts(lines)["unparsed"], 1)
