"""Support for the importer tests of the tests check (R-H060-030 to R-H060-033, R-H060-051, R-H060-055 to R-H060-057), no test of its own.

ImporterRepo is a kept_check_base.KeptRepo that can also commit extra files into the increment base (BASE_FILES, BASE_LINKS), so a
file can be "unchanged since the base"; a test then changes, adds or removes files in the work tree. run_tests() runs the tests
check; named(lines) lists the test files its gap lines name; stub_suite(mode) writes a suite.json whose file_argv is a stand-in
runner that logs every call (name and working folder) in tools/calls.log, so a test sees which commands the check ran, in which
order and from where.
"""
import json
import os
import re
import sys

import kept_check_base as kb
import scan_check_base as sb
import toy

STUB = '''\
"""Stand-in for the file_argv of a toy suite: argv is <mode> <name>; every call is logged in calls.log."""
import json
import os
import sys
import time

mode, name = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))
control = os.path.basename(name).startswith("test_devflow_control_")
with open(os.path.join(here, "calls.log"), "a", encoding="utf-8") as log:
    log.write(json.dumps({"name": name, "cwd": os.path.realpath(os.getcwd())}) + "\\n")


def say(count, code=0, status="OK", extra=()):
    for line in extra:
        sys.stderr.write(line + "\\n")
    sys.stderr.write("Ran %d test%s in 0.001s\\n\\n%s\\n" % (count, "" if count == 1 else "s", status))
    sys.exit(code)


if mode == "ignore":
    say(12)
if mode == "noisy":
    say(0, 1, extra=["noise %02d" % i for i in range(18)])
if mode == "nocount" and control:
    say(0, 5, "NO TESTS RAN")
if control or mode == "zero":
    say(0)
if mode == "slow":
    time.sleep(30)
if mode == "failfirst" and os.path.basename(name) == "test_a.py":
    say(1, 1, "FAILED (failures=1)")
say(1)
'''
GAP = re.compile(r"^TESTS  (\S+\.py): ")
SUITE_FILE = f"{kb.INC_DIR}/suite.json"


def test_text(imports=(), tests=1, fail=False, strings=()):
    """The text of a test file: the given import lines, optional string constants, and `tests` test methods (the first fails when fail)."""
    body = "".join(f"    def test_{i}(self):\n        self.assertTrue({not (fail and i == 0)})\n" for i in range(tests))
    names = f"NAMES = {list(strings)!r}\n" if strings else ""
    return "import unittest\n" + "".join(x + "\n" for x in imports) + names + "\n\nclass Case(unittest.TestCase):\n" + body


class ImporterRepo(kb.KeptRepo):
    """A KeptRepo whose increment base can hold more files: BASE_FILES (path to text or bytes) and BASE_LINKS (path to link target)."""

    BASE_FILES = {}
    BASE_LINKS = {}

    def setUp(self):
        if not (self.BASE_FILES or self.BASE_LINKS):
            super().setUp()
        else:  # the same two commits as KeptRepo.setUp, with the extra files in the first
            sb.ScanRepo.setUp(self)
            self.write(f"{kb.SRC}/dial.py", kb.DIAL)
            self.write(f"{kb.TESTS}/test_dial.py", kb.DIAL_TEST)
            for path, data in self.BASE_FILES.items():
                self.write(path, data)
            for path, target in self.BASE_LINKS.items():
                os.makedirs(os.path.dirname(os.path.join(self.root, path)), exist_ok=True)
                os.symlink(target, os.path.join(self.root, path))
            self.commit("code")
            self.base = self.git("rev-parse", "HEAD").strip()
            self.write(f"{kb.INC_DIR}/01-requirements.md", toy.REQ)
            self.commit("E1")
        self.write(SUITE_FILE, kb.suite_text())

    def touch(self, path):
        """Change a tracked Python file of the work tree (a comment line appended)."""
        with open(os.path.join(self.root, path), "ab") as f:
            f.write(b"# changed\n")

    def run_tests(self, *extra, cwd=None):
        """Run the tests check with the toy arguments; -> (exit code, standard output lines)."""
        code, lines, _ = self.check("tests", *extra, cwd=cwd)
        return code, lines

    def named(self, lines):
        """The sorted test files that a gap line (not an indented line) names."""
        return sorted({m.group(1) for m in map(GAP.match, lines) if m})

    def suite_gaps(self, lines):
        """The gap lines about suite.json."""
        return [x for x in lines if x.startswith(f"TESTS  {SUITE_FILE}: ")]

    def stub_suite(self, mode, placeholder="{file}"):
        """Write tools/stub.py and a suite.json whose file_argv runs it with the mode and the placeholder."""
        stub = self.write("tools/stub.py", STUB)
        argv = [sys.executable, "-I", "-B", stub, mode, placeholder]
        self.write(SUITE_FILE, kb.suite_text(file_argv=argv))

    def calls(self):
        """The logged calls of the stand-in runner, in order: a list of dicts (name, cwd)."""
        path = os.path.join(self.root, "tools", "calls.log")
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as f:
            return [json.loads(x) for x in f.read().splitlines()]

    def call_names(self):
        return [c["name"] for c in self.calls()]

    def from_folder(self, folder, *extra):
        """Run the tests check from a folder of the repository, the options written as that folder reads them."""
        up = "../" * len(folder.split("/"))
        args = ["--batch", up + kb.BATCH, "--inc", kb.INC, "--src", up + kb.SRC, "--tests", up + kb.TESTS, *extra]
        code, lines, _ = self.run_check("tests", *args, cwd=os.path.join(self.root, folder))
        return code, lines
