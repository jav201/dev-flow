"""req_lint closed word lists: the second-condition words of E1-2 (G-6) and the placeholder starts of the E1-9 negative control (G-7). The
lists are closed, so each member has its own known-bad case; the limits the contract names (`until`, `once`, ...) are known-good by ruling."""
import unittest

from lintbase import CTL4, REQ, S1, Lint, rep

LISTED = ("when", "while", "if", "unless", "whenever", "provided", "as long as", "so long as", "in case")


def stmt(new):
    return rep(REQ, S1, new)


def ctl(v):
    return rep(REQ, CTL4, f"- **Negative control:** {v}")


class SecondWords(Lint):
    def test_each_listed_word_after_the_first_is_a_second_condition(self):
        """E1-2 / G-6: every member of the closed list (`whenever`, `provided`, `as long as`, `so long as`, `in case` joined the four
        of F-R1) in the response gives `FAIL E1-2 <id>` naming that word; a list that lost one member lets its wording through."""
        for word in LISTED:
            with self.subTest(word=word):
                self.bad(stmt(f"The system shall render the needle {word} the angle is set."), "E1-2", "R-GAUGE-001", f"a second condition ('{word}')")

    def test_phrases_are_read_across_spacing_and_case(self):
        """E1-2 / G-6: `AS  LONG  AS` and `In Case` are the listed phrases; the message names the phrase in lower case, single-spaced."""
        self.bad(stmt("The system shall render the needle AS  LONG  AS the angle is set."), "E1-2", "R-GAUGE-001", "a second condition ('as long as')")
        self.bad(stmt("The system shall render the needle In Case the angle is set."), "E1-2", "R-GAUGE-001", "a second condition ('in case')")

    def test_listed_word_inside_a_when_clause_is_still_second(self):
        """E1-2 / G-6: the new words also count after a leading `When ...,` (one form per requirement): `When armed, the system shall
        render the needle provided it is set` has two conditions."""
        self.bad(stmt("When armed, the system shall render the needle provided the angle is set."), "E1-2", "R-GAUGE-001", "a second condition ('provided')")

    def test_wordings_outside_the_list_pass_by_ruling(self):
        """E1-2 / G-6 (LIMIT): `until`, `once`, `after`, `before` and `every time` are not judged by the script (a reviewer reads them);
        the contract names them as passing, so a test that failed them would contradict the ruling."""
        for word in ("until", "once", "after", "before", "every time"):
            with self.subTest(word=word):
                self.ok(stmt(f"The system shall render the needle {word} the angle is set."))

    def test_words_that_merely_contain_a_listed_word_pass(self):
        """E1-2 / G-6: whole words only: `verified` holds `if`, `meanwhile` holds `while`, `incase` is one token, `whenever` needs its own
        spelling; none of them is a second condition."""
        for word in ("verified", "meanwhile", "incase", "ifs", "unlessons", "providedly"):
            with self.subTest(word=word):
                self.ok(stmt(f"The system shall render the {word} needle at the reading angle."))

    def test_listed_word_as_the_first_word_is_not_second(self):
        """E1-2 / F-R1: the twin: `If a reading fails, then the system shall ...` starts with a listed word and passes (the five forms)."""
        self.ok(stmt("If a reading fails, then the system shall render the needle."))


class ControlPlaceholders(Lint):
    def test_new_placeholder_starts_fail(self):
        """E1-9 / G-7: `To be determined.`, `to be defined later` and `(fill in later)` start with the added phrases `to be` and `fill in`
        (symbols and case are stripped first); each is a placeholder though it holds 3 words. (`<fill in later>` is a tag the
        grammar refuses first: test_tag_placeholder_is_refused.)"""
        for v in ("To be determined.", "to be defined later", "(fill in later)", "TO  BE decided", "Fill   in later"):
            with self.subTest(value=v):
                self.bad(ctl(v), "E1-9", "R-GAUGE-004", "negative control is a placeholder")

    def test_tag_placeholder_is_refused(self):
        """PARSE / J-3: `<fill in later>` reads as a tag a renderer hides, so the reader sees an empty control; it is refused where
        it stands. Before the grammar it reached E1-9 as a placeholder."""
        text = ctl("<fill in later>")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '<fill')}", "reads as a tag, a comment or a link")

    def test_each_word_needs_a_letter(self):
        """E1-9 / G-7: `1 2 3` and `a 1 2` hold three words but fewer than three that carry a letter; both fail, the sentence with
        three real words passes."""
        for v in ("1 2 3", "a 1 2", "x 1 2 3"):
            with self.subTest(value=v):
                self.bad(ctl(v), "E1-9", "R-GAUGE-004", "fewer than 3 words that carry a letter")
        self.ok(ctl("a mutant that skips the list"))

    def test_text_that_only_starts_like_a_placeholder_passes(self):
        """E1-9 / G-7: `tobermory valves stay open` starts with `to` but not the phrase `to be`; `to bear a load` and `fill inside the box`
        break the phrase on the next letter. A start test that ignored word edges would block real controls."""
        for v in ("tobermory valves stay open", "to bear a heavy load", "fill inside the box", "a mutant that skips the list",
                  "a mutant that drops what has to be shown", "a mutant that keeps none of them"):
            with self.subTest(value=v):
                self.ok(ctl(v))


if __name__ == "__main__":
    unittest.main()
