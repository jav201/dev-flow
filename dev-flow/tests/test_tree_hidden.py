"""R-H060-073: a change hidden by git's own filters (an ignore rule below the batch folder, an index flag) is a gap.

The ignore rules and the flags are real ones, set through git in a TreeRepo; the assertions read the printed lines and counts.
"""
import os
import unittest

import scan_check_base as base
import tree_support as ts
from tree_support import line


class IgnoredBelowTheBatch(ts.TreeRepo):
    def ignore_logs(self):
        self.write(".gitignore", "*.log\n")
        self.commit("ignore logs")

    def test_a_run_log_under_a_committed_rule_is_listed_as_ignored(self):
        """R-H060-073/1 (T-829): `inc-1/run.log` under a committed `*.log` rule is a line; the committed step log is no entry."""
        self.ignore_logs()
        self.write(f"{ts.V2}/inc-1/run.log", "x\n")
        code, lines, err = self.tree()
        self.assertEqual((code, err), (1, ""))
        self.assertEqual(ts.gaps(lines), [line(f"{ts.V2}/inc-1/run.log", "ignored")])
        self.assertEqual(base.counts(lines), {"uncommitted": 1, "allowed": 0})

    def test_a_file_ignored_outside_the_batch_folder_is_no_gap(self):
        """R-H060-073/2 (T-831): `build/out.log` and `.dev-flow/v2-old/x.log` are ignored and outside the batch folder: no line."""
        self.ignore_logs()
        self.write(f"{ts.V2}/inc-1/run.log", "x\n")
        self.write(".dev-flow/v2-old/x.log", "x\n")
        self.write("build/out.log", "x\n")
        self.only(line(f"{ts.V2}/inc-1/run.log", "ignored"))

    def test_an_ignored_step_log_and_record_are_gaps(self):
        """R-H060-073/3 (T-833): the record and the step log named in `.git/info/exclude` are never allowed."""
        self.git("rm", "-q", ts.LOG)
        self.git("commit", "-q", "-m", "untrack the log")
        self.write(ts.LOG, "a\n")
        self.write(ts.RECORD, "{}\n")
        with open(os.path.join(self.root, ".git", "info", "exclude"), "ab") as f:
            f.write(f"{ts.RECORD}\n{ts.LOG}\n".encode("utf-8"))
        self.only(line(ts.RECORD, "ignored"), line(ts.LOG, "ignored"))

    def test_an_untracked_gitignore_that_hides_everything_hides_nothing_from_the_check(self):
        """R-H060-073/4 (T-832): an untracked `.gitignore` holding `*` below the batch folder and the file beside it are both lines."""
        self.write(f"{ts.V2}/inc-1/.gitignore", "*\n")
        self.write(f"{ts.V2}/inc-1/notes.md", "x\n")
        self.only(line(f"{ts.V2}/inc-1/.gitignore", "ignored"), line(f"{ts.V2}/inc-1/notes.md", "ignored"))

    def test_a_batch_folder_with_no_ignored_file_adds_no_line(self):
        """R-H060-073 (T-835): the clean tree passes."""
        self.only(code=0)


class IndexFlags(ts.TreeRepo):
    def flag(self, option, path="src/app.py"):
        self.git("update-index", option, path)

    def test_a_changed_file_flagged_assume_unchanged_is_hidden(self):
        """R-H060-073/5 (T-830): the change git no longer sees is a line named hidden; the committed step log is no entry."""
        self.write("src/app.py", "def run():\n    return 2\n")
        self.flag("--assume-unchanged")
        code, lines, err = self.tree()
        self.assertEqual((code, err), (1, ""))
        self.assertEqual(ts.gaps(lines), [line("src/app.py", "hidden")])
        self.assertEqual(base.counts(lines), {"uncommitted": 1, "allowed": 0})

    def test_an_unchanged_file_flagged_assume_unchanged_is_hidden_too(self):
        """R-H060-073 (T-836): the flag alone is the gap, changed or not."""
        self.flag("--assume-unchanged")
        self.only(line("src/app.py", "hidden"))

    def test_a_changed_file_flagged_skip_worktree_is_hidden(self):
        """R-H060-073/6 (T-837): a skip-worktree entry whose file is present is a line named hidden."""
        self.write("src/app.py", "def run():\n    return 2\n")
        self.flag("--skip-worktree")
        self.only(line("src/app.py", "hidden"))

    def test_a_skip_worktree_entry_absent_from_the_work_tree_is_no_gap(self):
        """R-H060-073/7 (T-837): the sparse-checkout shape (flagged, file removed) passes."""
        self.flag("--skip-worktree")
        os.remove(os.path.join(self.root, "src", "app.py"))
        self.only(code=0)

    @ts.POSIX
    def test_a_skip_worktree_entry_that_is_a_dangling_link_is_hidden(self):
        """R-H060-073 (T-838): the path is read with lstat and no link followed, so a link to a missing target exists."""
        self.write("src/c", "c\n")
        self.commit("c")
        self.flag("--skip-worktree", "src/c")
        os.remove(os.path.join(self.root, "src", "c"))
        os.symlink("no-such-target", os.path.join(self.root, "src", "c"))
        self.only(line("src/c", "hidden"))

    @ts.POSIX
    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root reads a folder of mode 000, so lstat does not fail")
    def test_a_skip_worktree_entry_under_a_folder_that_cannot_be_read_is_hidden(self):
        """R-H060-073/9 (T-869): `locked/d.py`, changed and flagged skip-worktree, lies under a folder of mode 000: looking at it fails
        with PermissionError, which is no proof of absence, so the entry is a line named hidden (mutant: any OSError reads as absent)."""
        self.write("locked/d.py", "d = 1\n")
        self.commit("d")
        self.write("locked/d.py", "d = 2\n")
        self.flag("--skip-worktree", "locked/d.py")
        folder = os.path.join(self.root, "locked")
        os.chmod(folder, 0)
        self.addCleanup(os.chmod, folder, 0o755)
        self.only(line("locked/d.py", "hidden"))

    def test_a_skip_worktree_entry_below_a_regular_file_is_absent(self):
        """R-H060-073/9 (T-870): `src/e/f.py` is flagged skip-worktree and `src/e` is now a regular file: the failure to look is
        NotADirectoryError, the file is absent and the entry no gap, only the new file `src/e` is listed (mutant: any OSError reads
        as present, so a sparse checkout whose folder became a file fails)."""
        self.write("src/e/f.py", "f = 1\n")
        self.commit("f")
        self.flag("--skip-worktree", "src/e/f.py")
        os.remove(os.path.join(self.root, "src", "e", "f.py"))
        os.rmdir(os.path.join(self.root, "src", "e"))
        self.write("src/e", "now a file\n")
        self.only(line("src/e", "untracked"))

    def test_a_tracked_file_with_the_plain_tag_is_not_a_flag(self):
        """R-H060-073/8 (T-839): every tracked file is tagged `H` in a clean repository and none is flagged."""
        self.write("other.py", "x = 1\n")
        self.commit("other")
        self.only(code=0)

    def test_a_modified_file_that_is_also_flagged_gives_both_lines(self):
        """R-H060-073 (T-855): a path git lists twice (staged change, flag) is two lines, the status line first."""
        self.write("src/app.py", "def run():\n    return 3\n")
        self.git("add", "src/app.py")
        self.flag("--assume-unchanged")
        self.only(line("src/app.py", "modified"), line("src/app.py", "hidden"))


if __name__ == "__main__":
    unittest.main()
