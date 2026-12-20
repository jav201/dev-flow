"""What scan_check.py prints and returns: the finding lines, the COUNTS line, the summary line and the exit code (R-H060-003)."""
import os
import unittest

import scan_check_base as sb
from scan_lines_base import (BELL_LIKE, HOME_TEXT, PATTERN, SECOND, LinesRepo, counts_line, finding, home_text, scan_lines, summary_line,
                             waiver)


class FindingLineTests(LinesRepo):
    """R-H060-003: one SCAN line per finding, then COUNTS, then the summary, and the exit code of the verdict."""

    def test_r_h060_003_clean_batch_prints_counts_and_pass_and_exits_zero(self):
        """R-H060-003/6: no finding gives COUNTS then the PASS summary and exit code 0, with nothing else."""
        code, out, err = self.scan()
        n = self.judged_count()
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, [counts_line(n, 0, 0, 0), summary_line(n, 0, 0, 0)])

    def test_r_h060_003_finding_gives_exit_one_and_the_exact_lines(self):
        """R-H060-003/1: a finding exits with code 1; the output is the line, COUNTS and the FAIL summary, in that order."""
        self.write("notes.md", "a\nb\n" + home_text())
        code, out, err = self.scan()
        n = self.judged_count()
        self.assertEqual((code, err), (1, ""))
        self.assertEqual(out, [finding("notes.md", "HOME", HOME_TEXT, 3), counts_line(n, 0, 0, 1), summary_line(n, 0, 0, 1)])

    def test_r_h060_003_no_line_holds_the_matched_text(self):
        """R-H060-003/2: a finding line holds a fixed text, never the account name or the deny pattern that matched."""
        self.write("notes.md", "x " + PATTERN + " y\n" + home_text())
        code, out, _ = self.scan("--deny", self.deny(PATTERN))
        self.assertEqual(code, 1)
        self.assertEqual(scan_lines(out), [finding("notes.md", "DENY", "deny-list line 1", 1),
                                           finding("notes.md", "HOME", HOME_TEXT, 2)])
        self.assertNotIn(sb.NAME, "\n".join(out))
        self.assertNotIn(PATTERN, "\n".join(out))

    def test_r_h060_003_gaps_equal_the_scan_lines_printed(self):
        """R-H060-003/3: the gaps key is the number of SCAN lines printed, a remaining-count line being one of them."""
        self.write("many.md", home_text() * 7)
        self.write("mixed.md", b"a\r\nb\n")
        code, out, _ = self.scan()
        lines = scan_lines(out)
        self.assertEqual(code, 1)
        self.assertGreater(len(lines), 5)
        self.assertIn(finding("many.md", "HOME", "2 more finding(s) not printed"), lines)
        self.assertEqual(sb.counts(out)["gaps"], len(lines))
        self.assertEqual(out[-1], summary_line(self.judged_count(), 0, 0, len(lines)))

    def test_r_h060_003_a_waived_finding_is_not_printed(self):
        """R-H060-003/4: a finding that a waiver drops is not a line, so the verdict is a pass with the waived count."""
        self.write("notes.md", home_text())
        self.put_rulings(waiver("HOME", "notes.md", 1))
        code, out, _ = self.scan()
        n = self.judged_count()
        self.assertEqual(code, 0)
        self.assertEqual(out, [counts_line(n, 0, 1, 0), summary_line(n, 0, 1, 0)])

    def test_r_h060_003_counts_line_holds_the_four_keys_in_order(self):
        """R-H060-003/5: COUNTS names scanned, patterns, waived and gaps, in that order, in the printed form of one JSON object."""
        self.write("notes.md", home_text())
        _, out, _ = self.scan("--deny", self.deny(PATTERN, SECOND))
        n = self.judged_count()
        self.assertEqual(list(sb.counts(out)), ["scanned", "patterns", "waived", "gaps"])
        self.assertIn(counts_line(n, 2, 0, 1), out)

    def test_r_h060_003_whole_file_finding_has_no_line_number(self):
        """R-H060-003/7: a finding on a whole file is `SCAN  <path>: <RULE>: <text>` with no line number."""
        self.write("mixed.md", b"a\r\nb\n")
        code, out, _ = self.scan()
        self.assertEqual(code, 1)
        self.assertEqual(scan_lines(out), [finding("mixed.md", "EOL", "both CRLF and LF line ends")])

    def test_r_h060_003_binary_file_finding_has_no_line_number(self):
        """R-H060-003/8: the finding of a binary file is on the whole file, so its line has no line number."""
        self.write("logo.png", b"\x89PNG " + home_text().encode("utf-8"))
        _, out, _ = self.scan()
        self.assertEqual(scan_lines(out), [finding("logo.png", "HOME", HOME_TEXT)])

    def test_r_h060_003_path_name_finding_names_the_path_name(self):
        """R-H060-003/9: a deny-list finding on a path name ends `in the path name`, with no line number (the path is masked)."""
        self.write(PATTERN + ".md", "ok\n")
        _, out, _ = self.scan("--deny", self.deny(PATTERN))
        self.assertEqual(scan_lines(out), [finding("<masked>.md", "DENY", "deny-list line 1 in the path name")])


class OrderTests(LinesRepo):
    """R-H060-003: the order of the printed lines."""

    def test_r_h060_003_files_by_name_then_lines_then_rules(self):
        """R-H060-003/10: paths in name order; in a path the whole-file finding first, then lines, then the rule order of a line."""
        ctrl = f"control character U+{BELL_LIKE[0]:04X}"
        self.write("a.md", b"x " + PATTERN.encode() + b"\n" + home_text().encode()[:-1] + BELL_LIKE + b"\n")
        self.write("b.md", "ok\n" + home_text())
        self.write("m.md", b"a\r\n" + home_text().encode())
        _, out, _ = self.scan("--deny", self.deny(PATTERN))
        self.assertEqual(scan_lines(out), [
            finding("a.md", "DENY", "deny-list line 1", 1), finding("a.md", "HOME", HOME_TEXT, 2), finding("a.md", "CTRL", ctrl, 2),
            finding("b.md", "HOME", HOME_TEXT, 2),
            finding("m.md", "EOL", "both CRLF and LF line ends"), finding("m.md", "HOME", HOME_TEXT, 2)])

    def test_r_h060_003_file_lines_come_before_the_rulings_lines(self):
        """R-H060-003/11: the lines of the judged files come first, then the lines of the rulings records, then COUNTS."""
        self.write("notes.md", home_text())
        [n] = self.put_rulings(waiver("HOME", "other.md", 1))
        _, out, _ = self.scan()
        self.assertEqual(scan_lines(out), [finding("notes.md", "HOME", HOME_TEXT, 1),
                                           f"SCAN  {sb.RULINGS_FILE}:{n}: waiver matches no finding"])
        self.assertTrue(out[-2].startswith("COUNTS "))
        self.assertEqual(len(out), 4)


class FaultTailTests(LinesRepo):
    """R-H060-003: a fault ends the run with its one line, and the COUNTS and summary lines follow with nothing scanned."""

    def test_r_h060_003_deny_list_fault_is_one_line_with_nothing_scanned(self):
        """R-H060-003/12: a deny-list fault prints its one line, COUNTS with scanned 0, the FAIL summary and exits with code 1."""
        self.write("notes.md", home_text())
        code, out, _ = self.scan("--deny", os.path.join(self.tmp, "no-such-list.txt"))
        self.assertEqual(code, 1)
        self.assertEqual(out, ["SCAN  deny list: cannot be read", counts_line(0, 0, 0, 1), summary_line(0, 0, 0, 1)])

    def test_r_h060_003_base_fault_is_one_line_with_nothing_scanned(self):
        """R-H060-003/13: a plan in no commit prints the one base line, COUNTS with scanned 0 and exits with code 1."""
        self.write("notes.md", home_text())
        code, out, _ = self.scan(batch="other")
        plan = os.path.basename(sb.PLAN_FILE)
        reason = f"other/{plan} is in no commit of HEAD: commit the work of E0 before this stage (REC-5)"
        self.assertEqual(code, 1)
        self.assertEqual(out, [f"SCAN  base: {reason}", counts_line(0, 0, 0, 1), summary_line(0, 0, 0, 1)])


if __name__ == "__main__":
    unittest.main()
