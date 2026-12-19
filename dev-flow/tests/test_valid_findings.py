"""valid_check.py, rulings L-1 … L-4 (record side, independent tester T2): the minimal record of each finding F1 … F5, F7 and F8, committed
into the toy so that only the record's content is at fault; each is run through valid_check.py (exit 1 and the gap asserted) and through
the runner's E5 stage (FAIL on E5-valid). Every known-bad record has a known-good neighbour (the unedited five-section record, or the
same record in the form the ruling allows)."""
import unittest

from test_stage_valid import REC
from test_valid_grammar import Committed

F = "```"
HANDBACK_LINE = "The hardware panel was not exercised."  # the Not run line of the toy hand-back (toy_full.HANDBACK)
TAIL = {
    "Verdict": "## Verdict\nPASS\n",
    "Runs": "## Runs\n`evidence/green.txt`\n",
    "Mutant": "## Mutant score\n5/5\n",
    "Review": "## Review verdicts\nPASS\n",
    "Notrun": "## Not run\nThe hardware panel was not exercised.\n",
}


def rec(pre="", **over):
    """A minimal five-section record; `over` replaces a section's text (keys Verdict, Runs, Mutant, Review, Notrun); `pre` goes first."""
    return pre + "".join(over.get(k, v) for k, v in TAIL.items())


class RecordBase(Committed):
    def commit_record(self, fn):
        """Every committed version of the toy's hand-back carries its Not run line into the record (E5-handbacks), so a record built
        here ends with that line unless it already holds it: the Not run section these tests mutate keeps its own first line."""
        def carried(t):
            text = fn(t)
            return text if HANDBACK_LINE in text else text.rstrip("\n") + "\n" + HANDBACK_LINE + "\n"
        super().commit_record(carried)

    def fails(self, text, *needles):
        """The record is committed whole; valid_check.py exits 1 with a VALID line holding every needle, and stage E5 FAILs on E5-valid."""
        self.commit_record(lambda t: text)
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", *needles)
        code, out, _ = self.stage()
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL E5-valid")
        self.assertNotRegex(out, r"(?m)^FAIL E5-handbacks")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)

    def passes(self, text):
        self.commit_record(lambda t: text)
        code, out, _ = self.valid()
        self.assertEqual(code, 0, out)
        code, out, _ = self.stage()
        self.assertEqual(code, 0, out)
        self.assertTrue(out.splitlines()[-1].endswith("· PASS"), out)


class Findings(RecordBase, unittest.TestCase):
    def test_twin_the_minimal_record_passes(self):
        """The known-good neighbour of every test here: the minimal five-section record passes valid_check.py and the E5 stage."""
        self.passes(rec())

    def test_f1_a_fence_info_string_is_not_the_judged_line(self):
        """L-1 (T2 F1): a fence line with an info string (```PASS) is not rendered as text; the Verdict, the Review verdicts and the Not run
        answer each refuse it as `does not start with a plain line` (the check used to read `PASS` and `None` out of the info string)."""
        for key, section, text in (("Verdict", "Verdict", f"## Verdict\n{F}PASS\nFAIL\n{F}\n"),
                                   ("Review", "Review verdicts", f"## Review verdicts\n{F}PASS\nBLOCKED\n{F}\n"),
                                   ("Notrun", "Not run", f"## Not run\n{F}None\nTBD\n{F}\n")):
            with self.subTest(section=section):
                self.setUp()
                self.fails(rec(**{key: text}), "section " + section, "does not start with a plain line")

    def test_f1_other_kinds_are_not_plain_lines_and_list_items_are(self):
        """L-1: a code line, a row, a quote and a rule are not plain lines either; the twins, `- PASS`, `1. PASS` and `**PASS**`,
        pass."""
        for text in (f"{F}\nPASS\n{F}", "| a | b |\n|---|---|\n| PASS | x |", "> PASS", "---"):
            with self.subTest(text=text):
                self.setUp()
                self.fails(rec(Verdict="## Verdict\n" + text + "\n"), "section Verdict", "does not start with a plain line")
        for text in ("- PASS", "1. PASS", "**PASS**"):
            with self.subTest(good=text):
                self.setUp()
                self.passes(rec(Verdict="## Verdict\n" + text + "\n"))

    def test_f2_markup_in_a_heading_title_hides_a_section(self):
        """L-2 (T2 F2): `## *Verdict*` (and `**`, `_`, a code span, emphasis inside the word, a bold number) renders as a Verdict heading
        that the check did not read as one, so a first `FAIL` verdict was invisible; each heading is refused, on its own line."""
        for title in ("*Verdict*", "**Verdict**", "_Verdict_", "`Verdict`", "Ver*d*ict", "**1.** Verdict"):
            with self.subTest(title=title):
                self.setUp()
                self.fails(rec(pre=f"## {title}\nFAIL\n"), "04-validation.md:1:", "a heading holds markup or a character outside ASCII")

    def test_f2_other_characters_in_a_title_are_refused(self):
        """L-2: a no-break space, a Cyrillic `е` and a Hangul filler in a section title each make a heading the reader sees as that
        section and the check does not; all are outside ASCII, so refused."""
        for title in ("Review verdicts", "Not run", "Mutant score", "Vеrdict", "ㅤVerdict"):
            with self.subTest(title=ascii(title)):
                self.setUp()
                self.fails(rec(pre=f"## {title}\nBLOCKED\n"), "04-validation.md:1:", "outside ASCII")

    def test_f2_two_spaces_in_a_title_are_the_same_section(self):
        """L-2: runs of spaces are collapsed (the page shows one space), so `## Review  verdicts` IS a second Review verdicts section:
        `appears twice`. Its twin, a single heading with the collapsed title, passes."""
        self.fails(rec(pre="## Review  verdicts\nBLOCKED\n"), "section Review verdicts", "appears twice")
        self.setUp()
        self.passes(rec().replace("## Review verdicts", "## Review  verdicts"))

    def test_f3_a_list_marker_does_not_hide_a_placeholder(self):
        """L-3 (T2 F3): `1. TBD` and `- TBD` read as TBD (one list marker of any kind is dropped), so they are placeholders."""
        for text in ("1. TBD", "- TBD", "2) pending"):
            with self.subTest(text=text):
                self.setUp()
                self.fails(rec(Notrun=f"## Not run\n{text}\n"), "section Not run", "starts with a placeholder")

    def test_f3_a_look_alike_or_blank_letter_is_refused(self):
        """L-3 (T2 F3): a Cyrillic `Т` in `ТBD`, a Hangul filler before `TBD` and a Hangul filler alone each hold a character outside the
        closed alphabet; the fault names its code point. The twin, plain `None.`, is the minimal record."""
        for text, point in (("ТBD", "U+0422"), ("ㅤ TBD", "U+3164"), ("ㅤ", "U+3164")):
            with self.subTest(point=point, text=ascii(text)):
                self.setUp()
                self.fails(rec(Notrun=f"## Not run\n{text}\n"), "section Not run", f"holds character {point} in its first line")

    def test_f3_the_closed_alphabet_applies_to_every_judged_line(self):
        """L-3, N-5: a tilde outside a code span is refused by the grammar itself (M-5), so the section is also `not a plain line`; an
        emoji and a middle dot, which the grammar places but the alphabet does not list, are refused in the judged line with their code
        point; the em dash and an arrow are in the alphabet and pass."""
        self.fails(rec(Verdict="## Verdict\nPASS ~all~ green\n"), "04-validation.md:2:", "a tilde outside a code span")
        self.setUp()
        self.fails(rec(Verdict="## Verdict\nPASS ~all~ green\n"), "section Verdict", "does not start with a plain line")
        self.setUp()
        self.fails(rec(Verdict="## Verdict\nPASS \u00b7 all green\n"), "section Verdict", "holds character U+00B7")
        self.setUp()
        self.fails(rec(Mutant="## Mutant score\n5/5 ✅\n"), "section Mutant score", "holds character U+2705")
        self.setUp()
        self.passes(rec(Verdict="## Verdict\nPASS — all green → shipped\n"))

    def test_f3_non_ascii_digits_are_not_a_score(self):
        """L-3: `N/M` is read in ASCII digits only; Arabic-Indic digits are outside the alphabet (and `\\d` would have counted them)."""
        self.fails(rec(Mutant="## Mutant score\n٥/٥ killed\n"), "section Mutant score", "holds character U+0665")

    def test_f4_a_title_with_more_than_its_name_is_refused(self):
        """L-2 (T2 F4): `## Verdict: FAIL`, `## Review verdicts: BLOCKED`, `## Not run: TBD` and `## Mutant score 0/5` carry the verdict
        in the title, which the check never judged; each is refused (the repair: the rest goes on the line below). The twins are the
        numbered and closed forms `## 1. Verdict` and `## Verdict ##`."""
        for title, line in (("Verdict: FAIL", "1"), ("Review verdicts: BLOCKED", "7"), ("Not run: TBD", "9"), ("Mutant score 0/5", "5")):
            with self.subTest(title=title):
                self.setUp()
                key = {"V": "Verdict", "R": "Review", "N": "Notrun", "M": "Mutant"}[title[0]]
                self.fails(rec(**{key: f"## {title}\n{TAIL[key].split(chr(10), 1)[1]}"}), f"04-validation.md:{line}:",
                           "holds more than its name")
        for title in ("1. Verdict", "Verdict ##", "2) Verdict"):
            with self.subTest(good=title):
                self.setUp()
                self.passes(rec(Verdict=f"## {title}\nPASS\n"))

    def test_f5_a_padded_code_span_is_a_gap(self):
        """L-4 (T2 F5, ruled again): a citation with a space at either end of its span (`` ` evidence/missing.txt ` ``) is not the path
        and nothing else: `cites ' evidence/missing.txt ', a path with a space in it`, so valid_check.py and the legacy EVID step of
        trace_check.py agree (both refuse it). The citation is still counted. The twin is the plain citation."""
        self.fails(rec(Runs="## Runs\n`evidence/green.txt` ` evidence/missing.txt `\n"), "cites ' evidence/missing.txt '",
                   "a path with a space in it")
        code, out, _ = self.valid()
        self.assertIn('"evidence": 2', out)
        self.setUp()
        self.fails(rec(Runs="## Runs\n`evidence/green.txt `\n"), "cites 'evidence/green.txt '", "a path with a space in it")
        self.setUp()
        self.passes(rec(Runs="## Runs\n`evidence/green.txt`\n"))

    def test_f5_a_path_with_a_space_is_a_gap(self):
        """L-4 (T2 F5): a space, or a no-break space, inside a cited path is the gap `a path with a space in it` (the check used to skip
        it silently, so the path never reached the commit test)."""
        for path in ("evidence/missing file.txt", "evidence/miss ing.txt"):
            with self.subTest(path=ascii(path)):
                self.setUp()
                self.fails(rec(Runs=f"## Runs\n`evidence/green.txt` `{path}`\n"), f"cites '{path}'", "a path with a space in it")

    def test_f5_mispaired_spans_count_what_the_reader_sees_as_code(self):
        """L-4 (T2 F5d): in `` `x`evidence/green.txt`evidence/missing.txt` `` the reader's code spans are `x` and `evidence/missing.txt`;
        the plain text between them is not a citation. The uncommitted span is the gap, and only one path is counted."""
        self.fails(rec(Runs="## Runs\n`x`evidence/green.txt`evidence/missing.txt`\n"), "cites evidence/missing.txt", "which is not committed")
        code, out, _ = self.valid()
        self.assertIn('"evidence": 1', out)

    def test_f7_a_path_inside_a_fence_is_not_checked_so_it_is_refused(self):
        """L-4 (T2 F6a / F7): a path written inside a fenced block (backticks or not) is a code block's text, not a citation; it is the
        gap `an evidence path inside a fenced block is not checked`, on its own line, however the committed one is cited above."""
        self.fails(rec(Runs=f"## Runs\n`evidence/green.txt`\n{F}\nevidence/missing.txt\n{F}\n"), "04-validation.md:6:",
                   "an evidence path inside a fenced block is not checked")

    def test_f8_underscore_emphasis_around_the_verdict_passes(self):
        """L-3 (T2 F8): `_PASS_` and `__PASS__` are emphasis: the judged word is PASS (it used to be `PASS_`, so a valid verdict failed);
        `_FAIL_` is still FAIL."""
        for text in ("_PASS_", "__PASS__"):
            with self.subTest(text=text):
                self.setUp()
                self.passes(rec(Verdict=f"## Verdict\n{text}\n"))
        self.setUp()
        self.fails(rec(Verdict="## Verdict\n_FAIL_\n"), "section Verdict", "holds FAIL")


class FirstWord(RecordBase, unittest.TestCase):
    def test_a_word_run_into_a_digit_or_letter_is_not_the_verdict(self):
        """L-3 (ruled again): the first word is a run of ASCII letters not followed by a letter or digit, so `PASS2`, `PASS1/1`, `PASSED`
        are not PASS, `FAIL2` is not FAIL and `BLOCKED2` is not BLOCKED (each is `not a verdict`); the twins read their word."""
        for name, key, text, fault in (("Verdict", "Verdict", "PASS2", "does not start with PASS or FAIL"),
                                       ("Verdict", "Verdict", "PASS1/1", "does not start with PASS or FAIL"),
                                       ("Verdict", "Verdict", "PASSED", "does not start with PASS or FAIL"),
                                       ("Verdict", "Verdict", "FAIL2", "does not start with PASS or FAIL"),
                                       ("Review verdicts", "Review", "PASS2", "does not start with PASS, BLOCKED or FAIL"),
                                       ("Review verdicts", "Review", "BLOCKED2", "does not start with PASS, BLOCKED or FAIL")):
            with self.subTest(section=name, text=text):
                self.setUp()
                self.fails(rec(**{key: f"## {name}\n{text}\n"}), f"section {name}", fault)

    def test_punctuation_after_the_word_still_reads_it(self):
        """L-3 twins: `PASS.`, `PASS,`, `PASS (reviewed)`, `_PASS_` and `PASS - all green` read PASS; `FAIL.` reads FAIL and
        `BLOCKED.` reads BLOCKED."""
        for text in ("PASS.", "PASS,", "PASS (reviewed)", "_PASS_", "PASS - all green"):
            with self.subTest(text=text):
                self.setUp()
                self.commit_record(lambda t: rec(Verdict=f"## Verdict\n{text}\n"))
                self.assertEqual(self.valid()[0], 0)
        self.setUp()
        self.commit_record(lambda t: rec(Verdict="## Verdict\nFAIL.\n"))
        self.assertIn("holds FAIL", self.valid()[1])
        self.setUp()
        self.commit_record(lambda t: rec(Review="## Review verdicts\nBLOCKED.\n"))
        self.assertIn("holds an open verdict", self.valid()[1])


class WorkingTreeLimit(Committed, unittest.TestCase):
    def test_limit_closed_an_uncommitted_repair_does_not_pass(self):
        """REC-4 / F12 (the limit L-5 is closed): a committed bad record fails, and an UNCOMMITTED edit that repairs it still fails
        with `differs from its commit`, so the committed record is what is judged; committing the repair passes."""
        self.commit_record(lambda t: t.replace("## Verdict\n\nPASS", "## Verdict\n\nFAIL"))
        self.assertEqual(self.valid()[0], 1)
        self.edit(self.inc + "/" + REC, lambda t: t.replace("## Verdict\n\nFAIL", "## Verdict\n\nPASS"))
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", "differs from its commit")
        self.commit_only(self.inc + "/" + REC)
        self.assertEqual(self.valid()[0], 0)


if __name__ == "__main__":
    unittest.main()
