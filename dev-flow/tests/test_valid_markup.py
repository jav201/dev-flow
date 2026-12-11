"""valid_check.py markup rules (G-12, J-2, J-3): a line inside a fence of three backticks is never a heading; a fence of any other form,
a tag, an entity or a comment is a line the closed line grammar refuses, with its number. Each record is the toy's plus ONE asserted
edit; every known-bad input has a known-good twin."""
import unittest

from test_stage_valid import ValidBase, body

RUNS_OLD = "Gauge suite green, transcript in `evidence/green.txt`."
RUNS_LINE = 9
TAG = "reads as a tag, a comment or a link"
CHARREF = "character reference"


def fenced(fence, inner):
    return lambda t: t.replace(RUNS_OLD, f"{fence}\n{inner}\n{fence}\n{RUNS_OLD}")


class Fences(ValidBase, unittest.TestCase):
    def test_comment_line_inside_a_fence_is_not_a_heading(self):
        """E5-3 / G-12, J-2: a block of three backticks in Runs that holds a `# comment` line before the evidence path: the line is code,
        not a heading, so Runs keeps its body and its path and the record passes."""
        self.good(fenced("```", "# run the suite\npython -m unittest"))

    def test_tilde_fence_is_refused(self):
        """E5-3 / J-2 (was known-good under G-12): a `~~~` fence is no fence in this grammar; its opening line is refused with its
        number (the twin, the same block in three backticks, is the test above)."""
        lines = self.refused(fenced("~~~", "# run the suite\npython -m unittest"), "fence form", line=RUNS_LINE)
        self.assertEqual(lines, [RUNS_LINE, RUNS_LINE + 3])

    def test_the_same_line_outside_a_fence_ends_the_section(self):
        """E5-3 / G-12: the twin: with no fence the same `# comment` line IS a heading, the evidence path falls outside Runs and the
        section is refused."""
        self.bad(lambda t: t.replace(RUNS_OLD, f"# run the suite\n{RUNS_OLD}"), "Runs", "has no body")

    def test_section_heading_inside_a_fence_is_not_a_second_section(self):
        """E5-3 / G-12, J-2: a block of three backticks that quotes `## Verdict` is not a second Verdict heading (`appears twice` would
        block a record that shows an example)."""
        self.good(fenced("```", "## Verdict\nFAIL"))

    def test_tilde_fence_quoting_a_heading_is_refused(self):
        """E5-3 / J-2: the known-bad twin of the test above: the same example in `~~~` is refused, and the quoted heading then counts
        as a real second Verdict, so the record fails closed twice over."""
        self.refused(fenced("~~~", "## Verdict\nFAIL"), "fence form", line=RUNS_LINE)

    def test_evidence_path_inside_a_fence_is_a_gap(self):
        """E5-3 / L-4 (was known-good: a fenced transcript line cites the path): the reader sees a code block, not a citation; the line
        is the gap `an evidence path inside a fenced block is not checked`, and Runs has no citation of its own. The twin, the path in a
        code span outside the fence, is the toy."""
        self.rec(lambda t: t.replace(RUNS_OLD, "```\nsuite green, transcript in `evidence/green.txt`\n```"))
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", f"04-validation.md:{RUNS_LINE + 1}:", "an evidence path inside a fenced block is not checked")
        self.gap(out, "VALID", "section Runs", "cites no evidence path")

    def test_a_tilde_line_does_not_close_a_backtick_fence(self):
        """E5-3 / G-12: a fence is closed by three backticks alone: `~~~` inside the block is code, and so is the `#` line after it."""
        self.good(fenced("```", "~~~\n# not a heading"))

    def test_unclosed_fence_is_refused_and_swallows_what_follows(self):
        """E5-3 / G-12, J-2: an unclosed fence is a finding on its opening line, and it hides every later heading: the sections after it
        are missing, so the record fails closed instead of passing on text no reader can see as sections."""
        self.rec(lambda t: t.replace(RUNS_OLD, "```\n" + RUNS_OLD))
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", f"04-validation.md:{RUNS_LINE}:", "fence is never closed")
        for name in ("Mutant score", "Review verdicts", "Not run"):
            self.gap(out, "VALID", "section " + name, "is missing")


class Markup(ValidBase, unittest.TestCase):
    def test_a_body_of_only_markup_is_refused(self):
        """E5-3 / J-3 (was: markup is removed, the body is empty): `&nbsp;`, `<br>`, `<p></p>` and a mix are lines the grammar
        refuses, each at the body's line; nothing is removed, so no hidden text is ever read as an answer."""
        for markup, message in (("&nbsp;", CHARREF), ("<br>", TAG), ("<p></p>", TAG), ("&#160; <br/> &amp;", TAG)):
            with self.subTest(markup=markup):
                self.setUp()
                self.refused(body("Not run", markup), message, line=21)

    def test_markup_in_a_code_span_is_a_literal_and_passes(self):
        """E5-3 / J-3: the twins: `<br>` and `&nbsp;` inside a code span are literal text, so a record that talks about them passes."""
        for text in ("None; `<br>` was not rendered.", "None; `&nbsp;` was not rendered.", "None. A < 3 is meant, not a tag."):
            with self.subTest(text=text):
                self.setUp()
                self.good(body("Not run", text))

    def test_text_beside_markup_is_refused(self):
        """E5-3 / J-3 (was: markup beside text is harmless): `None.<br>`, `&nbsp;None.` and `<p>None.</p>` are refused lines."""
        for text, message in (("None.<br>", TAG), ("&nbsp;None.", CHARREF), ("<p>None.</p>", TAG)):
            with self.subTest(text=text):
                self.setUp()
                self.refused(body("Not run", text), message, line=21)

    def test_markup_in_front_of_a_verdict_is_refused(self):
        """E5-3 / J-3 (was: tags are removed before the first word is read): `<b>PASS</b>` and `<b>FAIL</b>` are refused lines, so a
        tag can never decide a verdict; the twins, markdown bold, are read as PASS and as FAIL."""
        self.refused(body("Verdict", "<b>PASS</b> all green"), TAG, line=5)
        self.setUp()
        self.refused(body("Verdict", "<b>FAIL</b> two red"), TAG, line=5)
        self.setUp()
        self.good(body("Verdict", "**PASS** all green"))
        self.setUp()
        self.bad(body("Verdict", "**FAIL** two red"), "Verdict", "holds FAIL")

    def test_deleted_text_before_the_verdict_is_refused(self):
        """E5-3 / J-3 (the reviewer's contested probe): `<del>PASS</del> FAIL` was read as PASS once the tags were stripped; the tag is
        refused now, so the record fails whatever the words say."""
        self.refused(body("Verdict", "<del>PASS</del> FAIL"), TAG, line=5)


if __name__ == "__main__":
    unittest.main()
