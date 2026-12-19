"""Test support for the requirements both checks of increment h3 share (R-H060-066 to R-H060-070): printed paths, usage errors,
placement and git faults, lines and counts, time bounds. No test lives here.

Common is a KeptRepo (git sees no setting of the machine, names are invented) that can commit a clean tree for the tree check, run
either check as a child exactly as the stage runner does (`-I -B`, no shell) and hand back its exit code, its standard output lines
decoded as strict UTF-8 and its standard error. The expected texts (usage lines, count and summary forms, fix texts) come from the
pinned forms of interfaces.md sections 1 and 2, not from the code under test. A fixture that names a file with a byte or a character
a platform refuses is skipped there with a reason, never silently.
"""
import os
import shutil
import subprocess
import sys
import time

import kept_check_base as kb

TREE, EVIDENCE = "tree", "evidence"
SCRIPT = {TREE: os.path.join(kb.SCRIPTS, "tree_check.py"), EVIDENCE: os.path.join(kb.SCRIPTS, "evidence_check.py")}
BATCH, INC, INC_DIR = kb.BATCH, kb.INC, kb.INC_DIR
SRC, DIAL = kb.SRC, kb.DIAL
RECORD, LOG = f"{BATCH}/stages/E5-{INC}.json", f"{BATCH}/steps.log"
OLD_LOG = "first\nsecond\n"
ARGV = {TREE: ["--batch", BATCH, "--record", RECORD], EVIDENCE: ["--batch", BATCH, "--inc", INC]}
REQUIRED = {TREE: ["--batch", "--record"], EVIDENCE: ["--batch", "--inc"]}
USAGE = {
    TREE: "usage: tree_check.py --batch <batch> --record <path> "
          "(paths from the top level: no empty, . or .. part, no backslash, no control character)",
    EVIDENCE: "usage: evidence_check.py --batch <batch> --inc <inc>",
}
DOT = " \u00b7 "
FAILED_RUN = "named as a pass and holds a failed run: save the passing run alone, or rename the file or its folder"
FAILED_LINE = "FAILED (failures=1)\n"
WINDOWS = os.name == "nt"


def tree_counts(uncommitted, allowed):
    return f'COUNTS {{"uncommitted": {uncommitted}, "allowed": {allowed}}}'


def tree_summary(uncommitted, allowed, gaps):
    return f"tree_check: {uncommitted} path(s) not committed, {allowed} allowed, {gaps} gap(s)" + DOT + ("FAIL" if gaps else "PASS")


def evidence_counts(files, named, failed):
    return f'COUNTS {{"evidence_files": {files}, "pass_named": {named}, "failed_runs": {failed}}}'


def evidence_summary(files, named, failed, gaps):
    return (f"evidence_check: {files} file(s), {named} named as a pass, {failed} with a failed run, {gaps} gap(s)"
            + DOT + ("FAIL" if gaps else "PASS"))


def failed_line(path, number):
    """The evidence line of a pass-named file whose first failed-run line is number."""
    return f"EVIDENCE  {path}:{number}: {FAILED_RUN}"


def remove_tree(top):
    """Remove a folder tree with no recursion: shutil.rmtree of Python 3.11 recurses once per level and fails at 1500 levels."""
    folders, stack = [], [top]
    while stack:
        here = stack.pop()
        folders.append(here)
        with os.scandir(here) as entries:
            for entry in entries:
                if entry.is_dir(follow_symlinks=False):
                    stack.append(entry.path)
                else:
                    os.unlink(entry.path)
    for here in reversed(folders):
        os.rmdir(here)


class Common(kb.KeptRepo):
    """KeptRepo plus the helpers of the five common requirements; self.elapsed is the wall time of the last run."""

    def clean(self):
        """Commit a tree in which the tree check finds nothing: the ready state and a step log that HEAD holds."""
        self.ready(commit=False)
        self.write(LOG, OLD_LOG)
        self.commit("clean tree")

    def drive(self, which, *argv, cwd=None, env=None, timeout=60):
        """Run one check as a child with exactly these arguments; -> (exit code, standard output lines, standard error).
        The completed process stays in self.last. A child with no verdict within timeout seconds fails the test."""
        start = time.monotonic()
        try:
            self.last = subprocess.run([sys.executable, "-I", "-B", SCRIPT[which], *argv], cwd=cwd or self.root, env=env or self.env,
                                       stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            self.fail(f"the {which} check printed no verdict within {timeout} s")
        self.elapsed = time.monotonic() - start
        try:
            out = self.last.stdout.decode("utf-8")
        except UnicodeDecodeError as e:
            self.fail(f"standard output is not valid UTF-8: {e}")
        out = out.replace("\r\n", "\n")
        self.assertTrue(out == "" or out.endswith("\n"), "standard output does not end with a line end")
        return self.last.returncode, out.split("\n")[:-1], self.last.stderr.decode("utf-8", "replace").replace("\r\n", "\n")

    def tree(self, *extra, cwd=None, env=None):
        return self.drive(TREE, *ARGV[TREE], *extra, cwd=cwd, env=env)

    def evidence(self, *extra, cwd=None, env=None):
        return self.drive(EVIDENCE, *ARGV[EVIDENCE], *extra, cwd=cwd, env=env)

    def evidence_files(self):
        """How many regular files (no link) lie below the increment folder now, counted by a walk, for shallow folders."""
        top = os.path.join(self.root, INC_DIR)
        return sum(1 for here, _, files in os.walk(top) for x in files if not os.path.islink(os.path.join(here, x)))

    def bulk(self, folder, count, data=b"x\n"):
        """Write count small files `f<n>.txt` in a new folder of the repository (no git call per file)."""
        path = os.path.join(self.root, folder)
        os.makedirs(path)
        for i in range(count):
            with open(os.path.join(path, f"f{i:05d}.txt"), "wb") as f:
                f.write(data)

    def deep(self, folder, levels):
        """Make `levels` folders `d` nested below the folder of the repository, one mkdir each (os.makedirs recurses); -> the deepest
        path. The first one is removed without recursion when the test ends, before the temporary folder is."""
        here = os.path.join(self.root, folder)
        os.makedirs(here)
        for n in range(levels):
            here = os.path.join(here, "d")
            os.mkdir(here)
            if n == 0:
                self.addCleanup(remove_tree, here)
        return here

    def no_git_env(self):
        """The child's environment with no git on its search path."""
        empty = os.path.join(self.tmp, "no-git")
        os.makedirs(empty, exist_ok=True)
        return dict(self.env, PATH=empty)

    def failing_git_env(self, command, flag=""):
        """The child's environment with a `git` in front of the real one that exits 1 when its arguments hold `command` and, if given,
        `flag`, and runs the real git otherwise (a POSIX shell script). -> the environment."""
        folder = os.path.join(self.tmp, "shim")
        os.makedirs(folder, exist_ok=True)
        script = os.path.join(folder, "git")
        with open(script, "w", encoding="utf-8", newline="\n") as f:
            f.write('#!/bin/sh\nhit=""\nneed="$H3_FLAG"\nfor a in "$@"; do\n  [ "$a" = "$H3_COMMAND" ] && hit=1\n'
                    '  [ -n "$H3_FLAG" ] && [ "$a" = "$H3_FLAG" ] && need=""\ndone\n'
                    '[ -n "$hit" ] && [ -z "$need" ] && exit 1\nexec "$H3_REAL" "$@"\n')
        os.chmod(script, 0o755)
        real = shutil.which("git", path=self.env["PATH"])
        return dict(self.env, PATH=folder + os.pathsep + self.env["PATH"], H3_COMMAND=command, H3_FLAG=flag, H3_REAL=real)

    def fault_lines(self, which, line):
        """What a placement or git fault prints: the one fault line, the zero counts, the summary of one gap."""
        counts = tree_counts(0, 0) if which == TREE else evidence_counts(0, 0, 0)
        summary = tree_summary(0, 0, 1) if which == TREE else evidence_summary(0, 0, 0, 1)
        return [line, counts, summary]
