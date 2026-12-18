"""Where scan_check.py takes its deny list from and the form it reads (R-H060-011), through the command in a throwaway repository."""
import os
import unittest

import scan_check_base as sb
from scan_lines_base import PATTERN, SECOND, LinesRepo, finding, scan_lines

DEFAULT_REL = os.path.join(".git", "info", "dev-flow-deny")


def deny_line(path, n, line=1):
    return finding(path, "DENY", f"deny-list line {n}", line)


class DefaultPlaceTests(LinesRepo):
    """R-H060-011: with no --deny the list is the entry info/dev-flow-deny of the git folder of the repository."""

    def default_list(self, data):
        self.write(DEFAULT_REL, data)

    def test_r_h060_011_default_place_is_read_with_comments_and_blank_lines_counted(self):
        """R-H060-011/2: the list at the default place gives its patterns; a # line and a blank line are no pattern but count as lines."""
        self.default_list("# team list\n\n" + PATTERN + "\n")
        self.write("notes.md", "see " + PATTERN + "\n")
        code, out, _ = self.scan()
        self.assertEqual(code, 1)
        self.assertEqual(scan_lines(out), [deny_line("notes.md", 3)])
        self.assertEqual(sb.counts(out)["patterns"], 1)

    def test_r_h060_011_a_comment_is_not_a_pattern(self):
        """R-H060-011/6: the text of a # line is no pattern: a file that holds only that text is clean."""
        self.default_list("# " + PATTERN + "\n")
        self.write("notes.md", "see " + PATTERN + "\n")
        code, out, _ = self.scan()
        self.assertEqual((code, scan_lines(out)), (0, []))
        self.assertEqual(sb.counts(out)["patterns"], 0)

    def test_r_h060_011_an_indented_comment_is_skipped_after_stripping(self):
        """R-H060-011/7: a line is stripped of spaces first, so an indented # line is a comment too (reading of interfaces 4)."""
        self.default_list("   # " + PATTERN + "\n" + SECOND + "\n")
        self.write("notes.md", "see " + PATTERN + " and " + SECOND + "\n")
        _, out, _ = self.scan()
        self.assertEqual(scan_lines(out), [deny_line("notes.md", 2)])
        self.assertEqual(sb.counts(out)["patterns"], 1)

    def test_r_h060_011_surrounding_spaces_are_stripped(self):
        """R-H060-011/3: a pattern keeps no surrounding space, so it is found inside a word."""
        self.default_list("   " + PATTERN + "   \n")
        self.write("notes.md", "x" + PATTERN + "x\n")
        _, out, _ = self.scan()
        self.assertEqual(scan_lines(out), [deny_line("notes.md", 1)])

    def test_r_h060_011_no_entry_at_the_default_place_is_zero_patterns(self):
        """R-H060-011/4: with no entry at the default place the scan runs with zero patterns and passes."""
        self.assertFalse(os.path.lexists(os.path.join(self.root, DEFAULT_REL)))
        self.write("notes.md", "see " + PATTERN + "\n")
        code, out, err = self.scan()
        self.assertEqual((code, err, scan_lines(out)), (0, "", []))
        self.assertEqual(sb.counts(out)["patterns"], 0)

    def test_r_h060_011_an_empty_list_is_zero_patterns(self):
        """R-H060-011/8: an empty list file is a list with no pattern, not a fault."""
        self.default_list("")
        code, out, _ = self.scan()
        self.assertEqual((code, sb.counts(out)["patterns"]), (0, 0))

    def test_r_h060_011_a_copy_in_the_work_tree_is_not_the_list(self):
        """R-H060-011/1: a list kept in the work tree is not the default list; the git folder entry is."""
        self.write(os.path.join("info", "dev-flow-deny"), PATTERN + "\n")
        self.write("dev-flow-deny", PATTERN + "\n")
        code, out, _ = self.scan()
        self.assertEqual((code, scan_lines(out)), (0, []))
        self.assertEqual(sb.counts(out)["patterns"], 0)

    def test_r_h060_011_only_the_git_folder_entry_counts_when_both_exist(self):
        """R-H060-011/17: with a list in the work tree and one in the git folder, only the second one decides."""
        self.default_list(SECOND + "\n")
        self.write("dev-flow-deny", PATTERN + "\n")
        self.write("notes.md", PATTERN + " " + SECOND + "\n")
        _, out, _ = self.scan()
        self.assertEqual(scan_lines(out), [deny_line("notes.md", 1)])
        self.assertEqual(sb.counts(out)["patterns"], 1)

    def test_r_h060_011_default_place_is_found_from_a_subfolder(self):
        """R-H060-011/9: run from a subfolder, the scan still takes the list from the git folder of the repository."""
        self.default_list(PATTERN + "\n")
        self.write("sub/keep.md", "ok\n")
        self.write("notes.md", PATTERN + "\n")
        code, out, _ = self.scan(cwd=os.path.join(self.root, "sub"), batch="../" + sb.BATCH)
        self.assertEqual(code, 1)
        self.assertEqual(scan_lines(out), [deny_line("notes.md", 1)])

    def test_r_h060_011_a_linked_worktree_shares_the_list_of_the_clone(self):
        """R-H060-011/10: a linked worktree of the clone reads the one list in the shared git folder."""
        self.default_list(PATTERN + "\n")
        wt = os.path.join(self.tmp, "wt")
        self.git("worktree", "add", "-q", "-b", "side", wt)
        self.write(os.path.join("..", "wt", "notes.md"), PATTERN + "\n")
        code, out, _ = self.scan(cwd=wt)
        self.assertEqual(code, 1)
        self.assertEqual(scan_lines(out), [deny_line("notes.md", 1)])

    @unittest.skipIf(os.name == "nt", "POSIX symbolic link")
    def test_r_h060_011_a_broken_link_at_the_default_place_is_a_fault(self):
        """R-H060-011/11 (and R-H060-012/10): a link whose target is missing is not 'no entry': one deny-list fault line, exit 1."""
        os.symlink(os.path.join(self.tmp, "gone.txt"), os.path.join(self.root, DEFAULT_REL))
        code, out, _ = self.scan()
        self.assertEqual(code, 1)
        self.assertEqual(scan_lines(out), ["SCAN  deny list: cannot be read"])
        self.assertEqual(sb.counts(out)["scanned"], 0)


class ExplicitFileTests(LinesRepo):
    """R-H060-011: --deny names the list, in the same form."""

    def test_r_h060_011_deny_option_names_the_list_and_replaces_the_default(self):
        """R-H060-011/12: with --deny the file named is the list and the default place is not read."""
        self.write(DEFAULT_REL, PATTERN + "\n")
        self.write("notes.md", PATTERN + " " + SECOND + "\n")
        _, out, _ = self.scan("--deny", self.deny(SECOND))
        self.assertEqual(scan_lines(out), [deny_line("notes.md", 1)])
        self.assertEqual(sb.counts(out)["patterns"], 1)

    def test_r_h060_011_a_byte_order_mark_is_dropped(self):
        """R-H060-011/5: a byte-order mark before the first pattern is not part of it."""
        path = os.path.join(self.tmp, "bom.txt")
        with open(path, "wb") as f:
            f.write(bytes([0xEF, 0xBB, 0xBF]) + PATTERN.encode("utf-8") + b"\n")
        self.write("notes.md", PATTERN + "\n")
        _, out, _ = self.scan("--deny", path)
        self.assertEqual(scan_lines(out), [deny_line("notes.md", 1)])

    def test_r_h060_011_crlf_line_ends_are_read(self):
        """R-H060-011/13: a list with CRLF line ends gives its patterns without the CR, numbered by line."""
        path = os.path.join(self.tmp, "crlf.txt")
        with open(path, "wb") as f:
            f.write(b"# header\r\n" + SECOND.encode("utf-8") + b"\r\n" + PATTERN.encode("utf-8") + b"\r\n")
        self.write("notes.md", "x" + PATTERN + "\n" + SECOND + "x\n")
        _, out, _ = self.scan("--deny", path)
        self.assertEqual(scan_lines(out), [deny_line("notes.md", 3, 1), deny_line("notes.md", 2, 2)])

    def test_r_h060_011_the_option_path_is_read_from_the_working_folder(self):
        """R-H060-011/14: a relative --deny path is read as given, from the working folder."""
        listed = self.deny(PATTERN)
        self.write("notes.md", PATTERN + "\n")
        _, out, _ = self.scan("--deny", os.path.relpath(listed, self.root))
        self.assertEqual(scan_lines(out), [deny_line("notes.md", 1)])

    def test_r_h060_011_a_missing_named_list_is_a_fault_not_zero_patterns(self):
        """R-H060-011/15 (and R-H060-012/7): a --deny file that does not exist gives one fault line and exit 1."""
        code, out, _ = self.scan("--deny", os.path.join(self.tmp, "absent.txt"))
        self.assertEqual(code, 1)
        self.assertEqual(scan_lines(out), ["SCAN  deny list: cannot be read"])

    def test_r_h060_011_the_fault_line_names_neither_pattern_nor_path(self):
        """R-H060-011/16: a fault line of the list holds neither a pattern nor the path of the list."""
        path = os.path.join(self.tmp, "short.txt")
        with open(path, "wb") as f:
            f.write(PATTERN.encode("utf-8") + b"\nab\n")
        _, out, _ = self.scan("--deny", path)
        self.assertEqual(scan_lines(out), ["SCAN  deny list: line 2: pattern shorter than 3 characters"])
        self.assertNotIn(PATTERN, "\n".join(out))
        self.assertNotIn("short.txt", "\n".join(out))


if __name__ == "__main__":
    unittest.main()
