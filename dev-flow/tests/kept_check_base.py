"""Test support for the three E5 checks of increment h2 (guards_check.py, tests_check.py, handback_check.py).

KeptRepo is a scan_check_base.ScanRepo (git sees no setting of the machine, names are invented) grown to the shape these checks
judge: after the plan commit, a "code" commit holds a source folder `src` (module `dial.py`) and a tests folder `tests` (test file
`test_dial.py` that imports it), then an "E1" commit adds the increment's requirements, so the increment base is the "code" commit.
Nothing else is committed by setUp; ready() writes and commits a state in which every check passes, and a test changes it from
there. run_check(...) runs one check with exactly the given arguments; check(...) adds the arguments of the toy increment.
"""
import json
import os
import subprocess
import sys

import scan_check_base as base
import toy
import toy_full

SCRIPTS = os.path.join(base.SKILL, "scripts")
CHECKS = {"guards": "guards_check.py", "tests": "tests_check.py", "handbacks": "handback_check.py"}
BATCH, INC = base.BATCH, base.INC
INC_DIR = f"{BATCH}/{INC}"
GUARDS = ".dev-flow/guards.json"
SRC, TESTS = "src", "tests"
DIAL = "def reading(x):\n    return x * 2\n"
DIAL_TEST = """\
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "src"))
import dial  # noqa: E402


class Dial(unittest.TestCase):
    def test_double(self):
        self.assertEqual(dial.reading(2), 4)
"""
UNITTEST = [sys.executable, "-I", "-B", "-m", "unittest", "discover", "-s", TESTS, "-t", TESTS]
FILE_ARGV = UNITTEST + ["-p", "{file}"]
PATH_ARGV = [sys.executable, "-B", "-m", "unittest", "{path}"]  # no -I: a path names a module only from the working folder
VALID_NOT_RUN = "The hardware panel was not exercised."


def suite_text(argv=None, file_argv=FILE_ARGV, form="unittest", stream="stderr"):
    """The text of a suite.json; file_argv None leaves the key out."""
    data = {"argv": UNITTEST if argv is None else argv, "form": form, "stream": stream}
    if file_argv is not None:
        data["file_argv"] = file_argv
    return json.dumps(data)


def guard(name, pattern):
    """One guard item that runs the test files of the tests folder matching pattern, read as a unittest run on standard error."""
    return {"name": name, "argv": UNITTEST + ["-p", pattern], "form": "unittest", "stream": "stderr"}


def guards_text(*items):
    return json.dumps({"guards": list(items)})


def handback_text(role, *not_run):
    """A hand-back of the given role; each not_run item becomes one line `Not run: <item>`; none gives `Not run: None.`."""
    lines = [f"Not run: {x}" for x in not_run] or ["Not run: None."]
    return f"# Hand-back, {role}, increment 1\n\nGREEN. Two tests pass.\n\n" + "".join(x + "\n" for x in lines)


def valid_text(not_run=VALID_NOT_RUN):
    """The toy's validation record with its Not run section replaced by the given text."""
    head = toy.VALID[: toy.VALID.index("## Not run")]
    return head + "## Not run\n\n" + not_run + "\n"


class KeptRepo(base.ScanRepo):
    """self.base is the sha of the increment base (the "code" commit); self.root the repository."""

    def setUp(self):
        super().setUp()
        self.write(f"{SRC}/dial.py", DIAL)
        self.write(f"{TESTS}/test_dial.py", DIAL_TEST)
        self.commit("code")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.write(f"{INC_DIR}/01-requirements.md", toy.REQ)
        self.commit("E1")

    def ready(self, commit=True):
        """Write the passing state: empty guards file, suite file with file_argv, the toy rulings, one hand-back whose Not run line
        the validation record carries; commit it unless told not to."""
        self.write(GUARDS, guards_text())
        self.write(f"{INC_DIR}/suite.json", suite_text())
        self.write(f"{INC_DIR}/03-rulings.md", toy_full.RULINGS)
        self.write(f"{INC_DIR}/handback-implementer.md", handback_text("implementer", VALID_NOT_RUN))
        self.write(f"{INC_DIR}/04-validation.md", valid_text())
        if commit:
            self.commit("ready")

    def run_check(self, which, *argv, cwd=None, timeout=300):
        """Run one check ("guards", "tests" or "handbacks") with exactly these arguments; -> (exit code, standard output lines,
        standard error). The completed process stays in self.last."""
        script = os.path.join(SCRIPTS, CHECKS[which])
        self.last = subprocess.run([sys.executable, "-I", "-B", script, *argv], cwd=cwd or self.root, env=self.env,
                                   capture_output=True, text=True, encoding="utf-8", timeout=timeout)
        return self.last.returncode, self.last.stdout.split("\n")[:-1], self.last.stderr

    def check(self, which, *extra, cwd=None):
        """run_check with the toy increment's arguments (and --src, --tests for the tests check) followed by the extra ones."""
        args = ["--batch", BATCH, "--inc", INC]
        if which == "tests":
            args += ["--src", SRC, "--tests", TESTS]
        return self.run_check(which, *args, *extra, cwd=cwd)
