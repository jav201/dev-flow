"""What a waiver line of a counted rulings record does to the findings of the scan (R-H060-013), through the command."""
import unittest

import scan_check_base as sb
import toy_full
from scan_lines_base import (BELL_LIKE, HOME_TEXT, PLAN2, REPLACEMENT, SIZE_CAP, LinesRepo, counts_line, finding, home_text,
                             scan_lines, summary_line, waiver)

BY_RULE = (("HOME", home_text().encode("utf-8")), ("UTF8", b"a" + bytes([0xFF]) + b"b\n"), ("FFFD", b"a" + REPLACEMENT + b"\n"),
           ("CTRL", b"a" + BELL_LIKE + b"\n"), ("EOL", b"a\r\nb\n"))


class DropTests(LinesRepo):
    """R-H060-013: a waiver whose count equals the findings of its rule at its exact path drops them and counts them as waived."""

    def assert_clean_with(self, waived):
        code, out, err = self.scan()
        n = self.judged_count()
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(out, [counts_line(n, 0, waived, 0), summary_line(n, 0, waived, 0)])

    def test_r_h060_013_each_rule_is_dropped_by_its_waiver(self):
        """R-H060-013/9 (and /7): HOME, UTF8, FFFD, CTRL and EOL findings are dropped, counted as waived and are no gap."""
        for rule, data in BY_RULE:
            with self.subTest(rule=rule):
                self.write("waived.md", data)
                self.put_rulings(waiver(rule, "waived.md", 1))
                self.assert_clean_with(1)

    def test_r_h060_013_size_is_dropped_by_its_waiver(self):
        """R-H060-013/13: the SIZE finding of a file over the limit is dropped by a waiver of count 1."""
        self.write("big.md", b"a" * (SIZE_CAP + 1))
        self.put_rulings(waiver("SIZE", "big.md", 1))
        self.assert_clean_with(1)

    def test_r_h060_013_the_count_is_the_total_printed_or_not(self):
        """R-H060-013/10: a waiver names every finding of its rule in the file, the ones past the print cap too."""
        self.write("t.md", home_text() * 7)
        self.put_rulings(waiver("HOME", "t.md", 7))
        self.assert_clean_with(7)

    def test_r_h060_013_a_finding_named_by_two_waivers_is_counted_once(self):
        """R-H060-013/11: two waivers naming the same finding drop it once and count it once."""
        self.write("notes.md", home_text())
        self.put_rulings(waiver("HOME", "notes.md", 1), waiver("HOME", "notes.md", 1, "the second ruling names it again."))
        self.assert_clean_with(1)

    def test_r_h060_013_only_the_exact_path_is_waived(self):
        """R-H060-013/12: the same file name in another folder is another path: its finding stays."""
        self.write("docs/a.md", home_text())
        self.write("other/a.md", home_text())
        self.put_rulings(waiver("HOME", "docs/a.md", 1))
        code, out, _ = self.scan()
        self.assertEqual(code, 1)
        self.assertEqual(scan_lines(out), [finding("other/a.md", "HOME", HOME_TEXT, 1)])
        self.assertEqual(sb.counts(out)["waived"], 1)

    def test_r_h060_013_the_other_rules_of_the_file_stay(self):
        """R-H060-013/2: a waiver of HOME leaves the CTRL finding of the same file."""
        self.write("x.md", home_text() + "a" + BELL_LIKE.decode("latin-1") + "\n")
        [n] = self.put_rulings(waiver("HOME", "x.md", 1))
        code, out, _ = self.scan()
        self.assertEqual(code, 1)
        self.assertEqual(scan_lines(out), [finding("x.md", "CTRL", f"control character U+{BELL_LIKE[0]:04X}", 2)])
        self.assertEqual(sb.counts(out)["waived"], 1)
        self.assertNotIn(f"{sb.RULINGS_FILE}:{n}", "\n".join(out))


class NotAPrefixTests(LinesRepo):
    """R-H060-013: a waiver names one exact path; what is not a waiver drops nothing."""

    def gap(self, n, text):
        return f"SCAN  {sb.RULINGS_FILE}:{n}: {text}"

    def test_r_h060_013_a_prefix_or_a_glob_is_not_a_path(self):
        """R-H060-013/1: a folder, a prefix of the name and a glob drop nothing and each gives `waiver matches no finding`."""
        self.write("docs/a.md", home_text())
        for path in ("docs", "docs/", "docs/*.md", "docs/a.m", "*"):
            with self.subTest(path=path):
                [n] = self.put_rulings(waiver("HOME", path, 1))
                code, out, _ = self.scan()
                self.assertEqual(code, 1)
                self.assertEqual(scan_lines(out), [finding("docs/a.md", "HOME", HOME_TEXT, 1),
                                                   self.gap(n, "waiver matches no finding")])
                self.assertEqual(sb.counts(out)["waived"], 0)

    def test_r_h060_013_a_list_item_or_an_indented_line_is_no_waiver(self):
        """R-H060-013/3: a waiver written as a list item or indented under a paragraph drops nothing and is a gap."""
        self.write("notes.md", home_text())
        for label, tail in (("item", "- " + waiver("HOME", "notes.md", 1)),
                            ("indented", "Paragraph before it.\n  " + waiver("HOME", "notes.md", 1))):
            with self.subTest(form=label):
                self.put_raw_rulings(tail + "\n")
                n = self.line_number(sb.RULINGS_FILE, tail.split("\n")[-1])
                _, out, _ = self.scan()
                self.assertEqual(scan_lines(out), [finding("notes.md", "HOME", HOME_TEXT, 1),
                                                   self.gap(n, "waiver line is not in the waiver form")])

    def test_r_h060_013_a_reason_of_two_words_is_refused(self):
        """R-H060-013/4: a reason of two alphabetic words is no waiver: the finding stays and the line is a gap."""
        self.write("notes.md", home_text())
        [n] = self.put_rulings(waiver("HOME", "notes.md", 1, "two words."))
        _, out, _ = self.scan()
        self.assertEqual(scan_lines(out), [finding("notes.md", "HOME", HOME_TEXT, 1),
                                           self.gap(n, "waiver line is not in the waiver form")])

    def test_r_h060_013_a_placeholder_reason_is_refused(self):
        """R-H060-013/5: a reason that is a placeholder, with words enough, drops nothing and is a gap."""
        self.write("notes.md", home_text())
        for reason in ("TBD and some more words here.", "none of the above matters."):
            with self.subTest(reason=reason):
                [n] = self.put_rulings(waiver("HOME", "notes.md", 1, reason))
                _, out, _ = self.scan()
                self.assertEqual(scan_lines(out), [finding("notes.md", "HOME", HOME_TEXT, 1),
                                                   self.gap(n, "waiver line is not in the waiver form")])


class RecordsTests(LinesRepo):
    """R-H060-013: the records that count are the ones of the increments the plan lists."""

    def two_records(self, first, second):
        """Plan of two increments; the record of the first holds one waiver line, the one of the second another."""
        self.write(sb.PLAN_FILE, PLAN2)
        self.put_rulings(first)
        self.write(f"{sb.BATCH}/inc-2/03-rulings.md", toy_full.RULINGS + "\n" + second + "\n")

    def test_r_h060_013_waivers_of_every_listed_record_count_together(self):
        """R-H060-013/6: the waivers of two records of the batch are read together; a finding waived in the second one is dropped."""
        self.write("a.md", home_text())
        self.write("b.md", home_text())
        self.two_records(waiver("HOME", "a.md", 1), waiver("HOME", "b.md", 1))
        code, out, _ = self.scan()
        n = self.judged_count()
        self.assertEqual(code, 0, out)
        self.assertEqual(out, [counts_line(n, 0, 2, 0), summary_line(n, 0, 2, 0)])

    def test_r_h060_013_the_record_of_an_unlisted_folder_is_not_read(self):
        """R-H060-013/8: a record of a folder the plan does not list drops nothing, and its bad lines are no gap."""
        self.write("notes.md", home_text())
        self.write(f"{sb.BATCH}/inc-9/03-rulings.md", toy_full.RULINGS + "\n" + waiver("HOME", "notes.md", 1) + "\n\nScan: junk\n")
        code, out, _ = self.scan()
        self.assertEqual(code, 1)
        self.assertEqual(scan_lines(out), [finding("notes.md", "HOME", HOME_TEXT, 1)])
        self.assertEqual(sb.counts(out)["waived"], 0)

    def test_r_h060_013_a_waived_finding_is_no_gap(self):
        """R-H060-013/7: the gaps key of a run whose findings are all waived is 0, and the waived key is their number."""
        self.write("notes.md", home_text() * 3)
        self.put_rulings(waiver("HOME", "notes.md", 3))
        _, out, _ = self.scan()
        self.assertEqual((sb.counts(out)["gaps"], sb.counts(out)["waived"]), (0, 3))


if __name__ == "__main__":
    unittest.main()
