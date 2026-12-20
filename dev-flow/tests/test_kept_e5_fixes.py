"""Fixes of the E5 review of increment h2 that touch the shared input and output of the three kept-work checks (rulings PL-1, PL-2, FL-1, TO-1, SG-1).

Why each matters: a batch folder that is a link must be read as a link (R-H060-032/6, 038/6, 047/11), not silently followed to the folder it
points at; `--batch .` is a batch folder like any other; a `{path}` inside a test file's name is a name, not a placeholder; a `--timeout`
no process can honour is a usage error, not a traceback; a signed last commit must not put signature text into the commit of a record.
"""
import os
import posixpath
import sys
import unittest
from unittest import mock

import kept_check_base as kb
import kept_common_support as sup
import test_scan_review_fixes as fixes
import test_kept_common_usage as usage
import toy_full

sys.path.insert(0, kb.SCRIPTS)
import kept_io  # noqa: E402
import record_tree  # noqa: E402
import tests_check  # noqa: E402

RANGE = "[--timeout <seconds, 1 to 86400>]\n"
USAGE = {"guards": "usage: guards_check.py --batch <batch> --inc <inc> " + RANGE,
         "tests": "usage: tests_check.py --batch <batch> --inc <inc> --src <src> --tests <tests> " + RANGE}


def gap_for(which, batch):
    """The line a check prints for an increment folder it reaches through the link `batch`."""
    return {"guards": f"GUARD  {batch}/{kb.INC}/03-rulings.md: is not a regular file",
            "tests": f"TESTS  {batch}/{kb.INC}/suite.json: is not a regular file",
            "handbacks": f"HANDBACK  {batch}/{kb.INC}: is not a folder of the work tree"}[which]


class BatchState(sup.CommonRepo):
    """A batch folder written at `where` (a path from the top level, "" for the top level) holding a passing increment."""

    def batch_state(self, where):
        """The plan, the requirements (the base is the commit before them), then a code change and a passing state."""
        join = lambda name: posixpath.join(where, name)  # noqa: E731
        self.write(join("00-increments.md"), toy_full.PLAN)
        self.commit("plan")
        self.write(join(f"{kb.INC}/01-requirements.md"), kb.toy.REQ + "\nA line that makes it no copy of another file.\n")
        self.commit("E1")
        self.write("src/dial.py", sup.EDITED)
        self.write(kb.GUARDS, kb.guards_text())
        self.write(join(f"{kb.INC}/suite.json"), kb.suite_text())
        self.write(join(f"{kb.INC}/handback-implementer.md"), kb.handback_text("implementer", kb.VALID_NOT_RUN))
        self.write(join(f"{kb.INC}/04-validation.md"), kb.valid_text())
        self.commit("state")

    def run_all_three(self, batch):
        """-> {check: (exit code, standard error, output lines)} with --batch as given."""
        out = {}
        for which in sup.WHICH:
            extra = ["--src", kb.SRC, "--tests", kb.TESTS] if which == "tests" else []
            code, lines, err = self.run_check(which, "--batch", batch, "--inc", kb.INC, *extra)
            out[which] = (code, err, lines)
        return out

    def link(self, target, name):
        try:
            os.symlink(target, os.path.join(self.root, name))
        except (OSError, NotImplementedError):
            self.skipTest("this host cannot make a symbolic link")


class LinkedBatchFolder(BatchState):
    """PL-1: the batch folder is named from the top level, no link below it is resolved, so the walks print their fault."""

    def test_a_link_to_the_committed_batch_folder_is_named_and_read_through_nowhere(self):
        """R-H060-032/6, 038/6, 047/11: .dev-flow/link-v2 -> . (the committed batch folder), --batch the link: the exact gap, never a pass."""
        self.pass_state()
        self.link(".", f"{kb.BATCH}/link-v2")
        for which, (code, err, lines) in self.run_all_three(f"{kb.BATCH}/link-v2").items():
            with self.subTest(which=which):
                self.assertEqual((code, err), (1, ""), lines)
                self.assertIn(gap_for(which, f"{kb.BATCH}/link-v2"), lines)
                self.assertNotIn('"handbacks": 1', "".join(lines))

    def test_a_top_level_reached_through_a_link_above_it_still_works(self):
        """R-H060-041/13: the repository spelled through a link (a linked home above the top level) is no link below it: all three checks,
        the tests check with --src and --tests spelled through the same link."""
        self.pass_state()
        spelled = os.path.join(self.tmp, "home-link")
        self.link(self.root, spelled)
        through = lambda name: os.path.join(spelled, name)  # noqa: E731
        for which in sup.WHICH:
            with self.subTest(which=which):
                extra = ["--src", through(kb.SRC), "--tests", through(kb.TESTS)] if which == "tests" else []
                code, lines, err = self.run_check(which, "--batch", through(kb.BATCH), "--inc", kb.INC, *extra)
                self.assertEqual((code, err, sup.gap_lines(lines)), (0, "", []), lines)

    def test_a_link_outside_the_repository_straight_to_the_batch_folder_is_outside(self):
        """R-H060-041/14: a link outside the repository whose target is the batch folder is no batch folder of the repository."""
        self.pass_state()
        outside = os.path.join(self.tmp, "ext-batch-link")
        self.link(os.path.join(self.root, kb.BATCH), outside)
        prefix = {"guards": "GUARD", "tests": "TESTS", "handbacks": "HANDBACK"}
        for which, (code, err, lines) in self.run_all_three(outside).items():
            with self.subTest(which=which):
                self.assertEqual((code, err), (1, ""), lines)
                self.assertEqual(sup.gap_lines(lines), [f"{prefix[which]}  base: {outside} is outside the repository"], lines)

    def test_a_src_folder_spelled_through_a_link_above_the_top_level_is_named_from_it(self):
        """R-H060-041/15: --src and --tests through a link above the top level name src and tests; an outside one is outside."""
        self.pass_state()
        spelled = os.path.join(self.tmp, "home-link")
        self.link(self.root, spelled)
        code, lines, err = self.run_check("tests", "--batch", kb.BATCH, "--inc", kb.INC, "--src", os.path.join(spelled, kb.SRC),
                                          "--tests", os.path.join(spelled, kb.TESTS))
        self.assertEqual((code, err, sup.gap_lines(lines)), (0, "", []), lines)
        elsewhere = os.path.join(self.tmp, "elsewhere")
        os.makedirs(elsewhere)
        code, lines, _ = self.run_check("tests", "--batch", kb.BATCH, "--inc", kb.INC, "--src", elsewhere, "--tests", kb.TESTS)
        self.assertEqual((code, sup.gap_lines(lines)), (1, [f"TESTS  base: {elsewhere} is outside the repository"]), lines)

    def test_a_link_followed_by_dot_dot_is_not_collapsed(self):
        """R-H060-041/16: `<batch>/<link>/..` and `--src <src>/<link>/..` name a link followed by `..`: the Gap, never a read through it."""
        self.pass_state()
        self.link(".", f"{kb.BATCH}/sub")
        self.link(self.tmp, f"{kb.SRC}/escape")
        said = "follows a symbolic link with ..: name the folder without it"
        batch = f"{kb.BATCH}/sub/.."
        for which, prefix in (("guards", "GUARD"), ("tests", "TESTS"), ("handbacks", "HANDBACK")):
            with self.subTest(which=which, kind="batch"):
                extra = ["--src", kb.SRC, "--tests", kb.TESTS] if which == "tests" else []
                code, lines, err = self.run_check(which, "--batch", batch, "--inc", kb.INC, *extra)
                self.assertEqual((code, err, sup.gap_lines(lines)), (1, "", [f"{prefix}  base: {batch} {said}"]), lines)
        code, lines, _ = self.run_check("tests", "--batch", kb.BATCH, "--inc", kb.INC, "--src", f"{kb.SRC}/escape/..", "--tests", kb.TESTS)
        self.assertEqual((code, sup.gap_lines(lines)), (1, [f"TESTS  base: {kb.SRC}/escape/.. {said}"]), lines)

    def test_a_link_followed_by_dot_dot_above_or_at_the_top_level_is_not_collapsed(self):
        """R-H060-041/17: `<outside-link>/../<repo>/<batch>` and `--src <sub>/<top-link>/../<top-link>/src` are the Gap too, never a collapse."""
        self.pass_state()
        outside = os.path.join(self.tmp, "outside-link")
        self.link(os.path.join(self.root, kb.SRC), outside)
        self.link(self.root, f"{kb.TESTS}/top-link")
        said = "follows a symbolic link with ..: name the folder without it"
        batch = f"{outside}/../repo/{kb.BATCH}"
        for which, prefix in (("guards", "GUARD"), ("tests", "TESTS"), ("handbacks", "HANDBACK")):
            with self.subTest(which=which, kind="batch"):
                extra = ["--src", kb.SRC, "--tests", kb.TESTS] if which == "tests" else []
                code, lines, err = self.run_check(which, "--batch", batch, "--inc", kb.INC, *extra)
                self.assertEqual((code, err, sup.gap_lines(lines)), (1, "", [f"{prefix}  base: {batch} {said}"]), lines)
        src = f"{kb.TESTS}/top-link/../top-link/{kb.SRC}"
        code, lines, _ = self.run_check("tests", "--batch", kb.BATCH, "--inc", kb.INC, "--src", src, "--tests", kb.TESTS)
        self.assertEqual((code, sup.gap_lines(lines)), (1, [f"TESTS  base: {src} {said}"]), lines)
        for path in (batch, os.path.join(self.root, src)):
            with self.subTest(direct=path), self.assertRaises(kept_io.stage_trace.Gap) as caught:
                kept_io.from_top(self.root, path)
            self.assertEqual(str(caught.exception), f"{path} {said}")

    def test_dot_dot_with_no_link_on_the_way_still_names_the_folder(self):
        """R-H060-041/16: `--batch ../.dev-flow` from the folder src (no link) passes, as before."""
        self.pass_state()
        for which in ("guards", "handbacks"):
            with self.subTest(which=which):
                code, lines, err = self.run_check(which, "--batch", f"../{kb.BATCH}", "--inc", kb.INC, cwd=os.path.join(self.root, kb.SRC))
                self.assertEqual((code, err, sup.gap_lines(lines)), (0, "", []), lines)


class BatchFolderIsTheTopLevel(BatchState):
    """PL-2: `--batch .` names the increment `inc-1/...`, never `./inc-1/...`, which the walk refuses."""

    def test_the_three_checks_read_an_increment_of_a_batch_that_is_the_top_level(self):
        """PL-2: guards, tests and hand-backs pass on a valid increment whose batch folder is `.` (mutant: joins `./inc-1`)."""
        self.batch_state("")
        for which, (code, err, lines) in self.run_all_three(".").items():
            with self.subTest(which=which):
                self.assertEqual((code, err, sup.gap_lines(lines)), (0, "", []), lines)


class FillOnePlaceholder(unittest.TestCase):
    """FL-1: `fill` substitutes the one placeholder the list holds, once, and never looks inside the value it put in."""

    def test_a_file_name_that_holds_the_text_of_the_other_placeholder_is_kept(self):
        """R-H060-030: test_{path}.py under {file} stays test_{path}.py (mutant: the second replace turns it into a path)."""
        got = tests_check.fill(["run", "-p", "{file}"], "test_{path}.py", "tests/test_{path}.py")
        self.assertEqual(got, ["run", "-p", "test_{path}.py"])

    def test_a_path_that_holds_the_text_of_the_other_placeholder_is_kept(self):
        """R-H060-030: under {path} a path that holds {file} stays as it is."""
        got = tests_check.fill(["run", "{path}"], "x.py", "tests/{file}.py")
        self.assertEqual(got, ["run", "tests/{file}.py"])

    def test_each_placeholder_is_replaced_in_its_own_list(self):
        """R-H060-030: the plain cases hold: {file} by the base name, {path} by the path."""
        self.assertEqual(tests_check.fill(["a", "x{file}y"], "n.py", "t/n.py"), ["a", "xn.pyy"])
        self.assertEqual(tests_check.fill(["a", "x{path}y"], "n.py", "t/n.py"), ["a", "xt/n.pyy"])


class TimeoutBounds(sup.CommonRepo):
    """TO-1: `--timeout` is a whole number from 1 to 86400; a larger one, however long, is a usage error read before any int()."""

    def refused(self, which, value):
        code, lines, err = self.run_check(which, *usage.good(which), "--timeout", value)
        self.assertEqual((code, lines, err), (2, [], USAGE[which]), len(value))

    def test_a_value_above_86400_is_a_usage_error(self):
        """R-H060-040/11: 86401, a 19-digit value and a 5000-digit value (mutants: OverflowError, ValueError tracebacks)."""
        for which in usage.TIMED:
            for value in ("86401", "99999", "9999999999999999999", "9" * 5000):
                with self.subTest(which=which, digits=len(value)):
                    self.refused(which, value)

    def test_the_largest_value_is_accepted(self):
        """R-H060-040/11: 86400 is accepted (mutant: bound off by one)."""
        self.pass_state()
        for which in usage.TIMED:
            with self.subTest(which=which):
                code, lines, err = self.check(which, "--timeout", "86400")
                self.assertEqual((code, err), (0, ""), lines)

    def test_the_usage_lines_name_the_range(self):
        """R-H060-040/11: the usage line on standard error reads `[--timeout <seconds, 1 to 86400>]` (written out here, not taken from sup)."""
        for which in usage.TIMED:
            with self.subTest(which=which):
                code, lines, err = self.run_check(which, *usage.good(which), "--timeout", "0")
                self.assertEqual((code, lines, err), (2, [], USAGE[which]))


class SignedLastCommit(sup.CommonRepo):
    """SG-1: with log.showSignature on and a signed commit, the commit of a record is a hash, not verification text."""

    def test_the_commit_of_a_record_is_its_hash_under_show_signature(self):
        """R-H060-042/8: commit_of returns the 40-digit id of the signed commit (mutant: no --no-show-signature, text before the hash)."""
        self.ready()
        fixes.PlanBaseUnderShowSignature.sign_plan_commit(self)
        head = self.git("rev-parse", "HEAD").strip()
        here = os.getcwd()
        os.chdir(self.root)
        try:
            with mock.patch.dict(os.environ, self.env):
                self.assertEqual(record_tree.commit_of(f"{kb.INC_DIR}/04-validation.md"), (head, ""))
        finally:
            os.chdir(here)


if __name__ == "__main__":
    unittest.main()
