"""Record tests that kill the mutants of the L-2 heading rules the suite let live (independent tester, I2, t2, round 2).
GREEN on the reviewed code. Invented vocabulary only. Drop into dev-flow/tests/."""
import unittest

from test_stage_valid import ValidBase

MARKUP = "a heading holds markup or a character outside ASCII"


class HeadingMarkup(ValidBase, unittest.TestCase):
    def test_brackets_in_a_heading_are_refused(self):
        """L-2 (kills W09): `[` and `]` (a link label) are markup in a heading, also in a heading that is not a section. Twin: the
        same words as a bold line (N-1: other headings are not allowed) pass."""
        for title in ("[Verdict]", "Dial [old]", "Notes ]"):
            with self.subTest(title=title):
                self.setUp()
                self.refused(lambda t: t + f"\n## {title}\n\nA note on the dial.\n", MARKUP)
        self.setUp()
        self.good(lambda t: t + "\n**Dial notes**\n\nA note on the dial.\n")

    def test_single_tilde_in_a_heading_is_refused_by_the_grammar(self):
        """L-2, N-5 (was W06: the tilde in HEAD_BAD_RE): GitHub strikes text between single tildes, and since M-5 the grammar itself
        refuses a tilde outside a code span, so a heading with one is a refused line, not a heading, with the grammar's message."""
        for title in ("Notes ~draft~", "Gauge ~ notes"):
            with self.subTest(title=title):
                self.setUp()
                self.refused(lambda t: t + f"\n## {title}\n\nA note on the dial.\n", "a tilde outside a code span")


class LongTitle(ValidBase, unittest.TestCase):
    def test_a_long_section_title_is_one_gap_and_still_opens_the_section(self):
        """L-2, last line (kills W31): `## Verdict of the dial run` is reported once (the title holds more than its name) and still
        opens the Verdict section, so there is no second `section Verdict is missing` line and the body is still judged."""
        self.rec(lambda t: t.replace("## Verdict\n", "## Verdict of the dial run\n", 1))
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        gaps = [x for x in out.splitlines() if x.startswith("VALID ")]
        self.assertEqual(len(gaps), 1, out)
        self.assertIn("the title of section Verdict holds more than its name", gaps[0])
        self.assertNotIn("is missing", out)
        self.assertEqual(self.counts(out)["sections"], 5, out)


if __name__ == "__main__":
    unittest.main()
