"""The faults of waivers and of counted rulings records that scan_check.py reports (R-H060-014), through the command."""
import os
import unittest

import scan_check_base as sb
import toy_full
from scan_lines_base import HOME_TEXT, PATTERN, LinesRepo, finding, home_text, scan_lines, waiver

FORM_GAP = "waiver line is not in the waiver form"
NO_MATCH = "waiver matches no finding"
LIMIT = 1048576
GOOD = waiver("HOME", "notes.md", 1)
ATTEMPTS = (
    ("text", "Scan: HOME notes.md (1) no span here."),
    ("item", "- " + GOOD),
    ("field", "- **Scan:** HOME `notes.md` (1) one two three."),
    ("cont", "Paragraph before it.\n  " + GOOD),
    ("quote", "> " + GOOD),
    ("bad", "Scan: HOME `notes.md (1) one two three."),
)


class RulingsRepo(LinesRepo):
    def gap(self, n, text):
        return f"SCAN  {sb.RULINGS_FILE}:{n}: {text}"

    def fault(self, text):
        return f"SCAN  {sb.RULINGS_FILE}: {text}"

    def attempt(self, tail):
        """Write the record with the raw tail; -> (line number of the tail's last line, exit code, output lines)."""
        self.put_raw_rulings(tail + "\n")
        n = self.line_number(sb.RULINGS_FILE, tail.split("\n")[-1])
        code, out, _ = self.scan()
        return n, code, out


class WaiverGapTests(RulingsRepo):
    """R-H060-014: a waiver that matches nothing, and every `Scan:` line that is not a waiver, is a gap that fails the scan."""

    def test_r_h060_014_a_waiver_that_matches_no_finding_is_a_gap(self):
        """R-H060-014/1: a waiver for a path with no finding exits 1 with `waiver matches no finding` at its line."""
        [n] = self.put_rulings(waiver("HOME", "notes.md", 1))
        code, out, _ = self.scan()
        self.assertEqual(code, 1)
        self.assertEqual(scan_lines(out), [self.gap(n, NO_MATCH)])
        self.assertEqual(sb.counts(out)["gaps"], 1)

    def test_r_h060_014_a_waiver_for_another_rule_matches_no_finding(self):
        """R-H060-014/13: the finding of a file is of another rule than the waiver's: the waiver matches none and the finding stays."""
        self.write("notes.md", home_text())
        [n] = self.put_rulings(waiver("CTRL", "notes.md", 1))
        _, out, _ = self.scan()
        self.assertEqual(scan_lines(out), [finding("notes.md", "HOME", HOME_TEXT, 1), self.gap(n, NO_MATCH)])

    def test_r_h060_014_a_scan_line_out_of_the_form_is_a_gap(self):
        """R-H060-014/2: a column-0 `Scan:` line that is no waiver gives `waiver line is not in the waiver form`."""
        n, code, out = self.attempt("Scan: HOME notes.md (1) no span here.")
        self.assertEqual(code, 1)
        self.assertEqual(scan_lines(out), [self.gap(n, FORM_GAP)])

    def test_r_h060_014_the_prefix_is_read_in_any_letter_case(self):
        """R-H060-014/3: `scan:` and `SCAN:` start an attempt as `Scan:` does."""
        self.write("notes.md", home_text())
        for prefix in ("scan:", "SCAN:", "sCaN:"):
            with self.subTest(prefix=prefix):
                n, code, out = self.attempt(GOOD.replace("Scan:", prefix, 1))
                self.assertEqual(scan_lines(out), [finding("notes.md", "HOME", HOME_TEXT, 1), self.gap(n, FORM_GAP)])

    def test_r_h060_014_a_deny_waiver_is_refused(self):
        """R-H060-014/8: the DENY rule has no waiver: the finding stays and the line is out of the form."""
        self.write("notes.md", PATTERN + "\n")
        self.put_raw_rulings(waiver("DENY", "notes.md", 1) + "\n")
        n = self.line_number(sb.RULINGS_FILE, waiver("DENY", "notes.md", 1))
        _, out, _ = self.scan("--deny", self.deny(PATTERN))
        self.assertEqual(scan_lines(out), [finding("notes.md", "DENY", "deny-list line 1", 1), self.gap(n, FORM_GAP)])

    def test_r_h060_014_each_kind_of_attempt_is_a_gap(self):
        """R-H060-014/9: an attempt as text, list item, field, continuation, quote or refused line is a gap, never skipped."""
        self.write("notes.md", home_text())
        for kind, tail in ATTEMPTS:
            with self.subTest(kind=kind):
                n, code, out = self.attempt(tail)
                self.assertEqual(code, 1)
                self.assertEqual(scan_lines(out), [finding("notes.md", "HOME", HOME_TEXT, 1), self.gap(n, FORM_GAP)])
                self.assertEqual(sb.counts(out)["waived"], 0)

    def test_r_h060_014_a_waiver_on_a_line_with_a_reader_finding_is_refused(self):
        """R-H060-014/10: a waiver that holds a zero-width space drops nothing and is out of the form."""
        self.write("notes.md", home_text())
        n, _, out = self.attempt(GOOD.replace("Scan:", "Scan:" + chr(0x200B), 1))
        self.assertEqual(scan_lines(out), [finding("notes.md", "HOME", HOME_TEXT, 1), self.gap(n, FORM_GAP)])

    def test_r_h060_014_a_count_with_a_leading_zero_is_refused(self):
        """R-H060-014/11: the count 01 is out of the form: the finding stays and the line is a gap."""
        self.write("notes.md", home_text())
        n, _, out = self.attempt(waiver("HOME", "notes.md", "01"))
        self.assertEqual(scan_lines(out), [finding("notes.md", "HOME", HOME_TEXT, 1), self.gap(n, FORM_GAP)])

    def test_r_h060_014_a_waiver_in_a_fence_or_a_table_is_no_attempt(self):
        """R-H060-014/14: a Scan line in a fenced block or a table row is no waiver and no gap; `Scanned` words are no attempt."""
        self.write("notes.md", home_text())
        tail = "```text\n" + GOOD + "\n```\n\n| Scan | note |\n|---|---|\n| " + GOOD + " | x |\n\nScanned files: 3\n"
        self.put_raw_rulings(tail)
        _, out, _ = self.scan()
        self.assertEqual(scan_lines(out), [finding("notes.md", "HOME", HOME_TEXT, 1)])

    def test_r_h060_014_a_waiver_gap_of_an_unlisted_record_is_not_read(self):
        """R-H060-014/15: a record of a folder the plan does not list gives no gap for a bad Scan line."""
        self.write(f"{sb.BATCH}/inc-9/03-rulings.md", toy_full.RULINGS + "\nScan: junk\n")
        code, out, _ = self.scan()
        self.assertEqual((code, scan_lines(out)), (0, []))


class RecordFaultTests(RulingsRepo):
    """R-H060-014: a counted rulings record that is not a plain regular file in range is a fault of its own line."""

    @unittest.skipIf(os.name == "nt", "POSIX symbolic link")
    def test_r_h060_014_a_linked_record_is_not_read(self):
        """R-H060-014/4: a record that is a link, even to a regular file, is `is not a regular file` and its waiver counts for nothing."""
        self.write("notes.md", home_text())
        target = self.write(os.path.join("..", "outside.md"), toy_full.RULINGS + "\n" + GOOD + "\n")
        os.makedirs(os.path.dirname(os.path.join(self.root, sb.RULINGS_FILE)), exist_ok=True)
        os.symlink(target, os.path.join(self.root, sb.RULINGS_FILE))
        code, out, _ = self.scan()
        lines = scan_lines(out)
        self.assertEqual(code, 1)
        self.assertIn(self.fault("is not a regular file"), lines)
        self.assertIn(finding("notes.md", "HOME", HOME_TEXT, 1), lines)

    def test_r_h060_014_a_folder_in_place_of_the_record_is_not_a_regular_file(self):
        """R-H060-014/16: a folder at the path of the record is `is not a regular file`."""
        self.write(sb.RULINGS_FILE + "/inner.md", "ok\n")
        code, out, _ = self.scan()
        self.assertEqual(code, 1)
        self.assertIn(self.fault("is not a regular file"), scan_lines(out))

    @unittest.skipIf(os.name == "nt", "POSIX symbolic link")
    def test_r_h060_014_a_linked_increment_folder_is_not_read(self):
        """R-H060-014/12: an increment folder that is a link to a folder holding a record is not followed: the fault, no waiver."""
        self.write("notes.md", home_text())
        self.write(os.path.join("..", "elsewhere", "03-rulings.md"), toy_full.RULINGS + "\n" + GOOD + "\n")
        os.makedirs(os.path.join(self.root, sb.BATCH), exist_ok=True)
        os.symlink(os.path.join(self.tmp, "elsewhere"), os.path.join(self.root, sb.BATCH, sb.INC))
        code, out, _ = self.scan()
        lines = scan_lines(out)
        self.assertEqual(code, 1)
        self.assertIn(self.fault("is not a regular file"), lines)
        self.assertIn(finding("notes.md", "HOME", HOME_TEXT, 1), lines)
        self.assertEqual(sb.counts(out)["waived"], 0)

    def test_r_h060_014_a_record_over_the_size_limit_is_refused(self):
        """R-H060-014/5: a record of 1048577 bytes is `exceeds the 1048576-byte size limit` and is not read."""
        self.write(sb.RULINGS_FILE, b"a" * (LIMIT + 1))
        code, out, _ = self.scan()
        self.assertEqual(code, 1)
        self.assertIn(self.fault("exceeds the 1048576-byte size limit"), scan_lines(out))

    def test_r_h060_014_a_record_of_exactly_the_limit_is_read(self):
        """R-H060-014/17: a record of exactly 1048576 bytes is within the limit: no fault."""
        self.write(sb.RULINGS_FILE, b"a" * LIMIT)
        code, out, _ = self.scan()
        self.assertEqual((code, scan_lines(out)), (0, []))

    def test_r_h060_014_a_record_that_is_not_utf8_is_refused(self):
        """R-H060-014/6: a record holding an invalid byte is `is not valid UTF-8`, never decoded with replacement."""
        self.write("notes.md", home_text())
        self.write(sb.RULINGS_FILE, toy_full.RULINGS.encode("utf-8") + b"\n" + bytes([0xFF]) + b"\n" + GOOD.encode("utf-8") + b"\n")
        code, out, _ = self.scan()
        lines = scan_lines(out)
        self.assertEqual(code, 1)
        self.assertIn(self.fault("is not valid UTF-8"), lines)
        self.assertIn(finding("notes.md", "HOME", HOME_TEXT, 1), lines)

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), "needs a POSIX account that is not root")
    def test_r_h060_014_a_record_that_cannot_be_read_is_a_fault(self):
        """R-H060-014/7: a record the account cannot read is `cannot be read`, never skipped with no line."""
        path = self.write(sb.RULINGS_FILE, toy_full.RULINGS)
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, 0o644)
        code, out, _ = self.scan()
        self.assertEqual(code, 1)
        self.assertEqual(scan_lines(out), [self.fault("cannot be read")] * 2,
                         "one line for the judged file (R-H060-016) and one for the record: the record's own line is the case")
        self.assertEqual(sb.counts(out)["gaps"], 2)


if __name__ == "__main__":
    unittest.main()
