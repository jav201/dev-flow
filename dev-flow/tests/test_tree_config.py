"""R-H060-060 and R-H060-061: the same lines under the git settings that hide an entry, and one line for each hostile path.

Settings go into the toy repository's own configuration (self.git("config", ...)); hostile names are built at run time and a
platform that cannot hold the name skips the test.
"""
import os
import unittest

import scan_check_base as base
import tree_support as ts
from tree_support import line, untracked


class GitSettings(ts.TreeRepo):
    """R-H060-060: a setting that changes what git status lists changes no line of the check."""

    def test_untracked_files_show_under_show_untracked_files_no(self):
        """R-H060-060/1 (T-747): `status.showUntrackedFiles` set to `no` hides nothing from the check."""
        self.git("config", "status.showUntrackedFiles", "no")
        self.write("notes.md", "x\n")
        self.only(untracked("notes.md"))

    def test_a_staged_rename_stays_two_entries_under_renames_copies(self):
        """R-H060-060/2 (T-758): `status.renames` set to `copies` does not pair the rename into one entry."""
        self.git("config", "status.renames", "copies")
        self.write("src/x.py", "x = 1\n")
        self.commit("x")
        self.git("mv", "src/x.py", "src/y.py")
        self.only(line("src/x.py", "deleted"), line("src/y.py", "added"))

    def test_a_submodule_with_a_new_commit_shows_under_ignore_submodules_all(self):
        """R-H060-060/3 (T-763): `diff.ignoreSubmodules` set to `all` does not hide a submodule at another commit."""
        folder = self.submodule()
        self.git("config", "diff.ignoreSubmodules", "all")
        self.new_commit_in(folder)
        self.only(line("mod", "modified"))

    def test_a_submodule_with_untracked_content_shows_under_submodule_ignore_all(self):
        """R-H060-060/4 (T-763): `submodule.mod.ignore` set to `all` does not hide untracked content of a submodule."""
        folder = self.submodule()
        self.git("config", "submodule.mod.ignore", "all")
        self.write("mod/stray.txt", "s\n")
        self.assertTrue(os.path.isdir(folder))
        self.only(line("mod", "modified"))

    def test_the_same_lines_with_and_without_the_settings(self):
        """R-H060-060: one state, run with no setting and then with all four: the same lines."""
        self.submodule()
        self.write("mod/stray.txt", "s\n")
        self.write("notes.md", "x\n")
        plain = self.tree()
        for key, value in (("status.showUntrackedFiles", "no"), ("status.renames", "copies"), ("diff.ignoreSubmodules", "all"),
                           ("submodule.mod.ignore", "all")):
            self.git("config", key, value)
        self.assertEqual(self.tree()[:2], plain[:2])
        self.assertEqual(sorted(ts.gaps(plain[1])), sorted([untracked("notes.md"), line("mod", "modified")]))


class HostilePaths(ts.TreeRepo):
    """R-H060-061: one line per entry, whatever its name, and the other entries judged as without it."""

    def hostile(self, name, expected_path):
        """Make an untracked file called name beside an ordinary one; assert exactly the two lines, in git's order."""
        self.write("notes.md", "x\n")
        if isinstance(name, bytes):
            open(os.path.join(os.fsencode(self.root), name), "wb").close()
        else:
            self.write(name, "x\n")
        code, lines, err = self.tree()
        self.assertEqual((code, err), (1, ""))
        self.assertEqual(sorted(ts.gaps(lines)), sorted([untracked("notes.md"), untracked(expected_path)]))
        self.assertEqual(base.counts(lines), {"uncommitted": 2, "allowed": 0})

    @ts.POSIX
    def test_a_newline_in_a_name_gives_one_line(self):
        """R-H060-061/1 (T-754): `a<LF>b.txt` is one line with the newline masked as `?`."""
        self.hostile("a\nb.txt", "a?b.txt")

    @ts.POSIX
    def test_a_tab_in_a_name_is_printed_masked_not_quoted(self):
        """R-H060-061/2: `b<TAB>c.txt` is `b?c.txt`, never the quoted form with an escaped tab."""
        self.hostile("b\tc.txt", "b?c.txt")

    @ts.POSIX
    def test_the_spaces_at_both_ends_of_a_name_are_kept(self):
        """R-H060-061/3 (T-760): the file ` a.txt ` is printed with its two spaces."""
        self.hostile(" a.txt ", " a.txt ")

    @ts.POSIX
    def test_a_name_that_is_not_utf8_gives_a_line_and_no_traceback(self):
        """R-H060-061/4 (T-754): the byte 0xFF is printed as `?` and the check ends with a verdict, not a traceback."""
        try:
            self.hostile(b"x\xff.txt", "x?.txt")
        except OSError as e:  # a file system that refuses the name: the test cannot hold there
            self.skipTest(f"cannot name a file by the byte 0xFF here: {e}")

    def test_a_nested_repository_is_one_entry_named_by_its_folder(self):
        """R-H060-061/5 (T-761): an untracked repository at `vendor/lib` is the one line `vendor/lib/`."""
        self.nested()
        self.only(untracked("vendor/lib/"))

    @ts.POSIX
    def test_an_untracked_symbolic_link_is_listed_though_its_target_is_missing(self):
        """R-H060-061/6 (T-762): a link `cur` to a missing target is one untracked entry."""
        os.symlink("no-such-target", os.path.join(self.root, "cur"))
        self.only(untracked("cur"))

    def test_a_submodule_with_untracked_content_is_one_entry(self):
        """R-H060-061/7: a submodule at its committed commit holding one untracked file is the one line `mod`, modified."""
        self.submodule()
        self.write("mod/stray.txt", "s\n")
        self.only(line("mod", "modified"))


if __name__ == "__main__":
    unittest.main()
