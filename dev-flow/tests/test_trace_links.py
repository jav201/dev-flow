"""trace_check --stage E5 --tests: symbolic links and hidden parents (H-1, closes the symlink bypass of G-9; F21, a tests folder that
is really `.git`, source or a folder outside the project). Each known-bad call has a known-good twin in the same toy. Link cases
need a platform that can create symbolic links; they skip (not pass) where it cannot."""
import os
import sys
import tempfile
import unittest

import test_stage_checks as S

IDS = " ".join(S.toy.IDS)
DOT = "starting with '.'"


class Placed(S.Toy):
    """The toy lives in <tmp>/<PARENT> with a real folder `sibling` (holding a test file that names every id) beside <tmp>."""
    PARENT = "toy"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.top = os.path.realpath(tmp.name)
        self.root = os.path.join(self.top, self.PARENT)
        os.makedirs(self.root)
        self.t = S.toy.build(self.root)
        self.req = self.t["req"]
        self.inc = os.path.dirname(self.req)
        S.toy._write(self.top, "sibling/test_gauges.py", S.toy.TESTS)
        S.toy._write(self.top, self.PARENT.split(os.sep)[-1] + "-extra/test_gauges.py", S.toy.TESTS)

    def link(self, name, target):
        try:
            os.symlink(target, os.path.join(self.root, name), target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("this platform cannot create symbolic links here")

    def refused(self, folder, message):
        code, out, err = self.e5("--tests", folder, "--counts")
        self.assertEqual(code, 2, out + err)
        self.assertIn(message, err)
        self.assertNotIn("COUNTS", out)
        self.assertNotIn("PASS", out)


@unittest.skipUnless(hasattr(os, "symlink"), "no os.symlink on this platform")
class Links(Placed, unittest.TestCase):
    def test_link_to_the_git_folder_is_refused(self):
        """TEST / H-1: `linked -> .git` is read as the folder it points to, which starts with a dot: exit 2 with the dot-component
        message and no PASS (the link name alone is visible, so before H-1 it passed)."""
        self.link("linked", ".git")
        self.refused("linked", DOT)

    def test_reviewer_case_link_to_git_through_the_runner(self):
        """TEST / H-1 (stage): tests/ removed and committed, every id named in the commit message, `ln -s .git linked`, runner given
        `--arg tests=linked`: before H-1 TEST read `.git/COMMIT_EDITMSG` through the link and the stage passed with no test file;
        now E5-trace fails. The twin (a link to the real tests folder) is not refused."""
        self.sh(list(S.toy.GIT) + ["rm", "-rq", "tests"])
        self.sh(list(S.toy.GIT) + ["commit", "-q", "-m", "drop the tests " + IDS])
        self.link("linked", ".git")
        argv = [sys.executable, "-X", "utf8", "-I", S.RUNNER, "--skill", S.SKILL, "--stage", "E5", "--workdir", self.root,
                "--arg", "req=" + self.req, "--arg", "base=" + self.t["base"], "--arg", "src=" + self.t["src"]]
        code, out, _ = self.sh(argv + ["--arg", "tests=linked"])
        self.assertNotEqual(code, 0, out)
        self.assertRegex(out, r"(?m)^FAIL E5-trace")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)

    def test_link_to_the_tests_folder_runs(self):
        """TEST / H-1: the twin: `okay -> tests` is a visible folder inside the project; the stage runs and passes."""
        self.link("okay", "tests")
        code, out, err = self.e5("--tests", "okay", "--counts")
        self.assertEqual(code, 0, out + err)
        self.assertIn("COUNTS", out)

    def test_link_whose_target_is_outside_is_refused(self):
        """TEST / H-1: `out -> <the real sibling folder>` has a visible name and a target beyond the project: exit 2, `is outside`."""
        self.link("out", os.path.join(self.top, "sibling"))
        self.refused("out", "is outside the project")

    def test_link_to_the_source_root_is_refused(self):
        """TEST / H-1, F-R5: a link to the source root is resolved first, so the `must hold tests only` rule still sees the source."""
        self.link("srclink", self.t["src"])
        self.refused("srclink", "must hold tests only")


class Placement(Placed, unittest.TestCase):
    def test_sibling_folder_is_outside_the_project(self):
        """TEST / H-1, F-R5: `../sibling` names every id in a real folder beside the toy: exit 2, `is outside the project`; before
        the containment test the ids found there would pass TEST."""
        self.refused("../sibling", "is outside the project")

    def test_sibling_whose_name_starts_with_the_project_name_is_outside(self):
        """TEST / H-1: `../toy-extra` begins with the project's own path as a string but is another folder: exit 2, `is outside`
        (a containment test done on text prefixes would accept it)."""
        self.refused("../toy-extra", "is outside the project")

    def test_absolute_path_inside_the_project_runs(self):
        """TEST / H-1: the twin: an absolute path to the toy's own tests folder is inside the project and passes."""
        self.assertEqual(self.e5("--tests", os.path.join(self.root, "tests"))[0], 0)

    def test_absolute_path_outside_the_project_is_refused(self):
        """TEST / H-1: the twin of the absolute case: an absolute path to the sibling folder is refused as outside."""
        self.refused(os.path.join(self.top, "sibling"), "is outside the project")


class HiddenParent(Placed, unittest.TestCase):
    PARENT = os.path.join(".hid", "toy")

    def test_project_under_a_hidden_folder_is_not_refused_for_that(self):
        """TEST / H-1: a project that itself lives under `.hid/` passes with `--tests tests` and with the absolute path of the same
        folder (the dot test runs on the path relative to the project, not on the raw path); a hidden folder INSIDE it is
        still refused."""
        self.assertEqual(self.e5("--tests", "tests")[0], 0)
        self.assertEqual(self.e5("--tests", os.path.join(self.root, "tests"))[0], 0)
        self.refused(".dev-flow", DOT)


if __name__ == "__main__":
    unittest.main()
