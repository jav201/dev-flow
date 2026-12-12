"""req_lint: the rulings K-8 to K-13 (tester T1) and the limit F12. Each known-bad file is the toy plus ONE asserted edit, its
finding asserted by rule, place and message; each has a known-good neighbour."""
import unittest

from lintbase import CTL1, REQ, S1, Lint, rep

H4 = "### R-GAUGE-004 Invalid marks"
W6 = "- **R-GAUGE-006 — Withdrawn** (merged into R-GAUGE-001)."
US2 = "**US-2.** As an operator, I want a bad reading marked, so that I do not trust it."
SLICE_ROW = "| hold_reading | gaugekit/pipeline.py | R-GAUGE-003 |"
LISTED = "— … • × → ← ↑ ↓ ≥ ≤ ≠ ≈ ± ° § ⚠ ✓ ✗ ✔ ✖ ▪ ●"
STRANGE = {"Cyrillic e": "е", "fullwidth parenthesis": "（", "low comma": "‚", "one-dot leader": "․",
           "hyphen": "‐", "en dash": "–", "minus sign": "−", "no-break space": " ", "fraction slash": "⁄",
           "tilde": "~"}


class LeadingId(Lint):
    def test_k8_id_that_leads_a_line_must_define(self):
        """PARSE / K-8 (F1): an id behind bold in a heading, behind a code span, behind a numbered or `+` marker, or in single
        emphasis leads the line but defines nothing for either tool: refused on its line."""
        cases = {"bold in a heading": (H4, "### **R-GAUGE-004** Invalid marks", "R-GAUGE-004"),
                 "code in a heading": (H4, "### `R-GAUGE-004` Invalid marks", "R-GAUGE-004"),
                 "numbered item": (W6, "1. **R-GAUGE-006 — Withdrawn** (merged into R-GAUGE-001).", "R-GAUGE-006"),
                 "plus item": (W6, "+ **R-GAUGE-006 — Withdrawn** (merged into R-GAUGE-001).", "R-GAUGE-006"),
                 "single emphasis": (US2, US2.replace("**US-2.**", "*US-2.*"), "US-2"),
                 "underscores": (US2, US2.replace("**US-2.**", "__US-2.__"), "US-2")}
        for name, (old, new, rid) in cases.items():
            with self.subTest(form=name):
                text = rep(REQ, old, new)
                self.bad(text, "PARSE", f"req.md:{self.lineno(text, new)}", f"{rid} leads the line in a form that defines nothing")

    def test_k8_neighbours(self):
        """K-8: the defining forms pass (the toy), and an id that does not lead the line, or leads it without emphasis, is text."""
        self.ok(REQ)
        self.ok(rep(REQ, "## User stories\n", "## User stories\n\n*Note:* R-GAUGE-001 is read first.\n\nR-GAUGE-002 follows it.\n"))


class IdEnd(Lint):
    def test_k9_id_ends_cleanly(self):
        """PARSE / K-9 (F5): what follows the id on a definition line is a space, the end, `|`, a closing bold, or `.:,;)` then
        one of those; `_`, `*`, a backtick or a letter-led bold make the reader see a longer id than both tools read."""
        cases = {"underscore": (H4, "### R-GAUGE-004_b Invalid marks", "R-GAUGE-004", "_"),
                 "star in a row": ("| R-GAUGE-001 |", "| R-GAUGE-001* |", "R-GAUGE-001", "*"),
                 "bold opens": (US2, US2.replace("**US-2.**", "**US-2**x."), "US-2", "*"),
                 "no space after the dot": (US2, US2.replace("**US-2.** As", "**US-2.**As"), "US-2", "."),
                 "cut by emphasis": (H4, "### R-GAUGE-00*4* Invalid marks", "R-GAUGE-00", "*")}
        for name, (old, new, rid, c) in cases.items():
            with self.subTest(form=name):
                text = rep(REQ, old, new)
                self.bad(text, "PARSE", f"req.md:{self.lineno(text, new)}", f"{rid} is followed by '{c}': an id ends at a space")

    def test_k9_neighbours(self):
        """K-9: a colon, a comma or a closing bold after the id pass."""
        for old, new in ((H4, "### R-GAUGE-004: Invalid marks"), (US2, US2.replace("**US-2.**", "**US-2**,")),
                         (US2, US2.replace("**US-2.**", "**US-2:**"))):
            with self.subTest(new=new):
                self.ok(rep(REQ, old, new))


class Paragraph(Lint):
    def test_k10_bold_lead_definition_starts_a_paragraph(self):
        """PARSE / K-10 (F10): a bold-lead definition directly under text joins that paragraph for the reader: refused on its
        line; under a refused `--` too."""
        text = rep(REQ, US2, "Stories:\n" + US2)
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, US2)}", "US-2 is defined in the middle of a paragraph: put a blank line above it")
        text = rep(REQ, "\n" + H4, "\n--\n**R-GAUGE-004** Invalid marks")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '**R-GAUGE-004**')}", "R-GAUGE-004 is defined in the middle of a paragraph")

    def test_k10_neighbours(self):
        """K-10: after a blank line (the toy) or a rule it is a paragraph of its own; a list item may follow text."""
        self.ok(rep(REQ, "\n" + H4, "\n***\n**R-GAUGE-004** Invalid marks"))
        self.ok(rep(REQ, W6, "## Merged\n\nInto R-GAUGE-001:\n" + W6))


class StoryBracket(Lint):
    def test_k11_bracket_holds_only_story_ids(self):
        """PARSE / K-11 (F4): a final bracket with a US- id and anything else is refused (it hid a test id, a condition or a
        second `shall`)."""
        for tail in ("[US-1, see TC-5]", "[US-1 unless paused]", "[US-1;US-2]", "[, US-1]", "[US-1, R-GAUGE-002]"):
            with self.subTest(tail=tail):
                text = rep(REQ, S1 + " [US-1]", S1 + " " + tail)
                self.bad(text, "PARSE", "R-GAUGE-001", "the bracket at the end of the statement holds more than US- ids")

    def test_k11_neighbours(self):
        """K-11: US- ids separated by commas and spaces are the story bracket; the statement is read without it."""
        for tail in ("[US-1, US-2]", "[US-1 US-2]", "[US-1 , US-2]"):
            with self.subTest(tail=tail):
                self.ok(rep(REQ, S1 + " [US-1]", S1 + " " + tail))


class Alphabet(Lint):
    def place(self, c, where, wrap):
        """The toy with c in a statement, a negative control or a slice cell, bare, in double quotes or in a code span."""
        word = {"bare": f"pipe{c}line", "quotes": f'"pipe{c}line"', "code": f"`pipe{c}line`"}[wrap]
        if where == "statement":
            return rep(REQ, S1, S1.replace("the reading angle", f"the {word} angle")), "R-GAUGE-001"
        if where == "negative control":
            return rep(REQ, CTL1, CTL1.replace("at zero", f"at {word}")), "R-GAUGE-001"
        text = rep(REQ, SLICE_ROW, SLICE_ROW.replace("gaugekit/pipeline.py", f"gaugekit/{word}.py"))
        return text, f"req.md:{self.lineno(text, 'hold_reading')}"

    def test_k12_each_strange_character_fails_in_each_place(self):
        """PARSE / K-12 (F7, F8, F9): a Cyrillic letter, a fullwidth parenthesis, a low comma, a one-dot leader, a hyphen, an en
        dash, a minus sign, a no-break space, a fraction slash and a tilde each fail in a statement, a negative control and a
        slice cell, bare, inside double quotes and inside a code span (no exemption). Since M-5 a tilde outside a code span
        is refused by the grammar on its line (the line is then not read); inside a code span it is the K-12 finding."""
        for name, c in STRANGE.items():
            for where in ("statement", "negative control", "slice row"):
                for wrap in ("bare", "quotes", "code"):
                    with self.subTest(char=name, place=where, wrap=wrap):
                        text, at = self.place(c, where, wrap)
                        msg = f"character U+{ord(c):04X} in the {where}: write it in ASCII"
                        if c == "~" and wrap == "code":
                            msg = f"character '~' (U+007E) in the {where}: remove it"
                        elif c == "~":
                            at, msg = f"req.md:{self.lineno(text, 'pipe~line')}", "a tilde outside a code span"
                        self.bad(text, "PARSE", at, msg)

    def test_k12_every_listed_character_passes_in_each_place(self):
        """K-12: every character of the closed list passes in a statement, a negative control and a slice cell."""
        for where in ("statement", "negative control", "slice row"):
            with self.subTest(place=where):
                self.ok(self.place(" " + LISTED + " ", where, "bare")[0])

    def test_k12_withdrawn_requirement_is_not_scanned(self):
        """K-12: a withdrawn requirement is not linted: strange characters in its statement and control are no finding. A tilde
        there was one of them until M-5: now the grammar refuses it on the row, withdrawn or not."""
        old = "| R-GAUGE-002 | When a reading arrives, the system shall update the dial. [US-1] | >= 1 | a mutant that skips the update |"
        text = rep(REQ, old, old.replace("reading arrives", "rеading arrives").replace("skips the", "skips the"))
        self.bad(text, "PARSE", "R-GAUGE-002", "character U+0435 in the statement")
        self.ok(rep(text, "| R-GAUGE-002 |", "| R-GAUGE-002 — Withdrawn |"))
        text = rep(rep(text, "| R-GAUGE-002 |", "| R-GAUGE-002 — Withdrawn |"), "ading arrives", "ading~arrives")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'ading~arrives')}", "a tilde outside a code span")


class Messages(Lint):
    def test_k13_text_in_a_block_names_the_field_form(self):
        """PARSE / K-13: the finding for text in a block shows what a field looks like."""
        text = rep(REQ, W6, W6 + "\n  and its gauge.")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'and its gauge')}",
                 "text in R-GAUGE-006 that is no field (a field is '- **Label:** value')")


class Limits(Lint):
    def test_f12_text_beside_the_id_is_not_linted(self):
        """LIMIT (F12, contract K): text beside the id in an id cell or a heading title is not linted, so `| R-GAUGE-001 unless
        paused |` passes though a reader sees a condition; only `shall` there is a finding. This test pins the limit: if it
        starts failing, the limit was closed and SPEC's limit list must change with it."""
        self.ok(rep(REQ, "| R-GAUGE-001 |", "| R-GAUGE-001 unless paused |"))
        self.ok(rep(REQ, H4, H4 + " unless paused"))
        text = rep(REQ, H4, H4 + " it shall")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'it shall')}", "'shall' outside the statement")


if __name__ == "__main__":
    unittest.main()
