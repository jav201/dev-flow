"""Python files unchanged since the increment base that the tests check cannot judge (R-H060-051): a file that does not parse, one over
the size limit, a symbolic link, one nested deeper than the parser follows. Each is in the increment base, so it is unchanged; the
check prints no line for it, counts it in `unparsed`, takes no import key from it (a test file reached only through it does not run)
and goes on to run the importers it can see."""
import unittest

import importers_base as ib
from importers_base import test_text

LIMIT = 1048576


class Judged(ib.ImporterRepo):
    """Shared assertions: the check passes, runs test_dial.py alone, and counts the unjudgeable file."""

    def outcome(self):
        self.touch("src/dial.py")
        code, lines = self.run_tests()
        return code, lines, ib.sb.counts(lines)

    def assert_skipped(self, unparsed=1):
        code, lines, counts = self.outcome()
        self.assertEqual((code, [x for x in lines if x.startswith("TESTS")]), (0, []))
        self.assertEqual((counts["unparsed"], counts["importers"], counts["importer_tests"]), (unparsed, 1, 1))


class DoesNotParse(Judged):
    BASE_FILES = {"src/broken.py": "x = (\n"}

    def test_r_h060_051_1_no_line_for_an_unchanged_file_that_does_not_parse(self):
        """R-H060-051/1: src/broken.py (a syntax error) is unchanged: no gap line, exit 0."""
        code, lines, _ = self.outcome()
        self.assertEqual((code, [x for x in lines if x.startswith("TESTS")]), (0, []))

    def test_r_h060_051_2_it_is_counted_in_unparsed(self):
        """R-H060-051/2: the same file is the one `unparsed` of the COUNTS line; the check ran test_dial.py (1 importer, 1 test)."""
        self.assert_skipped()


class OverTheLimit(Judged):
    BASE_FILES = {"src/big.py": "import dial\n" + "#" * (LIMIT + 1 - len("import dial\n")),
                  "tests/test_big.py": test_text(["import big"], fail=True)}

    def test_r_h060_051_3_the_import_keys_of_a_file_over_the_limit_are_not_read(self):
        """R-H060-051/3: src/big.py has 1048577 bytes and `import dial`: it carries no reach, so tests/test_big.py (which imports it) does not run."""
        self.assertEqual(len(self.BASE_FILES["src/big.py"]), LIMIT + 1)
        self.assert_skipped()


class SymbolicLink(Judged):
    BASE_FILES = {"extras/helper.py": "import dial\n", "tests/test_link.py": test_text(["import old_link"], fail=True)}
    BASE_LINKS = {"src/old_link.py": "../extras/helper.py"}

    def test_r_h060_051_4_a_link_is_not_followed_and_gives_no_import_key(self):
        """R-H060-051/4: src/old_link.py is a link to a file that imports dial: unparsed 1, and tests/test_link.py does not run."""
        self.assert_skipped()


class NestedTooDeep(Judged):
    BASE_FILES = {"src/deep.py": "x = a" + ".b" * 200000 + "\n"}

    def test_r_h060_051_5_a_file_nested_too_deep_does_not_stop_the_check(self):
        """R-H060-051/5: 200000 chained attribute reads (a recursion error for the parser): no traceback, unparsed 1, the importer runs."""
        self.assert_skipped()
        self.assertEqual(self.last.stderr, "")


if __name__ == "__main__":
    unittest.main()
