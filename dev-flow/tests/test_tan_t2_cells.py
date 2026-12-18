"""Batch tan commit 1, T2 Assumptions cell validation tests: R-TAN-007 and R-TAN-008."""
import unittest

from tan_fixtures import (PLAN_WHERE, ROW_FALSE, ROW_PATH, ROW_TRUE, PlanCase, lineno, make_plan, make_row)


class AssumptionProbeObservedTests(PlanCase):
    """R-TAN-007: Assumption text, Probe, and Observed output cell rules."""

    def row_plan(self, assumption, probe, observed, verdict="TRUE", ruling="none"):
        row = make_row(assumption, probe, observed, verdict, ruling)
        text = make_plan(rows=[row, ROW_FALSE, ROW_PATH])
        return text, lineno(text, row)

    def test_r_tan_007_assumption_empty_or_placeholder(self):
        """R-TAN-007/1: empty or placeholder Assumption cell fails with the exact row fault."""
        for cell, fault in (("", "Assumption is empty"), ("TBD", "Assumption is a placeholder"),
                            ("none", "Assumption is a placeholder")):
            with self.subTest(cell=cell):
                text, line = self.row_plan(cell, "`git status`", "5 checks listed")
                self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{line}: assumption 1: {fault}")

    def test_r_tan_007_assumption_word_count_boundary(self):
        """R-TAN-007/2 (T-67): `1 2 3 a b` (2 alphabetic words) fails; 3 alphabetic words (`Stage E5 lacks`) passes."""
        text, line = self.row_plan("1 2 3 a b", "`wc -c dev-flow/SKILL.md`", "9975 bytes")
        self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{line}: assumption 1: Assumption holds fewer than 3 alphabetic words")
        good, _ = self.row_plan("Stage E5 lacks", "`wc -c dev-flow/SKILL.md`", "9975 bytes")
        self.assert_plan_pass(good)

    def test_r_tan_007_probe_empty_or_placeholder(self):
        """R-TAN-007/3: empty or placeholder Probe cell fails with the exact row fault."""
        for cell, fault in (("", "Probe is empty"), ("TBD", "Probe is a placeholder"), ("none", "Probe is a placeholder")):
            with self.subTest(cell=cell):
                text, line = self.row_plan("Stage E5 lacks rulings", cell, "5 checks listed")
                self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{line}: assumption 1: {fault}")

    def test_r_tan_007_probe_lacks_code_span_or_path_line(self):
        """R-TAN-007/4 (T-10, T-11, T-62): prose-only Probe, placeholder code span, 1-char code span, and absolute path fail."""
        for cell in ("checked docs", "run `TBD`", "run `x`", "/dev-flow/scripts/plan_check.py:127"):
            with self.subTest(probe=cell):
                text, line = self.row_plan("Skill fits under L4", cell, "9975 bytes")
                self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{line}: assumption 1: Probe lacks a code-span command or path:line reference")
        # T-11 bare placeholder code span fails Probe (placeholder or lacks valid code span).
        text, line = self.row_plan("Skill fits under L4", "`TBD`", "9975 bytes")
        code, out, err = self.check_plan(text)
        self.assertEqual((code, err), (1, ""), out)
        self.assertTrue(any(ln.startswith(f"PLAN  {PLAN_WHERE}:{line}: assumption 1: Probe ") for ln in out.splitlines()), out)

    def test_r_tan_007_observed_empty_placeholder_or_rubber_stamp(self):
        """R-TAN-007/5 (T-15): empty, whole-value placeholder, or bare rubber-stamp Observed output fails."""
        text, line = self.row_plan("Skill fits under L4", "`wc -c dev-flow/SKILL.md`", "")
        self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{line}: assumption 1: Observed output is empty")
        for bad in ("TBD", "none.", "ok", "OK.", "yes", "checked", "verified.", "confirmed"):
            with self.subTest(observed=bad):
                text, line = self.row_plan("Skill fits under L4", "`wc -c dev-flow/SKILL.md`", bad)
                self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{line}: assumption 1: Observed output is a placeholder")

    def test_r_tan_007_observed_lacks_evidence(self):
        """R-TAN-007/6 (T-63, T-64): `As expected` and `TRUE` lack a digit, code span, and path:line reference."""
        for bad in ("As expected", "TRUE", "looks fine"):
            with self.subTest(observed=bad):
                text, line = self.row_plan("Skill fits under L4", "`wc -c dev-flow/SKILL.md`", bad)
                self.assert_plan_gap(
                    text,
                    f"PLAN  {PLAN_WHERE}:{line}: assumption 1: Observed output lacks a digit, code span, or path:line reference",
                )

    def test_r_tan_007_valid_probes_pass(self):
        """R-TAN-007 (T-8, T-9): code-span command, relative path:line, file-with-extension:line, and line range pass."""
        for probe in ("`git status`", "dev-flow/scripts/plan_check.py:127", "plan_check.py:12-20"):
            with self.subTest(probe=probe):
                text, _ = self.row_plan("Stage E5 lacks rulings", probe, "5 checks listed")
                self.assert_plan_pass(text)

    def test_r_tan_007_valid_observed_outputs_pass(self):
        """R-TAN-007 (T-13, T-66): Observed output with digit, quoted `None` or `ok` code span, or path:line passes."""
        for obs in ("5 checks listed", "prints `None`", "`ok`", "None found in 3 checks", "see plan_check.py:127"):
            with self.subTest(observed=obs):
                text, _ = self.row_plan("Skill fits under L4", "`wc -c dev-flow/SKILL.md`", obs)
                self.assert_plan_pass(text)


class VerdictRulingTests(PlanCase):
    """R-TAN-008: Assumption Verdict and Ruling rules."""

    def row_plan(self, verdict, ruling, assumption="Skill fits under L4",
                 probe="`wc -c dev-flow/SKILL.md`", observed="9975 bytes"):
        row = make_row(assumption, probe, observed, verdict, ruling)
        text = make_plan(rows=[ROW_TRUE, row, ROW_PATH])
        return text, lineno(text, row)

    def test_r_tan_008_invalid_verdict(self):
        """R-TAN-008/1: Verdict outside TRUE, FALSE, UNDECIDABLE (including lowercase or empty) fails."""
        for bad in ("MAYBE", "true", "false", ""):
            with self.subTest(verdict=bad):
                text, line = self.row_plan(bad, "Put schemas in references.")
                self.assert_plan_gap(
                    text,
                    f"PLAN  {PLAN_WHERE}:{line}: assumption 2: Verdict '{bad}' is not one of TRUE, FALSE, UNDECIDABLE",
                )

    def test_r_tan_008_false_or_undecidable_empty_or_placeholder_ruling(self):
        """R-TAN-008/2 (T-15, T-17): FALSE or UNDECIDABLE row with empty or prefix-placeholder Ruling including `none` fails."""
        for verdict in ("FALSE", "UNDECIDABLE"):
            with self.subTest(verdict=verdict, ruling=""):
                text, line = self.row_plan(verdict, "")
                self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{line}: assumption 2: Ruling is empty on a {verdict} row")
            for bad in ("none", "n/a", "TBD", "none needed here"):
                with self.subTest(verdict=verdict, ruling=bad):
                    text, line = self.row_plan(verdict, bad)
                    self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{line}: assumption 2: Ruling is a placeholder on a {verdict} row")

    def test_r_tan_008_false_or_undecidable_short_ruling(self):
        """R-TAN-008/3 (T-65): FALSE or UNDECIDABLE row with Ruling under 3 alphabetic words fails; 3 words pass."""
        for verdict in ("FALSE", "UNDECIDABLE"):
            for bad in ("ok", "fix 1 2 it"):
                with self.subTest(verdict=verdict, ruling=bad):
                    text, line = self.row_plan(verdict, bad)
                    self.assert_plan_gap(
                        text,
                        f"PLAN  {PLAN_WHERE}:{line}: assumption 2: Ruling holds fewer than 3 alphabetic words on a {verdict} row",
                    )

    def test_r_tan_008_true_row_active_placeholder_ruling(self):
        """R-TAN-008/4: TRUE row with non-empty active placeholder Ruling (`TBD`, `pending`, `todo`) fails."""
        for bad in ("TBD", "todo", "pending", "fill in later"):
            with self.subTest(ruling=bad):
                text, line = self.row_plan("TRUE", bad)
                self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{line}: assumption 2: Ruling is a placeholder on a TRUE row")

    def test_r_tan_008_combined_row_reports_all_faults(self):
        """R-TAN-008 / R-TAN-007 (T-15): one row with bad Probe, Observed output, and Ruling reports all three faults."""
        text, line = self.row_plan("FALSE", "none", assumption="Skill fits under L4", probe="checked docs", observed="ok")
        code, out, err = self.check_plan(text)
        self.assertEqual((code, err), (1, ""), out)
        lines = out.splitlines()
        self.assertIn(f"PLAN  {PLAN_WHERE}:{line}: assumption 2: Probe lacks a code-span command or path:line reference", lines)
        self.assertIn(f"PLAN  {PLAN_WHERE}:{line}: assumption 2: Observed output is a placeholder", lines)
        self.assertIn(f"PLAN  {PLAN_WHERE}:{line}: assumption 2: Ruling is a placeholder on a FALSE row", lines)

    def test_r_tan_008_valid_verdicts_and_rulings_pass(self):
        """R-TAN-008 (T-13, T-14): TRUE with empty/none/n/a, FALSE and UNDECIDABLE with 3+ alphabetic words pass."""
        for verdict, ruling in (("TRUE", ""), ("TRUE", "none"), ("TRUE", "n/a"),
                                ("FALSE", "Put schemas in references."),
                                ("UNDECIDABLE", "Revisit after benchmark run.")):
            with self.subTest(verdict=verdict, ruling=ruling):
                text, _ = self.row_plan(verdict, ruling)
                self.assert_plan_pass(text)


if __name__ == "__main__":
    unittest.main()
