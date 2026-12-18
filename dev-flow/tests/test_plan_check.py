"""plan_check.py (E0-4, F2): the good plan passes with its exact counts; every rule of the closed table has a known-bad plan made
by ONE asserted edit of the good file, and the check must print a PLAN line naming the subject and exit 1."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, os.pardir, "scripts", "plan_check.py")

GOOD = """\
# Increment plan

| Increment | Stories | Scope | Order | Shared interfaces |
|---|---|---|---|---|
| inc-1 | US-1, US-2 | The dial follows the reading | 1 | none |
| inc-2 | US-3 | The alarm marks a bad reading | 2 | `AlarmBus` message shape |

## Read-back

This plan sets out the gauge kit increments and verifies its premises.

## Assumptions

| Assumption | Probe | Observed output | Verdict | Ruling |
|---|---|---|---|---|
| Gauge package exposes dial helper | `gaugekit/dial.py:1` | Line 1 defines `render_needle` | TRUE | n/a |
| Pipeline keeps the last reading | `gaugekit/pipeline.py:1` | Line 1 defines `hold_reading` | TRUE | n/a |
| Marks module flags bad values | `gaugekit/marks.py:1` | Line 1 defines `mark_invalid` | TRUE | n/a |
"""


class PlanBase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.batch = os.path.join(self.root, ".dev-flow")
        os.makedirs(self.batch)
        self.path = os.path.join(self.batch, "00-increments.md")
        self.write(GOOD)

    def write(self, text):
        with open(self.path, "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def edit(self, old, new):
        self.assertIn(old, GOOD)
        text = GOOD.replace(old, new, 1)
        self.assertNotEqual(text, GOOD, "the edit changed nothing")
        self.write(text)

    def run_check(self, *args):
        argv = [sys.executable, "-I", SCRIPT] + (list(args) if args else [".dev-flow"])
        p = subprocess.run(argv, cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout, p.stderr

    def bad(self, *needles, args=()):
        code, out, _ = self.run_check(*args)
        self.assertEqual(code, 1, out)
        lines = [x for x in out.splitlines() if x.startswith("PLAN  ") and all(n in x for n in needles)]
        self.assertTrue(lines, f"no PLAN line holding {needles} in:\n{out}")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        return out


class Good(PlanBase):
    def test_good_plan_passes_with_exact_counts(self):
        """E0-4 (F2): the good plan passes, COUNTS and the last line are exact."""
        code, out, _ = self.run_check()
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        self.assertEqual(json.loads(lines[-2][7:]), {"increments": 2, "stories": 3})
        self.assertEqual(lines[-1], "plan_check: 2 increment(s), 3 stor(ies), 0 gap(s) · PASS")

    def test_inc_that_is_a_row_passes(self):
        """E0-4: --inc names a row of the plan."""
        code, out, _ = self.run_check(".dev-flow", "--inc", "inc-2")
        self.assertEqual(code, 0, out)

    def test_increments_function_returns_rows_in_file_order(self):
        """E0-4 (F2): the public reader gives graph_check and end_check the rows as dicts."""
        sys.path.insert(0, os.path.dirname(SCRIPT))
        import plan_check
        rows, gaps = plan_check.increments(self.batch)
        self.assertEqual(gaps, [])
        self.assertEqual(rows, [{"name": "inc-1", "stories": ["US-1", "US-2"], "order": 1},
                                {"name": "inc-2", "stories": ["US-3"], "order": 2}])


class Usage(PlanBase):
    def test_no_batch_is_a_usage_error(self):
        """E0-4: no <batch> argument exits 2."""
        p = subprocess.run([sys.executable, "-I", SCRIPT], cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 2)

    def test_unknown_option_is_a_usage_error(self):
        """E0-4: an option the check does not take exits 2."""
        self.assertEqual(self.run_check(".dev-flow", "--all")[0], 2)

    def test_missing_file_is_a_gap(self):
        """E0-4 (F2): a batch with no 00-increments.md fails with a gap, never passes on nothing."""
        os.remove(self.path)
        self.bad("00-increments.md", "cannot be read")

    def test_inc_that_is_not_a_row(self):
        """E0-4 (F2): --inc names an increment the plan does not hold."""
        self.bad("increment 'inc-9' is not a row", args=(".dev-flow", "--inc", "inc-9"))


class Table(PlanBase):
    def test_header_renamed(self):
        """E0-4 (F2): a header cell other than the five is a gap."""
        self.edit("| Scope |", "| Goal |")
        self.bad("the header is not")

    def test_extra_column(self):
        """E0-4 (F2): a sixth column (a typed status) is a gap, however the rows fill it."""
        text = "\n".join(ln + (" Status |" if i == 2 else " --- |" if i == 3 else " done |") if ln.startswith("|") and i < 6 else ln
                          for i, ln in enumerate(GOOD.split("\n")))
        self.assertNotEqual(text, GOOD)
        self.write(text)
        self.bad("the header is not")

    def test_second_table_is_a_gap(self):
        """E0-4 (F2), R-TAN-006: a third table in 00-increments.md is a gap (file holds exactly two)."""
        self.write(GOOD + "\n| Note | Text |\n|---|---|\n| a | b |\n")
        self.bad("a third table")

    def test_no_data_row(self):
        """E0-4 (F2): a header with no row is a gap, not a pass over nothing."""
        self.write("\n".join(GOOD.split("\n")[:4]) + "\n")
        self.bad("no data row")

    def test_no_table(self):
        """E0-4 (F2): a file with no table is a gap."""
        self.write("# Increment plan\n\nNothing planned yet.\n")
        self.bad("holds no table")


class Cells(PlanBase):
    def test_increment_name_not_grammar(self):
        """E0-4 (F2): an upper-case increment name is not [a-z0-9][a-z0-9._-]*."""
        self.edit("| inc-2 |", "| Inc-2 |")
        self.bad("increment 'Inc-2'", "Increment 'Inc-2' is not")

    def test_increment_twice(self):
        """E0-4 (F2): each increment name once."""
        self.edit("| inc-2 |", "| inc-1 |")
        self.bad("increment 'inc-1' appears twice")

    def test_story_not_an_id(self):
        """E0-4 (F2): a story without the US- id grammar is a gap."""
        self.edit("| US-3 |", "| story 3 |")
        self.bad("increment 'inc-2'", "Stories")

    def test_story_separator(self):
        """E0-4 (F2): stories are separated by `, `, not a bare comma."""
        self.edit("US-1, US-2", "US-1,US-2")
        self.bad("increment 'inc-1'", "Stories")

    def test_story_twice_in_a_cell(self):
        """E0-4 (F2): a story id repeated in one cell is a gap."""
        self.edit("US-1, US-2", "US-1, US-1")
        self.bad("increment 'inc-1'", "Stories repeats US-1")

    def test_scope_empty(self):
        """E0-4 (F2): an empty scope is a gap."""
        self.edit("| The dial follows the reading |", "|  |")
        self.bad("increment 'inc-1'", "Scope is empty")

    def test_scope_placeholder_in_markup(self):
        """E0-4 (F2): a placeholder in markup (`**TBD**`) is read in both readings and is a gap."""
        self.edit("The dial follows the reading", "**TBD**")
        self.bad("increment 'inc-1'", "Scope is a placeholder")

    def test_order_one_and_three(self):
        """E0-4 (F2): orders 1, 3 are not exactly 1..N."""
        self.edit("| 2 |", "| 3 |")
        self.bad("the orders are 1, 3, not exactly 1..2")

    def test_order_twice(self):
        """E0-4 (F2): the same order on two rows is a gap."""
        self.edit("| 2 |", "| 1 |")
        self.bad("the orders are 1, 1")

    def test_order_not_digits(self):
        """E0-4 (F2): an order that is not ASCII digits is a gap."""
        self.edit("| 2 |", "| two |")
        self.bad("increment 'inc-2'", "Order 'two'")

    def test_order_leading_zero(self):
        """E0-4 (F2): `01` is not an order written as digits without a leading zero."""
        self.edit("| 1 |", "| 01 |")
        self.bad("increment 'inc-1'", "Order '01'")

    def test_interfaces_empty(self):
        """E0-4 (F2): an empty Shared interfaces cell is a gap (`none` is the answer)."""
        self.edit("| none |", "|  |")
        self.bad("increment 'inc-1'", "Shared interfaces is empty")

    def test_interfaces_placeholder(self):
        """E0-4 (F2): a placeholder in Shared interfaces is a gap."""
        self.edit("| none |", "| TBD |")
        self.bad("increment 'inc-1'", "Shared interfaces is a placeholder")


class Reader(PlanBase):
    def test_tab_is_a_reader_finding(self):
        """E0-4 (F2): a tab in a cell is a reader finding, so a gap of this check."""
        self.edit("The dial follows", "The dial\tfollows")
        self.bad("tab: use spaces")

    def test_html_comment_is_a_reader_finding(self):
        """E0-4 (F2): an HTML comment in the file is a reader finding, so a gap."""
        self.write(GOOD + "\n<!-- hidden -->\n")
        self.bad("tag, a comment")


if __name__ == "__main__":
    unittest.main()
