"""Record tests that kill the mutants of valid_check.py and md_lines.py the record suite let live (independent tester, I2, t2).
Each test names the mutant it kills and the rule it guards. Invented vocabulary only. Drop into dev-flow/tests/."""
import unittest

from test_stage_valid import ValidBase, body
from test_valid_grammar import Committed

F = "```"
RUNS = "## Runs\n\nGauge suite green, transcript in `evidence/green.txt`."


class FirstLine(ValidBase, unittest.TestCase):
    def test_leading_quote_underscore_and_backtick_are_stripped(self):
        """F-R2, L-3 (kills V17, V18, V19): the first body line is read with leading `*`, `_` and backticks stripped, so a verdict in
        underscore emphasis or in a code span is still the word PASS (L-3: `_PASS_` and `__PASS__` now pass too). Changed from the
        tester's version: a quote is no plain line (L-1), so `> PASS` moved to the known-bad test below."""
        for text in ("_PASS, every dial read back._", "`PASS`", "_PASS_", "__PASS__"):
            for name in ("Verdict", "Review verdicts"):
                with self.subTest(section=name, text=text):
                    self.setUp()
                    self.good(body(name, text))

    def test_a_quote_is_not_a_plain_line(self):
        """L-1 (the twin of the test above): `> PASS` renders as a quote, not as the line the check may judge; each section refuses it."""
        for name in ("Verdict", "Review verdicts"):
            with self.subTest(section=name):
                self.setUp()
                self.bad(body(name, "> PASS from the dial reviewer."), name, "does not start with a plain line")

    def test_only_the_first_body_line_is_judged(self):
        """F-R2 (kills V27): the verdict is the FIRST non-blank body line; a later line cannot repair or spoil it."""
        self.bad(body("Verdict", "FAIL, two dials red.\n\nPASS after the rerun."), "Verdict", "holds FAIL")
        self.setUp()
        self.good(body("Verdict", "PASS\n\nTwo dials were slow on the first run."))

    def test_blocked_in_the_verdict_is_not_a_verdict_word(self):
        """F-R2 (kills V15): BLOCKED is an open verdict only under Review verdicts; under Verdict it is `does not start with PASS or
        FAIL`, not `holds FAIL`."""
        out = self.bad(body("Verdict", "BLOCKED on the dial finding."), "Verdict", "does not start with PASS or FAIL")
        self.assertNotIn("holds FAIL", out)

    def test_a_ratio_followed_by_a_slash_is_not_a_score(self):
        """F-R2 / U-7 (kills V23): `N/M` must not run on into another `/`; `5/5/2` is not a score."""
        for text in ("5/5/2 killed", "3/4/x"):
            with self.subTest(text=text):
                self.setUp()
                self.bad(body("Mutant score", text), "Mutant score", "N/M")

    def test_a_word_that_only_begins_with_a_placeholder_is_an_answer(self):
        """U-6 twin (kills M36): the placeholder must be a whole word; `Pendingly` and `Todos` (named in test_real_answers_pass's
        docstring but not in its data) are answers."""
        for text in ("Pendingly, the panel was skipped.", "Todos gauges were not exercised.", "TBDX rig was not built."):
            with self.subTest(text=text):
                self.setUp()
                self.good(body("Not run", text))


class Evidence(ValidBase, unittest.TestCase):
    def test_uncommitted_path_inside_a_fence_is_a_gap(self):
        """E5-3 / G-11, L-4 (kills V52; changed from the tester's version): an evidence path inside a fenced block is not a citation the
        check can place, so it is the gap `an evidence path inside a fenced block is not checked` (it used to be `not committed`), even
        though the Runs section already cites a committed path."""
        self.rec(lambda t: t.replace("## Mutant score", f"{F}\nsee `evidence/missing.txt`\n{F}\n\n## Mutant score"))
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", "04-validation.md:", "an evidence path inside a fenced block is not checked")

    def test_path_on_a_refused_line_is_still_checked(self):
        """J-5 / E5-3 (kills V53): a refused line is not dropped: the path it cites is still checked against the commit."""
        self.rec(lambda t: t.replace("`evidence/green.txt`", "`evidence/green.txt` <!-- `evidence/missing.txt` -->"))
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", "reads as a tag, a comment or a link")
        self.gap(out, "VALID", "cites evidence/missing.txt", "which is not committed")


class HiddenStructure(Committed, unittest.TestCase):
    """U-4 cases 1 and 3, the shapes the record suite did not hold: a fence the reader closes where the check does not (or the
    reverse), and a heading the reader sees that the check would read as text."""

    def test_fence_closer_indented_one_to_three_spaces_inside_a_fence(self):
        """U-4 case 1 (kills M02): CommonMark closes a fence at a 3-backtick line indented 1-3 spaces, or at a longer run; the
        `## Verdict` / FAIL after it is then visible. The check refuses the line instead of keeping the fence open."""
        for closer in (" " + F, "   " + F, "````"):
            with self.subTest(closer=closer):
                self.setUp()
                self.assert_refused(lambda t: t + f"\n{F}\nlog\n{closer}\n\n## Verdict\n\nFAIL\n\n{F}\n", "a fence line inside a fence")

    def test_fence_line_indented_four_spaces_does_not_close(self):
        """U-4 case 1, other direction (kills M01): a 3-backtick line indented 4 spaces is code to the reader, so the `## Runs` after
        it is inside the code block; the check must not close the fence there."""
        hidden = f"{F}\nlog\n    {F}\n{RUNS}\n\n{F}\n    {F}"
        self.assert_refused(lambda t: t.replace(RUNS, hidden), "a fence line inside a fence")

    def test_heading_marker_takes_ascii_spaces_only(self):
        """U-4 case 3 (kills M05), O-4 / O-8: `##` + no-break space is a paragraph to the reader, so the only Verdict would be invisible as
        a section: refused (heading form). The known-good twin: `##` + two ASCII spaces IS a heading, and the section is read."""
        self.assert_refused(lambda t: t.replace("## Verdict", "##\u00a0Verdict"), "heading form")
        self.setUp()
        self.commit_record(lambda t: t.replace("## Verdict", "##  Verdict"))
        code, out, _ = self.valid()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.counts(out)["sections"], 5)

    def test_heading_inside_a_list_item_or_a_quote(self):
        """U-4 case 3 (kills M23, M27): `- ## Verdict`, `1. ## Verdict` and `> ## Verdict` render as headings; the check reads them as
        text, so a second Verdict there would bypass `appears twice`. They are refused."""
        for lead in ("- ", "1. ", "> "):
            with self.subTest(lead=lead):
                self.setUp()
                self.assert_refused(lambda t: t + f"\n{lead}## Verdict\n\nFAIL\n", "a block starts inside")

    def test_indented_underline_under_text(self):
        """U-4 case 3b (kills M25): an underline indented 1-3 spaces under text still makes a heading by underline for the reader."""
        for under in (" ---", "   ===", "  -------"):
            with self.subTest(under=under):
                self.setUp()
                self.assert_refused(lambda t: t + f"\nVerdict\n{under}\n\nFAIL\n", "a block starts inside")

    def test_markup_in_a_heading_title_is_refused(self):
        """J-3 on headings (kills M20): `## Ver<!-- -->dict` renders as a Verdict heading that the check's title test does not match,
        so a second Verdict would bypass `appears twice`. The plain-text rules apply to heading lines."""
        for title in ("Ver<!-- -->dict", "Verdi&#99;t", "Ver\\dict"):
            with self.subTest(title=title):
                self.setUp()
                self.commit_record(lambda t: t + f"\n## {title}\n\nFAIL\n")
                code, out, _ = self.valid()
                self.assertEqual(code, 1, out)
                self.gap(out, "VALID", "04-validation.md:")


if __name__ == "__main__":
    unittest.main()
