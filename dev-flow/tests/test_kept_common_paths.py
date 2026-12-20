"""R-H060-043: what a check prints about a path, a key or a reason carries no control, bidirectional or home-path text.

Why it matters: a file name is chosen by whoever writes the repository; printed raw, a newline forges a second output line, U+202E
reverses what the reader sees, and an account home path leaks a name into a log that is kept. Each such character prints as `?` and
each account home path as `<masked>`. The hostile names are built at run time with escapes; the source holds no raw control or
bidirectional character and no home path.
"""
import os
import unittest

import kept_check_base as kb
import scan_check_base as base
import kept_common_support as sup

SHAPES = ("posix", "mac", "wsl", "gitbash", "drive")


class Printed(sup.CommonRepo):
    """Changed Python files that do not parse give one gap line each, whose path is printed."""

    def hostile(self, names):
        """Write each name (under src) as an unparsable untracked file; -> the lines the tests check prints."""
        for name in names:
            self.write(f"{kb.SRC}/{name}", sup.BROKEN)
        code, lines, _ = self.check("tests")
        self.assertEqual(code, 1, lines)
        return lines

    @unittest.skipIf(os.name == "nt", "Windows refuses a newline in a file name")
    def test_a_newline_in_a_file_name_is_printed_as_a_question_mark(self):
        """R-H060-043/1 and /4: the name `a<LF>b.py` gives one line with `a?b.py`, not two lines (mutant: prints it raw; splits names on LF)."""
        lines = self.hostile(["a\nb.py"])
        self.assertIn(f"TESTS  {kb.SRC}/a?b.py: does not parse", lines)
        self.assertEqual(len(sup.gap_lines(lines)), 1, lines)

    def test_each_hostile_character_is_replaced(self):
        """R-H060-043/2: U+202A to U+202E, U+2066 to U+2069 and control characters print as `?` (mutant: prints U+202E as it is)."""
        chars = ["\u202a", "\u202b", "\u202c", "\u202d", "\u202e", "\u2066", "\u2067", "\u2068", "\u2069", "\x1b", "\x7f", "\x85", "\t"]
        refused = ("\x1b", "\t")  # Windows refuses characters 0-31 in a file name
        names = [f"n{i}{c}x.py" for i, c in enumerate(chars) if os.name != "nt" or c not in refused]
        lines = self.hostile(names)
        for i in range(len(chars)):
            if os.name == "nt" and chars[i] in refused:
                continue
            with self.subTest(code=hex(ord(chars[i]))):
                self.assertIn(f"TESTS  {kb.SRC}/n{i}?x.py: does not parse", lines)
        self.assertEqual([x for x in lines if any(c in x for c in chars)], [])

    def test_a_home_path_given_on_the_command_line_is_masked(self):
        """R-H060-043/3: a home path in --batch or --src prints as `<masked>` and the account name never reaches the output."""
        for shape in ("posix", "mac"):
            path = base.home(shape, tail="/elsewhere")
            with self.subTest(shape=shape, option="--batch"):
                code, lines, _ = self.run_check("guards", "--batch", path, "--inc", kb.INC)
                self.assertEqual(sup.gap_lines(lines), [sup.fault("guards", "<masked>/elsewhere is outside the repository")], lines)
            with self.subTest(shape=shape, option="--src"):
                code, lines, _ = self.run_check("tests", "--batch", kb.BATCH, "--inc", kb.INC, "--src", path, "--tests", kb.TESTS)
                self.assertEqual(sup.gap_lines(lines), [sup.fault("tests", "<masked>/elsewhere is outside the repository")], lines)
        for shape in SHAPES:
            with self.subTest(shape=shape, name="hidden"):
                path = base.home(shape, tail="/elsewhere")
                _, lines, err = self.run_check("tests", "--batch", kb.BATCH, "--inc", kb.INC, "--src", path, "--tests", kb.TESTS)
                self.assertNotIn(base.NAME, "\n".join(lines) + err)

    def test_a_control_character_of_a_key_written_twice_is_replaced(self):
        """R-H060-043/5: a key with ESC and U+202E written twice in the guards file prints with `?` in place of both."""
        self.ready(commit=False)
        self.write(kb.GUARDS, '{"a\\u001b\\u202eb": 1, "a\\u001b\\u202eb": 2}')
        self.commit("twice")
        code, lines, _ = self.check("guards")
        self.assertEqual(code, 1, lines)
        self.assertEqual(sup.gap_lines(lines), [f'GUARD  {kb.GUARDS}: writes the key "a??b" twice'], lines)


if __name__ == "__main__":
    unittest.main()
