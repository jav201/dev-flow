"""valid_check.py, rulings N-1 … N-3 (record side, independent tester T2, second pass): headings that are not section headings, the
number of a title, and the case of `evidence/`. Each record is committed into the toy; each exits 1 with the gap asserted and fails
stage E5 on E5-valid through the runner. Known-good neighbours: a title and the five sections, numbered titles, a bold line where a
sub-heading stood."""
import unittest

from test_valid_findings import RecordBase, rec

OTHER = "a heading that is neither the record's title nor one of its five sections"
TITLE = "# Validation, increment 1\n\n"


class EnumeratedSectionTitle(RecordBase, unittest.TestCase):
    def test_n1_a_numbered_title_other_than_1_dot_is_not_the_section(self):
        """N-1 (T2 N1): `## 1.1 Verdict`, `## 1 Verdict`, `## A. Verdict`, `## (1) Verdict`, `## I. Verdict`, `## II. Verdict` and
        `## Step 1: Verdict` render as a numbered Verdict heading with FAIL under it beside `## Verdict` / PASS; the check reads them as
        other headings and refuses each, on its line (the record is the minimal five sections plus the extra heading at the end)."""
        for title in ("1.1 Verdict", "1 Verdict", "A. Verdict", "(1) Verdict", "I. Verdict", "II. Verdict", "Step 1: Verdict"):
            with self.subTest(title=title):
                self.setUp()
                self.fails(rec() + f"\n## {title}\n\nFAIL\n", "04-validation.md:12:", OTHER)

    def test_n1_a_heading_that_names_a_verdict_is_an_other_heading(self):
        """N-1 (T2 N2): `## Final verdict` / FAIL, `## Review verdict` / BLOCKED (singular) and `## The verdict` / FAIL are not section
        titles (they do not start with a section name), so they are the gap of N-1; no word list is needed."""
        for title, word in (("Final verdict", "FAIL"), ("Review verdict", "BLOCKED"), ("The verdict", "FAIL")):
            with self.subTest(title=title):
                self.setUp()
                self.fails(rec() + f"\n## {title}\n\n{word}\n", "04-validation.md:12:", OTHER)

    def test_n1_a_second_heading_before_the_first_section_is_refused(self):
        """N-1: one title heading only; a second heading ahead of the sections is an other heading. The twin is the one title
        heading (and a record with no title at all), which pass."""
        self.fails("# Validation\n\n# Again\n\n" + rec(), "04-validation.md:3:", OTHER)
        self.setUp()
        self.passes("# Validation\n\n" + rec())
        self.setUp()
        self.passes(rec())

    def test_n1_one_gap_per_heading(self):
        """N-1: a heading gets ONE gap: markup in a non-section heading is the alphabet gap only (not also N-1), and a section title
        with more than its name is the exact-title gap only."""
        self.fails(rec() + "\n## *Notes*\n\nx\n", "04-validation.md:12:", "markup or a character outside ASCII")
        out = self.valid()[1]
        self.assertEqual(sum(1 for x in out.splitlines() if x.startswith("VALID  ") and ":12:" in x), 1, out)
        self.setUp()
        self.fails(rec(Verdict="## Verdict: PASS\nPASS\n"), "04-validation.md:1:", "holds more than its name")
        out = self.valid()[1]
        self.assertEqual(sum(1 for x in out.splitlines() if x.startswith("VALID  ") and ":1:" in x), 1, out)

    def test_n4_known_good_neighbours(self):
        """N-4: numbered section titles `## 1. Verdict` … `## 5) Not run` pass, and so does a bold line where a sub-heading stood."""
        numbered = "".join(f"## {n}{sep} {name}\n{body}" for n, sep, name, body in (
            (1, ".", "Verdict", "PASS\n"), (2, ")", "Runs", "`evidence/green.txt`\n"), (3, ".", "Mutant score", "5/5\n"),
            (4, ")", "Review verdicts", "PASS\n"), (5, ")", "Not run", "None\n")))
        self.passes(numbered)
        self.setUp()
        self.passes(rec(Runs="## Runs\n`evidence/green.txt`\n\n**Notes**\n\nThe dial run was repeated.\n"))


class NumberInsideTheTitle(RecordBase, unittest.TestCase):
    def test_n2_a_number_inside_the_title_is_not_dropped(self):
        """N-2 (T2 N3): the `1.` / `1)` number is dropped only at the very start of the title and only before a space. `## Ver1.dict`
        is not the Verdict section (so the sections lack it), `## Mutant score 0.` holds more than its name, and `## 1.Verdict` (no
        space) is not a numbered Verdict."""
        self.fails(rec().replace("## Verdict\n", "## Ver1.dict\n", 1), "section Verdict is missing")
        self.setUp()
        self.fails(rec().replace("## Mutant score\n", "## Mutant score 0.\n", 1), "04-validation.md:5:", "holds more than its name")
        self.setUp()
        self.fails(rec().replace("## Verdict\n", "## 1.Verdict\n", 1), "section Verdict is missing")


class EvidenceCase(RecordBase, unittest.TestCase):
    def test_n3_evidence_in_any_letter_case_is_a_citation(self):
        """N-3: a span that holds `Evidence/` or `EVIDENCE/` is a citation (the reader sees code); it is checked against the commit,
        where paths compare exactly, so an uncommitted one is `not committed`. The inside-a-fence form is the fenced-block gap in any case."""
        for path in ("Evidence/missing.txt", "EVIDENCE/missing.txt"):
            with self.subTest(path=path):
                self.setUp()
                self.fails(rec(Runs=f"## Runs\n`evidence/green.txt` `{path}`\n"), f"cites {path}", "which is not committed")
        self.setUp()
        self.fails(rec(Runs="## Runs\n`evidence/green.txt`\n```\nEvidence/missing.txt\n```\n"), "04-validation.md:6:",
                   "an evidence path inside a fenced block is not checked")

    def test_n3_runs_needs_a_citation_in_its_own_body_in_any_case(self):
        """N-3, twin: a Runs body whose only citation is `Evidence/green.txt` counts as citing (and then fails the commit test only),
        so the fault is `not committed`, never `cites no evidence path`."""
        self.fails(rec(Runs="## Runs\n`Evidence/green.txt`\n"), "cites Evidence/green.txt", "which is not committed")
        out = self.valid()[1]
        self.assertNotIn("cites no evidence path", out)


if __name__ == "__main__":
    unittest.main()
