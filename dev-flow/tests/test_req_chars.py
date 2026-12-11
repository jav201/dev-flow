"""req_lint closed alphabet and hidden text, G-2, G-3 and J-3: every invisible or combining character is a PARSE line, a look-alike
letter in a statement or a control is one, and an HTML comment, a tag or a tab is one. Each bad file is the toy plus ONE
asserted edit; each family has a known-good twin."""
import unittest

from lintbase import CTL1, REQ, S1, Lint, rep

PROSE = "update the dial"
INVISIBLE = {"zero-width space": "​", "combining grapheme joiner": "͏", "variation selector": "︀", "em space": " ",
             "ideographic space": "　", "bell (control)": "\u0007", "byte-order mark": "﻿", "combining acute": "́",
             "line separator": " "}


def stmt(new):
    return rep(REQ, S1, new)


class Invisible(Lint):
    def test_each_invisible_or_combining_character_is_a_finding(self):
        """PARSE / G-2: a character of category Cf, Mn, Zs (not U+0020 or U+00A0), Zl or Cc inside a prose line is reported with its
        line and its own code point; the narrower Cf-only test of F-T3 let a variation selector, an em space and a control through."""
        for name, ch in INVISIBLE.items():
            with self.subTest(char=name):
                text = rep(REQ, PROSE, f"update the{ch} dial")
                self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'update the' + ch)}", f"character U+{ord(ch):04X} (invisible or combining): remove it")

    def test_only_the_first_character_of_a_line_is_named(self):
        """PARSE / G-2: two bad characters on one line give ONE line naming the first; a second affected line gives a second."""
        text = rep(REQ, PROSE, "update​ the͏ dial")
        out = self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'update')}", "U+200B")
        self.assertEqual(len(self.finds(out, "PARSE", "req.md", "(invisible or combining)")), 1, out)
        out = self.bad(rep(text, "**US-2.**", "**US-2.** "), "PARSE", "req.md", "U+2003")
        self.assertEqual(len(self.finds(out, "PARSE", "req.md", "(invisible or combining)")), 2, out)

    def test_hidden_character_is_still_stripped_for_the_other_rules(self):
        """E1-1 / G-2: the character is reported AND removed before the other rules read the line, so a variation selector inside the
        second `shall` still leaves two of them."""
        text = stmt("The system shall render the needle and the system sha︀ll hold it.")
        self.bad(text, "E1-1", "R-GAUGE-001", "2 'shall'")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'sha' + chr(0xfe00))}", "U+FE00")

    def test_ordinary_whitespace_is_not_invisible(self):
        """PARSE / G-2, K-12, M-7: a no-break space (U+00A0) is no invisible character: in plain prose it passes. In a statement
        it is outside the closed alphabet of K-12, and in a story's definition line outside that of M-7 (before M-7 it passed
        there): a finding naming the id or the line, never the invisible-character one."""
        self.ok(rep(REQ, "## User stories\n", "## User stories\n\nThe stories\u00a0below.\n"))
        text = rep(REQ, "I want the dial to follow", "I want the dial\u00a0to follow")
        out = self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'dial' + chr(0xa0))}", "character U+00A0 in the definition line")
        self.assertNotIn("invisible or combining", out)
        for rid, text in (("R-GAUGE-002", rep(REQ, PROSE, "update\u00a0the dial")),
                          ("R-GAUGE-001", stmt("The system shall\u00a0render the needle at the reading angle."))):
            with self.subTest(rid=rid):
                out = self.bad(text, "PARSE", rid, "character U+00A0 in the statement: write it in ASCII")
                self.assertNotIn("invisible or combining", out)

    def test_tab_outside_a_fence_is_refused(self):
        """PARSE / J-3: a tab in prose or in a statement is refused where it stands (a renderer may read it as indentation);
        before the grammar it was allowed. The twin: a tab inside a fenced code block is code and passes."""
        for name, text in (("prose", rep(REQ, PROSE, "update\tthe dial")),
                           ("statement", stmt("The system shall\trender the needle at the reading angle."))):
            with self.subTest(place=name):
                self.bad(text, "PARSE", f"req.md:{self.lineno(text, chr(9))}", "tab: use spaces")
        self.ok(REQ + "\n```\n\tcode with a tab\n```\n")


class Letters(Lint):
    def test_look_alike_letter_in_a_statement(self):
        """PARSE / G-2: a Cyrillic `ѕ` (U+0455) inside `shall` hides it from every ASCII rule; it is its own PARSE line naming the id
        and the code point, so the statement cannot pass as a requirement that has no `shall`."""
        out = self.bad(stmt("The system ѕhall render the needle at the reading angle."), "PARSE", "R-GAUGE-001", "character U+0455 in the statement")
        self.assertEqual(len(self.finds(out, "PARSE", "R-GAUGE-001")), 1, out)

    def test_look_alike_letter_in_a_block_statement(self):
        """PARSE / G-2: the same in a block requirement's `- **Statement:**` line (not only a table cell)."""
        text = rep(REQ, "then the system shall mark the gauge invalid.", "then the system shаll mark the gauge invalid.")
        self.bad(text, "PARSE", "R-GAUGE-004", "character U+0430 in the statement")

    def test_accented_latin_letter_in_a_statement(self):
        """PARSE / G-2: any letter outside ASCII counts, not only look-alike scripts: Latin `é` (U+00E9) in a statement is a finding."""
        self.bad(stmt("The system shall render the needle at the r\u00e9ading angle."), "PARSE", "R-GAUGE-001", "character U+00E9 in the statement")

    def test_symbols_in_a_statement_are_allowed(self):
        """PARSE / G-2: the twins: `×`, `≥`, `—`, `°` and `→` are symbols, not letters; a statement holding all five passes with
        its five requirements still counted."""
        out = self.ok(stmt("The system shall render the needle at 45° × 2 → ≥ 1 — the reading angle."))
        self.assertEqual(self.counts(out)["req"], 5)

    def test_non_ascii_letters_outside_a_statement_are_not_findings(self):
        """PARSE / G-2, M-7: a letter outside ASCII in plain prose is no finding. In a user story's definition line and in a
        heading it was none either until M-7: now each is a finding on its line. (The negative control is checked since U-11:
        see test_non_ascii_letter_in_a_control.)"""
        self.ok(rep(REQ, "## User stories\n", "## User stories\n\nThe réading of each story.\n"))
        for old, new in (("I want the dial to follow the reading", "I want the dial to follow the réading"),
                         ("### R-GAUGE-004 Invalid marks", "### R-GAUGE-004 Invalid marks é"),
                         ("## Slice", "## Slicé")):
            with self.subTest(edit=new):
                text = rep(REQ, old, new)
                self.bad(text, "PARSE", f"req.md:{self.lineno(text, new)}", "character U+00E9 in the")


    def test_non_ascii_letter_in_a_control(self):
        """PARSE / K-12 (U-11): a look-alike letter in a negative control (`ТBD` with a Cyrillic Т) hides a placeholder from E1-9;
        a character outside the closed alphabet there is a finding naming the id, inside double quotes too (K-12 dropped the
        quote exemption of J-4). The twin: the same control in ASCII passes."""
        out = self.bad(rep(REQ, CTL1, "ТBD by the tester"), "PARSE", "R-GAUGE-001", "character U+0422 in the negative control")
        self.assertEqual(len(self.finds(out, "PARSE", "R-GAUGE-001")), 1, out)
        self.bad(rep(REQ, CTL1, "a mutant that fixes the angle at zéro"), "PARSE", "R-GAUGE-001", "U+00E9 in the negative control")
        self.bad(rep(REQ, CTL1, 'a mutant that prints "zéro" for zero'), "PARSE", "R-GAUGE-001", "U+00E9 in the negative control")
        self.ok(rep(REQ, CTL1, 'a mutant that prints "zero" for zero'))


class HtmlComment(Lint):
    def test_comment_on_a_heading_in_prose_and_around_a_row(self):
        """PARSE / G-3, J-3: `<!--` on a heading, in a prose line, on its own line and around a whole requirement row is refused with
        its file:line (since J-3 by the grammar's tag rule; around a row, by the end of the table above it); hidden text (a
        requirement withdrawn or reworded where the reader cannot see) is not allowed in a requirements file."""
        row = "| R-GAUGE-003 | While the pipeline is paused, the system shall hold the last reading. [US-1] | >= 1 | a mutant that clears the dial |"
        tag = "'<' before a letter, '/', '!' or '?' reads as a tag"
        cases = {"heading": (rep(REQ, "## Slice", "## Slice <!-- mapped -->"), tag),
                 "prose": (rep(REQ, "update the dial", "update the dial <!-- hidden -->"), tag),
                 "row": (rep(REQ, row, "<!-- " + row + " -->"), "a table ends with a blank line"),
                 "own line": (rep(REQ, "## Slice", "<!-- note -->\n\n## Slice"), tag)}
        for name, (text, msg) in cases.items():
            with self.subTest(place=name):
                self.bad(text, "PARSE", f"req.md:{self.lineno(text, '<!--')}", msg)

    def test_other_markup_is_not_a_comment(self):
        """PARSE / J-3: a tag (`<br>`) is refused like a comment (before the grammar it passed); the twins: a comparison in prose
        and the same tag inside a code span pass."""
        text = rep(REQ, "update the dial", "update the dial<br>now")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '<br>')}", "reads as a tag, a comment or a link")
        self.ok(rep(REQ, "so that I do not trust it", "so that I do not trust it (a <= b)"))
        self.ok(rep(REQ, "so that I do not trust it", "so that I do not trust it, not even `<br>`"))


if __name__ == "__main__":
    unittest.main()
