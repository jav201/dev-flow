"""R-H060-005, the deny-list pattern: Unicode case folding, the lowest deny-list line, content, binary bytes and path names, by
deny_hits, deny_lines, deny_spans, file_findings and the scan command."""
import unittest

from scan_rules_base import RulesRepo, counts, finds, rules

SHARP = chr(0xDF)
SIGMA_UP, SIGMA_FINAL = chr(0x3A3), chr(0x3C2)
P1, P2 = "orchid-gate", "tern-moss"
PATTERNS = [(4, P1), (9, P2)]


def deny_file(*numbered):
    """Deny-list lines that put each pattern on its own line number (the lines between hold comments)."""
    out, n = [], 0
    for line, pattern in sorted(numbered):
        out += ["# filler"] * (line - n - 1) + [pattern]
        n = line
    return out


class FoldedContainment(unittest.TestCase):
    def test_deny_hits_lists_the_lines_of_the_patterns_held(self):
        """R-H060-005/7 (T-169, T-172): the sorted deny-list lines of the patterns the text holds, none for a miss."""
        self.assertEqual(rules().deny_hits(f"ab {P2} {P1}", PATTERNS), [4, 9])
        self.assertEqual(rules().deny_hits("no match here", [(4, P1)]), [])

    def test_deny_hits_folds_the_case_not_only_lowers_it(self):
        """R-H060-005/6 (T-170, T-171): a sharp s pattern holds `STRASSE`, and a final sigma holds a capital sigma."""
        self.assertEqual(rules().deny_hits("docs/STRASSE.md", [(6, "stra" + SHARP + "e")]), [6])
        self.assertEqual(rules().deny_hits("see " + SIGMA_FINAL + "igma", [(1, SIGMA_UP + "igma")]), [1])

    def test_deny_hits_compares_with_letter_case(self):
        """R-H060-005/1: the pattern in lower case holds the text in capitals and the other way round."""
        self.assertEqual(rules().deny_hits(P1.upper(), [(2, P1)]), [2])
        self.assertEqual(rules().deny_hits(P1, [(2, P1.upper())]), [2])

    def test_deny_lines_keeps_the_lowest_line_per_text_line(self):
        """R-H060-005/7 (T-173): the higher-numbered pattern comes first on the line and the lowest deny-list line is the one kept."""
        self.assertEqual(rules().deny_lines(f"a\nab {P2} {P1}\nc", PATTERNS), {2: 4})

    def test_deny_lines_folds_the_case(self):
        """R-H060-005/6 (T-174): the sharp s pattern gives the lines that hold `STRASSE` and `strasse`."""
        got = rules().deny_lines("STRASSE\nx\nstrasse strasse", [(6, "stra" + SHARP + "e")])
        self.assertEqual(got, {1: 6, 3: 6})

    def test_deny_lines_with_no_pattern_held(self):
        """R-H060-005/9 (T-176): a text that holds no pattern gives an empty mapping."""
        self.assertEqual(rules().deny_lines("a\nb\n", PATTERNS), {})

    def test_deny_spans_are_for_masking_only(self):
        """R-H060-005/9 (T-20, T-21, T-22, T-177): the spans of the patterns ignore letter case, and a fold-only match gives none."""
        self.assertEqual(rules().deny_spans("Orchid-Gate notes", [(4, P1)]), [(0, len(P1))])
        self.assertEqual(rules().deny_spans("no match here", [(4, P1)]), [])
        text = f"ab {P2} {P1}"
        second = text.index(P1)
        self.assertEqual(rules().deny_spans(text, PATTERNS), [(3, 3 + len(P2)), (second, second + len(P1))])
        self.assertEqual(rules().deny_spans("docs/STRASSE.md", [(6, "stra" + SHARP + "e")]), [])


class FileFindingsOfDeny(unittest.TestCase):
    def test_path_name_of_an_added_file_is_judged(self):
        """R-H060-005/4 (T-56): the path name of an added or untracked file gives a DENY finding on line 0 ending `in the path name`."""
        got = rules().file_findings(f"docs/{P1}.md", "file", b"ok\n", None, [(4, P1)])
        self.assertEqual(got, [(0, "DENY", "deny-list line 4 in the path name")])

    def test_path_name_of_a_changed_tracked_file_is_not_judged(self):
        """R-H060-005/8 (T-184): the same path with added lines of a changed tracked file gives no finding."""
        self.assertEqual(rules().file_findings(f"docs/{P1}.md", "file", b"ok\n", [1], [(4, P1)]), [])

    def test_lowest_pattern_on_a_line_and_one_finding_per_line(self):
        """R-H060-005/7 (T-188): the line that holds two patterns gives the lowest line, and a repeated pattern gives one finding."""
        data = f"a\nab {P2} {P1}\n{P1} {P1}\n".encode("utf-8")
        got = rules().file_findings("t.md", "file", data, None, PATTERNS)
        self.assertEqual(got, [(2, "DENY", "deny-list line 4"), (3, "DENY", "deny-list line 4")])

    def test_binary_file_is_judged_whole(self):
        """R-H060-005/5: a `.png` holding a pattern gives one DENY finding on line 0 with no `in the path name`."""
        data = b"\x89PNG\x00" + P1.encode("utf-8") + b"\xff"
        self.assertEqual(rules().file_findings("img.png", "file", data, None, PATTERNS), [(0, "DENY", "deny-list line 4")])

    def test_link_text_is_judged_as_line_one(self):
        """R-H060-005/9: the text of a link is line 1 and gives a DENY finding."""
        got = rules().file_findings("l", "link", f"../{P1}".encode("utf-8"), None, PATTERNS)
        self.assertIn((1, "DENY", "deny-list line 4"), got)

    def test_folder_entry_path_name_only(self):
        """R-H060-005/4 (T-148, T-149): a folder entry added since the base gives the path-name finding and nothing else."""
        got = rules().file_findings(f"vendor/{P1}", "dir", b"", None, [(4, P1)])
        self.assertEqual(got, [(0, "DENY", "deny-list line 4 in the path name")])
        self.assertEqual(rules().file_findings("vendor/lib", "dir", b"", None, [(4, P1)]), [])


class DenyThroughTheCommand(RulesRepo):
    def setUp(self):
        super().setUp()
        self.denyfile = self.deny(*deny_file((4, P1), (9, P2)))

    def run_deny(self, **kw):
        return self.finds_of("--deny", self.denyfile, **kw)

    def test_line_finding_names_the_deny_list_line_and_no_pattern(self):
        """R-H060-005/1, 2, 3: letter case is ignored, the finding names the deny-list line (4, not 1) and prints no pattern."""
        self.write("notes.md", "fine\nsee Orchid-GATE here\n")
        code, found, lines = self.run_deny()
        self.assertEqual((code, found), (1, ["SCAN  notes.md:2: DENY: deny-list line 4"]))
        self.assertNotIn(P1, self.everything(lines).lower())
        self.assertEqual(counts(lines)["patterns"], 2)

    def test_lowest_line_wins_over_the_first_pattern_found(self):
        """R-H060-005/7 (T-188): the higher-numbered pattern first on the line, and the finding still names line 4."""
        self.write("notes.md", f"a\nab {P2} {P1}\n")
        code, found, _ = self.run_deny()
        self.assertEqual((code, found), (1, ["SCAN  notes.md:2: DENY: deny-list line 4"]))

    def test_folded_pattern_matches_what_a_lowered_one_misses(self):
        """R-H060-005/6: the pattern with a sharp s is found in `STRASSE` of a line."""
        self.denyfile = self.deny("stra" + SHARP + "e")
        self.write("notes.md", "see STRASSE now\n")
        code, found, _ = self.run_deny()
        self.assertEqual((code, found), (1, ["SCAN  notes.md:1: DENY: deny-list line 1"]))

    def test_path_name_of_an_untracked_file_is_judged(self):
        """R-H060-005/4: an untracked file whose path holds a pattern is a finding of the path name, the path printed masked."""
        self.write(f"docs/{P1}.md", "ok\n")
        code, found, _ = self.run_deny()
        self.assertEqual((code, found), (1, ["SCAN  docs/<masked>.md: DENY: deny-list line 4 in the path name"]))

    def test_lowest_line_for_a_path_holding_two_patterns(self):
        """R-H060-005/7: a path name with both patterns names the lowest deny-list line."""
        self.write(f"{P2}-{P1}.md", "ok\n")
        code, found, _ = self.run_deny()
        self.assertEqual((code, found), (1, ["SCAN  <masked>-<masked>.md: DENY: deny-list line 4 in the path name"]))

    def test_binary_file_bytes_are_judged(self):
        """R-H060-005/5: a `.png` holding a pattern is one `SCAN  <path>: DENY` line with no line number."""
        self.write("img.png", b"\x89PNG\x00" + P2.upper().encode("utf-8") + b"\xff")
        code, found, _ = self.run_deny()
        self.assertEqual((code, found), (1, ["SCAN  img.png: DENY: deny-list line 9"]))

    def test_path_name_of_a_changed_tracked_file_is_not_judged(self):
        """R-H060-005/8: README.md edited since the base is not judged by its name, a new file of the same name is."""
        self.denyfile = self.deny("readme.md")
        self.write("README.md", "seed\nmore\n")
        self.commit("edit")
        code, found, _ = self.run_deny()
        self.assertFalse(any("in the path name" in x for x in found), found)
        self.write("docs/README.md", "ok\n")
        code, found, _ = self.run_deny()
        self.assertEqual([x for x in found if "in the path name" in x], ["SCAN  docs/<masked>: DENY: deny-list line 1 in the path name"])

    def test_no_deny_list_judges_no_pattern(self):
        """R-H060-005/9: with no deny list at the default place the same text passes and the summary shows 0 patterns."""
        self.write("notes.md", f"see {P1}\n")
        code, lines, _ = self.scan()
        self.assertEqual((code, finds(lines), counts(lines)["patterns"]), (0, [], 0))


if __name__ == "__main__":
    unittest.main()
