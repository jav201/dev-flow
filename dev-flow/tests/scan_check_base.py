"""Test support for scan_check.py: a throwaway git repository whose batch plan is in a commit, and one way to run the scan in it.

The child sees no git setting of the machine: GIT_CONFIG_GLOBAL and GIT_CONFIG_SYSTEM name an empty file, HOME and XDG_CONFIG_HOME are the
test's temporary folder (no global ignore or attributes file is read), and a test sets what it
needs inside its own repository (self.git("config", ...)). NAME is an invented account name and home(...) builds a home-path shape
at run time, so no test source holds one. The deny list of the clone that runs the tests is never read: pass deny(...) with --deny,
or write the list into the test repository's own git folder.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.normpath(os.path.join(HERE, os.pardir))
SCAN = os.path.join(SKILL, "scripts", "scan_check.py")
sys.path.insert(0, HERE)
import toy  # noqa: E402
import toy_full  # noqa: E402

BATCH, INC = toy_full.BATCH, toy_full.INC
PLAN_FILE = f"{BATCH}/00-increments.md"
RULINGS_FILE = f"{BATCH}/{INC}/03-rulings.md"
NAME = "quill" + "wright"
SHAPES = {"posix": ("", "home"), "mac": ("", "Users"), "drive": ("C:", "Users"), "wsl": ("", "mnt", "c", "Users"),
          "gitbash": ("", "c", "Users")}


def home(shape="posix", name=NAME, tail=""):
    """A home path of one of the five shapes with forward slashes, joined here so that no source line holds one."""
    return "/".join(SHAPES[shape] + (name,)) + tail


def toy_suite_waived():
    """How many findings the toy builders' own waiver covers: what toy.suite_waiver says about the suite.json they write with
    this interpreter (0 under a system folder, 1 under a home folder). A pin of `waived` in a stage summary adds to it."""
    suite = {"argv": [sys.executable, "-m", "unittest", "discover", "-s", "tests"], "form": "unittest", "stream": "stderr"}
    line = toy.suite_waiver(f"{BATCH}/{INC}/suite.json", json.dumps(suite) + "\n")
    found = re.search(r"\((\d+)\)", line)
    return int(found.group(1)) if found else 0


def counts(lines):
    """The dict of the COUNTS line of a scan's output; a test fails when there is not exactly one."""
    found = [x for x in lines if x.startswith("COUNTS ")]
    assert len(found) == 1, f"expected one COUNTS line, got {found!r}"
    return json.loads(found[0][len("COUNTS "):])


class ScanRepo(unittest.TestCase):
    """A repository with a root commit and a second commit that adds the plan, so the base of the batch is the root commit and the
    plan itself is a judged file. self.root is its real path."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.tmp = os.path.realpath(tmp.name)
        self.root = os.path.join(self.tmp, "repo")
        os.makedirs(self.root)
        empty = os.path.join(self.tmp, "gitconfig")
        open(empty, "wb").close()
        self.env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE")}
        self.env.update(GIT_CONFIG_GLOBAL=empty, GIT_CONFIG_SYSTEM=empty, HOME=self.tmp, XDG_CONFIG_HOME=self.tmp)
        self.git("init", "-q")
        self.write("README.md", "seed\n")
        self.commit("source")
        self.write(PLAN_FILE, toy_full.PLAN)
        self.commit("plan")

    def git(self, *args):
        """Run git in the repository with the test identity; -> its standard output. A failing command fails the test."""
        p = subprocess.run(toy.GIT + args, cwd=self.root, env=self.env, capture_output=True, text=True, encoding="utf-8", check=True)
        return p.stdout

    def write(self, rel, data):
        """Write str (encoded as UTF-8, no newline translation) or bytes at rel under the repository; -> the full path."""
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        return path

    def commit(self, message="work"):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def deny(self, *patterns):
        """Write a deny list outside the work tree, one pattern per line; -> its path, for --deny."""
        path = os.path.join(self.tmp, "deny.txt")
        with open(path, "wb") as f:
            f.write("".join(p + "\n" for p in patterns).encode("utf-8"))
        return path

    def rulings(self, *lines):
        """Write the toy's rulings record of the planned increment with the given lines appended (waiver lines, attempts)."""
        return self.write(RULINGS_FILE, toy_full.RULINGS + "".join("\n" + x + "\n" for x in lines))

    def run_scan(self, *argv, cwd=None):
        """Run scan_check.py with exactly these arguments; -> (exit code, standard output lines, standard error). The completed
        process stays in self.last for a test that needs the raw streams."""
        self.last = subprocess.run([sys.executable, "-I", "-B", SCAN, *argv], cwd=cwd or self.root, env=self.env,
                                   capture_output=True, text=True, encoding="utf-8")
        return self.last.returncode, self.last.stdout.split("\n")[:-1], self.last.stderr

    def scan(self, *extra, cwd=None, batch=BATCH):
        """run_scan with --batch (the toy batch folder unless given) followed by the extra arguments."""
        return self.run_scan("--batch", batch, *extra, cwd=cwd)
