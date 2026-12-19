"""R-H060-039: every check of increment h2 prints one line per gap, then COUNTS, then its summary, and exits 0 with no gap and 1 with one.

Why it matters: the stage runner and the operator read the exit code, the COUNTS keys and the summary to learn what was judged; a check
that exits 0 on a gap, drops a count key, counts an indented output line as a gap or counts what it did not judge lets a broken
increment pass with a green summary. The three checks are driven through KeptRepo as the stage runner drives them.
"""
import json
import sys
import unittest

import kept_check_base as kb
import scan_check_base
import kept_common_support as sup

PASS_COUNTS = {
    "guards": {"guards": 1, "guard_tests": 1, "guards_removed": 0},
    "tests": {"changed": 1, "importers": 1, "importer_tests": 1, "tests_removed": 0, "unparsed": 0},
    "handbacks": {"handbacks": 1, "not_run": 1},
}
NOISY = ("import sys; [print(i, file=sys.stderr) for i in range(18)]; "
         "print('Ran 0 tests in 0.000s', file=sys.stderr); print('OK', file=sys.stderr); sys.exit(1)")
REMOVED = "Removed guard: `{}` \u2014 the word rules now run inside the lint suite."


class Shape(sup.CommonRepo):
    """R-H060-039/1, /3, /4: exit code, COUNTS line and summary form, with no gap and with one."""

    def test_pass_prints_the_counts_line_then_the_summary_and_exits_0(self):
        """R-H060-039/3: each check's COUNTS line holds exactly its keys, in order, and the summary follows it (mutant: drops a key)."""
        self.pass_state()
        for which in sup.WHICH:
            with self.subTest(which):
                code, lines, err = self.check(which)
                counts = PASS_COUNTS[which]
                self.assertEqual((code, err), (0, ""), lines)
                self.assertEqual(lines[-2:], [sup.counts_line(counts), sup.summary_line(which, counts, 0)])
                self.assertEqual(sup.gap_lines(lines), [])

    def test_a_gap_exits_1_and_the_summary_says_fail(self):
        """R-H060-039/1 and /4: one gap gives exit code 1, one gap line, `1 gap(s)` and FAIL (mutants: exit 0; PASS on a gap)."""
        self.gap_state()
        for which in sup.WHICH:
            with self.subTest(which):
                code, lines, _ = self.check(which)
                gaps = sup.gap_lines(lines)
                self.assertEqual(code, 1, lines)
                self.assertEqual(len(gaps), 1, lines)
                self.assertTrue(gaps[0].startswith(sup.PREFIX[which] + "  "), gaps)
                counts = scan_check_base.counts(lines)
                self.assertEqual(lines[-2], sup.counts_line(counts))
                self.assertEqual(lines[-1], sup.summary_line(which, counts, 1))
                self.assertTrue(lines[-1].endswith(sup.DOT + "FAIL"))

    def test_indented_output_lines_are_not_gaps(self):
        """R-H060-039/2: a guard that exits 1 with 20 output lines shows 15 indented lines and two gaps, and the summary says 2."""
        self.ready(commit=False)
        noisy = {"name": "noisy", "argv": [sys.executable, "-I", "-B", "-c", NOISY], "form": "unittest", "stream": "stderr"}
        self.write(kb.GUARDS, kb.guards_text(noisy))
        self.commit("noisy guard")
        code, lines, _ = self.check("guards")
        indented = [x for x in lines if x.startswith("    ")]
        self.assertEqual(code, 1, lines)
        self.assertEqual((len(indented), len(sup.gap_lines(lines))), (15, 2), lines)
        self.assertEqual(lines[-1], sup.summary_line("guards", scan_check_base.counts(lines), 2))


class Counts(sup.CommonRepo):
    """R-H060-039/5 to /8: what each COUNTS key counts."""

    def test_guards_removed_counts_ruled_and_unruled_removals(self):
        """R-H060-039/5: two base guards gone, one with a Removed guard line: guards_removed is 2 and only the unruled one is a gap."""
        self.rebase({kb.GUARDS: kb.guards_text(kb.guard("word-rules", "test_a.py"), kb.guard("no-home", "test_b.py"))})
        self.ready(commit=False)
        self.write(f"{kb.INC_DIR}/03-rulings.md", kb.toy_full.RULINGS + "\n" + REMOVED.format("word-rules") + "\n")
        self.commit("ruled")
        code, lines, _ = self.check("guards")
        counts = scan_check_base.counts(lines)
        self.assertEqual((counts["guards"], counts["guards_removed"]), (0, 2), lines)
        self.assertEqual((code, len(sup.gap_lines(lines))), (1, 1), lines)
        self.assertIn("no-home", sup.gap_lines(lines)[0])

    def test_importers_counts_only_files_that_reach_a_changed_module(self):
        """R-H060-039/6: a test file at the base that imports nothing changed is no importer (mutant: counts every test file)."""
        self.rebase({f"{kb.TESTS}/test_other.py": sup.OTHER})
        self.ready(commit=False)
        self.write(f"{kb.SRC}/dial.py", sup.EDITED)
        self.commit("edit")
        code, lines, _ = self.check("tests")
        counts = scan_check_base.counts(lines)
        self.assertEqual(code, 0, lines)
        self.assertEqual((counts["changed"], counts["importers"], counts["importer_tests"]), (1, 1, 1), lines)

    def test_not_run_none_is_not_counted(self):
        """R-H060-039/7: a hand-back whose only Not run line is `None.` counts as a hand-back and as 0 Not run lines."""
        self.ready(commit=False)
        self.write(f"{kb.INC_DIR}/handback-implementer.md", kb.handback_text("implementer"))
        self.commit("none")
        code, lines, _ = self.check("handbacks")
        self.assertEqual(code, 0, lines)
        self.assertEqual(scan_check_base.counts(lines), {"handbacks": 1, "not_run": 0})

    def test_unparsed_counts_only_unchanged_files_and_the_changed_one_is_a_gap(self):
        """R-H060-039/8: a file that does not parse and is unchanged since the base is unparsed 1; a changed one is a gap, not counted."""
        self.rebase({f"{kb.SRC}/old_bad.py": sup.BROKEN})
        self.ready(commit=False)
        self.write(f"{kb.SRC}/dial.py", sup.EDITED)
        self.write(f"{kb.SRC}/new_bad.py", sup.BROKEN)
        self.commit("edit")
        code, lines, _ = self.check("tests")
        counts = scan_check_base.counts(lines)
        self.assertEqual(counts["unparsed"], 1, lines)
        self.assertEqual(counts["changed"], 2, lines)
        self.assertIn(f"TESTS  {kb.SRC}/new_bad.py: does not parse", lines)
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(lines[-2][len("COUNTS "):]), counts)


if __name__ == "__main__":
    unittest.main()
