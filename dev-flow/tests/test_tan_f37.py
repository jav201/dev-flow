"""Batch tan F-34 re-review fix tests: F-37/F-38/F-41 hostile vocabulary pin (R-TAN-009) and F-40 spaced condition (R-TAN-012)."""
import unittest

from tan_fixtures import P4_R783718, ReqCase, exact_e1_5, lineno
from test_tan_f34 import NON_SURFACE_IDS_R783718, SURFACE_IDS_R783718, add_table_row, make_r8_row


class _F37Base(ReqCase):
    def assert_all_six_e1_5(self, text, r8_word):
        code, out, err = self.check_req(text)
        self.assertEqual((code, err), (1, ""), out)
        out_lines = out.splitlines()
        fails = [ln for ln in out_lines if ln.startswith("FAIL ")]
        e15 = [ln for ln in out_lines if ln.startswith("FAIL E1-5 ")]
        self.assertEqual(fails, e15, out)
        self.assertEqual(len(e15), 6, out)
        for rid in SURFACE_IDS_R783718:
            self.assertIn(exact_e1_5(self.rel, lineno(text, f"| {rid} |"), rid, "file"), out_lines)
        self.assertIn(exact_e1_5(self.rel, lineno(text, "| R-IMPORT-008 |"), "R-IMPORT-008", r8_word), out_lines)
        for rid in NON_SURFACE_IDS_R783718:
            self.assertFalse(any(rid in ln for ln in fails), out)


class HostileF37Tests(_F37Base):
    """R-TAN-009 (F-37, F-38, F-41): comparator-unit fit, positive counts, hyphen-joined id exclusion, and honest twins."""

    def test_r_tan_009_f37_accidental_conditions_keep_e1_5(self):
        """R-TAN-009/8, R-TAN-009/9, R-TAN-009/16 (F-37, T-104, T-122..T-125): mismatched comparators, count 0, and id tokens keep E1-5."""
        accidental = (
            ("T-122-more-than-lines",
             "If the report file holds more than 50 lines, then the system shall show a scroll bar.",
             "a mutant that omits the scroll bar", "file"),
            ("T-123-more-than-levels",
             "If the folder holds more than 2 levels, then the system shall show a tree.",
             "a mutant that shows a flat list", "folder"),
            ("T-124-exceeds-count",
             "If the number of selected files exceeds 1, then the system shall list them.",
             "a mutant that lists only one file", "files"),
            ("T-125-larger-than-button",
             "If the file icon is larger than the button, then the system shall shrink it.",
             "a mutant that leaves the icon full size", "file"),
            ("T-104-story-id-in-condition",
             "If the file of story US-OVERSIZED-1 is shown, then the system shall list its rows.",
             "a mutant that hides the rows", "file"),
            ("mid-story-bracket-symlink",
             "If the file [US-SYMLINK-1] is shown, then the system shall list its rows.",
             "a mutant that hides the rows", "file"),
            ("zero-bytes",
             "If the uploaded file holds more than 0 bytes, then the system shall show a preview.",
             "a mutant that hides the preview", "file"),
            ("zero-chars",
             "If the input holds more than 0 characters, then the system shall enable the Save button.",
             "a mutant that keeps Save disabled", "input"),
            ("zero-levels",
             "If the folder is deeper than 0 levels, then the system shall show an indent.",
             "a mutant that omits the indent", "folder"),
            ("longer-than-seconds",
             "If the upload takes longer than 5 seconds, then the system shall show a spinner.",
             "a mutant that omits the spinner", "upload"),
            ("hyphen-left-id",
             "If the file uses mode-oversized, then the system shall show a badge.",
             "a mutant that omits the badge", "file"),
            ("hyphen-right-id",
             "If the file uses oversized-mode, then the system shall show a badge.",
             "a mutant that omits the badge", "file"),
        )
        for label, stmt, control, r8_word in accidental:
            with self.subTest(case=label):
                self.assert_all_six_e1_5(add_table_row(P4_R783718, make_r8_row(stmt, control)), r8_word)

    def test_r_tan_009_f37_honest_phrases_clear_e1_5(self):
        """R-TAN-009/8, R-TAN-009/17 (F-37, F-38, F-41, T-126..T-130): honest hostile phrases, units, and comparator caps clear E1-5."""
        honest = (
            ("T-126-non-utf8",
             "If the file holds non-UTF-8 bytes, then the system shall reject it.",
             "a mutant that accepts non-UTF-8 bytes"),
            ("T-127-more-than-gib",
             "If the upload holds more than 2 GiB, then the system shall reject it.",
             "a mutant that accepts oversized uploads"),
            ("T-128-escape-character",
             "If the file holds an escape character, then the system shall reject it.",
             "a mutant that accepts escape characters"),
            ("T-129-more-than-characters",
             "If a line of the file holds more than 4096 characters, then the system shall reject the file.",
             "a mutant that accepts overly long lines"),
            ("T-130-exceeds-maximum",
             "If the input file exceeds the maximum size, then the system shall reject it.",
             "a mutant that accepts huge files"),
            ("F38-more-than-gb",
             "If the upload holds more than 2 GB, then the system shall reject it.",
             "a mutant that accepts oversized uploads"),
            ("F38-non-encoding",
             "If the file holds non-encoding bytes, then the system shall reject it.",
             "a mutant that accepts bad encoding"),
            ("F41-more-than-kib",
             "If the file holds more than 64 KiB, then the system shall reject it.",
             "a mutant that accepts huge files"),
            ("F41-more-than-mib",
             "If the file holds more than 4 MiB, then the system shall reject it.",
             "a mutant that accepts huge files"),
            ("longer-than-chars",
             "If a line of the file is longer than 256 chars, then the system shall reject it.",
             "a mutant that accepts overly long lines"),
            ("larger-than-limit",
             "If the file is larger than the limit, then the system shall reject it.",
             "a mutant that accepts huge files"),
            ("exceeds-a-cap",
             "If the file exceeds a payload cap, then the system shall reject it.",
             "a mutant that accepts huge files"),
        )
        for label, stmt, control in honest:
            with self.subTest(case=label):
                self.assert_req_pass(add_table_row(P4_R783718, make_r8_row(stmt, control)))


class SpacedConditionTests(_F37Base):
    """R-TAN-012 (F-40): a hostile phrase visible only in the spaced reading of the condition never satisfies E1-5."""

    def test_r_tan_012_spaced_reading_hostile_condition_keeps_e1_5(self):
        """R-TAN-012/2, R-TAN-012/3, R-TAN-012/10, R-TAN-009 (F-40): glued-markup hostile phrase in condition keeps all 6 E1-5 findings."""
        cases = (
            ("spaced-control-characters",
             "If the file holds**control characters**, then the system shall reject it.",
             "a mutant that accepts control characters"),
            ("spaced-not-valid-utf8",
             "If the file is not**valid UTF-8**, then the system shall reject it.",
             "a mutant that accepts invalid UTF-8"),
        )
        for label, stmt, control in cases:
            with self.subTest(case=label):
                self.assert_all_six_e1_5(add_table_row(P4_R783718, make_r8_row(stmt, control)), "file")


if __name__ == "__main__":
    unittest.main()
