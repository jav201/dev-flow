"""Batch tan commit 2, T1 E5 finding closure, path display, and E4 boundary tests: R-TAN-001."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

import toy
from tan_fixtures_t1 import (INC, MUTANT_SCRIPT, ROW_E3_MAJOR, ROW_E4_EQ, ROW_E5_MAJOR, ROW_E5_MINOR,
                             SCRIPTS, WHERE, RulingsT1Case, counts_of, lineno, make_rulings, run_rulings)


class E5ClosureTests(RulingsT1Case):
    """R-TAN-001: E5 finding closure, stage choices, forward-slash paths, and E4 table-only reader."""

    def test_r_tan_001_stage_choices_and_valid_e5_pass(self):
        """R-TAN-001/1 (T-54, T-55, T-56, T-57, T-58): E5 stage passes valid findings and no-findings; E4 exits 2; missing fails."""
        # T-55, T-57: valid E5 findings with E3 and E4 rows alongside.
        with_rows = make_rulings(rows=[ROW_E3_MAJOR, ROW_E4_EQ, ROW_E5_MAJOR, ROW_E5_MINOR])
        out = self.assert_pass("E5", with_rows, counts={"findings": 2, "major": 1, "ruled": 2})
        self.assertEqual(out.splitlines()[-1], "rulings_check: 2 finding(s), 1 major, 2 ruled, 0 gap(s) · PASS")

        # T-54: zero E5 rows with exact `E5: no findings.` line.
        no_finds = make_rulings(extra_lines=("E5: no findings.",), rows=[ROW_E3_MAJOR, ROW_E4_EQ])
        out = self.assert_pass("E5", no_finds, counts={"findings": 0, "major": 0, "ruled": 0})
        self.assertEqual(out.splitlines()[-1], "rulings_check: 0 finding(s), 0 major, 0 ruled, 0 gap(s) · PASS")

        # T-56: stages outside {E3, E5} and missing --stage exit 2 with no PASS or COUNTS.
        for argv in (("--stage", "E4", INC), ("--stage", "E1", INC), ("--stage", "E2", INC), (INC,)):
            with self.subTest(argv=argv):
                code, out, _ = run_rulings(self.root, *argv)
                self.assertEqual(code, 2, out)
                self.assertNotIn("PASS", out)
                self.assertNotIn("COUNTS", out)

        # T-58: missing 03-rulings.md at E5 emits exactly one RULING line and zero counts.
        os.remove(self.path)
        code, out, err = run_rulings(self.root, "--stage", "E5", INC)
        self.assertEqual((code, err), (1, ""), out)
        ruling_lines = [ln for ln in out.splitlines() if ln.startswith("RULING  ")]
        self.assertEqual(len(ruling_lines), 1, out)
        self.assertTrue(ruling_lines[0].startswith(f"RULING  {WHERE}: cannot be read"), out)
        self.assertEqual(counts_of(out), {"findings": 0, "major": 0, "ruled": 0})
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)

    def test_r_tan_001_unruled_e5_row_fails(self):
        """R-TAN-001/2: an E5 row with an empty Ruling exits 1 with the exact finding has-no-ruling gap."""
        cases = (
            ("minor-empty", [ROW_E5_MAJOR, "| F-2 | E5 | MINOR |  |  |"], "F-2", {"findings": 2, "major": 1, "ruled": 1}),
            ("major-empty", ["| F-1 | E5 | MAJOR |  | `gaugekit/dial.py` render_needle |"], "F-1",
             {"findings": 1, "major": 1, "ruled": 0}),
        )
        for label, rows, fid, want_counts in cases:
            with self.subTest(case=label):
                text = make_rulings(rows=rows)
                line = lineno(text, f"| {fid} | E5 |")
                out = self.assert_gap("E5", text, f"RULING  {WHERE}:{line}: finding '{fid}': has no ruling")
                self.assertEqual(counts_of(out), want_counts, out)

    def test_r_tan_001_blocker_or_major_deferred_fails(self):
        """R-TAN-001/3 (T-52): BLOCKER and MAJOR E5 rows ruled deferred fail; MINOR deferred and BLOCKER fixed pass."""
        for severity in ("MAJOR", "BLOCKER"):
            with self.subTest(severity=severity):
                row = f"| F-1 | E5 | {severity} | deferred | `gaugekit/dial.py` render_needle |"
                text = make_rulings(rows=[row])
                line = lineno(text, row)
                self.assert_gap("E5", text, f"RULING  {WHERE}:{line}: finding 'F-1': is a {severity} ruled deferred, so it is still open")
        # Passing twins: MINOR deferred and BLOCKER fixed with Where.
        minor_def = make_rulings(rows=["| F-2 | E5 | MINOR | deferred |  |"])
        self.assert_pass("E5", minor_def, counts={"findings": 1, "major": 0, "ruled": 1})
        blocker_fix = make_rulings(rows=["| F-1 | E5 | BLOCKER | fixed | `gaugekit/dial.py` render_needle |"])
        self.assert_pass("E5", blocker_fix, counts={"findings": 1, "major": 1, "ruled": 1})

    def test_r_tan_001_blocker_or_major_empty_where_fails(self):
        """R-TAN-001/4: BLOCKER and MAJOR E5 rows with empty Where fail; MINOR with empty Where passes."""
        for severity in ("MAJOR", "BLOCKER"):
            with self.subTest(severity=severity):
                row = f"| F-1 | E5 | {severity} | fixed |  |"
                text = make_rulings(rows=[row])
                line = lineno(text, row)
                self.assert_gap(
                    "E5", text,
                    f"RULING  {WHERE}:{line}: row 'F-1' Stage 'E5': Where is empty on a {severity} row (only MINOR may leave it empty)",
                )
        minor_empty = make_rulings(rows=["| F-2 | E5 | MINOR | fixed |  |"])
        self.assert_pass("E5", minor_empty, counts={"findings": 1, "major": 0, "ruled": 1})

    def test_r_tan_001_zero_e5_rows_without_no_findings_line_fails(self):
        """R-TAN-001/5 (T-53): zero E5 rows without exact plain-text `E5: no findings.` fails; no-table twin passes."""
        exact = f"RULING  {WHERE}: no E5 row and no line `E5: no findings.`: a stage with no finding says so"
        bad_cases = (
            ("only-e3-e4", make_rulings(extra_lines=("E3: no findings.",), rows=[ROW_E4_EQ])),
            ("no-table-no-line", make_rulings(extra_lines=("Review finished cleanly.",), rows=None)),
            ("singular", make_rulings(extra_lines=("E5: no finding.",), rows=[ROW_E4_EQ])),
            ("prefix-note", make_rulings(extra_lines=("Note E5: no findings.",), rows=[ROW_E4_EQ])),
            ("suffix-note", make_rulings(extra_lines=("E5: no findings. None.",), rows=[ROW_E4_EQ])),
            ("fenced", make_rulings(extra_lines=("```\nE5: no findings.\n```",), rows=[ROW_E4_EQ])),
        )
        for label, text in bad_cases:
            with self.subTest(case=label):
                self.assert_gap("E5", text, exact)
        # Twin: no table at all, exact plain-text `E5: no findings.`.
        no_table_ok = make_rulings(extra_lines=("E5: no findings.",), rows=None)
        self.assert_pass("E5", no_table_ok, counts={"findings": 0, "major": 0, "ruled": 0})

    def test_r_tan_001_no_findings_line_with_e5_rows_fails(self):
        """R-TAN-001/6: `E5: no findings.` standing alongside 1 or 2 E5 rows fails with exact row count."""
        for rows in ([ROW_E5_MAJOR], [ROW_E5_MAJOR, ROW_E5_MINOR]):
            with self.subTest(count=len(rows)):
                text = make_rulings(extra_lines=("E5: no findings.",), rows=rows)
                line = lineno(text, "E5: no findings.")
                self.assert_gap(
                    "E5", text,
                    f"RULING  {WHERE}:{line}: the line `E5: no findings.` stands with {len(rows)} E5 row(s)",
                )

    def test_r_tan_001_forward_slash_path_display(self):
        """R-TAN-001/7 (T-96): backslash folder arguments display forward slashes with no doubled slash in CLI and rulings()."""
        for arg in (r".dev-flow\inc-1", r".dev-flow\inc-1\\"):
            with self.subTest(cli_arg=arg):
                code, out, err = run_rulings(self.root, "--stage", "E5", arg)
                self.assertEqual((code, err), (1, ""), out)
                ruling_lines = [ln for ln in out.splitlines() if ln.startswith("RULING  ")]
                self.assertTrue(ruling_lines, out)
                self.assertTrue(ruling_lines[0].startswith("RULING  .dev-flow/inc-1/03-rulings.md: "), out)
                self.assertNotIn("\\", ruling_lines[0])
                self.assertNotIn("//", ruling_lines[0])

        sys.path.insert(0, SCRIPTS)
        import rulings_check  # noqa: E402
        rows, gaps = rulings_check.rulings(r".dev-flow\inc-1")
        self.assertEqual(rows, [])
        self.assertTrue(gaps and gaps[0].startswith(".dev-flow/inc-1/03-rulings.md: "), gaps)
        self.assertNotIn("\\", gaps[0])

    def test_r_tan_001_e4_rulings_table_only_without_reviewers(self):
        """R-TAN-001 (T-50): E4 rulings() reader and mutant_check stay table-only and pass with no role or reviewer lines."""
        e4_only = (
            "# Rulings, increment 1\n\n"
            "| Id | Stage | Severity | Ruling | Where |\n"
            "|---|---|---|---|---|\n"
            f"{ROW_E4_EQ}\n"
        )
        self.write_rulings(e4_only)
        sys.path.insert(0, SCRIPTS)
        import rulings_check  # noqa: E402
        rows, gaps = rulings_check.rulings(self.inc_dir)
        self.assertEqual(gaps, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["id"], "R-GAUGE-004/1")
        self.assertEqual(rows[0]["stage"], "E4")

        # Full product route: mutant_check.py at E4 passes on a SURVIVED mutant with no reviewer lines in 03-rulings.md.
        with tempfile.TemporaryDirectory() as proj:
            toy.build(proj)
            mutants = (
                "mutant-run: 6 mutant(s)\n"
                "R-GAUGE-001: KILLED\n"
                "R-GAUGE-002: KILLED\n"
                "R-GAUGE-003: KILLED\n"
                "R-GAUGE-004/1: SURVIVED\n"
                "R-GAUGE-004/2: KILLED\n"
                "R-GAUGE-005: KILLED\n"
            )
            toy._write(proj, INC + "/evidence/mutants.txt", mutants)
            toy._write(proj, WHERE, e4_only)
            p = subprocess.run([sys.executable, "-I", "-B", MUTANT_SCRIPT, INC], cwd=proj,
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout)
            self.assertEqual(json.loads(p.stdout.splitlines()[-2][7:]), {"mutants": 6, "killed": 5, "ruled": 1})
            self.assertTrue(p.stdout.splitlines()[-1].endswith("· PASS"), p.stdout)


if __name__ == "__main__":
    unittest.main()
