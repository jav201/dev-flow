"""Batch scope of scan_check.py, part 1 (R-H060-001): what is judged, from which base, at which line numbers. Every test runs the
scan as a child process in a throwaway repository whose batch plan is in the second commit, so the base is the first commit."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_scope_base as sb  # noqa: E402
from scan_scope_base import HOME_TEXT, finding, hline  # noqa: E402


def home_find(path, line):
    return finding(path, line, "HOME", HOME_TEXT)


class BatchScope(sb.ScopeRepo):
    """R-H060-001: the judged files and lines."""

    def test_r001_1_edit_after_last_commit_is_judged(self):
        """R-H060-001/1: a file clean at the last commit and edited in the work tree is judged on the work tree."""
        self.write("a.md", "clean\n")
        self.commit("a")
        self.write("a.md", "clean\n" + hline() + "\n")
        self.expect(self.result(), home_find("a.md", 2))

    def test_r001_2_untracked_file_is_judged(self):
        """R-H060-001/2: an untracked file is judged on every line; the plan and the file are the two judged paths."""
        self.write("notes.md", "one\ntwo\n" + hline() + "\n")
        res = self.result()
        self.expect(res, home_find("notes.md", 3))
        self.assertEqual(res.counts["scanned"], 2)

    def test_r001_3_ignored_untracked_file_is_not_judged(self):
        """R-H060-001/3: a file git ignores and does not track is not judged; without the rule it is."""
        self.write(".gitignore", "skip.log\n")
        self.write("skip.log", hline() + "\n")
        res = self.result()
        self.expect(res)
        self.assertEqual(res.counts["scanned"], 2)
        os.remove(os.path.join(self.root, ".gitignore"))
        self.expect(self.result(), home_find("skip.log", 1))

    def test_r001_4_only_added_lines_of_a_changed_file(self):
        """R-H060-001/4: a line of the base that holds a finding is not judged; the added line after it is."""
        self.rebuild({"old.md": hline("old ") + "\nb\nc\n"})
        self.write("old.md", hline("old ") + "\nb\nc\nnew clean\n")
        self.expect(self.result())
        self.write("old.md", hline("old ") + "\nb\nc\nnew clean\n" + hline("new ") + "\n")
        self.expect(self.result(), home_find("old.md", 5))

    def test_r001_5_line_number_is_the_work_tree_line(self):
        """R-H060-001/5: two lines inserted above move the finding to its work-tree line, not its base line."""
        self.rebuild({"a.md": "a\nb\nc\n"})
        self.write("a.md", "X\nY\na\nb\nc\n" + hline() + "\n")
        self.expect(self.result(), home_find("a.md", 6))

    def test_r001_6_moved_file_is_judged_as_added(self):
        """R-H060-001/6: a committed move follows no rename, so the moved file is an added file judged on every line."""
        self.rebuild({"from.md": hline() + "\nx\n"})
        self.git("mv", "from.md", "to.md")
        self.commit("move")
        self.expect(self.result(), home_find("to.md", 1))

    def test_r001_7_probe_committed_after_the_plan_is_judged(self):
        """R-H060-001/7: work committed after the plan and before the requirements (a stage E0 probe) is judged."""
        self.write(".dev-flow/probes/p.py", hline("# ") + "\n")
        self.commit("probe")
        self.write(".dev-flow/inc-1/01-requirements.md", "# Requirements\n")
        self.commit("requirements")
        self.expect(self.result(), home_find(".dev-flow/probes/p.py", 1))

    def test_r001_8_deleted_file_is_not_judged(self):
        """R-H060-001/8: a tracked file removed from the work tree is not judged and not counted."""
        self.rebuild({"gone.md": hline() + "\n", "stay.md": "ok\n"})
        os.remove(os.path.join(self.root, "gone.md"))
        res = self.result()
        self.expect(res)
        self.assertEqual(res.counts["scanned"], 1)

    def test_r001_14_file_added_since_the_base_is_judged_whole(self):
        """R-H060-001/14: a file committed after the base is judged on every line, with no diff read."""
        self.write("a.md", "one\n" + hline() + "\nthree\n")
        self.commit("a")
        self.expect(self.result(), home_find("a.md", 2))

    def test_r001_15_unchanged_base_file_is_not_judged(self):
        """R-H060-001/15: a tracked file of the base that is unchanged holds a finding and is not judged."""
        self.rebuild({"old.md": hline() + "\n"})
        res = self.result()
        self.expect(res)
        self.assertEqual(res.counts["scanned"], 1)

    def test_r001_16_added_file_edited_again_is_judged_whole(self):
        """R-H060-001/16: a file added since the base and edited again: its committed lines are judged too."""
        self.write("a.md", "one\n" + hline() + "\n")
        self.commit("a")
        self.write("a.md", "one\n" + hline() + "\nclean tail\n")
        self.expect(self.result(), home_find("a.md", 2))

    def test_r001_17_uncommitted_move_is_judged_as_added(self):
        """R-H060-001/17: a move staged and not committed is an added file, judged on every line."""
        self.rebuild({"from.md": hline() + "\nx\n"})
        self.git("mv", "from.md", "to.md")
        self.expect(self.result(), home_find("to.md", 1))

    def test_r001_18_staged_deletion_is_not_judged(self):
        """R-H060-001/18: a file removed with git rm is not judged."""
        self.rebuild({"gone.md": hline() + "\n"})
        self.git("rm", "-q", "gone.md")
        res = self.result()
        self.expect(res)
        self.assertEqual(res.counts["scanned"], 1)


if __name__ == "__main__":
    unittest.main()
