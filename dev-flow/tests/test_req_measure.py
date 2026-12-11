"""req_lint: E1-9 (threshold and negative control), E1-12 (split ids and slice), E0-3 (size notice). One asserted edit each."""
import unittest

from lintbase import CTL1, CTL4, REQ, THR4, Lint, many, rep

ROW1 = f"| >= 1 | {CTL1} |"


def thr(v):
    return rep(REQ, THR4, f"- **Pass threshold:** {v}")


def ctl(v):
    return rep(REQ, CTL4, f"- **Negative control:** {v}".rstrip())


class Threshold(Lint):
    def test_missing_field_and_column(self):
        """E1-9 / F10: no threshold at all, as a block field and as a table column."""
        self.bad(rep(REQ, THR4 + "\n", ""), "E1-9", "R-GAUGE-004", "no pass threshold field")
        text = rep(REQ, " Pass threshold |", "")
        text = rep(text, "| >= 1 |", "|", 3)
        text = rep(text, "|---|---|---|---|", "|---|---|---|")
        self.bad(text, "E1-9", "R-GAUGE-001", "no pass threshold field")

    def test_bad_thresholds(self):
        """E1-9 / F10: a word, 0/3 and 4/3 are not measurable thresholds."""
        for v, msg in (("high", "neither N/M"), ("0/3", "not 1 <= N <= M"), ("4/3", "not 1 <= N <= M")):
            with self.subTest(value=v):
                self.bad(thr(v), "E1-9", "R-GAUGE-004", msg)

    def test_good_thresholds(self):
        """E1-9 / none: 3/3, a percentage with comparator and 2/3 pass."""
        for v in ("3/3", ">= 95 %", "2/3"):
            with self.subTest(value=v):
                self.ok(thr(v))


class Control(Lint):
    def test_missing_control(self):
        """E1-9 / F10: no negative control field."""
        self.bad(rep(REQ, CTL4 + "\n", ""), "E1-9", "R-GAUGE-004", "no negative control field")

    def test_empty_and_placeholder_controls(self):
        """E1-9 / F10: empty, TBD, n/a and a dash are not a control."""
        for v, msg in (("", "is empty"), ("TBD", "placeholder"), ("n/a", "placeholder"), ("—", "is empty")):
            with self.subTest(value=v):
                self.bad(ctl(v), "E1-9", "R-GAUGE-004", msg)

    def test_empty_table_control(self):
        """E1-9 / F10: an emptied control cell in a table row."""
        self.bad(rep(REQ, ROW1, "| >= 1 |  |"), "E1-9", "R-GAUGE-001", "is empty")

    def test_words_that_start_like_placeholders_pass(self):
        """E1-9 / none: `native ...` and `nothing renders when ...` start with na / none letters but are real controls."""
        for v in ("native rendering is switched off in the mutant", "nothing renders when the mutant drops the needle"):
            with self.subTest(value=v):
                self.ok(ctl(v))


def child(i, parent="R-GAUGE-001"):
    return f"| {parent}.{i} | The system shall render part {i}. [US-1] | >= 1 | a mutant that drops part {i} |\n"


def with_kids(text, kids, withdrawn):
    if withdrawn:
        text = rep(text, "| R-GAUGE-001 |", "| R-GAUGE-001 — Withdrawn |")
    marker = "\n### R-GAUGE-004"
    return rep(text, marker, "".join(child(i) for i in kids).rstrip("\n") + "\n" + marker)


class Split(Lint):
    def test_active_parent_with_children(self):
        """E1-12 / F21: a split parent must be withdrawn; an active parent double-counts its children."""
        self.bad(with_kids(REQ, (1, 2), False), "E1-12", "R-GAUGE-001", "still active")

    def test_bad_child_numbers(self):
        """E1-12 / F21: children are .1..n with n >= 2: one child, or a gap."""
        for kids in ((1,), (1, 3)):
            with self.subTest(kids=kids):
                self.bad(with_kids(REQ, kids, True), "E1-12", "R-GAUGE-001", "children must be")

    def test_withdrawn_parent_with_children_passes(self):
        """E1-12 / none: the proper split."""
        self.ok(with_kids(REQ, (1, 2), True))


class Slice(Lint):
    def test_no_slice_heading(self):
        """E1-12 / F21: a file with no slice heading maps nothing to code."""
        self.bad(rep(REQ, "## Slice", "## Extent"), "E1-12", "req.md:1", "word 'slice'")

    def test_heading_without_table(self):
        """E1-12 / F21: a slice heading with no table."""
        head = REQ.index("| Function")
        text = REQ[:head]
        self.bad(text, "E1-12", f"req.md:{self.lineno(text, '## Slice')}", "no table follows")

    def test_table_without_rows(self):
        """E1-12 / F21: a slice table with no data row."""
        text = rep(REQ, "| render_needle | gaugekit/dial.py | R-GAUGE-001, R-GAUGE-002 |\n", "")
        text = rep(text, "| hold_reading | gaugekit/pipeline.py | R-GAUGE-003 |\n", "")
        text = rep(text, "| mark_invalid | gaugekit/marks.py | R-GAUGE-004, R-GAUGE-005 |\n", "")
        self.bad(text, "E1-12", f"req.md:{self.lineno(text, '## Slice')}", "no data row")

    def test_row_naming_no_requirement(self):
        """E1-12 / F21: a slice row that serves no requirement."""
        text = rep(REQ, "| gaugekit/pipeline.py | R-GAUGE-003 |", "| gaugekit/pipeline.py | nothing |")
        self.bad(text, "E1-12", f"req.md:{self.lineno(text, 'hold_reading')}", "names no requirement")

    def test_row_naming_only_withdrawn(self):
        """E1-12 / F21: a row naming only the withdrawn requirement serves nothing active."""
        text = rep(REQ, "| gaugekit/pipeline.py | R-GAUGE-003 |", "| gaugekit/pipeline.py | R-GAUGE-006 |")
        self.bad(text, "E1-12", f"req.md:{self.lineno(text, 'hold_reading')}", "no active requirement")


class Size(Lint):
    def test_81_warns_80_does_not(self):
        """E0-3 / F2: over 80 is an INFO line and warnings 1, exactly 80 is silent; the notice is never a finding."""
        out = self.ok(many(81))
        self.assertIn("INFO E0-3 81 active requirements, over 80", out)
        self.assertEqual(self.counts(out)["warnings"], 1)
        out = self.ok(many(80))
        self.assertNotIn("INFO", out)
        self.assertEqual(self.counts(out)["warnings"], 0)

    def test_max_option(self):
        """E0-3 / F2: --max 4 on the 5-requirement toy gives the notice."""
        out = self.ok(REQ, "--max", "4")
        self.assertIn("INFO E0-3 5 active requirements, over 4", out)

    def test_notice_keeps_failing_exit(self):
        """E0-3 / F2: the notice must not turn a failing file into a pass or change its exit code."""
        text = rep(many(81), "list widget 1. [US-1]", "list widget 1. [US-9]")
        code, out = self.run_lint(text)
        self.assertEqual(code, 1, out)
        self.assertIn("INFO E0-3", out)
        self.assertTrue(self.finds(out, "REC-1", "R-WIDGET-001", "US-9"))


if __name__ == "__main__":
    unittest.main()
