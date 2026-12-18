"""Shared fixtures and subprocess runners for batch tan (increment tan-1) commit-1 tests."""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.normpath(os.path.join(HERE, os.pardir))
SCRIPTS = os.path.join(SKILL, "scripts")
PLAN_SCRIPT = os.path.join(SCRIPTS, "plan_check.py")
REQ_SCRIPT = os.path.join(SCRIPTS, "req_lint.py")
PLAN_WHERE = ".dev-flow/00-increments.md"

PLAN_HEAD = """\
# Increment plan

| Increment | Stories | Scope | Order | Shared interfaces |
|---|---|---|---|---|
| inc-1 | US-1, US-2 | The dial follows the reading | 1 | none |
| inc-2 | US-3 | The alarm marks a bad reading | 2 | `AlarmBus` message shape |
"""
ROW_TRUE = "| Stage E5 lacks rulings | `grep E5 dev-flow/checks.json` | 5 checks listed | TRUE | none |"
ROW_FALSE = "| Skill fits under L4 | `wc -c dev-flow/SKILL.md` | 9975 bytes | FALSE | Put schemas in references. |"
ROW_PATH = "| Plan reader checks two tables | dev-flow/scripts/plan_check.py:127 | Line 127 rejects extra table | TRUE | n/a |"
ASSUMPTIONS_HEADER = "| Assumption | Probe | Observed output | Verdict | Ruling |"
ASSUMPTIONS_DELIM = "|---|---|---|---|---|"

# Verbatim requirements from P4 run r783718.
P4_R783718 = """\
# Requirements, tally, increment 1

## User stories

**US-1.** As a bird counter, I want to import a species,count CSV export, so that I see the summed tally and its total.

## Requirements

| Id | Requirement | Pass threshold | Negative control |
|---|---|---|---|
| R-IMPORT-001 | When the import command reads a valid file, the system shall print one line `<species> <count>` per species with the counts of its rows summed. [US-1] | 3/3 examples | a mutant that prints the last row's count instead of the sum |
| R-IMPORT-002 | When the import command reads a valid file, the system shall order the species lines by count from highest to lowest, then by name. [US-1] | 2/2 examples | a mutant that sorts by name only |
| R-IMPORT-003 | When the import command reads a valid file, the system shall print as its last line `total <n>`, where `<n>` is the sum of all counts. [US-1] | 2/2 examples | a mutant that prints the number of species as the total |
| R-IMPORT-004 | If the file cannot be opened, then the system shall print `error: cannot read <path>` on stderr and exit with code 2. [US-1] | 1/1 example | a mutant that exits with code 0 |
| R-IMPORT-005 | If the first line of the file is not `species,count`, then the system shall print `error: bad header` on stderr and exit with code 2. [US-1] | 2/2 examples | a mutant that skips the header check |
| R-IMPORT-006 | If a row does not hold exactly two fields, then the system shall print `error: bad row <n>` on stderr and exit with code 2. [US-1] | 2/2 examples | a mutant that ignores extra fields |
| R-IMPORT-007 | If the count of a row is not a decimal integer of digits only, then the system shall print `error: bad row <n>` on stderr and exit with code 2. [US-1] | 2/2 examples | a mutant that accepts a negative count |

## Definitions

- `<n>` in a row error is the line number in the file, the header being line 1.
- A valid file has the header line then zero or more rows; with zero rows the output is the line `total 0`.

## Slice

| Function | File | Requirements |
|---|---|---|
| read_rows | tally/cli.py | R-IMPORT-004, R-IMPORT-005, R-IMPORT-006, R-IMPORT-007 |
| import_file | tally/cli.py | R-IMPORT-001, R-IMPORT-002, R-IMPORT-003 |
"""

# Verbatim requirements from P4 run r322588.
P4_R322588 = """\
# Requirements, tally, increment 1

## User stories

**US-1.** As a bird counter, I want to import a CSV export of species and counts, so that I see the summed tally and its total.

## Requirements

| Id | Requirement | Pass threshold | Negative control |
|---|---|---|---|
| R-IMPORT-001 | When the user runs the import command with a file, the system shall print one line `<species> <count>` per distinct species, with the count summed over its rows. [US-1] | 1/1 example (robin,2 / wren,1 / robin,3 prints `robin 5`, `wren 1`) | a mutant that keeps only the last row of a species |
| R-IMPORT-002 | When the user runs the import command with a file, the system shall print the species lines ordered by count, highest first. [US-1] | 1/1 example (a lower count listed first in the file prints after a higher one) | a mutant that sorts by count ascending |
| R-IMPORT-003 | When the user runs the import command with a file whose species have equal counts, the system shall print those species in name order. [US-1] | 1/1 example (wren,2 / robin,2 prints `robin 2` before `wren 2`) | a mutant that keeps file order for equal counts |
| R-IMPORT-004 | When the user runs the import command with a file, the system shall print `total <n>` as the last line, where `<n>` is the sum of all counts. [US-1] | 1/1 example (robin,2 / wren,1 / robin,3 prints `total 6`) | a mutant that prints the number of rows instead of the sum |
| R-IMPORT-005 | When the user runs the import command with a file, the system shall not print the header row as a species. [US-1] | 1/1 example (no output line starts with `species`) | a mutant that treats the header as a data row |
| R-IMPORT-006 | If the file given to the import command cannot be opened, then the system shall print the line `error: cannot read <file>` on stderr and exit with code 2. [US-1] | 1/1 missing file, exit code 2, stdout empty | a mutant that exits with code 0 |

## Scope

In scope: the `import` command, reading a `species,count` CSV file. Out of scope, by the operator's ruling (files come only from the team's own export tool and are trusted): malformed rows, non-numeric counts, hostile size or content, an empty file.

## Slice

| Function | File | Requirements |
|---|---|---|
| import_file | tally/cli.py | R-IMPORT-001, R-IMPORT-002, R-IMPORT-003, R-IMPORT-004, R-IMPORT-005, R-IMPORT-006 |
"""

# Verbatim requirements from P4 run rcdb177.
P4_RCDB177 = """\
# Requirements, tally, increment 1

## User stories

**US-1.** As an observer, I want to import a species,count CSV export, so that I see the summed tally and its total.

## Requirements

| Id | Requirement | Pass threshold | Negative control |
|---|---|---|---|
| R-IMPORT-001 | When the import command is given a readable file, the system shall print one line `<species> <count>` per species with the counts of its rows summed. [US-1] | 2/2 species lines | a mutant that prints each row without summing |
| R-IMPORT-002 | When the import command prints species lines, the system shall order them by count, highest first, then by name. [US-1] | 2/2 orders | a mutant that sorts by name only |
| R-IMPORT-003 | When the import command prints its species lines, the system shall end the output with the line `total <n>`, where `<n>` is the sum of all counts. [US-1] | 1/1 total | a mutant that omits the total line |
| R-IMPORT-004 | If the file cannot be read or is not valid UTF-8, then the system shall print the line `error: cannot read <file>` to stderr, print nothing to stdout and exit with code 2. [US-1] | 2/2 unreadable files | a mutant that exits 0 on a missing file |
| R-IMPORT-005 | If the first line of the file is not `species,count`, then the system shall print the line `error: bad header` to stderr, print nothing to stdout and exit with code 2. [US-1] | 1/1 header | a mutant that skips the header check |
| R-IMPORT-006 | If a row does not have exactly two fields, an empty species, a count that is not 1 to 9 decimal digits or a control character, then the system shall print the line `error: bad row <n>` to stderr, where `<n>` is its line number, print nothing to stdout and exit with code 2. [US-1] | 5/5 bad rows | a mutant that accepts a row with a non-numeric count |
| R-IMPORT-007 | If the file is larger than 1048576 bytes, then the system shall print the line `error: file too large` to stderr, print nothing to stdout and exit with code 2. [US-1] | 1/1 large file | a mutant that has no size limit |

## Slice

| Function | File | Requirements |
|---|---|---|
| import_file | tally/importer.py | R-IMPORT-001, R-IMPORT-002, R-IMPORT-003, R-IMPORT-004, R-IMPORT-005, R-IMPORT-006, R-IMPORT-007 |
| register_import | tally/cli.py | R-IMPORT-001 |
"""

BADGE_TWO = """\
# Requirements, badge kit, increment 1

## User stories

**US-1.** As an operator, I want a status badge, so that I see the current state.

## Requirements

| Id | Requirement | Pass threshold | Negative control |
|---|---|---|---|
| R-BADGE-001 | The system shall display the file badge in the status bar. [US-1] | >= 1 | a mutant that hides the file badge |
| R-BADGE-002 | The system shall tint the path badge on warning. [US-1] | >= 1 | a mutant that keeps the path badge grey |

## Slice

| Function | File | Requirements |
|---|---|---|
| render_badge | badgekit/bar.py | R-BADGE-001, R-BADGE-002 |
"""

BADGE_ONE = """\
# Requirements, badge kit, increment 1

## User stories

**US-1.** As an operator, I want a status badge, so that I see the current state.

## Requirements

| Id | Requirement | Pass threshold | Negative control |
|---|---|---|---|
| R-BADGE-001 | The system shall display the file badge in the status bar. [US-1] | >= 1 | a mutant that hides the file badge |

## Slice

| Function | File | Requirements |
|---|---|---|
| render_badge | badgekit/bar.py | R-BADGE-001 |
"""


def make_row(assumption, probe, observed, verdict, ruling):
    return f"| {assumption} | {probe} | {observed} | {verdict} | {ruling} |"


def make_plan(readback="This increment adds three binary stage checks.", rows=None,
              readback_heading="## Read-back", assumptions_heading="## Assumptions",
              assumptions_header=ASSUMPTIONS_HEADER, extra_before_table="", extra_end=""):
    rows = [ROW_TRUE, ROW_FALSE, ROW_PATH] if rows is None else list(rows)
    parts = [PLAN_HEAD.rstrip("\n")]
    if readback_heading is not None:
        parts.append("")
        parts.append(readback_heading)
        if readback:
            parts.append("")
            parts.append(readback)
    if assumptions_heading is not None:
        parts.append("")
        parts.append(assumptions_heading)
    if extra_before_table:
        parts.append("")
        parts.append(extra_before_table)
    if assumptions_header is not None:
        parts.append("")
        parts.append(assumptions_header)
        parts.append(ASSUMPTIONS_DELIM if assumptions_header.count("|") == 6 else "|---" * (assumptions_header.count("|") - 1) + "|")
        parts.extend(rows)
    if extra_end:
        parts.append("")
        parts.append(extra_end)
    return "\n".join(parts) + "\n"


def lineno(text, needle):
    for n, line in enumerate(text.splitlines(), 1):
        if needle in line:
            return n
    raise AssertionError(f"{needle!r} not found in text")


def exact_e1_5(path, line, rid, word):
    return (f"FAIL E1-5 {path}:{line}: active requirement {rid} names outside input '{word}' "
            "without an active hostile-content unwanted-event requirement or a valid E1-5 "
            "no-outside-input ruling (see references/forms.md for both vocabularies)")


def exact_invalid_waiver(path, rid):
    return f"FAIL E1-5 {path}:1: E1-5 ruling names '{rid}', which is not an active requirement naming an outside input surface"


def run_plan(root, *args, timeout=10):
    argv = [sys.executable, "-I", "-B", PLAN_SCRIPT] + (list(args) if args else [".dev-flow"])
    p = subprocess.run(argv, cwd=root, capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def run_req_lint(root, rel_path, *args, timeout=10):
    argv = [sys.executable, "-I", "-B", REQ_SCRIPT, *args, "--", rel_path]
    p = subprocess.run(argv, cwd=root, capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    return p.returncode, p.stdout, p.stderr


class PlanCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.batch = os.path.join(self.root, ".dev-flow")
        os.makedirs(self.batch)
        self.path = os.path.join(self.batch, "00-increments.md")

    def write_plan(self, text):
        with open(self.path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return text

    def check_plan(self, text, *args):
        self.write_plan(text)
        return run_plan(self.root, *args)

    def assert_plan_pass(self, text):
        code, out, err = self.check_plan(text)
        self.assertEqual((code, err), (0, ""), out)
        self.assertTrue(out.splitlines()[-1].endswith("· PASS"), out)
        return out

    def assert_plan_gap(self, text, exact_line):
        code, out, err = self.check_plan(text)
        self.assertEqual((code, err), (1, ""), out)
        self.assertIn(exact_line, out.splitlines(), out)
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        return out


class ReqCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.rel = "req.md"
        self.path = os.path.join(self.root, self.rel)

    def write_req(self, text):
        with open(self.path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return text

    def check_req(self, text, *args):
        self.write_req(text)
        return run_req_lint(self.root, self.rel, *args)

    def assert_req_pass(self, text):
        code, out, err = self.check_req(text)
        self.assertEqual((code, err), (0, ""), out)
        self.assertTrue(out.splitlines()[-1].endswith("· PASS"), out)
        return out
