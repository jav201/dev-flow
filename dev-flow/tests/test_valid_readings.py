"""valid_check.py, rulings O-1 (V-4) and O-6 (the record's title): the judged line is read in both readings of md_lines (markup removed,
markup turned into spaces); the title holds no section name. Each record is committed into the toy; each known-bad exits 1 with the gap
asserted and fails stage E5 on E5-valid through the runner. Known-good twins follow each."""
import unittest

from test_valid_findings import RecordBase, rec

TITLE_GAP = "the record's title holds a section name: a section heading is exactly its name"


class JudgedLine(RecordBase, unittest.TestCase):
    def test_o1_markup_inside_a_placeholder_is_still_a_placeholder(self):
        """O-1 (V-4): `TB*D*`, `to *be* decided`, `To **be** decided after the demo.` and ``T`ODO`` are TBD, `to be` and TODO to the reader
        (the placeholder is read in either reading); each is a placeholder under Not run. Twins: a real answer with a code span in it."""
        for text in ("TB*D*", "to *be* decided", "To **be** decided after the demo.", "T`ODO`"):
            with self.subTest(text=text):
                self.setUp()
                self.fails(rec(Notrun=f"## Not run\n{text}\n"), "section Not run", "starts with a placeholder")
        for text in ("None; `<br>` was not rendered.", "The `dial` panel was not exercised.", "**None.**"):
            with self.subTest(good=text):
                self.setUp()
                self.passes(rec(Notrun=f"## Not run\n{text}\n"))

    def test_o1_a_verdict_word_must_hold_in_both_readings(self):
        """O-1 (V-4): `PASS*2*`, `PASS*ED*`, ``PASS`ED`` and `PASS*IVE: FAIL*` read PASS in one reading only, so under Verdict none is a
        verdict; the same two forms under Review verdicts. Twins: `**PASS**`, `PASS, no open finding.`."""
        for text in ("PASS*2*", "PASS*ED*", "PASS`ED`", "PASS*IVE: FAIL*"):
            with self.subTest(section="Verdict", text=text):
                self.setUp()
                self.fails(rec(Verdict=f"## Verdict\n{text}\n"), "section Verdict", "does not start with PASS or FAIL")
        for text in ("PASS*ED*", "PASS*2*"):
            with self.subTest(section="Review verdicts", text=text):
                self.setUp()
                self.fails(rec(Review=f"## Review verdicts\n{text}\n"), "section Review verdicts", "does not start with PASS, BLOCKED or FAIL")
        for text in ("**PASS**", "PASS, no open finding."):
            with self.subTest(good=text):
                self.setUp()
                self.passes(rec(Verdict=f"## Verdict\n{text}\n", Review=f"## Review verdicts\n{text}\n"))

    def test_o1_a_fail_read_in_either_reading_is_still_fail(self):
        """O-1: `**FAIL**` and `_FAIL_` read FAIL in both readings: `holds FAIL`; `**BLOCKED**` under Review verdicts is an open verdict."""
        for text in ("**FAIL**", "_FAIL_"):
            with self.subTest(text=text):
                self.setUp()
                self.fails(rec(Verdict=f"## Verdict\n{text}\n"), "section Verdict", "holds FAIL")
        self.setUp()
        self.fails(rec(Review="## Review verdicts\n**BLOCKED**\n"), "section Review verdicts", "holds an open verdict")

    def test_o1_a_score_must_hold_in_both_readings(self):
        """O-1 (V-4): a ratio broken by markup (`5*/5*`, `5/*5*`) is not a score in one reading, so it is refused; the twin `5/5 killed.` and
        the bold `**5/5** killed` pass."""
        for text in ("5*/5*", "6/*5*"):
            with self.subTest(text=text):
                self.setUp()
                self.fails(rec(Mutant=f"## Mutant score\n{text}\n"), "section Mutant score", "N/M")
        for text in ("5/5 killed.", "**5/5** killed"):
            with self.subTest(good=text):
                self.setUp()
                self.passes(rec(Mutant=f"## Mutant score\n{text}\n"))


class TitleName(RecordBase, unittest.TestCase):
    def test_o6_a_title_that_holds_a_section_name_is_refused(self):
        """O-6 (observation): a FIRST heading that holds a section name as whole words stands where a title stands, and its text was not
        judged: `## Final verdict` / FAIL, `## 1.1 Verdict`, `## Review verdict` / BLOCKED, `## 1.Verdict` each hid a verdict above the real
        sections. Each is the gap, on line 1. Words are matched whole and in any case (`Not Run`, `VERDICTS`)."""
        for title, word in (("Final verdict", "FAIL"), ("1.1 Verdict", "FAIL"), ("Review verdict", "BLOCKED"), ("1.Verdict", "FAIL"),
                            ("Log of Not Run items", "TBD"), ("All VERDICTS", "FAIL"), ("Dial runs", "x")):
            with self.subTest(title=title):
                self.setUp()
                self.fails(f"## {title}\n{word}\n\n" + rec(), "04-validation.md:1:", TITLE_GAP)

    def test_o6_known_good_titles(self):
        """O-6 twins: the toy's own title, a title holding `reruns` (not the whole word `runs`), and a record with no title pass."""
        self.passes("# Validation, increment 1\n\n" + rec())
        self.setUp()
        self.passes("# Reruns of the dial kit\n\n" + rec())
        self.setUp()
        self.passes(rec())


if __name__ == "__main__":
    unittest.main()
