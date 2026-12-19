"""R-H060-066: a path that a check of increment h3 prints carries no control, bidirectional, invalid-UTF-8 or home-path text.

Why it matters: a file name is chosen by whoever writes the repository; printed raw, a newline forges a second output line, U+202E
reverses what the reader sees, a byte that is not UTF-8 breaks the log that keeps the output and an account home path leaks a name.
Each such character and byte prints as `?` and each account home path as `<masked>`. Hostile names are built at run time with escapes
(the source holds no raw control or bidirectional character and no home path). Both checks are driven as the stage runner drives them.
"""
import os
import unittest

import h3_common_support as sup
import scan_check_base as base

NOT_ON_WINDOWS = unittest.skipIf(sup.WINDOWS, "a file name with a control character or a byte that is not UTF-8 cannot be made on Windows")
BIDI = ["\u202a", "\u202b", "\u202c", "\u202d", "\u202e", "\u2066", "\u2067", "\u2068", "\u2069"]
CONTROLS = ["\x01", "\x07", "\x1b", "\t", "\r", "\x7f", "\x85", "\n"]


class TreePaths(sup.Common):
    """The tree check prints the path of each untracked file it names."""

    def setUp(self):
        super().setUp()
        self.clean()

    def untracked(self, *names):
        """Write each name as an untracked file; -> the lines of the tree check, which must exit 1 with one gap line per name."""
        for name in names:
            self.write(name, "x\n")
        code, lines, err = self.tree()
        self.assertEqual((code, err, len(lines)), (1, "", len(names) + 2), lines)
        return lines

    @NOT_ON_WINDOWS
    def test_a_newline_in_an_untracked_name_prints_as_a_question_mark(self):
        """R-H060-066/1: the name `a<LF>b.txt` gives one line with `a?b.txt`, not two lines (mutant: prints the newline as it is)."""
        lines = self.untracked("a\nb.txt")
        self.assertEqual(lines, ["TREE  a?b.txt: untracked", sup.tree_counts(1, 0), sup.tree_summary(1, 0, 1)])

    @NOT_ON_WINDOWS
    def test_a_byte_that_is_not_utf8_is_never_written_to_standard_output(self):
        """R-H060-066/3: the name `x<0xFF>.txt` prints as `x?.txt` and standard output holds no 0xFF byte (mutant: writes the byte)."""
        with open(os.path.join(os.fsencode(self.root), b"x\xff.txt"), "wb") as f:
            f.write(b"x\n")
        code, lines, err = self.tree()
        self.assertEqual((code, err), (1, ""), lines)
        self.assertEqual(lines[0], "TREE  x?.txt: untracked")
        self.assertNotIn(b"\xff", self.last.stdout)

    def test_each_bidirectional_character_is_replaced(self):
        """R-H060-066/2 and /4: U+202A to U+202E and U+2066 to U+2069 print as `?` (mutants: print U+202E, or U+2066, as they are)."""
        names = [f"n{i}{c}x.txt" for i, c in enumerate(BIDI)]
        lines = self.untracked(*names)
        self.assertEqual(sorted(lines[:-2]), sorted(f"TREE  n{i}?x.txt: untracked" for i in range(len(BIDI))))
        self.assertEqual([x for x in lines if any(c in x for c in BIDI)], [])

    @NOT_ON_WINDOWS
    def test_each_control_character_is_replaced(self):
        """R-H060-066/1: control characters, U+007F and U+0085 included, print as `?` and add no line (mutant: prints one as it is)."""
        names = [f"c{i}{c}x.txt" for i, c in enumerate(CONTROLS)]
        lines = self.untracked(*names)
        self.assertEqual(sorted(lines[:-2]), sorted(f"TREE  c{i}?x.txt: untracked" for i in range(len(CONTROLS))))

    def test_an_account_home_path_inside_a_name_prints_as_masked(self):
        """R-H060-066: a home path inside an untracked path prints as `<masked>` and the account name never reaches the output."""
        lines = self.untracked("x)" + base.home("posix", tail="/a.txt"))
        self.assertEqual(lines[0], "TREE  x)<masked>/a.txt: untracked")
        self.assertNotIn(base.NAME, "\n".join(lines) + self.last.stderr.decode("utf-8", "replace"))

    def test_a_home_path_given_as_an_option_value_is_never_printed(self):
        """R-H060-066/5: each of --batch and --record given an absolute home path is a usage error that echoes no part of it
        (the drive shape `C:/...` has no empty first part and is a plain relative path, so it is no usage error and is left out)."""
        for shape in ("posix", "mac", "wsl", "gitbash"):
            for option in sup.REQUIRED[sup.TREE]:
                with self.subTest(shape=shape, option=option):
                    argv = list(sup.ARGV[sup.TREE])
                    argv[argv.index(option) + 1] = base.home(shape, tail="/elsewhere/steps.log")
                    code, lines, err = self.drive(sup.TREE, *argv)
                    self.assertEqual((code, lines, err), (2, [], sup.USAGE[sup.TREE] + "\n"))


class EvidencePaths(sup.Common):
    """The evidence check prints the path of each pass-named file that holds a failed run and of each base fault."""

    def failing(self, *names):
        """Write each name below the increment folder as a pass-named file with a failed run (the name is the path below it);
        -> the gap lines of the check, one per name, the COUNTS and summary lines checked to be last."""
        for name in names:
            self.write(f"{sup.INC_DIR}/{name}", sup.FAILED_LINE)
        code, lines, err = self.evidence()
        self.assertEqual((code, err, len(lines)), (1, "", len(names) + 2), lines)
        self.assertEqual(lines[-1], sup.evidence_summary(self.evidence_files(), len(names), len(names), len(names)))
        return lines[:-2]

    def test_each_bidirectional_character_is_replaced(self):
        """R-H060-066/2 and /4: U+202A to U+202E and U+2066 to U+2069 in a file name print as `?` (mutants: print U+202E, or U+2066)."""
        names = [f"evidence/green{i}{c}x.txt" for i, c in enumerate(BIDI)]
        lines = self.failing(*names)
        want = [sup.failed_line(f"{sup.INC_DIR}/evidence/green{i}?x.txt", 1) for i in range(len(BIDI))]
        self.assertEqual(sorted(lines), sorted(want))
        self.assertEqual([x for x in lines if any(c in x for c in BIDI)], [])

    @NOT_ON_WINDOWS
    def test_a_control_character_in_a_file_name_is_replaced(self):
        """R-H060-066/1: a tab, an escape, a carriage return and a newline in a file name print as `?` and add no line."""
        names = [f"green{i}{c}x.txt" for i, c in enumerate(["\t", "\x1b", "\r", "\n", "\x7f"])]
        lines = self.failing(*names)
        want = [sup.failed_line(f"{sup.INC_DIR}/green{i}?x.txt", 1) for i in range(len(names))]
        self.assertEqual(sorted(lines), sorted(want))

    @NOT_ON_WINDOWS
    def test_a_byte_that_is_not_utf8_in_a_file_name_prints_as_a_question_mark(self):
        """R-H060-066/3: the name `green<0xFF>.txt` prints as `green?.txt` and standard output holds no 0xFF byte (T-783)."""
        with open(os.path.join(os.fsencode(self.root), os.fsencode(sup.INC_DIR), b"green\xff.txt"), "wb") as f:
            f.write(sup.FAILED_LINE.encode("ascii"))
        code, lines, err = self.evidence()
        self.assertEqual((code, err), (1, ""), lines)
        self.assertEqual(lines[0], sup.failed_line(f"{sup.INC_DIR}/green?.txt", 1))
        self.assertNotIn(b"\xff", self.last.stdout)

    def test_an_account_home_path_inside_a_name_prints_as_masked(self):
        """R-H060-066: a home path inside the path of a pass-named file prints as `<masked>`; the account name is never printed."""
        lines = self.failing("x)" + base.home("posix", tail="/green.txt"))
        self.assertEqual(lines, [sup.failed_line(f"{sup.INC_DIR}/x)<masked>/green.txt", 1)])
        self.assertNotIn(base.NAME, self.last.stdout.decode("utf-8"))

    def test_a_home_path_given_in_batch_prints_as_masked(self):
        """R-H060-066/5 (T-781): `--batch` naming a folder outside the repository by a home path prints `<masked>` for the account home
        path and never the account name, in the shapes the scan of h1 knows (mutant: prints the path as given)."""
        for shape in ("posix", "mac"):
            with self.subTest(shape=shape):
                path = base.home(shape, tail="/elsewhere/.dev-flow")
                code, lines, err = self.drive(sup.EVIDENCE, "--batch", path, "--inc", sup.INC)
                self.assertEqual((code, err), (1, ""), lines)
                self.assertEqual(lines[0], "EVIDENCE  base: <masked>/elsewhere/.dev-flow is outside the repository")
        for shape in ("posix", "mac", "drive", "wsl", "gitbash"):
            with self.subTest(shape=shape, name="hidden"):
                path = base.home(shape, tail="/elsewhere/.dev-flow")
                _, lines, err = self.drive(sup.EVIDENCE, "--batch", path, "--inc", sup.INC)
                self.assertNotIn(base.NAME, "\n".join(lines) + err)


if __name__ == "__main__":
    unittest.main()
