"""The eval build registry: every eval case has a builder, every builder a case, and every start state builds into its own repository (R-H060-021, R-H060-022)."""
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_registry as R  # noqa: E402

GIT_ID = ("-c", "user.name=tester", "-c", "user.email=tester@example.invalid", "-c", "commit.gpgsign=false")


def isolated_env(keep):
    """The child environment of a git call: no global or system git configuration, and HOME and XDG_CONFIG_HOME in the empty
    folder `keep`, so no global ignore or attributes file of the machine is read."""
    empty = os.path.join(keep, "gitconfig")
    open(empty, "wb").close()
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE")}
    env.update(GIT_CONFIG_GLOBAL=empty, GIT_CONFIG_SYSTEM=empty, HOME=keep, XDG_CONFIG_HOME=keep)
    return env


_KEEP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # removed when the module is released or the process ends


def git(folder, *args):
    subprocess.run(["git", *GIT_ID, "-C", folder, *args], check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, env=isolated_env(_KEEP.name))


def make_commit(folder):
    git(folder, "init", "-q")
    with open(os.path.join(folder, "a.txt"), "w", encoding="utf-8", newline="") as fh:
        fh.write("a\n")
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "first")


def raises(folder):
    raise RuntimeError("stage E4 failed")


def exits(folder):
    sys.exit("not empty")


def nothing(folder):
    return None


def init_only(folder):
    git(folder, "init", "-q")


def empty_git_entry(folder):
    os.makedirs(os.path.join(folder, ".git"))


class Gaps(unittest.TestCase):
    """R-H060-021: a case with no entry, an entry with no case, a folder with no prompt.md."""

    def cases(self):
        return R.case_names(R.EVALS)

    def test_case_without_entry(self):
        registry = {k: v for k, v in R.BUILDERS.items() if k != "fold-to-canon"}
        self.assertEqual(R.registry_gaps(self.cases(), registry), ["eval case 'fold-to-canon' has no entry in the build registry"])

    def test_entry_without_case(self):
        registry = dict(R.BUILDERS, **{"ghost-case": nothing})
        self.assertEqual(R.registry_gaps(self.cases(), registry), ["build registry entry 'ghost-case' names no eval case folder"])

    def test_listing_needs_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "a"))
            os.makedirs(os.path.join(tmp, "b"))
            for rel in (os.path.join("a", "prompt.md"), "RESULTS.md"):
                with open(os.path.join(tmp, rel), "w", encoding="utf-8", newline="") as fh:
                    fh.write("x\n")
            self.assertEqual(R.case_names(tmp), ["a"])

    def test_real_registry_has_no_gap(self):
        self.assertEqual(R.registry_gaps(self.cases(), R.BUILDERS), [], "\n".join(R.registry_gaps(self.cases(), R.BUILDERS)))


class GitIsolation(unittest.TestCase):
    """The helper git of this module reads no file of the operator's home folder (a global ignore file would hide a.txt)."""

    def test_a_global_ignore_file_of_the_real_home_does_not_reach_the_helper(self):
        with tempfile.TemporaryDirectory() as real_home, tempfile.TemporaryDirectory() as folder:
            os.makedirs(os.path.join(real_home, ".config", "git"))
            with open(os.path.join(real_home, ".config", "git", "ignore"), "w", encoding="utf-8", newline="\n") as fh:
                fh.write("*.txt\n")
            env = {k: v for k, v in os.environ.items() if k != "XDG_CONFIG_HOME"}
            env["HOME"] = real_home
            with mock.patch.dict(os.environ, env, clear=True):
                make_commit(folder)  # `git commit` fails with nothing to commit when the ignore file reached the child


class Faults(unittest.TestCase):
    """R-H060-022: a builder that raises, exits, leaves no repository of its own or no commit."""

    def fault(self, build, outer=False):
        with tempfile.TemporaryDirectory() as tmp:
            if outer:
                make_commit(tmp)
            folder = os.path.join(tmp, "case")
            os.makedirs(folder)
            return R.build_fault("x", build, folder)

    def test_builder_raises(self):
        self.assertEqual(self.fault(raises), "eval case 'x' did not build: RuntimeError: stage E4 failed")

    def test_builder_exits(self):
        self.assertEqual(self.fault(exits), "eval case 'x' did not build: exit not empty")

    def test_builder_writes_nothing(self):
        self.assertEqual(self.fault(nothing), "eval case 'x' did not build: the folder is not a git repository")

    def test_builder_without_commit(self):
        self.assertEqual(self.fault(init_only), "eval case 'x' did not build: the repository has no commit")

    def test_empty_folder_in_enclosing_repository(self):
        self.assertEqual(self.fault(nothing, outer=True), "eval case 'x' did not build: the folder is not a git repository")

    def test_git_entry_that_is_no_repository_in_enclosing_repository(self):
        """R-H060-022/8: a `.git` entry that is no repository must not borrow the commit of the repository around the folder."""
        self.assertEqual(self.fault(empty_git_entry, outer=True), "eval case 'x' did not build: the repository has no commit")

    def test_good_builder_has_no_fault(self):
        self.assertIsNone(self.fault(make_commit))

    def test_every_real_case_builds(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, build in sorted(R.BUILDERS.items()):
                with self.subTest(case=name):
                    folder = os.path.join(tmp, name)
                    os.makedirs(folder)
                    self.assertIsNone(R.build_fault(name, build, folder))


if __name__ == "__main__":
    unittest.main()
