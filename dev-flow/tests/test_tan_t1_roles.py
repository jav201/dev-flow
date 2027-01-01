"""Batch tan commit 2, T1 Builder, Conductor, and reviewer role-line tests: R-TAN-002."""
import unittest

from tan_fixtures_t1 import WHERE, RulingsT1Case, lineno, make_rulings


class RoleLineTests(RulingsT1Case):
    """R-TAN-002: Builder, Conductor, stage reviewer forms, duplicates, placeholders, and closed family table."""

    def test_r_tan_002_missing_builder_line(self):
        """R-TAN-002/1: omitting a plain-text stage builder line (including fenced or quoted) fails at E3 and E5."""
        for stage in ("E3", "E5"):
            rev = (f"{stage} reviewer: review (claude-opus-5-5)",)
            cases = (
                ("absent", make_rulings(builders=(), reviewers=rev, extra_lines=(f"{stage}: no findings.",))),
                ("fenced", make_rulings(builders=(), reviewers=rev,
                                        extra_lines=(f"```\n{stage} builder: gemini-flash\n```", f"{stage}: no findings."))),
                ("quoted", make_rulings(builders=(), reviewers=rev,
                                        extra_lines=(f"> {stage} builder: gemini-flash", f"{stage}: no findings."))),
            )
            for label, text in cases:
                with self.subTest(stage=stage, case=label):
                    self.assert_gap(stage, text, f"RULING  {WHERE}: missing line {stage} builder: <model>")

    def test_r_tan_002_missing_conductor_line(self):
        """R-TAN-002/2: omitting a plain-text Conductor line (including fenced or quoted) fails at E3 and E5."""
        for stage in ("E3", "E5"):
            rev = (f"{stage} reviewer: review (claude-opus-5-5)",)
            cases = (
                ("absent", make_rulings(conductors=(), reviewers=rev, extra_lines=(f"{stage}: no findings.",))),
                ("fenced", make_rulings(conductors=(), reviewers=rev,
                                        extra_lines=("```\nConductor: claude-opus-5-5\n```", f"{stage}: no findings."))),
                ("quoted", make_rulings(conductors=(), reviewers=rev,
                                        extra_lines=("> Conductor: claude-opus-5-5", f"{stage}: no findings."))),
            )
            for label, text in cases:
                with self.subTest(stage=stage, case=label):
                    self.assert_gap(stage, text, f"RULING  {WHERE}: missing line Conductor: <model>")

    def test_r_tan_002_malformed_role_lines_and_suppression(self):
        """R-TAN-002/3 (T-88): malformed role lines fail form and suppress missing/no-reviewer; other stage ignored."""
        # Malformed stage builder lines suppress `missing line E5 builder: <model>`.
        bad_builders = (
            "- E5 builder: gemini-flash",
            "**E5 builder:** gemini-flash",
            "- **E5 builder:** gemini-flash",
            "E5 builder: ",
            "E5 builder: gemini 4",
            "e5 builder: gemini-flash",
        )
        for raw in bad_builders:
            with self.subTest(builder=raw):
                text = make_rulings(builders=(), raw_role_lines=(raw,), extra_lines=("E5: no findings.",))
                line = lineno(text, raw.strip())
                self.assert_gap(
                    "E5", text,
                    f"RULING  {WHERE}:{line}: E5 builder line is not in the form 'E5 builder: <model>'",
                    absent=("missing line E5 builder: <model>",),
                )

        # Malformed Conductor lines suppress `missing line Conductor: <model>`.
        for raw in ("- Conductor: claude-opus-5-5", "**Conductor:** claude-opus-5-5", "Conductor: claude opus", "conductor: claude-opus-5-5"):
            with self.subTest(conductor=raw):
                text = make_rulings(conductors=(), raw_role_lines=(raw,), extra_lines=("E3: no findings.",),
                                    reviewers=("E3 reviewer: design (claude-opus-5-5)",))
                line = lineno(text, raw)
                self.assert_gap(
                    "E3", text,
                    f"RULING  {WHERE}:{line}: Conductor line is not in the form 'Conductor: <model>'",
                    absent=("missing line Conductor: <model>",),
                )

        # T-88 and other malformed stage reviewer lines suppress `no <stage> reviewer ...` when zero valid reviewers exist.
        bad_revs = (
            ("E5", "- E5 reviewer: code (claude-opus-5-5)"),
            ("E5", "E5 reviewer: code+security (claude-opus-5-5)"),
            ("E5", "E5 reviewer: claude-opus-5-5"),
            ("E5", "E5 reviewer: -bad (claude-opus-5-5)"),
            ("E3", "- **E3 reviewer:** design (claude-opus-5-5)"),
            ("E3", "e3 reviewer: design (claude-opus-5-5)"),
        )
        for stage, raw in bad_revs:
            with self.subTest(stage=stage, reviewer=raw):
                text = make_rulings(reviewers=(), raw_role_lines=(raw,), extra_lines=(f"{stage}: no findings.",))
                line = lineno(text, raw)
                self.assert_gap(
                    stage, text,
                    f"RULING  {WHERE}:{line}: {stage} reviewer line is not in the form '{stage} reviewer: <label> (<model>)'",
                    absent=(f"no {stage} reviewer matches the conductor model family",
                            f"no {stage} reviewer differs from the builder model family"),
                )

        # Reviewer lines belonging to the other stage (even malformed) are ignored at the checked stage.
        other_ignored_e5 = make_rulings(
            reviewers=("E5 reviewer: code (claude-opus-5-5)",),
            raw_role_lines=("- E3 reviewer: malformed",),
            extra_lines=("E5: no findings.",),
        )
        self.assert_pass("E5", other_ignored_e5)
        other_ignored_e3 = make_rulings(
            reviewers=("E3 reviewer: design (claude-opus-5-5)",),
            raw_role_lines=("- E5 reviewer: malformed",),
            extra_lines=("E3: no findings.",),
        )
        self.assert_pass("E3", other_ignored_e3)

    def test_r_tan_002_duplicate_builder_model(self):
        """R-TAN-002/4 (T-92): exact or case-folded duplicate stage builder model fails; distinct same-family models pass."""
        # T-92 exact repeat at E3 and E5.
        for stage in ("E3", "E5"):
            with self.subTest(stage=stage, case="exact"):
                text = make_rulings(
                    builders=("gemini-flash", "gemini-flash"),
                    reviewers=(f"{stage} reviewer: review (claude-opus-5-5)",),
                    extra_lines=(f"{stage}: no findings.",),
                )
                line = lineno(text, f"{stage} builder: gemini-flash", occurrence=1)
                self.assert_gap(stage, text, f"RULING  {WHERE}:{line}: duplicate {stage} builder model 'gemini-flash'")

        # Case-folded repeat fails too.
        folded = make_rulings(
            builders=("Gemini-Flash", "gemini-flash"),
            reviewers=("E5 reviewer: code (claude-opus-5-5)",),
            extra_lines=("E5: no findings.",),
        )
        line = lineno(folded, "E5 builder: gemini-flash")
        self.assert_gap("E5", folded, f"RULING  {WHERE}:{line}: duplicate E5 builder model 'gemini-flash'")

        # Twin: two distinct models of the same family are not duplicates.
        distinct = make_rulings(
            builders=("claude-sonnet-5-5", "claude-opus-5-5"),
            conductors=("claude-opus-5-5",),
            reviewers=("E5 reviewer: code (claude-opus-5-5)", "E5 reviewer: sec (gemini-flash)"),
            extra_lines=("E5: no findings.",),
        )
        self.assert_pass("E5", distinct)

    def test_r_tan_002_more_than_one_conductor_line(self):
        """R-TAN-002/5 (T-93): more than one Conductor line fails naming the second line."""
        cases = (
            ("E3", ("claude-opus-5-5", "claude-opus-5-5")),
            ("E5", ("claude-opus-5-5", "gemini-flash")),
        )
        for stage, conductors in cases:
            with self.subTest(stage=stage, conductors=conductors):
                text = make_rulings(
                    conductors=conductors,
                    reviewers=(f"{stage} reviewer: review (claude-opus-5-5)",),
                    extra_lines=(f"{stage}: no findings.",),
                )
                line = lineno(text, f"Conductor: {conductors[1]}", occurrence=1 if conductors[0] == conductors[1] else 0)
                self.assert_gap(stage, text, f"RULING  {WHERE}:{line}: more than one Conductor line")

    def test_r_tan_002_placeholder_reviewer_label(self):
        """R-TAN-002/6 (T-95): placeholder reviewer labels fail; single-char and punctuated labels pass."""
        for stage, label in (("E3", "TBD"), ("E3", "none"), ("E5", "TODO"), ("E5", "pending"), ("E5", "to be"), ("E5", "fill in")):
            with self.subTest(stage=stage, label=label):
                rev = f"{stage} reviewer: {label} (claude-opus-5-5)"
                text = make_rulings(reviewers=(rev,), extra_lines=(f"{stage}: no findings.",))
                line = lineno(text, rev)
                self.assert_gap(stage, text, f"RULING  {WHERE}:{line}: {stage} reviewer label '{label}' is a placeholder")

        # Twins: single-char label `a` and spaced/punctuated label `design-sec_1.0`.
        for label in ("a", "design-sec_1.0", "design security"):
            with self.subTest(valid_label=label):
                text = make_rulings(reviewers=(f"E5 reviewer: {label} (claude-opus-5-5)",), extra_lines=("E5: no findings.",))
                self.assert_pass("E5", text)

    def test_r_tan_002_unrecognized_and_recognized_model_families(self):
        """R-TAN-002/7 (T-39..43, T-48, T-84..87, T-89, T-94): unknown tokens fail closed; all 6 families pass."""
        # T-94 and boundary non-matches on stage builder.
        for bad in ("other-1", "toy-model", "openai/other-1", "o2-mini", "o10", "claudex"):
            with self.subTest(role="builder", model=bad):
                text = make_rulings(builders=(bad,), reviewers=("E3 reviewer: design (claude-opus-5-5)",),
                                    extra_lines=("E3: no findings.",))
                line = lineno(text, f"E3 builder: {bad}")
                self.assert_gap("E3", text, f"RULING  {WHERE}:{line}: E3 builder model '{bad}' is not in a recognized model family")

        # Unrecognized conductor.
        for bad in ("toy-model", "other-1"):
            with self.subTest(role="conductor", model=bad):
                text = make_rulings(conductors=(bad,), reviewers=("E5 reviewer: code (claude-opus-5-5)",),
                                    extra_lines=("E5: no findings.",))
                line = lineno(text, f"Conductor: {bad}")
                self.assert_gap("E5", text, f"RULING  {WHERE}:{line}: conductor model '{bad}' is not in a recognized model family")

        # T-89: extra unrecognized reviewer `acme-model-4` beside two valid reviewers still fails closed.
        t89 = make_rulings(
            builders=("claude-sonnet-5-5",),
            conductors=("claude-opus-5-5",),
            reviewers=("E5 reviewer: code (claude-opus-5-5)", "E5 reviewer: sec (gemini-flash)",
                       "E5 reviewer: extra (acme-model-4)"),
            extra_lines=("E5: no findings.",),
        )
        line = lineno(t89, "E5 reviewer: extra (acme-model-4)")
        self.assert_gap("E5", t89, f"RULING  {WHERE}:{line}: E5 reviewer model 'acme-model-4' is not in a recognized model family")

        # T-39..41, T-84..87: all 6 recognized families, uppercase, slashes, and digit-suffixed names pass.
        valid_pairs = (
            ("Claude-Opus-5-5", "gemini-flash", "gemini-flash"),
            ("gemini-flash", "claude-opus-5-5", "anthropic/claude-sonnet-5-5"),
            ("gpt-5", "qwen4-max", "qwen3-coder-plus"),
            ("gpt5", "kimi-code/kimi-for-coding", "kimi-k2"),
            ("openai/o3-mini", "deepseek-r1", "deepseek/deepseek-v3"),
        )
        for builder, conductor, rev in valid_pairs:
            with self.subTest(builder=builder, conductor=conductor, reviewer=rev):
                text = make_rulings(builders=(builder,), conductors=(conductor,),
                                    reviewers=(f"E5 reviewer: code ({rev})",), extra_lines=("E5: no findings.",))
                self.assert_pass("E5", text)
        # Verify o1, o4, and openai prefixes all map to openai (accepted with a non-openai cross-family reviewer).
        openai_all = make_rulings(
            builders=("o1",),
            conductors=("o4-mini",),
            reviewers=("E5 reviewer: cond (openai-codex)", "E5 reviewer: cross (kimi-code/kimi-for-coding)"),
            extra_lines=("E5: no findings.",),
        )
        self.assert_pass("E5", openai_all)

    def test_r_tan_002_conductor_family_reviewer_required(self):
        """R-TAN-002/8 (T-46): a stage with no reviewer matching the conductor family fails at E3 and E5."""
        # T-46: E5 reviewer differs from builder (`claude`) but does not match conductor (`claude`).
        t46 = make_rulings(
            builders=("claude-sonnet-5-5",),
            conductors=("claude-opus-5-5",),
            reviewers=("E5 reviewer: sec (gemini-flash)",),
            extra_lines=("E5: no findings.",),
        )
        self.assert_gap(
            "E5", t46,
            f"RULING  {WHERE}: no E5 reviewer matches the conductor model family",
            absent=("no E5 reviewer differs from the builder model family",),
        )

        # Reviewer from the other stage does not satisfy this stage.
        e3_only_at_e5 = make_rulings(
            reviewers=("E3 reviewer: design (claude-opus-5-5)",),
            extra_lines=("E5: no findings.",),
        )
        self.assert_gap("E5", e3_only_at_e5, f"RULING  {WHERE}: no E5 reviewer matches the conductor model family")

        e5_only_at_e3 = make_rulings(
            reviewers=("E5 reviewer: code (claude-opus-5-5)",),
            extra_lines=("E3: no findings.",),
        )
        self.assert_gap("E3", e5_only_at_e3, f"RULING  {WHERE}: no E3 reviewer matches the conductor model family")


if __name__ == "__main__":
    unittest.main()
