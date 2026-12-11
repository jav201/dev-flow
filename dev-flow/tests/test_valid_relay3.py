"""valid_check.py, rulings P-2 (nothing but the title above the first section), P-7 (an underscore does not end a first word)
and the n09 half of P-5 (a verdict word split by markup). Each record is committed into the toy; each known-bad exits 1 with the
gap asserted and fails stage E5 on E5-valid through the runner; known-good twins follow."""
import unittest

from test_valid_findings import RecordBase, rec

ABOVE = "text above the first section: only the record's title heading stands there, move it into a section"
TITLE = "# Gauge kit validation\n\n"
SIX = (("Not-run", "TBD"), ("Final mutant scores", "0/5"), ("Last run", "all green"), ("Run", "all green"),
       ("Re-run", "all green"), ("Reruns", "FAIL"))


class TextAboveTheFirstSection(RecordBase, unittest.TestCase):
    def test_p2_the_six_spellings_hide_text_above_the_sections(self):
        """P-2 (REVIEW-4 observation): a first heading that is not a section, with its text under it and the five good sections below,
        left that text unjudged (`## Not-run` / TBD, `## Last run`, `## Reruns` / FAIL ...): each is the gap on the text's line, exit 1,
        stage E5 FAIL."""
        for title, text in SIX:
            with self.subTest(title=title):
                self.setUp()
                self.fails(f"## {title}\n{text}\n\n" + rec(), "04-validation.md:2:", ABOVE)

    def test_p2_text_above_a_title_and_text_with_no_title(self):
        """P-2: the ruling holds for text above the title (line 1, the title after it) and for text above the first section when the
        record has no title at all; each is the gap on that line."""
        self.fails("A stray line.\n" + TITLE + rec(), "04-validation.md:1:", ABOVE)
        self.setUp()
        self.fails("A stray line.\n\n" + rec(), "04-validation.md:1:", ABOVE)

    def test_p2_every_kind_of_line_counts(self):
        """P-2: a list item, a field, a quote, a table row, a rule and a fenced block under the title are each text above the first
        section (the gap is on the first such line, line 3)."""
        for text in ("- an item", "**Notes:** x", "> quoted", "| a | b |\n|---|---|", "---", "```\ncode\n```"):
            with self.subTest(text=text):
                self.setUp()
                self.fails(TITLE + text + "\n\n" + rec(), "04-validation.md:3:", ABOVE)

    def test_p2_one_gap_on_the_first_line_only(self):
        """P-2: two lines of text above the sections are ONE gap, on the first."""
        self.commit_record(lambda t: TITLE + "First.\n\nSecond.\n\n" + rec())
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.assertEqual(out.count(ABOVE), 1, out)
        self.gap(out, "VALID", "04-validation.md:3:", ABOVE)

    def test_p2_a_refused_line_has_its_own_gap_and_does_not_use_up_the_one(self):
        """P-2: a refused line (a comment) above the sections gets its own gap and no second one; the text after it still gets the
        one gap. Alone, the refused line leaves no `text above` gap."""
        self.commit_record(lambda t: TITLE + "<!-- note -->\n\n" + rec())
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", "04-validation.md:3:", "reads as a tag, a comment or a link")
        self.assertNotIn(ABOVE, out)
        self.setUp()
        self.fails(TITLE + "<!-- note -->\nText.\n\n" + rec(), "04-validation.md:4:", ABOVE)

    def test_p2_known_good_twins(self):
        """P-2 twins: the same titles with nothing but blank lines under them, a record with no title, and the toy's own record pass
        valid_check.py and stage E5."""
        for title, _ in SIX:
            with self.subTest(title=title):
                self.setUp()
                self.passes(f"## {title}\n\n\n" + rec())
        self.setUp()
        self.passes(TITLE + "\n\n" + rec())
        self.setUp()
        self.passes(rec())
        self.setUp()
        code, out, _ = self.valid()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.stage()[0], 0)


class UnderscoreEndsNoWord(RecordBase, unittest.TestCase):
    def test_p7_an_underscore_after_the_word_is_not_a_word_end(self):
        """P-7 (L-8): `PASS_ED` is not PASS under Verdict (`does not start with PASS or FAIL`) nor under Review verdicts (`does not
        start with PASS, BLOCKED or FAIL`); an identifier that starts with a verdict word is not a verdict."""
        self.fails(rec(Verdict="## Verdict\nPASS_ED\n"), "section Verdict", "does not start with PASS or FAIL")
        self.setUp()
        self.fails(rec(Review="## Review verdicts\nPASS_ED\n"), "section Review verdicts", "does not start with PASS, BLOCKED or FAIL")

    def test_p7_an_underscore_inside_a_fail_word_is_not_fail_either(self):
        """P-7: `FAIL_ED` under Verdict and `BLOCKED_X` under Review verdicts are not verdict words (the three first-word regexes
        refuse the underscore)."""
        self.fails(rec(Verdict="## Verdict\nFAIL_ED\n"), "section Verdict", "does not start with PASS or FAIL")
        self.setUp()
        self.fails(rec(Review="## Review verdicts\nBLOCKED_X\n"), "section Review verdicts", "does not start with PASS, BLOCKED or FAIL")

    def test_p7_known_good_twins(self):
        """P-7 twins: `_PASS_` and `PASS_` still read PASS (the readings drop underscores at a word's ends), in both sections."""
        for text in ("_PASS_", "PASS_"):
            with self.subTest(text=text):
                self.setUp()
                self.passes(rec(Verdict=f"## Verdict\n{text}\n", Review=f"## Review verdicts\n{text}\n"))


class VerdictSplitByMarkup(RecordBase, unittest.TestCase):
    def test_n09_a_fail_split_by_markup_is_still_fail(self):
        """P-5 (n09): `FA*IL*` under Verdict holds FAIL and `BLOCK*ED*` under Review verdicts holds an open verdict, in the text of
        the fault (a word read in either reading is found; the check must not need it in both). Twins: `PASS*ED*` is not a verdict."""
        self.fails(rec(Verdict="## Verdict\nFA*IL*\n"), "section Verdict", "holds FAIL")
        self.setUp()
        self.fails(rec(Review="## Review verdicts\nBLOCK*ED*\n"), "section Review verdicts", "holds an open verdict")
        self.setUp()
        self.fails(rec(Verdict="## Verdict\nPASS*ED*\n"), "section Verdict", "does not start with PASS or FAIL")


if __name__ == "__main__":
    unittest.main()
