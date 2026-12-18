"""Builders of the scan_lines tests: the expected output lines made from their parts (never retyped whole), and a ScanRepo with the
shortcuts the line, deny-list, waiver and rulings-record tests share. It knows the interface of scan_check.py, never its code."""
import json
import os

import scan_check_base as sb
import toy_full

DOT, DASH = "\u00b7", "\u2014"
HOME_TEXT = "account home path"
REASON = "the example names stay on purpose."
USAGE = "usage: " + os.path.basename(sb.SCAN) + " --batch <batch> [--deny <file>]"
SIZE_CAP = 16777216
PATTERN = "orchid-gate"
SECOND = "tern-moss"
REPLACEMENT = bytes([0xEF, 0xBF, 0xBD])
BELL_LIKE = bytes([8])
PLAN2 = toy_full.PLAN.replace(
    "| inc-1 | US-1, US-2 | The dial follows the reading and marks a bad one | 1 | none |\n",
    "| inc-1 | US-1, US-2 | The dial follows the reading and marks a bad one | 1 | none |\n"
    "| inc-2 | US-3 | The dial shows a second reading as well | 2 | none |\n")


def finding(path, rule, text, line=None):
    """The finding line of the interface: with a line number when one is given, on the whole file or path name otherwise."""
    where = path if line is None else f"{path}:{line}"
    return f"SCAN  {where}: {rule}: {text}"


def counts_line(scanned, patterns, waived, gaps):
    return "COUNTS " + json.dumps({"scanned": scanned, "patterns": patterns, "waived": waived, "gaps": gaps})


def summary_line(scanned, patterns, waived, gaps):
    verdict = "PASS" if gaps == 0 else "FAIL"
    return f"scan_check: {scanned} file(s), {patterns} pattern(s), {waived} waived, {gaps} gap(s) {DOT} {verdict}"


def waiver(rule, path, count, reason=REASON):
    """A waiver line in the form of the interface, joined from its parts."""
    return f"Scan: {rule} `{path}` ({count}) {DASH} {reason}"


def scan_lines(out):
    return [x for x in out if x.startswith("SCAN  ")]


def home_text(label="see"):
    return label + " " + sb.home() + "\n"


class LinesRepo(sb.ScanRepo):
    """ScanRepo plus the shortcuts of the line tests."""

    def base_commit(self):
        return self.git("rev-list", "--max-parents=0", "HEAD").strip()

    def judged_count(self):
        """The files a scan judges, counted with git alone: changed since the base (deleted ones left out) and untracked."""
        changed = self.git("diff", "--name-only", "--diff-filter=d", "--no-renames", self.base_commit()).split("\n")
        loose = self.git("ls-files", "--others", "--exclude-standard").split("\n")
        return len({x for x in changed + loose if x})

    def rulings_text(self, *lines):
        return toy_full.RULINGS + "".join("\n" + x + "\n" for x in lines)

    def line_number(self, rel, text):
        """The 1-based number of the first line of the file at rel that equals text (read back from the file, never counted)."""
        with open(os.path.join(self.root, rel), encoding="utf-8", newline="") as f:
            return f.read().split("\n").index(text) + 1

    def put_rulings(self, *lines):
        """Write the toy rulings record with each line as its own paragraph; -> the line numbers of the given lines."""
        self.rulings(*lines)
        return [self.line_number(sb.RULINGS_FILE, x) for x in lines]

    def put_raw_rulings(self, tail):
        """Write the toy rulings record followed by a blank line and the raw tail text."""
        return self.write(sb.RULINGS_FILE, toy_full.RULINGS + "\n" + tail)

    def expect_tail(self, out, scanned, patterns, waived):
        """The last two lines are COUNTS and the summary, with gaps the number of SCAN lines printed before them."""
        gaps = len(scan_lines(out))
        self.assertEqual(out[-2:], [counts_line(scanned, patterns, waived, gaps), summary_line(scanned, patterns, waived, gaps)])
        self.assertEqual(out[:gaps], scan_lines(out))
