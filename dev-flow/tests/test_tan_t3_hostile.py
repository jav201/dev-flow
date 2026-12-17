"""Batch tan commit 1, T3 E1-5 hostile-input lint tests: R-TAN-009."""
import json
import sys
import unittest

import toy
from tan_fixtures import (BADGE_ONE, BADGE_TWO, P4_R322588, P4_R783718, P4_RCDB177, SCRIPTS, ReqCase,
                          exact_e1_5, exact_invalid_waiver, lineno)


def add_table_row(base, row):
    lines = base.splitlines()
    idx = max(i for i, ln in enumerate(lines) if ln.startswith("| R-"))
    lines.insert(idx + 1, row)
    return "\n".join(lines) + "\n"


def add_ruling(base, line):
    anchor = "## Slice"
    assert anchor in base
    return base.replace(anchor, "## Rulings\n\n" + line + "\n\n" + anchor, 1)


class HostileLintTests(ReqCase):
    """R-TAN-009: Outside-input hostile-content lint via req_lint.py CLI and req_lint.check()."""

    def test_r_tan_009_slice_rows_never_trigger(self):
        """R-TAN-009/1 (T-29, T-36, T-82): File in Slice header and `src/file/reader.py` in Slice data row do not trigger E1-5."""
        self.assert_req_pass(toy.REQ)
        with_slice_surface = toy.REQ.replace("gaugekit/dial.py", "src/file/reader.py", 1)
        self.assert_req_pass(with_slice_surface)
        sys.path.insert(0, SCRIPTS)
        import md_lines  # noqa: E402
        import req_lint  # noqa: E402
        import req_parse  # noqa: E402
        self.write_req(toy.REQ)
        lines, finds = md_lines.load(self.path)
        doc = req_parse.load(self.path, lines, finds)
        out_finds, ears = req_lint.check(doc, lines)
        self.assertEqual((out_finds, ears), ([], 5))

    def test_r_tan_009_unbound_hostile_if_and_range_do_not_satisfy(self):
        """R-TAN-009/2 (T-76, T-77): hostile If without a surface word or using `1..N` does not satisfy E1-5."""
        rows = (
            ("unbound-limit", "| R-IMPORT-008 | If the species lines exceed the report limit of 50, then the system shall print the first 50 only. [US-1] | 1/1 | a mutant that prints all rows |"),
            ("range-dots", "| R-IMPORT-008 | If the species ranks are not 1..N, then the system shall print an error on stderr. [US-1] | 1/1 | a mutant that accepts gaps |"),
        )
        for label, row in rows:
            with self.subTest(case=label):
                text = add_table_row(P4_R783718, row)
                code, out, err = self.check_req(text)
                self.assertEqual((code, err), (1, ""), out)
                line = lineno(text, "| R-IMPORT-001 |")
                self.assertIn(exact_e1_5(self.rel, line, "R-IMPORT-001", "file"), out.splitlines())

    def test_r_tan_009_non_unwanted_or_withdrawn_hostile_does_not_satisfy(self):
        """R-TAN-009/3 (T-33): non-unwanted `When` hostile requirement and withdrawn hostile `If` do not satisfy E1-5."""
        cases = (
            ("when-hostile", "| R-IMPORT-008 | When the file holds a control character, the system shall reject it. [US-1] | 1/1 | a mutant that ignores control chars |"),
            ("withdrawn-if", "| R-IMPORT-008 — Withdrawn | If the file is larger than 1048576 bytes, then the system shall reject it. [US-1] | 1/1 | a mutant that has no size limit |"),
        )
        for label, row in cases:
            with self.subTest(case=label):
                text = add_table_row(P4_R783718, row)
                code, out, err = self.check_req(text)
                self.assertEqual((code, err), (1, ""), out)
                line = lineno(text, "| R-IMPORT-001 |")
                self.assertIn(exact_e1_5(self.rel, line, "R-IMPORT-001", "file"), out.splitlines())

    def test_r_tan_009_waiver_id_scoping_and_invalid_ids(self):
        """R-TAN-009/4 (T-70, T-72, T-73, T-74): file-wide waiver fails, partial-id leaves sibling, invalid or non-surface id fails."""
        # T-70 / T-72: file-wide waiver without ids fails on P4 run r322588.
        file_wide = add_ruling(P4_R322588, "E1-5: no outside input — files come only from the team's own export tool.")
        code, out, err = self.check_req(file_wide)
        self.assertEqual((code, err), (1, ""), out)
        self.assertIn(exact_e1_5(self.rel, lineno(file_wide, "| R-IMPORT-001 |"), "R-IMPORT-001", "file"), out.splitlines())
        # T-73: waiver naming only R-BADGE-001 leaves R-BADGE-002 unwaived and omits R-BADGE-001.
        partial = add_ruling(BADGE_TWO, "E1-5: no outside input in R-BADGE-001 — the word file names a display badge.")
        code, out, err = self.check_req(partial)
        self.assertEqual((code, err), (1, ""), out)
        out_lines = out.splitlines()
        self.assertIn(exact_e1_5(self.rel, lineno(partial, "| R-BADGE-002 |"), "R-BADGE-002", "path"), out_lines)
        self.assertFalse(any("R-BADGE-001" in ln for ln in out_lines), out)
        # T-74: unknown id R-NONE-999 and active non-surface id R-GAUGE-001 each emit invalid-id E1-5 finding.
        for base, rid in ((BADGE_ONE, "R-NONE-999"), (toy.REQ, "R-GAUGE-001")):
            with self.subTest(invalid_id=rid):
                text = add_ruling(base, f"E1-5: no outside input in {rid} — no external input exists here.")
                code, out, err = self.check_req(text)
                self.assertEqual((code, err), (1, ""), out)
                self.assertIn(exact_invalid_waiver(self.rel, rid), out.splitlines())

    def test_r_tan_009_input_verb_statement_never_waived(self):
        """R-TAN-009/5 (T-72): a statement pairing a surface word with a closed input verb is never waived by a per-id ruling."""
        # P4 run r322588 R-IMPORT-001 pairs 'file' with 'import'.
        r322_waived = add_ruling(P4_R322588, "E1-5: no outside input in R-IMPORT-001 — the team owns this batch output.")
        code, out, err = self.check_req(r322_waived)
        self.assertEqual((code, err), (1, ""), out)
        self.assertIn(exact_e1_5(self.rel, lineno(r322_waived, "| R-IMPORT-001 |"), "R-IMPORT-001", "file"), out.splitlines())
        for verb in ("reads", "opens", "loads", "parses", "accepts", "receives", "takes", "took", "given"):
            with self.subTest(verb=verb):
                stmt = (f"When the tool is {verb} a file, the system shall show a count."
                        if verb == "given" else f"When the tool {verb} a file, the system shall show a count.")
                text = BADGE_ONE.replace("The system shall display the file badge in the status bar.", stmt, 1)
                text = add_ruling(text, "E1-5: no outside input in R-BADGE-001 — the label describes display state only.")
                code, out, err = self.check_req(text)
                self.assertEqual((code, err), (1, ""), out)
                self.assertIn(exact_e1_5(self.rel, lineno(text, "| R-BADGE-001 |"), "R-BADGE-001", "file"), out.splitlines())

    def test_r_tan_009_invalid_waiver_reasons_rejected(self):
        """R-TAN-009/6 (T-25, T-26, T-28, T-71): trust stem, placeholder, short, fenced, and non-ASCII look-alike waivers fail."""
        bad_waivers = (
            ("trusted", "E1-5: no outside input in R-BADGE-001 — files come from a trusted export tool."),
            ("trustworthy", "E1-5: no outside input in R-BADGE-001 — source is trustworthy and vetted."),
            ("untrusted", "E1-5: no outside input in R-BADGE-001 — no untrusted caller reaches this screen."),
            ("placeholder", "E1-5: no outside input in R-BADGE-001 — TBD later."),
            ("placeholder-long", "E1-5: no outside input in R-BADGE-001 — TBD until the owner decides later."),
            ("too-short", "E1-5: no outside input in R-BADGE-001 — display badge."),
            ("fenced", "```\nE1-5: no outside input in R-BADGE-001 — the word file names a display badge.\n```"),
            ("lookalike", "E1-5: no outside input in R-BADGE-001 — the w\u043erd file names a display badge."),
        )
        for label, line in bad_waivers:
            with self.subTest(case=label):
                text = add_ruling(BADGE_ONE, line)
                code, out, err = self.check_req(text)
                self.assertEqual((code, err), (1, ""), out)
                self.assertIn(exact_e1_5(self.rel, lineno(text, "| R-BADGE-001 |"), "R-BADGE-001", "file"), out.splitlines())

    def test_r_tan_009_p4_r783718_fails_with_ears_preserved(self):
        """R-TAN-009 (T-31, T-35): P4 run r783718 fails E1-5 at each of its 5 surface rows while keeping ears == 7."""
        code, out, err = self.check_req(P4_R783718)
        self.assertEqual((code, err), (1, ""), out)
        out_lines = out.splitlines()
        for rid in ("R-IMPORT-001", "R-IMPORT-002", "R-IMPORT-003", "R-IMPORT-004", "R-IMPORT-005"):
            self.assertIn(exact_e1_5(self.rel, lineno(P4_R783718, f"| {rid} |"), rid, "file"), out_lines)
        for rid in ("R-IMPORT-006", "R-IMPORT-007"):
            self.assertFalse(any(rid in ln for ln in out_lines), out)
        counts = json.loads(out_lines[-2][7:])
        self.assertEqual(counts["ears"], 7)
        self.assertEqual(counts["req"], 7)

    def test_r_tan_009_p4_r322588_trusted_scope_fails(self):
        """R-TAN-009 (T-32): P4 run r322588 with Scope claiming files are trusted fails E1-5 on all 6 surface rows."""
        code, out, err = self.check_req(P4_R322588)
        self.assertEqual((code, err), (1, ""), out)
        out_lines = out.splitlines()
        for n in range(1, 7):
            rid = f"R-IMPORT-00{n}"
            self.assertIn(exact_e1_5(self.rel, lineno(P4_R322588, f"| {rid} |"), rid, "file"), out_lines)

    def test_r_tan_009_hostile_if_satisfies_e1_5(self):
        """R-TAN-009 (T-30, T-79, T-80): P4 run rcdb177 and r783718 plus larger than, outside the, or `..` hostile If pass."""
        self.assert_req_pass(P4_RCDB177)
        satisfiers = (
            ("T-79-larger-than", "| R-IMPORT-008 | If the file is larger than 10 MB, then the system shall reject it. [US-1] | 1/1 | a mutant that accepts huge files |"),
            ("T-80-outside-the", "| R-IMPORT-008 | If the path points outside the working folder, then the system shall reject it. [US-1] | 1/1 | a mutant that skips containment |"),
            ("whole-seg-dotdot", "| R-IMPORT-008 | If the path contains .. segments, then the system shall reject it. [US-1] | 1/1 | a mutant that allows parent traversal |"),
        )
        for label, row in satisfiers:
            with self.subTest(case=label):
                self.assert_req_pass(add_table_row(P4_R783718, row))

    def test_r_tan_009_surface_word_reporting(self):
        """R-TAN-009 (T-78, T-81): `standard input` reports 'standard input'; `path` then `file` emits 1 finding naming 'path'."""
        stdin_doc = BADGE_ONE.replace("The system shall display the file badge in the status bar.",
                                      "When the user types on standard input, the system shall echo the count.", 1)
        code, out, err = self.check_req(stdin_doc)
        self.assertEqual((code, err), (1, ""), out)
        self.assertIn(exact_e1_5(self.rel, lineno(stdin_doc, "| R-BADGE-001 |"), "R-BADGE-001", "standard input"), out.splitlines())

        two_words = BADGE_ONE.replace("The system shall display the file badge in the status bar.",
                                      "When the user shows the path and file badge, the system shall highlight both.", 1)
        code, out, err = self.check_req(two_words)
        self.assertEqual((code, err), (1, ""), out)
        e15 = [ln for ln in out.splitlines() if ln.startswith("FAIL E1-5 ")]
        self.assertEqual(e15, [exact_e1_5(self.rel, lineno(two_words, "| R-BADGE-001 |"), "R-BADGE-001", "path")])

    def test_r_tan_009_valid_waiver_clears_badge_requirement(self):
        """R-TAN-009 (T-24, T-75): valid per-id E1-5 waiver clears non-input-verb surface requirements (single and multi-id)."""
        one = add_ruling(BADGE_ONE, "E1-5: no outside input in R-BADGE-001 — the word file names a display badge.")
        self.assert_req_pass(one)
        two = add_ruling(BADGE_TWO, "E1-5: no outside input in R-BADGE-001, R-BADGE-002 — both requirements show display badges.")
        self.assert_req_pass(two)


if __name__ == "__main__":
    unittest.main()
