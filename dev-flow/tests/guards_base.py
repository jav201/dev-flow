"""Test support for the guards check tests (R-H060-026 to 029, 044, 045, 053, 054): GuardsRepo, a kept_check_base.KeptRepo whose
batch is the nested folder `work/v2` (so the guards file `.dev-flow/guards.json` is no file of the batch and the folder `.dev-flow`
can be replaced by a link without taking the batch with it), a way to rebuild the commits so the increment base holds a guards file,
guard items made of one-line Python programs, and a run that leaves the check's standard input open.

A guard here is a `line`-form item: the program prints `TESTS <n>` on the declared stream. A program must hold no control
character, so the code is one line, its newlines written as the two characters backslash and n inside a string literal.
"""
import os
import subprocess
import sys

import kept_check_base as kept
import scan_check_base as base
import toy_full

BATCH, INC = "work/v2", "inc-1"
INC_DIR = f"{BATCH}/{INC}"
RULINGS = f"{INC_DIR}/03-rulings.md"
GUARDS = kept.GUARDS
DOT = "\u00b7"
DASH = "\u2014"
PY = sys.executable
MISSING = ('is missing: declare the law guards as {"guards": [{"name": "<name>", "argv": ["<program>", "<argument>"], '
           '"form": "unittest", "stream": "stderr"}]}, or {"guards": []} for none')


def prog(code, *rest):
    """The argv of a one-line Python program run with the isolated no-bytecode flags."""
    return [PY, "-I", "-B", "-c", code, *rest]


def line_guard(name, code, stream="stdout"):
    return {"name": name, "argv": prog(code), "form": "line", "stream": stream}


def passing(name, n=1):
    """A guard that counts n tests on standard output."""
    return line_guard(name, f"print('TESTS {n}')")


def unittest_guard(name, code, stream="stderr"):
    return {"name": name, "argv": prog(code), "form": "unittest", "stream": stream}


def marker(name, n=1, path="ran.log"):
    """A guard that counts n tests and appends its name to a file of the top level, so a test sees which guards ran, in what order."""
    return line_guard(name, f"open({path!r}, 'a').write({name!r} + '\\n'); print('TESTS {n}')")


def removed_line(name, kind="guard"):
    word = "Removed guard" if kind == "guard" else "Removed"
    return f"{word}: `{name}` {DASH} the word rules now run inside the lint suite."


def gaps_of(lines):
    """The gap lines of a check's output: everything before the COUNTS line, the indented output lines of a run included."""
    found = [i for i, x in enumerate(lines) if x.startswith("COUNTS ")]
    assert len(found) == 1 and len(lines) == found[0] + 2, f"output is not gaps, COUNTS, summary: {lines!r}"
    return lines[:found[0]]


def summary_of(lines):
    return lines[-1]


class GuardsRepo(kept.KeptRepo):
    """The repository of kept_check_base with the batch `work/v2`; self.base is the increment base, self.plan the plan commit."""

    def setUp(self):
        super(kept.KeptRepo, self).setUp()  # ScanRepo: seed commit and the plan of the h1 batch folder
        self.git("reset", "-q", "--hard", "HEAD~1")
        self.write(f"{BATCH}/00-increments.md", toy_full.PLAN)
        self.commit("plan")
        self.plan = self.git("rev-parse", "HEAD").strip()
        self.history()

    def history(self, guards=None, link=None):
        """Rebuild the commits after the plan: `code` (the increment base) holding the guards file as the text `guards`, or as a
        symbolic link to the file `link`, or no guards file, then `E1`, the requirements of the increment."""
        self.git("reset", "-q", "--hard", self.plan)
        self.git("clean", "-fdxq")
        self.write(f"{kept.SRC}/dial.py", kept.DIAL)
        self.write(f"{kept.TESTS}/test_dial.py", kept.DIAL_TEST)
        if guards is not None:
            self.write(GUARDS, guards)
        if link is not None:
            os.makedirs(os.path.dirname(os.path.join(self.root, GUARDS)), exist_ok=True)
            os.symlink(link, os.path.join(self.root, GUARDS))
        self.commit("code")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.write(f"{INC_DIR}/01-requirements.md", kept.toy.REQ)
        self.commit("E1")

    def put(self, *items, commit=False):
        """Write the guards file of the work tree with these guard items; commit it when told to."""
        path = os.path.join(self.root, GUARDS)
        if os.path.islink(path):
            os.remove(path)
        self.write(GUARDS, kept.guards_text(*items))
        if commit:
            self.commit("guards")

    def rulings(self, *lines):
        """Write the toy rulings record of the increment with the given lines appended, each after a blank line."""
        return self.write(RULINGS, toy_full.RULINGS + "".join("\n" + x + "\n" for x in lines))

    def ready(self, *items, commit=True):
        """The passing state: the given guards (none by default) and the toy rulings record."""
        self.put(*items)
        self.rulings()
        if commit:
            self.commit("ready")

    def check(self, which, *extra, cwd=None):
        return self.run_check(which, "--batch", BATCH, "--inc", INC, *extra, cwd=cwd)

    def check_from(self, sub, *extra):
        """The check run from the folder `sub` of the repository, its --batch spelled from there."""
        cwd = os.path.join(self.root, sub)
        return self.run_check("guards", "--batch", os.path.relpath(os.path.join(self.root, BATCH), cwd), "--inc", INC, *extra, cwd=cwd)

    def guards(self, *extra):
        return self.check("guards", *extra)

    def gap_lines(self, *extra):
        """Run the guards check; -> (exit code, its gap lines). The standard error must be empty."""
        code, lines, err = self.guards(*extra)
        self.assertEqual(err, "", "a guards check prints nothing on standard error when it judges")
        return code, gaps_of(lines)

    def counts(self):
        """The COUNTS dict of the last run."""
        return base.counts(self.last.stdout.split("\n")[:-1])

    def guards_open_stdin(self, *extra, timeout=120):
        """Run the guards check with a standard input that is open and never written: a read from it blocks until the pipe is closed."""
        r, w = os.pipe()
        try:
            script = os.path.join(kept.SCRIPTS, kept.CHECKS["guards"])
            self.last = subprocess.run([PY, "-I", "-B", script, "--batch", BATCH, "--inc", INC, *extra], cwd=self.root, env=self.env,
                                       stdin=r, capture_output=True, text=True, encoding="utf-8", timeout=timeout)
        finally:
            os.close(r)
            os.close(w)
        lines = self.last.stdout.split("\n")[:-1]
        return self.last.returncode, lines

    def ran(self, path="ran.log"):
        """The names a marker guard wrote, in order; [] when it never ran."""
        full = os.path.join(self.root, path)
        if not os.path.exists(full):
            return []
        with open(full, encoding="utf-8") as f:
            return f.read().split()
