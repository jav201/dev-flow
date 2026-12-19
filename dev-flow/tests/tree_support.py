"""Test support for the tree check (tree_check.py, increment h3): a throwaway repository in the state the stage finds it, and one way to run the check.

TreeRepo is a scan_check_base.ScanRepo (git sees no setting of the machine, names are invented) with a committed batch folder
`.dev-flow/v2` that holds a step log `steps.log` (HEAD: "a\\n"), a source file `src/app.py` and the file `README.md`; the work tree
equals HEAD, so the check passes with 0 entries until a test changes it. grow() appends one line to the step log, the one change a
stage run makes: the step log is an ordinary entry, so a grown log is `modified` (ruling F-13). run_tree(...) runs the check from the top
level with exactly the given arguments; tree() adds the two options of the shipped stage entry. A test of a hostile name builds the name at run time; a platform that cannot make the file skips the test.
"""
import os
import subprocess
import sys
import unittest

import scan_check_base as base
import toy

TREE = os.path.join(base.SKILL, "scripts", "tree_check.py")
V2 = ".dev-flow/v2"
RECORD = f"{V2}/stages/E5-inc-1.json"
LOG = f"{V2}/steps.log"
ARGV = ["--batch", V2, "--record", RECORD]
PREFIX = "TREE  "
POSIX = unittest.skipUnless(os.name == "posix", "needs POSIX file names, links or FIFOs")


def untracked(path):
    """The line a run prints for an untracked path."""
    return f"{PREFIX}{path}: untracked"


def line(path, state):
    return f"{PREFIX}{path}: {state}"


def gaps(lines):
    """The lines a run printed before its COUNTS line: the gap lines, faults included."""
    cut = [i for i, x in enumerate(lines) if x.startswith("COUNTS ")]
    assert len(cut) == 1, f"expected one COUNTS line, got {lines!r}"
    return lines[:cut[0]]


def summary(entries, allowed, gap_count):
    """The summary line of the tree check for these counts."""
    verdict = "FAIL" if gap_count else "PASS"
    return f"tree_check: {entries} path(s) not committed, {allowed} allowed, {gap_count} gap(s) \u00b7 {verdict}"


class TreeRepo(base.ScanRepo):
    """self.root is the repository top level, a real path; every test starts from a committed tree with the step log at HEAD."""

    def setUp(self):
        super().setUp()
        self.write(LOG, "a\n")
        self.write("src/app.py", "def run():\n    return 1\n")
        self.commit("toy")

    def grow(self, text="b\n"):
        """Append one line to the step log: what the runner does after the checks of a stage; the check lists it as `modified`."""
        with open(os.path.join(self.root, LOG), "ab") as f:
            f.write(text.encode("utf-8"))

    def run_tree(self, *argv, cwd=None, env=None, timeout=60):
        """Run tree_check.py with exactly these arguments; -> (exit code, standard output lines, standard error)."""
        self.last = subprocess.run([sys.executable, "-I", "-B", TREE, *argv], cwd=cwd or self.root, env=env or self.env,
                                   capture_output=True, text=True, encoding="utf-8", timeout=timeout)
        return self.last.returncode, self.last.stdout.split("\n")[:-1], self.last.stderr

    def tree(self, *extra, cwd=None, env=None):
        """run_tree with the options of the shipped E5 entry followed by the extra arguments."""
        return self.run_tree(*ARGV, *extra, cwd=cwd, env=env)

    def only(self, *expected, code=1):
        """Run the check; assert exit code, no standard error and exactly these gap lines in this order; -> the lines."""
        got, lines, err = self.tree()
        self.assertEqual((got, err), (code, ""), lines)
        self.assertEqual(gaps(lines), list(expected))
        return lines

    def sub_git(self, folder, *args, check=True):
        """Run git in another folder (a nested repository, a submodule) with the test identity and no machine setting."""
        return subprocess.run(toy.GIT + args, cwd=folder, env=self.env, capture_output=True, text=True, encoding="utf-8", check=check)

    def nested(self, name="vendor/lib"):
        """A repository with one commit at name under the top level, not known to the outer repository."""
        folder = os.path.join(self.root, name)
        os.makedirs(folder)
        self.sub_git(folder, "init", "-q")
        with open(os.path.join(folder, "x.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write("x\n")
        self.sub_git(folder, "add", "-A")
        self.sub_git(folder, "commit", "-q", "-m", "inner")
        return folder

    def submodule(self, name="mod"):
        """A committed submodule `name` whose checked-out commit is the committed one; -> the folder of its work tree."""
        source = os.path.join(self.tmp, "modsrc")
        os.makedirs(source)
        self.sub_git(source, "init", "-q")
        with open(os.path.join(source, "m.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write("m\n")
        self.sub_git(source, "add", "-A")
        self.sub_git(source, "commit", "-q", "-m", "module")
        self.sub_git(self.root, "-c", "protocol.file.allow=always", "submodule", "add", "-q", source, name)
        self.commit("submodule")
        return os.path.join(self.root, name)

    def new_commit_in(self, folder):
        """Commit one more file inside the submodule or nested repository at folder: its checked-out commit now differs."""
        with open(os.path.join(folder, "n.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write("n\n")
        self.sub_git(folder, "add", "-A")
        self.sub_git(folder, "commit", "-q", "-m", "next")


def module():
    """The tree_check module itself, imported when a test asks for it (a missing module fails that test alone)."""
    scripts = os.path.join(base.SKILL, "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import tree_check
    return tree_check
