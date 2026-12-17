"""Batch tan commit 1, direct unit tests of the new dev-flow/scripts/hostile.py module (R-TAN-009, R-TAN-011, R-TAN-012).

Because hostile.py does not exist on base v0.4.0, this module is skipped during RED-on-base runs (tester card item 5).
"""
import os
import sys
import tempfile
import unittest

import test_word_rules
import toy
from tan_fixtures import BADGE_ONE, BADGE_TWO, P4_R322588, P4_R783718, P4_RCDB177, SCRIPTS, lineno

sys.path.insert(0, SCRIPTS)
import hostile  # noqa: E402
import md_lines  # noqa: E402
import req_parse  # noqa: E402

CAP = 1048576


class HostileApiTests(unittest.TestCase):
    """Direct tests of pinned hostile.py functions: valid_hostile_waiver, lint_hostile, record_fault."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name

    def parse_doc(self, text, name="req.md"):
        path = os.path.join(self.root, name)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        lines, finds = md_lines.load(path)
        return req_parse.load(path, lines, finds), lines

    def test_r_tan_009_direct_waiver_and_lint_api(self):
        """R-TAN-009 (T-24..T-34, T-70..T-82): valid_hostile_waiver and lint_hostile match pinned graph examples."""
        # T-24, T-25, T-26, T-27, T-28, T-70, T-71
        waiver_cases = (
            ("T-24", "E1-5: no outside input in R-BADGE-001 — the word file names a display badge.\n", {"R-BADGE-001"}),
            ("multi", "E1-5: no outside input in R-BADGE-001, R-BADGE-002 — both requirements show display badges.\n",
             {"R-BADGE-001", "R-BADGE-002"}),
            ("T-25", "E1-5: no outside input in R-BADGE-001 — files come from a trusted export tool.\n", set()),
            ("T-26", "E1-5: no outside input in R-BADGE-001 — TBD later.\n", set()),
            ("T-27", "E1-5: no *out*side input in R-BADGE-001 — the word file names a display badge.\n", set()),
            ("T-28", "```\nE1-5: no outside input in R-BADGE-001 — the word file names a display badge.\n```\n", set()),
            ("T-70", "E1-5: no outside input — files come only from the team's own export tool.\n", set()),
            ("T-71", "E1-5: no outside input in R-BADGE-001 — source is trustworthy and vetted.\n", set()),
        )
        for label, text, want in waiver_cases:
            with self.subTest(waiver=label):
                path = os.path.join(self.root, f"w_{label}.md")
                with open(path, "w", encoding="utf-8", newline="\n") as f:
                    f.write(text)
                lines, _ = md_lines.load(path)
                self.assertEqual(hostile.valid_hostile_waiver(lines), want)

        # T-29, T-30, T-82: zero findings
        for label, text in (("T-29-toy", toy.REQ), ("T-30-rcdb177", P4_RCDB177),
                            ("T-82-slice-file", toy.REQ.replace("gaugekit/dial.py", "src/file/reader.py", 1))):
            with self.subTest(clean=label):
                doc, lines = self.parse_doc(text, f"{label}.md")
                self.assertEqual(hostile.lint_hostile(doc, lines), [])

        # T-31: P4 run r783718 emits 5 E1-5 findings, first at R-IMPORT-001's line naming 'file' and references/forms.md
        doc, lines = self.parse_doc(P4_R783718, "r783718.md")
        got = hostile.lint_hostile(doc, lines)
        self.assertEqual(len(got), 5, got)
        self.assertEqual(got[0][0], "E1-5")
        self.assertEqual(got[0][1], lineno(P4_R783718, "| R-IMPORT-001 |"))
        self.assertIn("R-IMPORT-001", got[0][2])
        self.assertIn("outside input 'file'", got[0][2])
        self.assertIn("references/forms.md", got[0][2])

        # T-32: P4 run r322588 emits 6 E1-5 findings
        doc, lines = self.parse_doc(P4_R322588, "r322588.md")
        got = hostile.lint_hostile(doc, lines)
        self.assertEqual(len(got), 6, got)
        self.assertTrue(all(rule == "E1-5" for rule, _, _ in got))

        # T-73 & T-74 & T-75: per-id waiver, invalid id, and full waiver
        partial = BADGE_TWO.replace("## Slice", "## Rulings\n\nE1-5: no outside input in R-BADGE-001 — the word file names a display badge.\n\n## Slice", 1)
        doc, lines = self.parse_doc(partial, "partial.md")
        got = hostile.lint_hostile(doc, lines)
        self.assertEqual(len(got), 1, got)
        self.assertIn("R-BADGE-002", got[0][2])

        inv = BADGE_ONE.replace("## Slice", "## Rulings\n\nE1-5: no outside input in R-NONE-999 — no outside input exists here.\n\n## Slice", 1)
        doc, lines = self.parse_doc(inv, "inv.md")
        got = hostile.lint_hostile(doc, lines)
        self.assertTrue(any(rule == "E1-5" and "R-NONE-999" in msg for rule, _, msg in got), got)

        ok = BADGE_ONE.replace("## Slice", "## Rulings\n\nE1-5: no outside input in R-BADGE-001 — the word file names a display badge.\n\n## Slice", 1)
        doc, lines = self.parse_doc(ok, "ok.md")
        self.assertEqual(hostile.lint_hostile(doc, lines), [])

    def test_r_tan_011_record_fault_api(self):
        """R-TAN-011 (T-100..T-103): record_fault accepts 1048576 bytes, rejects 1048577 and /dev/zero, returns None on missing."""
        at_cap = os.path.join(self.root, "exact.md")
        with open(at_cap, "wb") as f:
            f.write(b"x" * CAP)
        self.assertIsNone(hostile.record_fault(at_cap))

        over_cap = os.path.join(self.root, "over.md")
        with open(over_cap, "wb") as f:
            f.write(b"x" * (CAP + 1))
        self.assertEqual(hostile.record_fault(over_cap), "exceeds the 1048576-byte size limit")

        self.assertIsNone(hostile.record_fault(os.path.join(self.root, "does-not-exist.md")))

        if os.name != "nt":
            self.assertEqual(hostile.record_fault("/dev/zero"), "is not a regular file")

    def test_r_tan_012_hostile_module_clean_under_word_rules(self):
        """R-TAN-012: hostile.py has zero raw regex offences under test_word_rules."""
        self.assertEqual(test_word_rules.offences(test_word_rules.read("hostile.py"), "hostile.py"), [])


if __name__ == "__main__":
    unittest.main()
