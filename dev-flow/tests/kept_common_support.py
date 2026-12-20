"""Test support for the requirements all three E5 checks share (R-H060-039 to R-H060-043): output forms, usage, placement, folders, printing.

No test lives here. CommonRepo is a KeptRepo that knows the three checks' prefixes, usage lines, count keys and summary forms, can run a
check from a folder below the top level, can rebuild the increment base so that it already holds files, and can commit a state in which
a given check passes or shows one gap. The expected texts come from the pinned forms of interfaces.md section 2, not from the code.
"""
import json
import os

import kept_check_base as kb

WHICH = ("guards", "tests", "handbacks")
PREFIX = {"guards": "GUARD", "tests": "TESTS", "handbacks": "HANDBACK"}
SCRIPT = kb.CHECKS
FORMS = {"guards": "--batch <batch> --inc <inc> [--timeout <seconds, 1 to 86400>]",
         "tests": "--batch <batch> --inc <inc> --src <src> --tests <tests> [--timeout <seconds, 1 to 86400>]",
         "handbacks": "--batch <batch> --inc <inc>"}
DOT = " \u00b7 "
SUMMARY = {
    "guards": "guards_check: {guards} guard(s), {guard_tests} test(s), {guards_removed} removed, {g} gap(s)",
    "tests": "tests_check: {changed} changed module(s), {importers} importer(s), {importer_tests} test(s), {tests_removed} removed, {g} gap(s)",
    "handbacks": "handback_check: {handbacks} hand-back(s), {not_run} Not run line(s), {g} gap(s)",
}
EDITED = kb.DIAL + "\n# edited\n"
BROKEN = "def (:\n"
OTHER = "import unittest\n\n\nclass Other(unittest.TestCase):\n    def test_other(self):\n        self.assertTrue(True)\n"


def usage(which):
    """The usage line of a check, as pinned (standard error, exit 2)."""
    return f"usage: {SCRIPT[which]} {FORMS[which]}"


def fault(which, reason):
    """The one line a placement fault prints."""
    return f"{PREFIX[which]}  base: {reason}"


def gap_lines(lines):
    """The gap lines of an output: not indented, not the COUNTS line, not the summary."""
    return [x for x in lines if not x.startswith(("    ", "COUNTS ")) and not x.endswith((DOT + "PASS", DOT + "FAIL"))]


def counts_line(counts):
    """The COUNTS line for a dict, keys in the order given."""
    return "COUNTS " + json.dumps(counts)


def summary_line(which, counts, gaps):
    """The summary line a check prints for these counts and this number of gap lines."""
    return SUMMARY[which].format(g=gaps, **counts) + DOT + ("FAIL" if gaps else "PASS")


class CommonRepo(kb.KeptRepo):
    """KeptRepo plus the helpers of the five common requirements."""

    def rebase(self, files):
        """Move the increment base forward: drop the requirements commit, commit `files` (path to text), commit the requirements
        again. self.base becomes the commit that holds the files."""
        self.git("reset", "-q", "--hard", self.base)
        for rel, text in files.items():
            self.write(rel, text)
        self.commit("code with extra files")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.write(f"{kb.INC_DIR}/01-requirements.md", kb.toy.REQ)
        self.commit("E1")

    def pass_state(self):
        """Commit a state in which every check passes with non-zero counts: one guard, a changed source, one hand-back."""
        self.ready(commit=False)
        self.write(kb.GUARDS, kb.guards_text(kb.guard("dial", "test_dial.py")))
        self.write(f"{kb.SRC}/dial.py", EDITED)
        self.commit("pass state")

    def gap_state(self):
        """Commit a state in which each check shows exactly one gap: a guards file out of its form, a changed source with a suite
        that has no file_argv, and no hand-back file."""
        self.ready(commit=False)
        self.write(kb.GUARDS, '{"guards": {}}')
        self.write(f"{kb.SRC}/dial.py", EDITED)
        self.write(f"{kb.INC_DIR}/suite.json", kb.suite_text(file_argv=None))
        os.remove(os.path.join(self.root, kb.INC_DIR, "handback-implementer.md"))
        self.commit("gap state")

    def folder_args(self, which, sub):
        """The arguments of a run whose working folder is the top-level folder `sub` (src or tests): paths relative to it."""
        args = ["--batch", f"../{kb.BATCH}", "--inc", kb.INC]
        if which == "tests":
            args += ["--src", "." if sub == kb.SRC else f"../{kb.SRC}", "--tests", "." if sub == kb.TESTS else f"../{kb.TESTS}"]
        return args

    def from_folder(self, which, sub):
        """Run a check from the folder `sub` of the repository; -> (exit code, standard output lines, standard error)."""
        return self.run_check(which, *self.folder_args(which, sub), cwd=os.path.join(self.root, sub))
