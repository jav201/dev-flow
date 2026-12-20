"""R-H060-010 (printed paths and reasons are masked), R-H060-024 (print cap) and R-H060-025 (waiver count), by mask, cap_findings,
apply_waivers and the scan command."""
import os
import unittest

from scan_rules_base import NAME, RulesRepo, counts, home, rules, waiver

SHARP = chr(0xDF)
P1 = "orchid-gate"
PATTERNS = [(4, P1)]
ROUTES = ".dev-flow/inc-1/03-rulings.md"
WHERE = ROUTES


def f(path, line, rule, text="x"):
    return (path, line, rule, text)


def w(rule, path, count, n=9):
    return {"rule": rule, "path": path, "count": count, "where": WHERE, "n": n}


class MaskText(unittest.TestCase):
    def test_pattern_span_is_masked(self):
        """R-H060-010/3 (T-23, T-26): a deny pattern in a path is replaced by `<masked>`; a clean path is printed as it is."""
        self.assertEqual(rules().mask(f"docs/{P1}.md", PATTERNS), "docs/<masked>.md")
        self.assertEqual(rules().mask("docs/plain.md", PATTERNS), "docs/plain.md")

    def test_home_span_in_a_reason_is_masked(self):
        """R-H060-010/4 (T-25): the home path of a base reason is replaced and the rest of the reason stays."""
        self.assertEqual(rules().mask(home("posix", tail="/repo is outside the repository"), []), "<masked>/repo is outside the repository")

    def test_control_characters_become_a_question_mark(self):
        """R-H060-010/1, 5, 8 (T-24, T-179): a newline, a tab, U+202E, U+0000 and U+0085 each become `?`."""
        self.assertEqual(rules().mask("notes/a" + chr(10) + "b.md", []), "notes/a?b.md")
        self.assertEqual(rules().mask("a" + chr(0x202E) + "b.md", []), "a?b.md")
        self.assertEqual(rules().mask("a" + chr(9) + chr(0) + chr(0x85) + "b", []), "a???b")

    def test_a_match_only_case_folding_finds_masks_the_whole_text(self):
        """R-H060-010/7 (T-178, T-180): `STRASSE` against a sharp s pattern is replaced whole; a span match keeps the rest."""
        self.assertEqual(rules().mask("docs/STRASSE.md", [(6, "stra" + SHARP + "e")]), "<masked>")
        self.assertEqual(rules().mask(f"../{P1} is outside the repository", PATTERNS), "../<masked> is outside the repository")

    def test_two_patterns_and_the_pattern_inside_a_home_path(self):
        """R-H060-010/3, 4: two spans are masked apart, and a home path that holds the pattern is masked once."""
        self.assertEqual(rules().mask(f"a-{P1}-tern-moss", [(4, P1), (9, "tern-moss")]), "a-<masked>-<masked>")
        self.assertEqual(rules().mask(home("posix", "x" + P1), [(4, P1)]), "<masked>")


class CapFunction(unittest.TestCase):
    def test_seven_findings_print_five_and_a_remainder(self):
        """R-H060-024/1 (T-202): the first five in line order, then one entry with the number not printed."""
        got = rules().cap_findings([f("t.md", i, "HOME", "account home path") for i in range(7, 0, -1)])
        self.assertEqual(got[:5], [f("t.md", i, "HOME", "account home path") for i in range(1, 6)])
        self.assertEqual(got[5:], [("t.md", 0, "HOME", "2 more finding(s) not printed")])

    def test_exactly_five_print_no_remainder(self):
        """R-H060-024/4 (T-203): five findings of one rule print five and no further entry; four print four."""
        for n in (4, 5):
            with self.subTest(n=n):
                self.assertEqual(len(rules().cap_findings([f("t.md", i, "HOME") for i in range(1, n + 1)])), n)

    def test_one_above_the_cap_is_one_more(self):
        """R-H060-024/1: six findings print five and `1 more finding(s) not printed`."""
        got = rules().cap_findings([f("t.md", i, "HOME") for i in range(1, 7)])
        self.assertEqual((len(got), got[-1]), (6, ("t.md", 0, "HOME", "1 more finding(s) not printed")))

    def test_each_rule_has_its_own_cap(self):
        """R-H060-024/3 (T-204): six HOME and six CTRL findings of one file print ten, then one remainder entry per rule."""
        kept = [f("t.md", i, r) for r in ("HOME", "CTRL") for i in range(1, 7)]
        got = rules().cap_findings(kept)
        self.assertEqual(len(got), 12)
        self.assertEqual(got[-2:], [("t.md", 0, "HOME", "1 more finding(s) not printed"), ("t.md", 0, "CTRL", "1 more finding(s) not printed")])

    def test_each_file_has_its_own_cap(self):
        """R-H060-024/3 (T-205): three findings in each of two files print all six."""
        kept = [f(p, i, "HOME") for p in ("a.md", "b.md") for i in range(1, 4)]
        self.assertEqual(len(rules().cap_findings(kept)), 6)


class CapThroughTheCommand(RulesRepo):
    def test_cap_edges_through_the_command(self):
        """R-H060-024/1, 2, 4: 5 findings print 5 lines, 6 and 7 print 5 and the remainder line, and `gaps` is the count of SCAN lines."""
        for n, extra in ((5, 0), (6, 1), (7, 2)):
            with self.subTest(n=n):
                self.write("t.md", "".join("cd " + home("posix") + "\n" for _ in range(n)))
                code, found, lines = self.finds_of()
                self.assertEqual(code, 1)
                self.assertEqual(found[:5], [f"SCAN  t.md:{i}: HOME: account home path" for i in range(1, 6)])
                self.assertEqual(found[5:], [f"SCAN  t.md: HOME: {extra} more finding(s) not printed"] if extra else [])
                self.assertEqual(counts(lines)["gaps"], len(found))

    def test_caps_of_two_rules_are_apart(self):
        """R-H060-024/3: six HOME lines and six CTRL lines of one file print 12 lines in all, the HOME remainder line before CTRL's."""
        rows = "".join("cd " + home("posix") + "\n" for _ in range(6)) + "".join("a\x08\n" for _ in range(6))
        self.write("t.md", rows)
        code, found, lines = self.finds_of()
        self.assertEqual(len(found), 12)
        self.assertEqual(found[-2:], ["SCAN  t.md: HOME: 1 more finding(s) not printed", "SCAN  t.md: CTRL: 1 more finding(s) not printed"])
        self.assertEqual(counts(lines)["gaps"], 12)

    def test_waiver_counts_the_findings_not_printed(self):
        """R-H060-024/2: a waiver of 7 for the 7 findings drops the printed and the not printed ones, all counted in `waived`."""
        self.write("t.md", "".join("cd " + home("posix") + "\n" for _ in range(7)))
        self.rulings(waiver("HOME", "t.md", 7))
        code, found, lines = self.finds_of()
        self.assertEqual((code, found, counts(lines)["waived"]), (0, [], 7))


class MaskedThroughTheCommand(RulesRepo):
    def deny_run(self, *patterns):
        return self.finds_of("--deny", self.deny(*patterns))

    @unittest.skipIf(os.name == "nt", "Windows refuses a newline and a tab in a file name")
    def test_newline_and_tab_in_a_path_name_print_as_question_marks(self):
        """R-H060-010/1, 2, 8: an untracked `a<newline>b.md` is one path and prints as `a?b.md`; so does a tab."""
        for ch in (chr(10), chr(9)):
            with self.subTest(ch=ord(ch)):
                path = self.write(f"a{ch}b.md", b"\xff\n")
                code, found, _ = self.finds_of()
                self.assertEqual((code, found), (1, ["SCAN  a?b.md:1: UTF8: bytes that are not valid UTF-8"]))
                os.remove(path)

    def test_bidirectional_character_in_a_path_name(self):
        """R-H060-010/5: U+202E in a path name prints as `?`."""
        self.write("a" + chr(0x202E) + "b.md", b"\xff\n")
        code, found, _ = self.finds_of()
        self.assertEqual((code, found), (1, ["SCAN  a?b.md:1: UTF8: bytes that are not valid UTF-8"]))

    def test_deny_pattern_in_a_path_name_is_masked(self):
        """R-H060-010/3: the pattern in `docs/<pattern>.md` is not printed, in a content finding and in the path-name finding."""
        self.write(f"docs/{P1}.md", b"\xff\n")
        code, found, lines = self.deny_run(P1)
        self.assertEqual(found, ["SCAN  docs/<masked>.md: DENY: deny-list line 1 in the path name",
                                 "SCAN  docs/<masked>.md:1: UTF8: bytes that are not valid UTF-8"])
        self.assertNotIn(P1, self.everything(lines))

    def test_case_fold_only_match_masks_the_whole_path(self):
        """R-H060-010/7: `STRASSE` in a path against a sharp s pattern prints the path as `<masked>`."""
        self.write("docs/STRASSE.md", "ok\n")
        code, found, lines = self.deny_run("stra" + SHARP + "e")
        self.assertEqual(found, ["SCAN  <masked>: DENY: deny-list line 1 in the path name"])

    def test_home_path_in_a_base_reason_is_masked(self):
        """R-H060-010/4 (T-123): a batch given as a home path outside the repository prints `<masked>`, never the name."""
        code, lines, err = self.run_scan("--batch", home("posix", NAME, "/elsewhere"))
        self.assertEqual((code, lines[0]), (1, "SCAN  base: <masked>/elsewhere is outside the repository"))
        self.assertNotIn(NAME, self.everything(lines))

    def test_deny_list_is_read_before_the_base(self):
        """R-H060-010/6 (T-220): a pattern in a base reason is masked, since the deny list was read before the base was placed."""
        code, lines, err = self.run_scan("--batch", f"../{P1}", "--deny", self.deny(P1))
        self.assertEqual((code, lines[0]), (1, "SCAN  base: ../<masked> is outside the repository"))
        self.assertNotIn(P1, self.everything(lines))


class WaiverCountFunction(unittest.TestCase):
    def homes(self, n):
        return [f("docs/routes.md", i, "HOME", "account home path") for i in (3, 7)[:n]]

    def test_lower_count_keeps_the_findings(self):
        """R-H060-025/1 (T-198): a count of 1 for 2 findings keeps both, drops none and gives the covers-gap."""
        kept, waived, gaps = rules().apply_waivers(self.homes(2), [w("HOME", "docs/routes.md", 1)])
        self.assertEqual((kept, waived, gaps), (self.homes(2), 0, [f"{WHERE}:9: waiver covers 1 finding(s), the file has 2"]))

    def test_higher_count_keeps_the_findings(self):
        """R-H060-025/2 (T-199): a count of 3 for 2 findings keeps both."""
        kept, waived, gaps = rules().apply_waivers(self.homes(2), [w("HOME", "docs/routes.md", 3)])
        self.assertEqual((kept, waived, gaps), (self.homes(2), 0, [f"{WHERE}:9: waiver covers 3 finding(s), the file has 2"]))

    def test_count_is_the_total_not_the_printed(self):
        """R-H060-025/3, 5 (T-200): 7 findings and a count of 5 or 6 are kept, a count of 7 drops them all."""
        seven = [f("t.md", i, "HOME") for i in range(1, 8)]
        for count in (5, 6):
            kept, waived, gaps = rules().apply_waivers(seven, [w("HOME", "t.md", count)])
            self.assertEqual((len(kept), waived, gaps), (7, 0, [f"{WHERE}:9: waiver covers {count} finding(s), the file has 7"]))
        self.assertEqual(rules().apply_waivers(seven, [w("HOME", "t.md", 7)]), ([], 7, []))

    def test_count_two_on_an_eol_waiver_is_refused(self):
        """R-H060-025/4 (T-201): one EOL finding and a count of 2 gives the covers-gap."""
        eol = [f("a.md", 0, "EOL", "both CRLF and LF line ends")]
        kept, waived, gaps = rules().apply_waivers(eol, [w("EOL", "a.md", 2)])
        self.assertEqual((kept, waived, gaps), (eol, 0, [f"{WHERE}:9: waiver covers 2 finding(s), the file has 1"]))


class WaiverCountThroughTheCommand(RulesRepo):
    def setUp(self):
        super().setUp()
        self.write("t.md", "".join("cd " + home("posix") + "\n" for _ in range(2)))
        self.expect = [f"SCAN  t.md:{i}: HOME: account home path" for i in (1, 2)]

    def run_with(self, count):
        (n,) = self.rulings_with(waiver("HOME", "t.md", count))
        code, found, lines = self.finds_of()
        return code, found, lines, n

    def test_wrong_count_keeps_the_findings_and_names_the_line(self):
        """R-H060-025/1, 2, 3: counts of 1 and of 3 for 2 findings keep both and print the covers line at the waiver's line."""
        for count in (1, 3):
            with self.subTest(count=count):
                code, found, lines, n = self.run_with(count)
                gap = f"SCAN  {ROUTES}:{n}: waiver covers {count} finding(s), the file has 2"
                self.assertEqual((code, found), (1, self.expect + [gap]))
                self.assertEqual((counts(lines)["waived"], counts(lines)["gaps"]), (0, 3))

    def test_right_count_drops_the_findings(self):
        """R-H060-025/1, 2 (contrast): a count of 2 drops both and the run passes with `waived` 2."""
        code, found, lines, _ = self.run_with(2)
        self.assertEqual((code, found, counts(lines)["waived"]), (0, [], 2))

    def test_count_two_on_a_single_eol_finding(self):
        """R-H060-025/4: a file with mixed line ends has one EOL finding, and a waiver of 2 is refused."""
        self.write("m.md", b"a\r\nb\n")
        (n,) = self.rulings_with(waiver("EOL", "m.md", 2))
        code, found, _ = self.finds_of()
        self.assertIn("SCAN  m.md: EOL: both CRLF and LF line ends", found)
        self.assertIn(f"SCAN  {ROUTES}:{n}: waiver covers 2 finding(s), the file has 1", found)
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
