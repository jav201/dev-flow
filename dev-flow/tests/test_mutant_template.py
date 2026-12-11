"""mutant_runner_template.py (E4-5; F23): the unfilled template exits 2 and writes nothing; a filled copy on the toy writes a
transcript in the closed grammar of mutant_check.py with one KILLED and one SURVIVED mutant (each line asserted against the
grammar here, the checker itself is not a dependency); a missing anchor stops the run with exit 2 before any mutant runs; a test command
that cannot run or is red on the unmutated copy (or times out there) is exit 2 with no transcript."""
import os
import re
import subprocess
import sys
import tempfile
import unittest

import test_stage_checks as S

TEMPLATE = os.path.join(S.SKILL, "scripts", "mutant_runner_template.py")
OUT = ".dev-flow/inc-1/evidence/mutants.txt"
NAME = r"(?:HLR|LLR|R)-[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*(?:/[0-9]+)?"
FIRST = re.compile(r"^mutant-run: ([0-9]+) mutant\(s\)(?: .*)?$")
VERDICT = re.compile(r"^(" + NAME + r"): (KILLED|SURVIVED|TIMEOUT|ANCHOR-MISSING)(?: .*)?$")
DETAIL = re.compile(r"^    \S.*$")
DIAL_TEST = """\
import unittest

from gaugekit.dial import render_needle


class Dial(unittest.TestCase):
    def test_wraps(self):
        self.assertEqual(render_needle(370), 10)
"""
ANCHORS = '''ANCHORS = [
    ("R-GAUGE-001", "dial.py", "angle % 360", "0"),
    ("R-GAUGE-004", "marks.py", "value < 0", "value < 1"),
]
'''


def fill(text, anchors=ANCHORS, extra=()):
    text = text.replace('PACKAGE = "<package>"', 'PACKAGE = "gaugekit"')
    text = re.sub(r"ANCHORS = \[.*?\n\]\n", lambda m: anchors, text, count=1, flags=re.S)
    for old, new in extra:
        assert old in text, old
        text = text.replace(old, new)
    return text


class Template(S.Toy, unittest.TestCase):
    def runner(self, **kw):
        with open(TEMPLATE, encoding="utf-8") as f:
            text = fill(f.read(), **kw)
        with open(os.path.join(self.root, "runner.py"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        with open(os.path.join(self.root, "tests", "test_dial.py"), "w", encoding="utf-8", newline="\n") as f:
            f.write(DIAL_TEST)

    def go(self):
        return self.sh([sys.executable, "-I", os.path.join(self.root, "runner.py"), OUT])

    def transcript(self):
        with open(os.path.join(self.root, OUT), encoding="utf-8") as f:
            return f.read().split("\n")

    def test_unfilled_template_exits_2_and_writes_nothing(self):
        """E4-5 / F23: the template as shipped (placeholders) is refused: exit 2, no transcript, no folder."""
        with tempfile.TemporaryDirectory() as tmp:
            p = subprocess.run([sys.executable, "-I", TEMPLATE, "mutants.txt"], cwd=tmp, capture_output=True, text=True)
            self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
            self.assertIn("fill PACKAGE and ANCHORS first", p.stderr)
            self.assertEqual(os.listdir(tmp), [])

    def test_no_argument_is_usage_error(self):
        """E4-5 / F23: no transcript path is exit 2."""
        p = subprocess.run([sys.executable, "-I", TEMPLATE], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)

    def test_filled_copy_writes_the_transcript_grammar(self):
        """E4-5 / F23: a filled copy on the toy writes only grammar lines, one KILLED and one SURVIVED, and leaves the tree alone."""
        self.runner()
        code, out, err = self.go()
        self.assertEqual(code, 0, out + err)
        lines = self.transcript()
        self.assertEqual(lines[-1], "", "the file ends with a newline")
        lines = lines[:-1]
        self.assertEqual(FIRST.match(lines[0]).group(1), "2")
        verdicts = {}
        for n, line in enumerate(lines[1:], 2):
            m = VERDICT.match(line)
            if m:
                verdicts[m.group(1)] = m.group(2)
            else:
                self.assertTrue(line == "" or DETAIL.match(line), f"line {n} is not in the grammar: {line!r}")
        self.assertEqual(verdicts, {"R-GAUGE-001": "KILLED", "R-GAUGE-004": "SURVIVED"})
        with open(os.path.join(self.root, "gaugekit", "dial.py"), encoding="utf-8") as f:
            self.assertIn("angle % 360", f.read())

    def test_missing_anchor_stops_before_anything_runs(self):
        """E4-5 / F23: an anchor that is not in its file: exit 2, no transcript, and the test command never ran."""
        marker = os.path.join(self.root, "ran.marker")
        bad = ANCHORS.replace("value < 0", "value < 99")
        self.runner(anchors=bad, extra=(('TEST_ARGV = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]',
                                         f'TEST_ARGV = [sys.executable, "-c", "open({marker!r}, \'w\')"]'),))
        code, out, err = self.go()
        self.assertEqual(code, 2, out + err)
        self.assertIn("R-GAUGE-004", err)
        self.assertFalse(os.path.exists(os.path.join(self.root, OUT)))
        self.assertFalse(os.path.exists(marker))

    def test_timeout_is_a_verdict_not_a_kill(self):
        """E4-5 / F23: a test command that outlasts TIMEOUT on a mutant is TIMEOUT, never KILLED (it is green, fast, on the baseline)."""
        slow = ('import os, time; time.sleep(30 if "angle % 360" not in open(os.path.join("gaugekit", "dial.py")).read() '
                'and "value < 0" in open(os.path.join("gaugekit", "marks.py")).read() else 0)')
        self.runner(extra=(("TIMEOUT = 120", "TIMEOUT = 2"),
                           ('TEST_ARGV = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]',
                            f'TEST_ARGV = [sys.executable, "-c", {slow!r}]')))
        code, out, err = self.go()
        self.assertEqual(code, 0, out + err)
        self.assertEqual([m.group(2) for m in map(VERDICT.match, self.transcript()) if m], ["TIMEOUT", "SURVIVED"])

    def refused(self, argv, why):
        self.runner(extra=(('TEST_ARGV = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]', f"TEST_ARGV = {argv}"),))
        code, out, err = self.go()
        self.assertEqual(code, 2, out + err)
        self.assertIn("the tests do not pass on the unmutated copy: fix the test command", err)
        self.assertIn(why, err)
        self.assertFalse(os.path.exists(os.path.join(self.root, OUT)))

    def test_test_command_that_cannot_run_is_refused(self):
        """R-1: a start folder that does not exist makes every mutant exit non-zero: exit 2, no transcript, the reason said."""
        self.refused('[sys.executable, "-m", "unittest", "discover", "-s", "tset"]', "tset")

    def test_tests_failing_on_the_unmutated_copy_are_refused(self):
        """R-1: a suite that is red before any mutation kills nothing: exit 2, no transcript."""
        self.refused('[sys.executable, "-c", "import sys; print(\'broken\'); sys.exit(1)"]', "exit 1: broken")

    def test_test_command_that_cannot_start_is_refused(self):
        """R-1: an executable that does not exist is refused the same way, not a traceback."""
        self.refused('["no-such-program-gauge"]', "cannot start")

    def test_baseline_that_times_out_is_refused(self):
        """R-1: a baseline that does not finish within TIMEOUT is exit 2, not a verdict."""
        self.runner(extra=(("TIMEOUT = 120", "TIMEOUT = 1"),
                           ('TEST_ARGV = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]',
                            'TEST_ARGV = [sys.executable, "-c", "import time; time.sleep(30)"]')))
        code, out, err = self.go()
        self.assertEqual(code, 2, out + err)
        self.assertIn("no verdict within 1 s", err)
        self.assertFalse(os.path.exists(os.path.join(self.root, OUT)))

    def half(self, package, anchors):
        """The template with only PACKAGE (package=True) or only ANCHORS (anchors=True) filled, plus the toy's test."""
        with open(TEMPLATE, encoding="utf-8") as f:
            text = f.read()
        if package:
            text = text.replace('PACKAGE = "<package>"', 'PACKAGE = "gaugekit"')
        if anchors:
            text = re.sub(r"ANCHORS = \[.*?\n\]\n", lambda m: ANCHORS, text, count=1, flags=re.S)
        with open(os.path.join(self.root, "runner.py"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def test_half_filled_template_is_refused_with_the_fill_message(self):
        """E4-5 / F23: PACKAGE filled with ANCHORS left, or ANCHORS filled with PACKAGE left, is refused with the fill message, exit 2,
        no transcript (each half has its own check)."""
        for package, anchors in ((True, False), (False, True)):
            with self.subTest(package=package, anchors=anchors):
                self.half(package, anchors)
                code, out, err = self.go()
                self.assertEqual(code, 2, out + err)
                self.assertIn("fill PACKAGE and ANCHORS first", err)
                self.assertFalse(os.path.exists(os.path.join(self.root, OUT)))

    def test_anchor_that_is_not_unique_stops_before_anything_runs(self):
        """E4-5 / F23: an anchor text that occurs twice in its file is as bad as a missing one: exit 2, no transcript, no run."""
        marker = os.path.join(self.root, "ran.marker")
        twice = ANCHORS.replace('"angle % 360"', '"angle"')
        self.runner(anchors=twice, extra=(('TEST_ARGV = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]',
                                           f'TEST_ARGV = [sys.executable, "-c", "open({marker!r}, \'w\')"]'),))
        code, out, err = self.go()
        self.assertEqual(code, 2, out + err)
        self.assertIn("R-GAUGE-001", err)
        self.assertFalse(os.path.exists(os.path.join(self.root, OUT)))
        self.assertFalse(os.path.exists(marker))

    def test_transcript_folder_is_created(self):
        """E4-5 / F23: a transcript path in folders that do not exist yet is written (the folders are made)."""
        self.runner()
        code, out, err = self.sh([sys.executable, "-I", os.path.join(self.root, "runner.py"), "fresh/deeper/mutants.txt"])
        self.assertEqual(code, 0, out + err)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "fresh", "deeper", "mutants.txt")))

    def test_more_than_one_argument_is_usage_error(self):
        """E4-5 / F23: a second argument is exit 2 and nothing is written or run."""
        self.runner()
        code, out, err = self.sh([sys.executable, "-I", os.path.join(self.root, "runner.py"), OUT, "extra"])
        self.assertEqual(code, 2, out + err)
        self.assertFalse(os.path.exists(os.path.join(self.root, OUT)))

    def test_test_command_runs_with_stdin_closed(self):
        """E4-5 / F23: the test command's stdin is closed: a command that reads stdin to the end finishes although the caller keeps
        its own stdin open (an inherited stdin would hang the run)."""
        self.runner(extra=(('TEST_ARGV = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]',
                            'TEST_ARGV = [sys.executable, "-c", "import sys; sys.stdin.read()"]'),))
        p = subprocess.Popen([sys.executable, "-I", os.path.join(self.root, "runner.py"), OUT], cwd=self.root, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for pipe in (p.stdin, p.stdout, p.stderr):
            self.addCleanup(pipe.close)
        self.addCleanup(p.kill)
        self.assertEqual(p.wait(timeout=60), 0, p.stdout.read())


if __name__ == "__main__":
    unittest.main()
