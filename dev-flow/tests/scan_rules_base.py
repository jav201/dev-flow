"""Builders of the scan-rules tests (the rules of scan_rules.py and what the scan command prints for them).

rules() imports scan_rules when a test asks for it, so a missing function fails one test and not the whole module. RulesRepo is the
shared ScanRepo plus a few helpers: the SCAN lines of an output, a waiver line and the line it lands on in the rulings record, and
a run with a time bound for a fixture that would hang a reader that opens it. Strings that hold a home shape, a control or a bidirectional
character, or an invalid byte are built here at run time from parts, so no source line of the tests holds one.
"""
import importlib
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_check_base as B  # noqa: E402
from scan_check_base import BATCH, NAME, RULINGS_FILE, ScanRepo, counts, home  # noqa: E402,F401

BS = chr(92)
EM = chr(0x2014)
REASON = "the fixture names an invented account on purpose."
PLACEHOLDERS = ("user", "username", "name", "you", "me", "runner", "runneradmin", "public", "default", "shared", "example",
                "linuxbrew", "ubuntu", "ec2-user", "vagrant")
USAGE_BOUND = 60


def rules():
    """The scan_rules module, imported on first use."""
    scripts = os.path.join(B.SKILL, "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    return importlib.import_module("scan_rules")


def drive(sep, name=NAME, letter="C", users="Users"):
    """A drive-shape home path whose two separators are sep (one slash, one backslash or two backslashes)."""
    return f"{letter}:{sep}{users}{sep}{name}"


def waiver(rule, path, count, reason=REASON):
    """A waiver line in the form the record reads: the word, the rule, the path in a code span, the count, an em dash, the reason."""
    return f"Scan: {rule} `{path}` ({count}) {EM} {reason}"


def finds(lines):
    """The SCAN lines of a scan output."""
    return [x for x in lines if x.startswith("SCAN  ")]


def code_point_line(cp):
    """The CTRL finding text for one code point, four upper-case hex digits."""
    return f"control character U+{cp:04X}"


class RulesRepo(ScanRepo):
    """ScanRepo with helpers for the rule tests."""

    def finds_of(self, *extra, **kw):
        """Run the scan; -> (exit code, its SCAN lines, all the output lines)."""
        code, lines, _err = self.scan(*extra, **kw)
        return code, finds(lines), lines

    def rulings_with(self, *waiver_lines):
        """Write the rulings record with these lines appended; -> the 1-based line number of each of them, in order."""
        path = self.rulings(*waiver_lines)
        with open(path, encoding="utf-8") as f:
            text = f.read().split("\n")
        return [text.index(w) + 1 for w in waiver_lines]

    def everything(self, lines):
        """The whole output of the last run as one text: standard output lines and standard error."""
        return "\n".join(lines) + "\n" + self.last.stderr

    def scan_timed(self, *argv):
        """The scan with exactly these arguments and a time bound; -> (exit code, standard output lines, standard error)."""
        try:
            p = subprocess.run([sys.executable, "-I", "-B", B.SCAN, *argv], cwd=self.root, env=self.env, capture_output=True,
                               text=True, encoding="utf-8", timeout=USAGE_BOUND)
        except subprocess.TimeoutExpired:
            self.fail("the scan did not end: it opened a file that must not be opened")
        self.last = p
        return p.returncode, p.stdout.split("\n")[:-1], p.stderr
