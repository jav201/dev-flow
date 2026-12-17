"""The hardened cases of plan_check.py, split from test_plan_check.py to keep each module short."""

import json
import os
import sys
import unittest

from test_plan_check import GOOD, PlanBase, SCRIPT


class Hardened(PlanBase):
    """Counterexamples found by mutating plan_check.py: each fails on a named mutant and passes on the real code."""

    def counts(self, out):
        return json.loads(out.splitlines()[-2][7:])

    def test_header_is_read_case_insensitive(self):
        """E0-4 (F2): the header is compared case-insensitively, so a lower-case header is the same header."""
        self.edit("| Increment | Stories | Scope | Order | Shared interfaces |",
                  "| increment | STORIES | scope | Order | shared INTERFACES |")
        code, out, _ = self.run_check()
        self.assertEqual(code, 0, out)

    def test_increment_name_cannot_start_with_a_separator(self):
        """E0-4 (F2): the first character of an increment name is a letter or digit, never `-` or `.`."""
        for bad in ("-inc", ".inc"):
            with self.subTest(name=bad):
                self.write(GOOD.replace("| inc-2 |", f"| {bad} |", 1))
                self.bad(f"Increment '{bad}' is not")

    def test_scope_none_is_a_placeholder(self):
        """E0-4 (F2): `none` is an answer for Shared interfaces only; as a Scope it is a placeholder."""
        self.edit("The dial follows the reading", "none")
        self.bad("increment 'inc-1'", "Scope is a placeholder")

    def test_placeholder_hidden_in_either_reading_of_a_cell(self):
        """E0-4 (F2): a placeholder is judged in BOTH readings: `T**BD**` reads TBD without markup spaces, `to**be**` reads `to be` with them."""
        for cell in ("T**BD**", "to**be**"):
            with self.subTest(scope=cell):
                self.edit("The dial follows the reading", cell)
                self.bad("increment 'inc-1'", "Scope is a placeholder")
            with self.subTest(interfaces=cell):
                self.edit("| none |", f"| {cell} |")
                self.bad("increment 'inc-1'", "Shared interfaces is a placeholder")

    def test_increment_name_is_read_in_both_readings(self):
        """E0-4 (F2): `inc**1**` reads `inc1` and `inc 1`; the second is not a name, so the cell is a gap."""
        self.edit("| inc-1 |", "| inc**1** |")
        self.bad("Increment 'inc**1**' is not")

    def test_orders_need_not_follow_file_order(self):
        """E0-4 (F2): the orders are exactly 1..N whatever the row order; the rows keep the file order."""
        text = GOOD.replace("reading | 1 |", "reading | X |").replace("bad reading | 2 |", "bad reading | 1 |").replace("| X |", "| 2 |")
        self.assertNotEqual(text, GOOD)
        self.write(text)
        code, out, _ = self.run_check()
        self.assertEqual(code, 0, out)
        sys.path.insert(0, os.path.dirname(SCRIPT))
        import plan_check
        rows, _ = plan_check.increments(self.batch)
        self.assertEqual([(r["name"], r["order"]) for r in rows], [("inc-1", 2), ("inc-2", 1)])

    def test_short_header_is_a_gap_not_a_crash(self):
        """E0-4 (F2): a header of four cells is a gap and the check still prints COUNTS and its last line."""
        self.write(GOOD.replace("| Order | Shared interfaces |", "| Order |").replace("|---|---|---|---|---|", "|---|---|---|---|", 1)
                   .replace("| 1 | none |", "| 1 |").replace("| 2 | `AlarmBus` message shape |", "| 2 |"))
        code, out, err = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertNotIn("Traceback", err)
        self.assertIn("the header is not", out)
        self.assertEqual(self.counts(out), {"increments": 0, "stories": 0})

    def test_row_with_a_missing_cell_is_a_gap_not_a_crash(self):
        """E0-4 (F2): a data row of four cells under a five-cell header is refused by the reader and judged by nothing else."""
        self.edit("| inc-2 | US-3 | The alarm marks a bad reading | 2 | `AlarmBus` message shape |",
                  "| inc-2 | US-3 | The alarm marks a bad reading | 2 |")
        code, out, err = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertNotIn("Traceback", err)
        self.assertIn("PLAN  ", out)
        self.assertEqual(self.counts(out)["increments"], 1)

    def test_empty_inc_name_is_not_a_row(self):
        """E0-4 (F2): `--inc ""` names no row, so it is a gap, never skipped as if absent."""
        self.bad("increment '' is not a row", args=(".dev-flow", "--inc", ""))

    def test_inc_is_a_whole_name_not_a_prefix(self):
        """E0-4 (F2): `--inc inc` is not the row `inc-1`."""
        self.bad("increment 'inc' is not a row", args=(".dev-flow", "--inc", "inc"))

    def test_option_abbreviation_is_a_usage_error(self):
        """E0-4: `--i` is not `--inc`; an abbreviated option exits 2."""
        self.assertEqual(self.run_check(".dev-flow", "--i", "inc-1")[0], 2)

    def test_stories_count_is_distinct_ids(self):
        """E0-4 (F2): COUNTS stories counts distinct ids: a story shared by two increments counts once."""
        self.edit("| US-3 |", "| US-1 |")
        code, out, _ = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.counts(out), {"increments": 2, "stories": 2})
        self.assertIn("2 increment(s), 2 stor(ies)", out.splitlines()[-1])

    def test_file_that_is_not_utf8(self):
        """E0-4 (F2): a plan that is not UTF-8 is a gap (exit 1), not a traceback."""
        with open(self.path, "wb") as f:
            f.write(GOOD.encode("utf-8") + b"\xff\xfe\n")
        code, out, err = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertNotIn("Traceback", err)
        self.assertIn("is not valid UTF-8", out)
        self.assertEqual(self.counts(out), {"increments": 0, "stories": 0})


    def test_cells_are_whole_values_not_prefixes_or_suffixes(self):
        """E0-4 (F2): every cell is a whole value: garbage before or after an order, a name, a story id or a header word is a gap."""
        cases = (("| 2 |", "| 2x |", "Order '2x'"), ("| 2 |", "| x2 |", "Order 'x2'"),
                 ("| inc-2 |", "| inc 2 |", "Increment 'inc 2' is not"), ("| inc-2 |", "| inc-2! |", "Increment 'inc-2!' is not"),
                 ("| Order |", "| Order x |", "the header is not"), ("| Order |", "| xOrder |", "the header is not"),
                 ("| Increment |", "| Increment! |", "the header is not"))
        for old, new, needle in cases:
            with self.subTest(new=new):
                self.edit(old, new)
                self.bad(needle)

    def test_a_story_is_a_US_id_not_another_id(self):
        """E0-4 (F2): Stories hold US- ids only; a requirement id, a test id or a lower-case `us-3` is not a story."""
        for other in ("HLR-3", "R-GAUGE-001", "AT-3", "TC-3", "us-3"):
            with self.subTest(story=other):
                self.edit("| US-3 |", f"| {other} |")
                self.bad("increment 'inc-2'", "Stories")


if __name__ == '__main__':
    unittest.main()
