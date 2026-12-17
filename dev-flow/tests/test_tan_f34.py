"""Batch tan E5 re-review fix tests: F-34 hostile phrase vocabulary (R-TAN-009/8) and F-35 spaced view (R-TAN-012/3)."""
import unittest

from tan_fixtures import BADGE_ONE, P4_R783718, ReqCase, exact_e1_5, lineno

SURFACE_IDS_R783718 = ("R-IMPORT-001", "R-IMPORT-002", "R-IMPORT-003", "R-IMPORT-004", "R-IMPORT-005")
NON_SURFACE_IDS_R783718 = ("R-IMPORT-006", "R-IMPORT-007")
BADGE_STMT = "The system shall display the file badge in the status bar."
BADGE_WAIVER = "E1-5: no outside input in R-BADGE-001 — the word file names a display badge."


def add_table_row(base, row):
    lines = base.splitlines()
    idx = max(i for i, ln in enumerate(lines) if ln.startswith("| R-"))
    lines.insert(idx + 1, row)
    return "\n".join(lines) + "\n"


def add_ruling(base, line):
    anchor = "## Slice"
    assert anchor in base
    return base.replace(anchor, "## Rulings\n\n" + line + "\n\n" + anchor, 1)


def make_r8_row(statement, control):
    return f"| R-IMPORT-008 | {statement} [US-1] | 1/1 | {control} |"


class HostileEverydayPhraseTests(ReqCase):
    """R-TAN-009/8 (F-34): bare everyday words never satisfy E1-5; honest hostile phrases and bound comparators do."""

    def test_r_tan_009_accidental_everyday_words_keep_e1_5(self):
        """R-TAN-009/8, R-TAN-009/16 (F-34, T-117, T-118, T-119): accidental everyday words in conditions keep E1-5 findings."""
        accidental = (
            ("T-117-escape-picker",
             "If the user presses escape in the file picker, then the system shall close the picker.",
             "a mutant that leaves the picker open", "file"),
            ("T-118-utf8-encoding",
             "If the file encoding is UTF-8, then the system shall show the rows.",
             "a mutant that hides the rows", "file"),
            ("T-119-more-than-1-file",
             "If the user selects more than 1 file, then the system shall list them.",
             "a mutant that lists only one file", "file"),
            ("any-size",
             "If the user picks a file of any size, then the system shall show its name.",
             "a mutant that hides the name", "file"),
            ("path-length",
             "If the path length is shown in the status bar, then the system shall align it right.",
             "a mutant that aligns it left", "path"),
            ("folder-depth",
             "If the user sets the folder tree depth to 1, then the system shall hide nested folders.",
             "a mutant that shows all folders", "folder"),
            ("bare-bytes",
             "If the file holds 10 bytes, then the system shall show the summary.",
             "a mutant that skips the summary", "file"),
            ("bare-nesting",
             "If the folder allows nesting, then the system shall show a tree.",
             "a mutant that shows a flat list", "folder"),
            ("bare-ansi",
             "If the file names an ANSI color, then the system shall show a swatch.",
             "a mutant that hides the swatch", "file"),
            ("greater-than-2-files",
             "If the user selects greater than 2 files, then the system shall show a count.",
             "a mutant that omits the count", "files"),
        )
        for label, stmt, control, r8_word in accidental:
            with self.subTest(case=label):
                text = add_table_row(P4_R783718, make_r8_row(stmt, control))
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

    def test_r_tan_009_honest_hostile_phrases_clear_e1_5(self):
        """R-TAN-009/8, R-TAN-009/17 (F-34, T-120, T-121): honest hostile phrases and bound comparators clear E1-5 findings."""
        honest = (
            ("T-120-more-than-bytes",
             "If the file holds more than 1048576 bytes, then the system shall reject it.",
             "a mutant that accepts huge files"),
            ("T-121-ansi-escape-sequence",
             "If a field of the file holds an ANSI escape sequence, then the system shall reject the file.",
             "a mutant that accepts escape sequences"),
            ("not-valid-utf8",
             "If the file is not valid UTF-8, then the system shall reject it.",
             "a mutant that accepts invalid UTF-8"),
            ("larger-than-bytes",
             "If the file is larger than 1048576 bytes, then the system shall reject it.",
             "a mutant that accepts huge files"),
            ("more-than-mb",
             "If the file holds more than 10 MB, then the system shall reject it.",
             "a mutant that accepts huge files"),
            ("greater-than-kb",
             "If the file holds greater than 1,000 KB, then the system shall reject it.",
             "a mutant that accepts oversized files"),
            ("more-than-nesting-cap",
             "If the folder depth is more than the nesting cap, then the system shall reject it.",
             "a mutant that accepts deep trees"),
            ("invalid-encoding",
             "If the file holds an invalid encoding, then the system shall reject it.",
             "a mutant that accepts bad encoding"),
            ("escape-code",
             "If the file holds an escape code, then the system shall reject it.",
             "a mutant that accepts escape codes"),
            ("ansi-escape",
             "If the file holds an ANSI escape, then the system shall reject it.",
             "a mutant that accepts ANSI escapes"),
            ("deeper-than",
             "If the folder is deeper than 8 levels, then the system shall reject it.",
             "a mutant that accepts deep trees"),
        )
        for label, stmt, control in honest:
            with self.subTest(case=label):
                self.assert_req_pass(add_table_row(P4_R783718, make_r8_row(stmt, control)))


class SpacedViewTests(ReqCase):
    """R-TAN-012/3 (F-35): surface words and input verbs visible only in the spaced reading still enforce E1-5."""

    def test_r_tan_012_spaced_reading_surface_word_triggers_e1_5(self):
        """R-TAN-012/2, R-TAN-012/3, R-TAN-012/8, R-TAN-009 (F-35): glued-markup surface word gives the exact E1-5 finding."""
        cases = (
            ("code-input-file", "The system shall display the input`file` badge in the status bar.", "input"),
            ("code-badge-file", "The system shall display the badge`file` icon in the status bar.", "file"),
            ("bold-input-file", "The system shall display the input**file** badge in the status bar.", "input"),
        )
        for label, stmt, word in cases:
            with self.subTest(case=label):
                text = BADGE_ONE.replace(BADGE_STMT, stmt, 1)
                self.assertNotEqual(text, BADGE_ONE)
                code, out, err = self.check_req(text)
                self.assertEqual((code, err), (1, ""), out)
                fails = [ln for ln in out.splitlines() if ln.startswith("FAIL ")]
                want = exact_e1_5(self.rel, lineno(text, "| R-BADGE-001 |"), "R-BADGE-001", word)
                self.assertEqual(fails, [want], out)

    def test_r_tan_012_spaced_reading_input_verb_blocks_waiver(self):
        """R-TAN-012/2, R-TAN-012/3, R-TAN-012/9, R-TAN-009/5 (F-35): glued-markup input verb blocks a valid E1-5 waiver."""
        # Baseline proof: the same waiver clears unedited BADGE_ONE when no input verb is present.
        self.assert_req_pass(add_ruling(BADGE_ONE, BADGE_WAIVER))

        cases = (
            ("code-tool-reads", "When the tool`reads` the file, the system shall show the badge."),
            ("bold-tool-opens", "When the tool**opens** the file, the system shall show the badge."),
        )
        for label, stmt in cases:
            with self.subTest(case=label):
                text = add_ruling(BADGE_ONE.replace(BADGE_STMT, stmt, 1), BADGE_WAIVER)
                code, out, err = self.check_req(text)
                self.assertEqual((code, err), (1, ""), out)
                fails = [ln for ln in out.splitlines() if ln.startswith("FAIL ")]
                want = exact_e1_5(self.rel, lineno(text, "| R-BADGE-001 |"), "R-BADGE-001", "file")
                self.assertEqual(fails, [want], out)


if __name__ == "__main__":
    unittest.main()
