"""R-H060-068: a placement or git fault ends either check with exit 1 and its one fault line, and nothing further is judged.

Why it matters: a check that cannot place the repository, its top level, its batch folder or its increment has no ground to judge on; if
it went on, or exited 0, a stage would pass with nothing checked. The tree check prints `TREE  git: <reason>` and the evidence check
`EVIDENCE  base: <reason>`, the reason being the one the hand-back check of increment h2 prints after `HANDBACK  base: ` for the same
fault (read from that check here, not retyped). The repository holds an untracked file in every test, so a check that judged on would
print a line for it. A fault line is followed by zero counts and the summary of one gap.
"""
import os
import unittest

import h3_common_support as sup

NOT_ON_WINDOWS = unittest.skipIf(sup.WINDOWS, "a POSIX shell script stands in for git, and a symbolic link needs a privilege there")
BASE = "HANDBACK  base: "
TOP = "TREE  git: run the stage from the repository top level"


class Faults(sup.Common):
    """Shared helpers: the repository is clean apart from one untracked file."""

    def setUp(self):
        super().setUp()
        self.clean()
        self.write("notes.md", "an untracked file\n")

    def faulted(self, which, result, line=None, prefix=None):
        """The run ended with exit 1, no traceback, and the one fault line (the whole line, or its start) and the zero counts."""
        code, lines, err = result
        self.assertEqual((code, err), (1, ""), lines)
        want = self.fault_lines(which, line or prefix)
        self.assertEqual(len(lines), 3, lines)
        self.assertEqual(lines[1:], want[1:])
        if line:
            self.assertEqual(lines[0], line)
        else:
            self.assertTrue(lines[0].startswith(prefix), lines)

    def h2_reason(self, *argv):
        """The reason the hand-back check of h2 prints after `HANDBACK  base: ` for the same fault, read from that check."""
        _, lines, _ = self.run_check("handbacks", *argv)
        found = [x[len(BASE):] for x in lines if x.startswith(BASE)]
        self.assertEqual(len(found), 1, lines)
        return found[0]


@NOT_ON_WINDOWS
class TreeFaults(Faults):
    """The tree check: git cannot run, no repository, a failed git command, a working folder that is not the top level."""

    def test_no_git_on_the_search_path(self):
        """R-H060-068/1: with an empty search path the check cannot run git: exit 1 and `cannot run git: ...` (mutant: judges)."""
        self.faulted(sup.TREE, self.tree(env=self.no_git_env()), prefix="TREE  git: cannot run git: ")

    def test_outside_a_git_repository(self):
        """R-H060-068/2: run in a folder of no repository (the search for one stops at its parent): exit 1, `git rev-parse failed`."""
        bare = os.path.join(self.tmp, "no-repository")
        os.makedirs(bare)
        env = dict(self.env, GIT_CEILING_DIRECTORIES=self.tmp)
        self.faulted(sup.TREE, self.tree(cwd=bare, env=env), line="TREE  git: git rev-parse failed")

    def test_a_corrupt_index_is_a_git_status_fault(self):
        """R-H060-068/3: `.git/index` holding `not an index` makes git status fail: one fault line, not a pass with no entry."""
        with open(os.path.join(self.root, ".git", "index"), "wb") as f:
            f.write(b"not an index")
        self.faulted(sup.TREE, self.tree(), line="TREE  git: git status failed")

    def test_each_git_command_that_fails_is_named(self):
        """R-H060-068/3 and /9: git status, the listing of ignored files and the listing of flags each made to fail by a stand-in
        `git` in front of the real one: the fault names the command (mutants: ignore the exit code of the ignored listing). The step
        log has no allowance since the E5 ruling of class S, so the check no longer runs ls-tree or cat-file."""
        cases = [("status", "", "git status failed"), ("ls-files", "-o", "git ls-files failed"), ("ls-files", "-v", "git ls-files failed")]
        for command, flag, reason in cases:
            with self.subTest(command=command, flag=flag):
                self.faulted(sup.TREE, self.tree(env=self.failing_git_env(command, flag)), line=f"TREE  git: {reason}")

    def test_the_stand_in_git_runs_the_real_git_when_nothing_is_to_fail(self):
        """R-H060-068: the stand-in of the test above passes every other command through, so its faults come from the one it fails."""
        code, lines, err = self.tree(env=self.failing_git_env("no-such-command"))
        self.assertEqual((code, err, lines[0]), (1, "", "TREE  notes.md: untracked"))

    def test_a_run_from_a_subfolder_is_refused(self):
        """R-H060-068/7: from `src` the check asks for the top level and judges nothing (mutant: judges, so the log shows on every run)."""
        self.faulted(sup.TREE, self.tree(cwd=os.path.join(self.root, "src")), line=TOP)

    def test_a_run_through_a_link_to_the_top_level_is_the_top_level(self):
        """R-H060-068/8: from a symbolic link to the top level, made outside the repository, the lines are those of a run from the
        top level (mutant: compares the working folder with the top level as spelled, which the PWD of the child shows)."""
        link = os.path.join(self.tmp, "link-to-top")
        os.symlink(self.root, link)
        env = dict(self.env, PWD=link)
        result = self.tree(cwd=link, env=env)
        self.assertEqual(result, self.tree())
        self.assertEqual(result[:2], (1, ["TREE  notes.md: untracked", sup.tree_counts(1, 0), sup.tree_summary(1, 0, 1)]))


class EvidenceFaults(Faults):
    """The evidence check: git cannot run, no repository, a batch folder or an increment it cannot place."""

    def test_a_batch_folder_outside_the_repository(self):
        """R-H060-068/4: `--batch` names a folder that exists outside the repository (mutant: accepts it)."""
        outside = os.path.join(self.tmp, "elsewhere")
        os.makedirs(outside)
        reason = self.h2_reason("--batch", outside, "--inc", sup.INC)
        self.assertTrue(reason.endswith("is outside the repository"), reason)
        self.faulted(sup.EVIDENCE, self.drive(sup.EVIDENCE, "--batch", outside, "--inc", sup.INC), line="EVIDENCE  base: " + reason)

    def test_an_increment_the_plan_does_not_list(self):
        """R-H060-068/5: `inc-9` is no row of the plan (mutant: accepts it); the text is that of the hand-back check of h2 (T-780)."""
        reason = self.h2_reason("--batch", sup.BATCH, "--inc", "inc-9")
        self.assertEqual(reason, f"{sup.BATCH}/inc-9: is not a row of the plan")
        self.faulted(sup.EVIDENCE, self.drive(sup.EVIDENCE, "--batch", sup.BATCH, "--inc", "inc-9"), line="EVIDENCE  base: " + reason)

    def test_no_git_on_the_search_path(self):
        """R-H060-068/6: with an empty search path the check ends on one `cannot run git: ...` line, not a traceback (T-782)."""
        self.env = self.no_git_env()
        reason = self.h2_reason("--batch", sup.BATCH, "--inc", sup.INC)
        self.assertTrue(reason.startswith("cannot run git: "), reason)
        self.faulted(sup.EVIDENCE, self.evidence(), line="EVIDENCE  base: " + reason)

    @NOT_ON_WINDOWS
    def test_outside_a_git_repository(self):
        """R-H060-068: run in a folder of no repository (the search stops at its parent): `base: git rev-parse failed`."""
        bare = os.path.join(self.tmp, "no-repository")
        os.makedirs(bare)
        env = dict(self.env, GIT_CEILING_DIRECTORIES=self.tmp)
        self.faulted(sup.EVIDENCE, self.evidence(cwd=bare, env=env), line="EVIDENCE  base: git rev-parse failed")


if __name__ == "__main__":
    unittest.main()
