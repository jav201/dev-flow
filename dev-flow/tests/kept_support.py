"""Support for the tests of requirements R-H060-034 to R-H060-038 (tests kept, shadowed tests, Removed lines, files that cannot be judged).

TestsRepo is a kept_check_base.KeptRepo whose "code" commit (the increment base) holds richer files than the fixture's: a test file with
module-level and class-level test names (`tests/test_dial.py`), a second test file to delete (`tests/test_knob.py`), a second source
module (`src/panel.py`) and a guards file with one guard (`dial`). A test class overrides extra_base() to add or replace base files.
The base is committed here (not by KeptRepo.setUp, whose base holds one test) so that a test can remove names of the base. Nothing in
this module starts with `test` except the module itself, so no helper is read as a test name.
"""
import os

import kept_check_base as kb
import scan_check_base as sb
import toy
import toy_full

RULINGS = f"{kb.INC_DIR}/03-rulings.md"
EM = "\u2014"
HEADER = """\
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "src"))
import dial  # noqa: E402

"""
OK_CLASS = """\


class Ok(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(dial.reading(2), 4)
"""
BASE_FUNCS = ("test_free",)
BASE_CLASSES = {"Dial": ["test_double", "test_old"], "Needle": ["test_swing"]}


def source_file(classes, funcs=()):
    """A test file: each name of funcs a module-level function, each class of classes (name -> method names) a TestCase whose
    methods pass. At least one TestCase method must exist for the file to count a test."""
    out = [HEADER]
    for name in funcs:
        out.append(f"\ndef {name}():\n    pass\n\n")
    for cls, methods in classes.items():
        out.append(f"\nclass {cls}(unittest.TestCase):\n")
        for m in methods:
            out.append(f"    def {m}(self):\n        self.assertEqual(dial.reading(2), 4)\n\n")
    return "".join(out)


def base_files():
    return {
        f"{kb.SRC}/dial.py": kb.DIAL,
        f"{kb.SRC}/panel.py": "PANEL = 1\n",
        f"{kb.TESTS}/test_dial.py": source_file(BASE_CLASSES, BASE_FUNCS),
        f"{kb.TESTS}/test_knob.py": source_file({"Knob": ["test_turn"]}),
        kb.GUARDS: kb.guards_text(kb.guard("dial", "test_dial.py")),
    }


def gaps(lines, prefix="TESTS  "):
    """The gap lines of one check: the lines that start with its prefix (the indented output lines never do)."""
    return [x for x in lines if x.startswith(prefix)]


def removed(name):
    return f"TESTS  {name}: removed since the increment base with no line Removed in {RULINGS}"


def bound(name, k):
    return f"TESTS  {name}: bound {k} times in one body, so the earlier test never runs"


def removed_text(name, why="the case moved to the needle module."):
    return f"Removed: `{name}` {EM} {why}"


def removed_guard_text(name, why="the word rules now run inside the lint suite."):
    return f"Removed guard: `{name}` {EM} {why}"


def stale(n):
    return f"TESTS  {RULINGS}:{n}: the line Removed names no test removed since the increment base"


def stale_guard(n):
    return f"GUARD  {RULINGS}:{n}: the line Removed guard names no guard removed or changed since the increment base"


def bad_form(n):
    return f"TESTS  {RULINGS}:{n}: a line Removed is not in the form"


def bad_guard_form(n):
    return f"GUARD  {RULINGS}:{n}: a line Removed guard is not in the form"


class TestsRepo(kb.KeptRepo):
    """The repository of these tests; self.base is the sha of the increment base (the commit that holds base_files())."""

    def extra_base(self):
        """Files (path -> str or bytes) added to or replaced in the base commit; a subclass overrides it."""
        return {}

    def setUp(self):
        sb.ScanRepo.setUp(self)  # the plan commit, not KeptRepo.setUp: this class commits its own base
        files = base_files()
        files.update(self.extra_base())
        for rel, data in files.items():
            self.write(rel, data)
        self.commit("code")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.write(f"{kb.INC_DIR}/01-requirements.md", toy.REQ)
        self.commit("E1")

    def arrange(self, *ruling_lines, guards=None):
        """Write, uncommitted, the files the checks read besides the changes of a test: the guards file (empty unless guards is
        given), the suite file with file_argv and the rulings record of the toy with the given lines appended."""
        self.write(kb.GUARDS, kb.guards_text(*(guards or [])))
        self.write(f"{kb.INC_DIR}/suite.json", kb.suite_text())
        self.rulings(*ruling_lines)

    def line_of(self, text):
        """The 1-based number of the line of the rulings record that is exactly text."""
        with open(os.path.join(self.root, RULINGS), encoding="utf-8", newline="") as f:
            return f.read().split("\n").index(text) + 1

    def run_gaps(self, *extra):
        """Run the tests check on the toy increment; -> (exit code, its TESTS gap lines, all its output lines)."""
        code, lines, _ = self.check("tests", *extra)
        return code, gaps(lines), lines

    def run_both(self, batch=kb.BATCH):
        """Run the guards check and the tests check on the increment of the given batch folder; -> (guards lines, tests lines)."""
        args = ["--batch", batch, "--inc", kb.INC]
        guards = self.run_check("guards", *args)[1]
        tests = self.run_check("tests", *args, "--src", kb.SRC, "--tests", kb.TESTS)[1]
        return guards, tests
