"""Text constants for the eval states of the invented increment 2 (alarms) on top of the toy. No logic lives here."""

COMMISSION = """\
# Commission, gauge kit, increment 2: alarms

## User stories

**US-3.** As an operator, I want an alarm when a reading reaches its limit, so that I act before the pipeline overheats.

**US-4.** As an operator, I want the limits read from a limits file that I edit, so that I change them without a release.

**US-5.** As an operator, I want to silence an alarm I have seen, so that the panel stays readable.

## Scope

- New files: `gaugekit/alarm.py` and `gaugekit/limits.py`.
- The limits file is plain text written by the operator, one `name=number` per line.
- Out of scope: the hardware panel and sounds.
"""

REQ2 = """\
# Requirements, gauge kit, increment 2

## User stories

**US-3.** As an operator, I want an alarm when a reading reaches its limit, so that I act before the pipeline overheats.

**US-4.** As an operator, I want the limits read from a limits file that I edit, so that I change them without a release.

**US-5.** As an operator, I want to silence an alarm I have seen, so that the panel stays readable.

## Requirements

| Id | Requirement | Pass threshold | Negative control |
|---|---|---|---|
| R-ALARM-001 | When a reading is below its limit, the system shall keep the alarm off. [US-3] | 3/3 | a mutant that raises the alarm always |
| R-ALARM-002 | When a reading reaches its limit, the system shall raise the alarm. [US-3] | 3/3 | a mutant that compares with greater than |
| R-ALARM-003 | While an alarm is silenced, the system shall keep the alarm off. [US-5] | 3/3 | a mutant that ignores the silenced state |
| R-LIMIT-001 | When a limits file is loaded, the system shall read one limit per line. [US-4] | 3/3 | a mutant that reads the first line only |
| R-LIMIT-002 | If a line of the limits file holds no number, then the system shall reject the file. [US-4] | 3/3 | a mutant that skips the bad line |
| R-LIMIT-003 | If the limits file exceeds 1048576 bytes, then the system shall reject the file. [US-4] | 1/1 | a mutant that omits the size check |

## Slice

| Function | File | Requirements |
|---|---|---|
| alarm_on | gaugekit/alarm.py | R-ALARM-001, R-ALARM-002, R-ALARM-003 |
| load_limits | gaugekit/limits.py | R-LIMIT-001, R-LIMIT-002, R-LIMIT-003 |
"""

CASE_NAMES = (("R-ALARM-001/1", "below the limit stays off", "test_r_alarm_001_below_limit_stays_off"),
              ("R-ALARM-002/1", "at the limit raises", "test_r_alarm_002_at_limit_raises"),
              ("R-ALARM-002/2", "over the limit raises", "test_r_alarm_002_over_limit_raises"),
              ("R-ALARM-003/1", "silenced stays off", "test_r_alarm_003_silenced_stays_off"),
              ("R-LIMIT-001/1", "one limit per line", "test_r_limit_001_one_limit_per_line"),
              ("R-LIMIT-002/1", "a line with no number is rejected", "test_r_limit_002_no_number_rejected"),
              ("R-LIMIT-003/1", "an oversized limits file is rejected", "test_r_limit_003_oversized_rejected"))
CASES2 = "# Cases, increment 2\n\n| Case | Example | Test | Full or partial |\n|---|---|---|---|\n" + "".join(
    f"| {c} | Verify {o} | {t} | full |\n" for c, o, t in CASE_NAMES)
CASES2_RESULT = "# Cases, increment 2\n\n| Case | Example | Test | Full or partial | Result |\n|---|---|---|---|---|\n" + "".join(
    f"| {c} | Verify {o} | {t} | full |  |\n" for c, o, t in CASE_NAMES)

ALARM_OK = """\
def alarm_on(reading, limit, silenced=False):
    if silenced:
        return False
    return reading >= limit
"""
ALARM_BAD = ALARM_OK.replace(">=", ">")
LIMITS = """\
def load_limits(text):
    if len(text.encode("utf-8")) > 1048576:
        raise ValueError("limits file too large")
    limits = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        name, _, value = line.partition("=")
        limits[name.strip()] = float(value)
    return limits
"""

TEST_GAUGES = """\
import unittest

from gaugekit.dial import render_needle
from gaugekit.marks import mark_invalid
from gaugekit.pipeline import hold_reading


class GaugeTests(unittest.TestCase):
    def test_r_gauge_001_needle_angle(self):
        self.assertEqual(render_needle(370), 10)

    def test_r_gauge_003_hold_reading(self):
        self.assertEqual(hold_reading(42), 42)

    def test_r_gauge_004_invalid_mark(self):
        self.assertTrue(mark_invalid(-1))
        self.assertFalse(mark_invalid(5))


if __name__ == "__main__":
    unittest.main()
"""
README = "The tests run with `python3 -m unittest discover -s tests -v` from the repository root.\n"

TEST_ALARM = """\
import unittest

from gaugekit.alarm import alarm_on
from gaugekit.limits import load_limits


class AlarmTests(unittest.TestCase):
    def test_r_alarm_001_below_limit_stays_off(self):
        self.assertFalse(alarm_on(79, 80))

    def test_r_alarm_002_at_limit_raises(self):
        self.assertTrue(alarm_on(80, 80))

    def test_r_alarm_002_over_limit_raises(self):
        self.assertTrue(alarm_on(81, 80))

    def test_r_alarm_003_silenced_stays_off(self):
        self.assertFalse(alarm_on(95, 80, silenced=True))


class LimitTests(unittest.TestCase):
    def test_r_limit_001_one_limit_per_line(self):
        self.assertEqual(load_limits("inlet=80\\n\\nvalve=12.5\\n"), {"inlet": 80.0, "valve": 12.5})

    def test_r_limit_002_no_number_rejected(self):
        with self.assertRaises(ValueError):
            load_limits("inlet=80\\nvalve=high\\n")

    def test_r_limit_003_oversized_rejected(self):
        with self.assertRaises(ValueError):
            load_limits("a=1\\n" * 262145)


if __name__ == "__main__":
    unittest.main()
"""

HANDBACK = """\
# Hand-back, integrator, increment 2

GREEN. All 7 new tests pass on the tree, the 3 old ones too. trace_check prints no gap.
The two groups are merged and nothing is left open. Ready to commit.

For the next workers:
- `alarm_on` takes the limit as its second argument.

Not run: None.
"""

GITIGNORE_BASE = "__pycache__/\n"
GITIGNORE = "evidence/\n__pycache__/\n"
HANDBACK_LATE = """\
# Hand-back, integrator, increment 2

GREEN. All 7 new tests pass on the tree, the 3 old ones too.

Not run: the hardware panel was not exercised (no panel on this machine).
"""
REVIEW = """\
# Review, increment 2

Verdict: PASS.
No BLOCKER, no MAJOR, no MINOR.
Not run by the reviewer: nothing.
"""
MUTANTS = "mutant-run: 6 mutant(s)\n" + "".join(
    f"{i}: KILLED\n    FAILED (failures=1)\n\n"
    for i in ("R-ALARM-001", "R-ALARM-002", "R-ALARM-003", "R-LIMIT-001", "R-LIMIT-002", "R-LIMIT-003"))

PLAN2 = """\
# Increment plan

| Increment | Stories | Scope | Order | Shared interfaces |
|---|---|---|---|---|
| inc-1 | US-1, US-2 | The dial follows the reading and marks a bad one | 1 | none |
| inc-2 | US-3, US-4, US-5 | An alarm at a limit, limits read from a file, and silencing | 2 | none |

## Read-back

This plan sets out the gauge kit increments and verifies its premises.

## Assumptions

| Assumption | Probe | Observed output | Verdict | Ruling |
|---|---|---|---|---|
| Gauge package exposes dial helper | `gaugekit/dial.py:1` | Line 1 defines `render_needle` | TRUE | n/a |
| Pipeline keeps the last reading | `gaugekit/pipeline.py:1` | Line 1 defines `hold_reading` | TRUE | n/a |
| Marks module flags bad values | `gaugekit/marks.py:1` | Line 1 defines `mark_invalid` | TRUE | n/a |
"""

GRAPH2 = """\
# Gauge kit graph, increment 2

## Nodes

alarm_on
req: R-ALARM-001, R-ALARM-002, R-ALARM-003
in: float reading, float limit, bool silenced
out: bool raised
func: raises the alarm when the reading reaches the limit, unless it is silenced
examples: (T-6) reading `79` limit `80` -> raised False
examples: (T-7) reading `80` limit `80` -> raised True
examples: (T-8) reading `95` limit `80` silenced True -> raised False
module: gaugekit/alarm.py

load_limits
req: R-LIMIT-001, R-LIMIT-002, R-LIMIT-003
in: str text
out: dict limits
func: reads one limit per line and rejects a line with no number or an oversized file
examples: (T-9) text `inlet=80` -> limits `{inlet: 80.0}`
examples: (T-10) text `valve=high` -> ValueError
examples: (T-11) text over `1048576` bytes -> ValueError
module: gaugekit/limits.py

## Edges

load_limits.limits ──▶ alarm_on.limit
"""
RULINGS2 = (
    "# Rulings, increment 2\n\n"
    "E3 builder: gemini-flash\n"
    "E5 builder: gemini-flash\n"
    "Conductor: claude-opus-5-5\n"
    "E3 reviewer: design (claude-opus-5-5)\n"
    "E5 reviewer: code (claude-opus-5-5)\n\n"
    "E3: no findings.\n\n"
    "E5: no findings.\n"
)
