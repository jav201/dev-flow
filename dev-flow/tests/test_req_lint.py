"""req_lint: the statement rules REC-1, E1-1, E1-2, E1-3, E1-6, the output contract, withdrawn requirements and usage.
Each known-bad file is the toy's requirements file with one asserted edit; the toy itself is the known-good twin."""
import json
import os
import subprocess
import sys
import unittest

from lintbase import CTL1, LINT, REQ, S1, ST4, Lint, rep


def stmt(new):
    return rep(REQ, S1, new)


class Good(Lint):
    def test_toy_passes_with_exact_counts(self):
        """Output contract: the toy exits 0, COUNTS is the line before the last with exactly its five keys, the summary ends PASS."""
        code, out = self.run_lint(REQ)
        self.assertEqual(code, 0, out)
        counts = self.counts(out)
        self.assertEqual(counts, {"us": 2, "req": 5, "ears": 5, "slice": 3, "warnings": 0})
        self.assertEqual(list(counts), ["us", "req", "ears", "slice", "warnings"])
        self.assertTrue(out.splitlines()[-1].endswith("· PASS"))
        self.assertIn("(1 withdrawn)", out.splitlines()[-1])

    def test_five_forms_pass_in_any_case(self):
        """E1-2 / none: each EARS form passes, also in other case; a lint that only knew lower case would block real files."""
        forms = ["The system shall render the needle.", "THE SYSTEM SHALL render the needle.",
                 "When a reading arrives, the system shall render the needle.", "WHEN a reading arrives, THE SYSTEM SHALL render the needle.",
                 "While paused, the system shall render the needle.", "While the pipeline runs, The System Shall render the needle.",
                 "If a reading fails, then the system shall render the needle.", "IF a reading fails, THEN the system shall render the needle.",
                 "Where a label exists, the system shall render the needle.", "WHERE a label exists, the system shall render the needle."]
        for f in forms:
            with self.subTest(form=f):
                self.ok(stmt(f))

    def test_known_good_names(self):
        """E1-6 / none: the plural `file(s)` and non-source file names are not identifiers or source files."""
        base = rep(REQ, ST4, "- **Statement:** If a file exceeds 1048576 bytes, then the system shall mark the gauge invalid.")
        for f in ("The system shall list the file(s) it read.", "The system shall write report.html.", "The system shall write totals.csv."):
            with self.subTest(statement=f):
                self.ok(rep(base, S1, f))


class EarsCount(Lint):
    def test_ears_count_excludes_only_e11_e12_findings(self):
        """Output contract / F3, F-R1: `ears` drops a requirement with an E1-1 or E1-2 finding (`only when` carries both E1-3 and,
        since F-R1, E1-2) and keeps one that has only another finding (an E1-6 call form)."""
        out = self.bad(stmt("The system must render the needle."), "E1-1", "R-GAUGE-001")
        self.assertEqual((self.counts(out)["req"], self.counts(out)["ears"]), (5, 4))
        out = self.bad(stmt("The system shall render the needle only when armed."), "E1-3", "R-GAUGE-001")
        self.assertTrue(self.finds(out, "E1-2", "R-GAUGE-001", "'when'"), out)
        self.assertEqual(self.counts(out)["ears"], 4)
        out = self.bad(stmt("The system shall call render(angle) for the needle."), "E1-6", "R-GAUGE-001")
        self.assertEqual(self.counts(out)["ears"], 5)


class Story(Lint):
    def test_requirement_without_story(self):
        """REC-1 / F21: a requirement that names no US- id has no reason to exist and passed unnoticed."""
        self.bad(rep(REQ, " [US-1] | >= 1 | " + CTL1, " | >= 1 | " + CTL1), "REC-1", "R-GAUGE-001", "names no US-")

    def test_undefined_story(self):
        """REC-1 / F21: a requirement naming a story the file does not define."""
        self.bad(rep(REQ, "[US-1] | >= 1 | " + CTL1, "[US-9] | >= 1 | " + CTL1), "REC-1", "R-GAUGE-001", "US-9")

    def test_no_story_at_all(self):
        """REC-1 / F21: a file with no story definition is a finding on the file, not a silent pass."""
        text = "\n".join(x for x in REQ.split("\n") if not x.startswith("**US-"))
        self.assertNotEqual(text, REQ)
        self.bad(text, "REC-1", "req.md:1", "no user story")


class Shall(Lint):
    def test_no_statement(self):
        """E1-1 / F3: a block requirement with no statement field."""
        self.bad(rep(REQ, "- **Statement:** If a reading is out of range, then the system shall mark the gauge invalid.\n", ""),
                 "E1-1", "R-GAUGE-004", "no statement")

    def test_two_shall(self):
        """E1-1 / F3: two `shall` are two requirements in one."""
        self.bad(stmt("The system shall render the needle and the system shall hold it."), "E1-1", "R-GAUGE-001", "2 'shall'")

    def test_zero_shall(self):
        """E1-1 / F3: a statement with no `shall` is not a requirement."""
        self.bad(stmt("The system must render the needle."), "E1-1", "R-GAUGE-001", "0 'shall'")

    def test_wrong_subject(self):
        """E1-1 / F3: `shall` must follow 'the system', not another subject."""
        self.bad(stmt("The gauge shall render the needle."), "E1-1", "R-GAUGE-001", "not directly preceded")


class Response(Lint):
    def test_no_response_after_shall(self):
        """E1-1 / H-3 (none): `shall` followed by no word with a letter (nothing, a space, a number) states no response; it passed
        because only the count of `shall` and the subject were tested. Also leaves `ears` one lower."""
        for text in ("The system shall.", "When a widget is added, the system shall .", "While paused, the system shall 42."):
            with self.subTest(statement=text):
                out = self.bad(stmt(text), "E1-1", "R-GAUGE-001", "no response after 'shall'")
                self.assertEqual(self.counts(out)["ears"], 4)

    def test_a_short_response_passes(self):
        """E1-1 / H-3 (none): the twins: a one-word response, a one-letter word, a response with a number after a word and one with letters from the whole alphabet pass."""
        for text in ("When pressed, the system shall beep.", "The system shall a.", "While paused, the system shall hold 42 readings.",
                     "The system shall stop."):
            with self.subTest(statement=text):
                self.ok(stmt(text))


class Forms(Lint):
    def test_after_is_not_a_form(self):
        """E1-2 / none: `After` is not one of the five forms."""
        self.bad(stmt("After a reading arrives, the system shall render the needle."), "E1-2", "R-GAUGE-001", "none of the five")

    def test_if_without_then(self):
        """E1-2 / none: the unwanted form needs `then`."""
        self.bad(stmt("If a reading fails, the system shall render the needle."), "E1-2", "R-GAUGE-001", "none of the five")

    def test_combination(self):
        """E1-2 / F-R1: two forms in one sentence (`when` after the leading `While`) are a second condition."""
        self.bad(stmt("While paused, when a reading arrives, the system shall render the needle."), "E1-2", "R-GAUGE-001",
                 "a second condition ('when')")

    def test_only_when(self):
        """E1-3 / none: `only when` hides a second requirement."""
        self.bad(stmt("The system shall render the needle only when armed."), "E1-3", "R-GAUGE-001", "only when")


class Names(Lint):
    def test_identifiers_in_statement(self):
        """E1-6 / none: a call form, a source file, a test name and a TC id each make the statement name an implementation detail."""
        cases = {"call form": "The system shall call render(angle) for the needle.", "source file name": "The system shall draw the needle from gauge.py.",
                 "test name": "The system shall pass test_gauge for the needle.", "test id": "The system shall render the needle as TC-5 states."}
        for kind, text in cases.items():
            with self.subTest(kind=kind):
                self.bad(stmt(text), "E1-6", "R-GAUGE-001", kind)


class Withdrawn(Lint):
    def test_withdrawn_not_linted_and_counted(self):
        """Withdrawn / H-2 (none): a requirement marked in the one valid position (`### R-GAUGE-005 — Withdrawn`, the mark directly
        after the id) with a broken statement is not linted and counts as withdrawn; a lint that read the mark anywhere else, or
        linted the withdrawn block, would fail this twin or the next test."""
        text = rep(REQ, "### R-GAUGE-005 Labels", "### R-GAUGE-005 — Withdrawn")
        text = rep(text, "- **Statement:** Where a widget has a label, the system shall show the label.", "- **Statement:** The gauge must label.")
        code, out = self.run_lint(text)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.counts(out)["req"], 4)
        self.assertIn("4 active requirements (2 withdrawn)", out)

    def test_mark_after_a_title_is_read_differently(self):
        """Withdrawn / H-2, G-1 (F21): the same mark AFTER a title (`### R-GAUGE-005 Labels — Withdrawn`) does not withdraw it for the
        lint while trace_check.py still reads it as withdrawn; the disagreement is the finding, and the requirement is linted as
        active (its broken statement is also reported). Without it a word in a title would silently drop a requirement from the lint."""
        text = rep(REQ, "### R-GAUGE-005 Labels", "### R-GAUGE-005 Labels — Withdrawn")
        text = rep(text, "- **Statement:** Where a widget has a label, the system shall show the label.", "- **Statement:** The gauge must label.")
        out = self.bad(text, "PARSE", "R-GAUGE-005", "read differently by trace_check.py (withdrawn, by trace_check.py only)")
        self.assertTrue(self.finds(out, "E1-1", "R-GAUGE-005", "0 'shall'"), out)
        self.assertEqual(self.counts(out)["req"], 5)


class Usage(Lint):
    def test_missing_file(self):
        """Usage: an unreadable file exits 2 with no COUNTS (a file never read must not look like a pass)."""
        p = subprocess.run([sys.executable, "-I", LINT, "absent.md"], cwd=self.dir, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 2)
        self.assertNotIn("COUNTS", p.stdout)

    def test_two_files(self):
        """Usage: exactly one file; a second is refused, not ignored."""
        self.run_lint(REQ)
        p = subprocess.run([sys.executable, "-I", LINT, "req.md", "req.md"], cwd=self.dir, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 2)
        self.assertNotIn("COUNTS", p.stdout)


if __name__ == "__main__":
    unittest.main()
