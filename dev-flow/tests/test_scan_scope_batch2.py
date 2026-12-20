"""Batch scope of scan_check.py, part 2 (R-H060-001): the base in the history (root commit, repeated plan), a run from a subfolder,
hostile git settings and a bare carriage return in a diff. Every test runs the scan as a child process."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_scope_base as sb  # noqa: E402
from scan_scope_base import HOME_TEXT, finding, hline  # noqa: E402


def home_find(path, line):
    return finding(path, line, "HOME", HOME_TEXT)


class BatchBase(sb.ScopeRepo):
    """R-H060-001: where the base lies."""

    def test_r001_9_plan_in_the_root_commit(self):
        """R-H060-001/9: a plan added by the root commit gives the empty tree as base, so the root commit's files are judged."""
        self.rebuild({"src.md": hline() + "\n"}, plan="root")
        res = self.result()
        self.expect(res, home_find("src.md", 1))
        self.assertEqual(res.counts["scanned"], 2)

    def test_r001_10_first_commit_adding_the_plan_is_the_base(self):
        """R-H060-001/10: a plan added, deleted and added again: the first adding commit gives the base, so the work between is judged."""
        self.write("early.md", hline() + "\n")
        self.commit("early")
        self.git("rm", "-q", sb.PLAN_FILE)
        self.commit("drop the plan")
        self.write(sb.PLAN_FILE, sb.toy_full.PLAN)
        self.commit("plan again")
        self.expect(self.result(), home_find("early.md", 1))


class BatchRun(sb.ScopeRepo):
    """R-H060-001: the working folder and the git settings of the repository."""

    def test_r001_11_run_from_a_subfolder(self):
        """R-H060-001/11: run from a subfolder with a relative batch, the untracked top-level file is judged and named from the top."""
        self.write("sub/keep.md", "ok\n")
        self.commit("sub")
        self.write("notes.md", hline() + "\n")
        self.write("sub/new.md", "clean\n")
        res = self.result(cwd=os.path.join(self.root, "sub"), batch="../" + sb.BATCH)
        self.expect(res, home_find("notes.md", 1))

    def test_r001_12_hostile_git_settings(self):
        """R-H060-001/12: colour forced on, a wide context, fused hunks, ignored submodules and a quoted path in the repository's
        settings change no judgement: the unchanged home line between two added lines is not blamed, the second added line is."""
        self.rebuild({"a.md": "l1\n" + hline("old ") + "\nl3\nl4\nl5\nl6\n"})
        for key, value in (("color.ui", "always"), ("diff.context", "50"), ("diff.interHunkContext", "5"),
                           ("diff.ignoreSubmodules", "all"), ("diff.noprefix", "true"), ("core.quotePath", "true")):
            self.git("config", key, value)
        self.write("a.md", "l1\nX\n" + hline("old ") + "\nl3\nl4\nl5\n" + hline("new ") + "\nl6\n")
        self.write("caf\u00e9.md", hline() + "\n")
        self.expect(self.result(), home_find("a.md", 7), home_find("caf\u00e9.md", 1))

    def test_r001_13_bare_cr_cannot_forge_a_hunk(self):
        """R-H060-001/13: an added line holding a bare CR and text shaped like a hunk header forges no header: the unchanged home
        line that the forged header would claim is not blamed."""
        lines = [f"line{n}" for n in range(1, 13)]
        lines[8] = hline("old ")
        self.rebuild({"a.md": "\n".join(lines) + "\n"})
        forged_start = 9
        lines.insert(1, f"x\r@@ -1 +{forged_start},3 @@")
        self.assertEqual(lines[forged_start], hline("old "))
        self.write("a.md", "\n".join(lines) + "\n")
        self.expect(self.result())


if __name__ == "__main__":
    unittest.main()
