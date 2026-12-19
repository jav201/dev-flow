"""R-H060-041: a placement or git fault ends each check with exit 1 and the one fault line, and nothing else is judged.

Why it matters: a check that cannot place its top level, its batch, its increment base or its folders has no ground to judge on; if it
went on (or exited 0) the stage would pass with nothing checked. The fault lines are the pinned `<check>  base: <reason>` and
`<check>  git: git <command> failed`; the repository is left with no ready state, so a check that judged on would add a gap line.
"""
import os
import unittest

import kept_check_base as kb
import kept_common_support as sup

IN_NO_COMMIT = f"{kb.INC_DIR}/01-requirements.md is in no commit of HEAD: commit the work of E1 before this stage (REC-5)"
TOP_LEVEL = "{} is the repository top level: name a folder inside it"


class Placement(sup.CommonRepo):
    """One fault per test; the checks that have the option under test are driven."""

    def faulted(self, which, reason, *argv, cwd=None):
        """The check ends with exit 1, its one fault line `<check>  base: <reason>` and then COUNTS and the summary."""
        code, lines, err = self.run_check(which, *argv, cwd=cwd)
        self.assertEqual(code, 1, (lines, err))
        self.assertEqual(sup.gap_lines(lines), [sup.fault(which, reason)], lines)
        self.assertEqual(len(lines), 3, lines)
        self.assertTrue(lines[-1].endswith(sup.DOT + "FAIL"), lines)

    def line_of(self, which, *argv, cwd=None):
        """Run a check; -> (exit code, its gap lines)."""
        code, lines, _ = self.run_check(which, *argv, cwd=cwd)
        return code, sup.gap_lines(lines)

    def args(self, which, **change):
        """The toy command line of a check with some options replaced (batch=, inc=, src=, tests=)."""
        values = {"--batch": kb.BATCH, "--inc": kb.INC, "--src": kb.SRC, "--tests": kb.TESTS}
        values.update({f"--{k}": v for k, v in change.items()})
        keep = ["--batch", "--inc"] + (["--src", "--tests"] if which == "tests" else [])
        return [x for option in keep for x in (option, values[option])]

    def outside(self):
        """A folder that exists and lies outside the repository."""
        path = os.path.join(self.tmp, "elsewhere")
        os.makedirs(path)
        return path

    def test_no_git_on_the_search_path(self):
        """R-H060-041/1: with an empty search path the check cannot run git: exit 1 and `base: cannot run git: ...` (mutant: judges)."""
        nogit = os.path.join(self.tmp, "nogit")
        os.makedirs(nogit)
        self.env["PATH"] = nogit
        for which in sup.WHICH:
            with self.subTest(which):
                code, gaps = self.line_of(which, *self.args(which))
                self.assertEqual(code, 1)
                self.assertEqual(len(gaps), 1, gaps)
                self.assertTrue(gaps[0].startswith(sup.fault(which, "cannot run git: ")), gaps)

    def test_outside_a_git_repository(self):
        """R-H060-041/2: run in a folder of no repository: exit 1 and `base: git rev-parse failed` (mutant: exits 0)."""
        bare = os.path.join(self.tmp, "no-repository")
        os.makedirs(bare)
        for which in sup.WHICH:
            with self.subTest(which):
                self.faulted(which, "git rev-parse failed", *self.args(which), cwd=bare)

    def test_a_batch_folder_outside_the_repository(self):
        """R-H060-041/3: --batch names a folder that exists outside the repository (mutant: accepts it)."""
        elsewhere = self.outside()
        for which in sup.WHICH:
            with self.subTest(which):
                code, gaps = self.line_of(which, *self.args(which, batch=elsewhere))
                self.assertEqual(code, 1)
                self.assertEqual(len(gaps), 1, gaps)
                self.assertTrue(gaps[0].startswith(sup.fault(which, "")), gaps)
                self.assertTrue(gaps[0].endswith(" is outside the repository"), gaps)

    def test_a_batch_folder_named_through_a_link_to_outside_the_repository(self):
        """R-H060-041/3: --batch names, with no `..`, a link below the top level that points outside the repository: the name
        places from the top level, and the base placement refuses its real path (mutant: accepts it)."""
        os.symlink(self.outside(), os.path.join(self.root, "outlink"))
        for which in sup.WHICH:
            with self.subTest(which):
                self.faulted(which, "outlink is outside the repository", *self.args(which, batch="outlink"))

    def test_an_increment_the_plan_does_not_list(self):
        """R-H060-041/4: --inc names a row the plan does not have (mutant: accepts it)."""
        for which in sup.WHICH:
            with self.subTest(which):
                self.faulted(which, f"{kb.BATCH}/inc-9: is not a row of the plan", *self.args(which, inc="inc-9"))

    def test_requirements_in_no_commit(self):
        """R-H060-041/5: the increment's requirements are in no commit, so its base cannot be placed (mutant: judges anyway)."""
        self.git("reset", "-q", "--hard", self.base)
        for which in sup.WHICH:
            with self.subTest(which):
                self.faulted(which, IN_NO_COMMIT, *self.args(which))

    def test_a_src_folder_outside_the_repository(self):
        """R-H060-041/6: --src names a folder outside the repository (mutant: accepts it)."""
        elsewhere = self.outside()
        code, gaps = self.line_of("tests", *self.args("tests", src=elsewhere))
        self.assertEqual(code, 1)
        self.assertEqual(len(gaps), 1, gaps)
        self.assertTrue(gaps[0].startswith(sup.fault("tests", "")) and gaps[0].endswith(" is outside the repository"), gaps)

    def test_a_tests_path_that_names_a_file(self):
        """R-H060-041/7: --tests names a file (mutant: accepts a path that is no folder)."""
        path = f"{kb.TESTS}/test_dial.py"
        self.faulted("tests", f"{path} is not a folder", *self.args("tests", tests=path))

    def test_a_later_git_command_that_fails(self):
        """R-H060-041/8: git cannot read the index, so the diff of the changed files fails: exit 1 and `git: git diff failed`."""
        self.ready()
        self.write(".git/index", "not an index\n")
        code, lines, err = self.check("tests")
        self.assertEqual(code, 1, (lines, err))
        self.assertEqual(sup.gap_lines(lines), ["TESTS  git: git diff failed"], lines)

    def test_a_tests_folder_that_is_a_symbolic_link(self):
        """R-H060-041/9: --tests names a link to a folder (mutant: follows the link)."""
        os.symlink(os.path.join(self.root, kb.TESTS), os.path.join(self.root, "tests_link"))
        self.faulted("tests", "tests_link is not a folder", *self.args("tests", tests="tests_link"))

    def test_src_dot_at_the_top_level(self):
        """R-H060-041/10: --src . from the top level is the repository top level (mutant: accepts it)."""
        self.faulted("tests", TOP_LEVEL.format("."), *self.args("tests", src="."))

    def test_tests_dot_dot_from_one_folder_below_the_top_level(self):
        """R-H060-041/11: from the folder src, --tests .. is the top level again (mutant: accepts it)."""
        argv = ["--batch", f"../{kb.BATCH}", "--inc", kb.INC, "--src", ".", "--tests", ".."]
        self.faulted("tests", TOP_LEVEL.format(".."), *argv, cwd=os.path.join(self.root, kb.SRC))

    def test_the_fault_line_is_the_pinned_form_for_every_prefix(self):
        """R-H060-041: the three prefixes of one fault differ in the prefix alone (GUARD, TESTS, HANDBACK), nothing else."""
        reasons = set()
        for which in sup.WHICH:
            _, gaps = self.line_of(which, *self.args(which, inc="inc-9"))
            reasons.add(gaps[0].split("  ", 1)[1])
        self.assertEqual(reasons, {f"base: {kb.BATCH}/inc-9: is not a row of the plan"})


if __name__ == "__main__":
    unittest.main()
