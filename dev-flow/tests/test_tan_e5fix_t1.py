"""Batch tan E5 fix cycle, T1 tests: F-17 stage builders, F-18 look-alike prefix, F-19 mirror, F-31 M1/M2."""
import os
import unittest

from tan_fixtures_t1 import (INC, TABLE_HEAD, WHERE, RulingsT1Case, counts_of, lineno, run_rulings)


def stage_rulings(e3_builders=(), e5_builders=(), conductors=("claude-opus-5-5",),
                  reviewers=(), raw_lines=(), extra_lines=(), rows=None):
    """Build a 03-rulings.md record with explicit E3 builder and E5 builder lines."""
    parts = ["# Rulings, increment 1", ""]
    role_block = [f"E3 builder: {m}" for m in e3_builders]
    role_block += [f"E5 builder: {m}" for m in e5_builders]
    role_block += [f"Conductor: {m}" for m in conductors]
    role_block += list(reviewers)
    if role_block:
        parts.extend(role_block)
        parts.append("")
    for ln in raw_lines:
        parts.extend((ln, ""))
    for ln in extra_lines:
        parts.extend((ln, ""))
    if rows is not None:
        parts.extend((TABLE_HEAD, *rows, ""))
    return "\n".join(parts).rstrip("\n") + "\n"


class StageBuilderAndLookalikeTests(RulingsT1Case):
    """R-TAN-002 (F-17, F-18): per-stage builder lines, bare Builder gap, and look-alike role-line prefixes."""

    def test_r_tan_002_stage_builder_isolation_and_per_stage_checks(self):
        """R-TAN-002/1, R-TAN-002/3, R-TAN-002/4, R-TAN-002/7, R-TAN-002/11 (T-110, T-111, T-115, T-49, T-92, T-94)."""
        # T-110 / T-115: E3 builder only fails E5 as missing E5 builder while passing E3.
        with self.subTest(case="T-110-e3-only"):
            e3_only = stage_rulings(
                e3_builders=("gemini-flash",),
                reviewers=("E3 reviewer: design (claude-opus-5-5)", "E5 reviewer: code (claude-opus-5-5)"),
                extra_lines=("E3: no findings.", "E5: no findings."),
            )
            self.assert_pass("E3", e3_only)
            self.assert_gap("E5", e3_only, f"RULING  {WHERE}: missing line E5 builder: <model>")

        # Symmetric: E5 builder only passes E5 while failing E3 as missing E3 builder.
        with self.subTest(case="e5-only"):
            e5_only = stage_rulings(
                e5_builders=("gemini-flash",),
                reviewers=("E3 reviewer: design (claude-opus-5-5)", "E5 reviewer: code (claude-opus-5-5)"),
                extra_lines=("E3: no findings.", "E5: no findings."),
            )
            self.assert_pass("E5", e5_only)
            self.assert_gap("E3", e5_only, f"RULING  {WHERE}: missing line E3 builder: <model>")

        # Adding E5 builder claude-sonnet-5-5 with only claude E5 reviewer fails E5 cross-family; E3 still passes (T-111).
        with self.subTest(case="T-111-e5-claude-cross"):
            with_e5_claude = stage_rulings(
                e3_builders=("gemini-flash",), e5_builders=("claude-sonnet-5-5",),
                reviewers=("E3 reviewer: design (claude-opus-5-5)", "E5 reviewer: code (claude-opus-5-5)"),
                extra_lines=("E3: no findings.", "E5: no findings."),
            )
            self.assert_gap("E5", with_e5_claude, f"RULING  {WHERE}: no E5 reviewer differs from the builder model family",
                            absent=("missing line E5 builder: <model>",))
            self.assert_pass("E3", with_e5_claude)

        # Builder lines of the other stage (valid, malformed, duplicate, unrecognized) are ignored at each stage.
        for stage, other in (("E5", "E3"), ("E3", "E5")):
            with self.subTest(stage=stage, other_ignored=other):
                kw = {"e5_builders": ("gemini-flash",)} if stage == "E5" else {"e3_builders": ("gemini-flash",)}
                text = stage_rulings(
                    **kw, reviewers=(f"{stage} reviewer: rev (claude-opus-5-5)",),
                    raw_lines=(f"- {other} builder: bad model", f"{other} builder: other-1", f"{other} builder: other-1"),
                    extra_lines=(f"{stage}: no findings.",),
                )
                self.assert_pass(stage, text)

        # Same model on E3 builder and E5 builder is not a duplicate across stages.
        both_same = stage_rulings(
            e3_builders=("gemini-flash",), e5_builders=("gemini-flash",),
            reviewers=("E3 reviewer: design (claude-opus-5-5)", "E5 reviewer: code (claude-opus-5-5)"),
            extra_lines=("E3: no findings.", "E5: no findings."),
        )
        self.assert_pass("E3", both_same)
        self.assert_pass("E5", both_same)

        # Duplicate, unrecognized-family, and not-in-form per stage with exact messages.
        for stage in ("E3", "E5"):
            rev, key = (f"{stage} reviewer: rev (claude-opus-5-5)",), ("e3_builders" if stage == "E3" else "e5_builders")
            with self.subTest(stage=stage, check="duplicate"):
                dup = stage_rulings(**{key: ("Gemini-Flash", "gemini-flash")},
                                    reviewers=rev, extra_lines=(f"{stage}: no findings.",))
                line = lineno(dup, f"{stage} builder: gemini-flash")
                self.assert_gap(stage, dup, f"RULING  {WHERE}:{line}: duplicate {stage} builder model 'gemini-flash'")
            with self.subTest(stage=stage, check="unrecognized"):
                unk = stage_rulings(**{key: ("other-1",)}, reviewers=rev, extra_lines=(f"{stage}: no findings.",))
                line = lineno(unk, f"{stage} builder: other-1")
                self.assert_gap(stage, unk,
                                f"RULING  {WHERE}:{line}: {stage} builder model 'other-1' is not in a recognized model family")
            for raw in (f"- {stage} builder: gemini-flash", f"**{stage} builder:** gemini-flash",
                        f"{stage} builder: *cla*ude-sonnet-5-5", f"{stage.lower()} builder: gemini-flash",
                        f"{stage} builder: gemini 4"):
                with self.subTest(stage=stage, malformed=raw):
                    bad = stage_rulings(reviewers=rev, raw_lines=(raw,), extra_lines=(f"{stage}: no findings.",))
                    line = lineno(bad, raw)
                    self.assert_gap(stage, bad, f"RULING  {WHERE}:{line}: {stage} builder line is not in the form '{stage} builder: <model>'",
                                    absent=(f"missing line {stage} builder: <model>",))

    def test_r_tan_002_bare_builder_line_fails_both_stages(self):
        """R-TAN-002/9 (T-112): bare Builder line gives the no-stage gap at E3 and E5 and never suppresses missing."""
        for stage in ("E3", "E5"):
            rev = (f"{stage} reviewer: rev (claude-opus-5-5)",)
            for raw in ("Builder: gemini-flash", "- Builder: gemini-flash",
                        "**Builder:** gemini-flash", "builder: gemini-flash"):
                with self.subTest(stage=stage, raw=raw):
                    text = stage_rulings(reviewers=rev, raw_lines=(raw,), extra_lines=(f"{stage}: no findings.",))
                    line = lineno(text, raw)
                    out = self.assert_gap(
                        stage, text,
                        f"RULING  {WHERE}:{line}: Builder line names no stage: write 'E3 builder: <model>' or 'E5 builder: <model>'",
                    )
                    self.assertIn(f"RULING  {WHERE}: missing line {stage} builder: <model>", out.splitlines())

            # Bare Builder beside a valid stage builder still emits the no-stage gap (without missing).
            with self.subTest(stage=stage, case="beside-valid"):
                key = "e3_builders" if stage == "E3" else "e5_builders"
                text = stage_rulings(**{key: ("gemini-flash",)}, reviewers=rev,
                                     raw_lines=("Builder: claude-sonnet-5-5",), extra_lines=(f"{stage}: no findings.",))
                line = lineno(text, "Builder: claude-sonnet-5-5")
                self.assert_gap(
                    stage, text,
                    f"RULING  {WHERE}:{line}: Builder line names no stage: write 'E3 builder: <model>' or 'E5 builder: <model>'",
                    absent=(f"missing line {stage} builder: <model>",),
                )

    def test_r_tan_002_role_line_prefix_lookalike_rejected(self):
        """R-TAN-002/10 (T-113, T-114): Cyrillic look-alike in 1- or 2-token prefix fails; after colon or 3+ tokens pass."""
        self.assertEqual(ord("В"), 0x0412)
        lookalikes = ("Вuilder: claude-sonnet-5-5", "E5 Вuilder: claude-sonnet-5-5",
                      "- Вuilder: claude-sonnet-5-5", "**Вuilder:** claude-sonnet-5-5")
        for stage in ("E5", "E3"):
            key, rev = ("e5_builders" if stage == "E5" else "e3_builders"), (f"{stage} reviewer: rev (claude-opus-5-5)",)
            for raw in lookalikes:
                with self.subTest(stage=stage, lookalike=raw):
                    text = stage_rulings(**{key: ("gemini-flash",)}, reviewers=rev,
                                         raw_lines=(raw,), extra_lines=(f"{stage}: no findings.",))
                    line = lineno(text, raw)
                    self.assert_gap(stage, text, f"RULING  {WHERE}:{line}: character U+0412 before the colon: write role lines in plain ASCII")

        # Look-alike alone does not suppress `missing line E5 builder: <model>`.
        only_look = stage_rulings(reviewers=("E5 reviewer: code (claude-opus-5-5)",),
                                  raw_lines=("Вuilder: claude-sonnet-5-5",), extra_lines=("E5: no findings.",))
        line = lineno(only_look, "Вuilder: claude-sonnet-5-5")
        out = self.assert_gap("E5", only_look, f"RULING  {WHERE}:{line}: character U+0412 before the colon: write role lines in plain ASCII")
        self.assertIn(f"RULING  {WHERE}: missing line E5 builder: <model>", out.splitlines())

        # T-114 twins: non-ASCII only after first colon, or before it in a 3+ token prefix, or inside a fence, gives no gap.
        allowed_lines = ("Note: review run · PASS", "Stage note: checked В ok", "One two В: three tokens before colon",
                         "F-6 (design-gap, MINOR): summary · end", "Review note · detail: ok", "```\nВuilder: claude-sonnet-5-5\n```")
        for prose in allowed_lines:
            with self.subTest(allowed=prose):
                text = stage_rulings(e5_builders=("gemini-flash",), reviewers=("E5 reviewer: code (claude-opus-5-5)",),
                                     extra_lines=(prose, "E5: no findings."))
                self.assert_pass("E5", text)


class CrossFamilyAndF31Tests(RulingsT1Case):
    """R-TAN-003 (F-19, F-17) and R-TAN-001 (F-31 M1, M2): mirror cross-family, stage isolation, backslash folder, 0-byte."""

    def test_r_tan_003_mirror_two_builder_families_gemini_reviewer_fails(self):
        """R-TAN-003/3, R-TAN-003/5 (F-19): gemini+claude builders with gemini conductor and only gemini reviewer fail."""
        for builders in (("gemini-flash", "claude-sonnet-5-5"), ("claude-sonnet-5-5", "gemini-flash")):
            with self.subTest(builders=builders, rev_family="gemini"):
                text = stage_rulings(
                    e5_builders=builders,
                    conductors=("gemini-flash",),
                    reviewers=("E5 reviewer: code (gemini-flash)",),
                    extra_lines=("E5: no findings.",),
                )
                self.assert_gap(
                    "E5", text,
                    f"RULING  {WHERE}: no E5 reviewer differs from the builder model family",
                    absent=("no E5 reviewer matches the conductor model family",),
                )
            with self.subTest(builders=builders, rev_family="claude"):
                text = stage_rulings(
                    e5_builders=builders,
                    conductors=("claude-opus-5-5",),
                    reviewers=("E5 reviewer: code (claude-opus-5-5)",),
                    extra_lines=("E5: no findings.",),
                )
                self.assert_gap(
                    "E5", text,
                    f"RULING  {WHERE}: no E5 reviewer differs from the builder model family",
                    absent=("no E5 reviewer matches the conductor model family",),
                )

        # Passing twin with both families reviewing.
        ok = stage_rulings(
            e5_builders=("gemini-flash", "claude-sonnet-5-5"),
            conductors=("gemini-flash",),
            reviewers=("E5 reviewer: code (gemini-flash)", "E5 reviewer: sec (claude-opus-5-5)"),
            extra_lines=("E5: no findings.",),
        )
        self.assert_pass("E5", ok)

    def test_r_tan_003_other_stage_builder_ignored_for_cross_family(self):
        """R-TAN-003/4, R-TAN-003/6 (T-111): other-stage builder lines never enter the checked stage's cross-family set."""
        # At E3, E5 builder claude-sonnet-5-5 is ignored so claude E3 reviewer satisfies cross-family for E3 builder gemini.
        e3_ok = stage_rulings(
            e3_builders=("gemini-flash",),
            e5_builders=("claude-sonnet-5-5",),
            conductors=("claude-opus-5-5",),
            reviewers=("E3 reviewer: design (claude-opus-5-5)",),
            extra_lines=("E3: no findings.",),
        )
        self.assert_pass("E3", e3_ok)

        # At E5, E3 builder claude-sonnet-5-5 is ignored so claude E5 reviewer satisfies cross-family for E5 builder gemini.
        e5_ok = stage_rulings(
            e3_builders=("claude-sonnet-5-5",),
            e5_builders=("gemini-flash",),
            conductors=("claude-opus-5-5",),
            reviewers=("E5 reviewer: code (claude-opus-5-5)",),
            extra_lines=("E5: no findings.",),
        )
        self.assert_pass("E5", e5_ok)

        # At E5, E3 builder gemini does not mask E5 builder claude needing a non-claude E5 reviewer.
        e5_fail = stage_rulings(
            e3_builders=("gemini-flash",),
            e5_builders=("claude-sonnet-5-5",),
            conductors=("claude-opus-5-5",),
            reviewers=("E5 reviewer: code (claude-opus-5-5)",),
            extra_lines=("E5: no findings.",),
        )
        self.assert_gap("E5", e5_fail, f"RULING  {WHERE}: no E5 reviewer differs from the builder model family")

    @unittest.skipIf(os.name == "nt", "POSIX literal backslash folder name")
    def test_r_tan_001_existing_backslash_folder_stage_gaps(self):
        """R-TAN-001/7, R-TAN-001/9 (F-31 M1): existing POSIX folder literally named with backslash prints `/` only."""
        bs_folder = r".dev-flow\inc-1"
        bs_dir = os.path.join(self.root, bs_folder)
        os.makedirs(bs_dir)
        text = stage_rulings(
            e5_builders=("gemini-flash",),
            reviewers=("E5 reviewer: code (claude-opus-5-5)",),
            rows=["| F-1 | E5 | MAJOR |  | `gaugekit/dial.py` render_needle |"],
        )
        with open(os.path.join(bs_dir, "03-rulings.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        line = lineno(text, "| F-1 | E5 |")
        code, out, err = run_rulings(self.root, "--stage", "E5", bs_folder)
        self.assertEqual((code, err), (1, ""), out)
        ruling_lines = [ln for ln in out.splitlines() if ln.startswith("RULING  ")]
        self.assertEqual(ruling_lines, [f"RULING  .dev-flow/inc-1/03-rulings.md:{line}: finding 'F-1': has no ruling"])
        self.assertTrue(all("\\" not in ln for ln in ruling_lines), ruling_lines)

    def test_r_tan_001_zero_byte_rulings_fails_e3_and_e5(self):
        """R-TAN-001/5, R-TAN-001/10 (F-31 M2): 0-byte 03-rulings.md fails E3 and E5 with exit 1 and stage gaps."""
        open(self.path, "wb").close()
        self.assertEqual(os.path.getsize(self.path), 0)
        for stage in ("E3", "E5"):
            with self.subTest(stage=stage):
                code, out, err = run_rulings(self.root, "--stage", stage, INC)
                self.assertEqual((code, err), (1, ""), out)
                lines = out.splitlines()
                self.assertIn(f"RULING  {WHERE}: no {stage} row and no line `{stage}: no findings.`: a stage with no finding says so", lines)
                self.assertIn(f"RULING  {WHERE}: missing line {stage} builder: <model>", lines)
                self.assertIn(f"RULING  {WHERE}: missing line Conductor: <model>", lines)
                self.assertEqual(counts_of(out), {"findings": 0, "major": 0, "ruled": 0})
                self.assertTrue(lines[-1].endswith("· FAIL"), out)


if __name__ == "__main__":
    unittest.main()
