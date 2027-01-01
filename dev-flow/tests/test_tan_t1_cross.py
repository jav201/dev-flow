"""Batch tan commit 2, T1 cross-family review (R-TAN-003) and E5 runner wiring (R-TAN-004) tests."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import toy
import toy_full
from scan_check_base import toy_suite_waived
from tan_fixtures_t1 import CHECKS_JSON, END_SCRIPT, INC, SKILL, WHERE, RulingsT1Case, lineno, make_rulings

EXPECTED_E5_INPUTS = [
    "{batch}/00-increments.md",
    "{batch}/{inc}",
    "{src}",
    "{tests}",
    ".dev-flow/guards.json",
]
EXPECTED_E5_IDS = ["E5-suite", "E5-req-lint", "E5-trace", "E5-valid", "E5-cases", "E5-rulings", "E5-comments", "E5-scan",
                   "E5-red-base", "E5-guards", "E5-tests", "E5-handbacks", "E5-evidence", "E5-tree"]
EXPECTED_E5_RULINGS_ARGV = ["{python}", "-I", "-B", "{skill}/scripts/rulings_check.py", "--stage", "E5", "{batch}/{inc}"]
BRAND_WORDS = ("claude", "gemini", "gpt", "openai", "deepseek", "kimi", "qwen")


def run_end(root):
    argv = [sys.executable, "-I", "-B", END_SCRIPT, "--codewire", toy_full.standin(),
            "--canon", "REQUIREMENTS.md", "--src", "gaugekit", "--tests", "tests", ".dev-flow"]
    p = subprocess.run(argv, cwd=root, capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout, p.stderr


class CrossFamilyTests(RulingsT1Case):
    """R-TAN-003: Cross-family reviewer against every recognized builder model family."""

    def test_r_tan_003_same_family_different_strings_rejected(self):
        """R-TAN-003/1 (T-47): distinct raw model names in the same family still fail cross-family review."""
        # T-47: claude-sonnet builder with claude-opus and claude-haiku reviewers.
        t47 = make_rulings(
            builders=("claude-sonnet-5-5",),
            conductors=("claude-opus-5-5",),
            reviewers=("E5 reviewer: code (claude-opus-5-5)", "E5 reviewer: sec (claude-haiku-5-5)"),
            extra_lines=("E5: no findings.",),
        )
        self.assert_gap(
            "E5", t47,
            f"RULING  {WHERE}: no E5 reviewer differs from the builder model family",
            absent=("no E5 reviewer matches the conductor model family",),
        )

        # OpenAI family aliases: gpt-5 builder, o3-mini conductor, o3-mini + openai/gpt5 reviewers all map to openai.
        openai_same = make_rulings(
            builders=("gpt-5",),
            conductors=("o3-mini",),
            reviewers=("E5 reviewer: code (o3-mini)", "E5 reviewer: sec (openai/gpt5)"),
            extra_lines=("E5: no findings.",),
        )
        self.assert_gap(
            "E5", openai_same,
            f"RULING  {WHERE}: no E5 reviewer differs from the builder model family",
            absent=("no E5 reviewer matches the conductor model family",),
        )

        # Case-insensitive and slash-prefixed same family at E3.
        e3_same = make_rulings(
            builders=("claude-sonnet-5-5",),
            conductors=("Claude-Opus-5-5",),
            reviewers=("E3 reviewer: design (anthropic/claude-opus-5-5)",),
            extra_lines=("E3: no findings.",),
        )
        self.assert_gap("E3", e3_same, f"RULING  {WHERE}: no E3 reviewer differs from the builder model family")

    def test_r_tan_003_unrecognized_reviewer_never_satisfies_cross_family(self):
        """R-TAN-003/2 (T-48): an unrecognized reviewer token never counts as differing from a builder family."""
        # T-48 at E3: claude builder + claude reviewer + unrecognized `other-1` reviewer.
        t48 = make_rulings(
            builders=("claude-sonnet-5-5",),
            conductors=("claude-opus-5-5",),
            reviewers=("E3 reviewer: design (claude-opus-5-5)", "E3 reviewer: second (other-1)"),
            extra_lines=("E3: no findings.",),
        )
        line = lineno(t48, "E3 reviewer: second (other-1)")
        out = self.assert_gap("E3", t48, f"RULING  {WHERE}:{line}: E3 reviewer model 'other-1' is not in a recognized model family")
        self.assertIn(f"RULING  {WHERE}: no E3 reviewer differs from the builder model family", out.splitlines())

        # Single unrecognized reviewer `other-1` fails unrecognized, conductor match, and builder cross-family.
        only_unknown = make_rulings(
            builders=("gemini-flash",),
            conductors=("claude-opus-5-5",),
            reviewers=("E3 reviewer: design (other-1)",),
            extra_lines=("E3: no findings.",),
        )
        line = lineno(only_unknown, "E3 reviewer: design (other-1)")
        out = self.assert_gap("E3", only_unknown, f"RULING  {WHERE}:{line}: E3 reviewer model 'other-1' is not in a recognized model family")
        lines = out.splitlines()
        self.assertIn(f"RULING  {WHERE}: no E3 reviewer matches the conductor model family", lines)
        self.assertIn(f"RULING  {WHERE}: no E3 reviewer differs from the builder model family", lines)

        # E5 with `acme-model-4` beside `claude-opus-5-5` for a `claude-sonnet-5-5` builder.
        e5_unknown = make_rulings(
            builders=("claude-sonnet-5-5",),
            conductors=("claude-opus-5-5",),
            reviewers=("E5 reviewer: code (claude-opus-5-5)", "E5 reviewer: extra (acme-model-4)"),
            extra_lines=("E5: no findings.",),
        )
        line = lineno(e5_unknown, "E5 reviewer: extra (acme-model-4)")
        out = self.assert_gap("E5", e5_unknown, f"RULING  {WHERE}:{line}: E5 reviewer model 'acme-model-4' is not in a recognized model family")
        self.assertIn(f"RULING  {WHERE}: no E5 reviewer differs from the builder model family", out.splitlines())

    def test_r_tan_003_every_builder_family_needs_other_family_reviewer(self):
        """R-TAN-003/3 (T-90, T-91): every recognized builder family needs a reviewer of another family, regardless of family."""
        # T-90 + F-19 mirror: claude-only and gemini-only single-family reviewers both fail across both builder orderings.
        for builders in (("gemini-flash", "claude-sonnet-5-5"), ("claude-sonnet-5-5", "gemini-flash")):
            for solo in ("claude-opus-5-5", "gemini-flash"):
                with self.subTest(builders=builders, solo_reviewer=solo):
                    text = make_rulings(
                        builders=builders,
                        conductors=(solo,),
                        reviewers=(f"E5 reviewer: code ({solo})",),
                        extra_lines=("E5: no findings.",),
                    )
                    self.assert_gap(
                        "E5", text,
                        f"RULING  {WHERE}: no E5 reviewer differs from the builder model family",
                        absent=("no E5 reviewer matches the conductor model family",),
                    )

        # T-91: two builders (gemini + claude) with reviewers of both families pass.
        t91 = make_rulings(
            builders=("gemini-flash", "claude-sonnet-5-5"),
            conductors=("claude-opus-5-5",),
            reviewers=("E5 reviewer: code (claude-opus-5-5)", "E5 reviewer: sec (gemini-flash)"),
            extra_lines=("E5: no findings.",),
        )
        self.assert_pass("E5", t91)

    def test_r_tan_003_single_builder_cross_family_twins_pass(self):
        """R-TAN-003 (T-44, T-45): valid single-builder cross-family records pass at E3 and E5."""
        # T-44: E5 builder claude, conductor claude, reviewers claude + gemini.
        t44 = make_rulings(
            builders=("claude-sonnet-5-5",),
            conductors=("claude-opus-5-5",),
            reviewers=("E5 reviewer: code (claude-opus-5-5)", "E5 reviewer: sec (gemini-flash)"),
            extra_lines=("E5: no findings.",),
        )
        self.assert_pass("E5", t44)

        # T-45: E3 builder gemini, conductor claude, single reviewer claude.
        t45 = make_rulings(
            builders=("gemini-flash",),
            conductors=("claude-opus-5-5",),
            reviewers=("E3 reviewer: design-security (claude-opus-5-5)",),
            extra_lines=("E3: no findings.",),
        )
        self.assert_pass("E3", t45)

        # Additional non-claude/gemini cross-family pair.
        pair = make_rulings(
            builders=("deepseek-r1",),
            conductors=("qwen4-max",),
            reviewers=("E5 reviewer: code (qwen3-coder-plus)",),
            extra_lines=("E5: no findings.",),
        )
        self.assert_pass("E5", pair)


class E5RunnerWiringTests(unittest.TestCase):
    """R-TAN-004: E5 checks.json input hash binding, E5-rulings execution, and -I -B no-bytecode flags."""

    def load_cfg(self):
        with open(CHECKS_JSON, encoding="utf-8") as f:
            return json.load(f)

    def test_r_tan_004_e5_inputs_bind_rulings_record(self):
        """R-TAN-004/1 (T-99): E5.inputs binds 03-rulings.md so an edit committed with the E5 record fails END-records."""
        cfg = self.load_cfg()
        with self.subTest(check="checks-json-inputs"):
            self.assertEqual(cfg["stages"]["E5"]["inputs"], EXPECTED_E5_INPUTS)

        with self.subTest(check="post-e5-edit-caught-by-end"):
            with tempfile.TemporaryDirectory() as root:
                toy_full.prepared(root, ("E0", "E1", "E2", "E3", "E4", "E5"))
                code, out, err = run_end(root)
                self.assertEqual((code, err), (0, ""), out)
                self.assertIn("5 record(s), 0 gap(s) · PASS", out)
                with open(os.path.join(root, WHERE), "a", encoding="utf-8", newline="\n") as f:
                    f.write("\nPost-E5 note.\n")
                toy._git(root, "add", "-A")
                toy._git(root, "commit", "-q", "--amend", "--no-edit")
                code, out, err = run_end(root)
                self.assertEqual((code, err), (1, ""), out)
                self.assertIn("inc-1: stage E5 ran on other inputs: run the stage again", out)

        with self.subTest(check="missing-rulings-stops-e5"):
            with tempfile.TemporaryDirectory() as root:
                t = toy_full.prepared(root, ("E0", "E1", "E2", "E4"))
                os.remove(os.path.join(root, WHERE))
                code, out, _ = toy_full.stage(root, t, "E5", toy_full.standin())
                self.assertEqual(code, 1, out)
                # the folder {batch}/{inc} is the input now, so the stage runs and E5-rulings is the check that stops it
                self.assertRegex(out, r"(?m)^FAIL E5-rulings ")
                self.assertIn("cannot be read", out)

    def test_r_tan_004_e5_rulings_check_wired_and_enforced(self):
        """R-TAN-004/2: E5-rulings is wired in checks.json (brand-free proves) and enforced by run_checks.py."""
        cfg = self.load_cfg()
        checks = cfg["stages"]["E5"]["checks"]
        with self.subTest(check="checks-json-order-and-proves"):
            self.assertEqual([c["id"] for c in checks], EXPECTED_E5_IDS)
            proves = next(c["proves"] for c in checks if c["id"] == "E5-rulings")
            self.assertIn("03-rulings.md", proves)
            self.assertIn("E5: no findings.", proves)
            for brand in BRAND_WORDS:
                self.assertNotRegex(proves, rf"(?i)\b{brand}\b")

        with self.subTest(check="runner-e5-pass-and-fail"):
            with tempfile.TemporaryDirectory() as root:
                t = toy_full.prepared(root, ("E0", "E1", "E2", "E4"))
                code, out, err = toy_full.stage(root, t, "E5", toy_full.standin())
                self.assertEqual((code, err), (0, ""), out)
                self.assertRegex(out, r"(?m)^PASS E5-rulings ")
                self.assertRegex(
                    out.splitlines()[-1],
                    r"^dev-flow E5 inc-1 Validate · checks 14 ran · 14 pass · 0 fail · .* · cases 5 · findings 0 · major 0 · ruled 0 · py_files 0 · comments 0 · comments_allowed 0 · comments_ruled 0 · scanned \d+ · patterns 0 · waived " + str(toy_suite_waived()) + " · guards 0 · guard_tests 0 · guards_removed 0 · changed 2 · importers 1 · importer_tests 2 · tests_removed 0 · unparsed 0 · handbacks 1 · not_run 1 · evidence_files \\d+ · pass_named 1 · failed_runs 0 · uncommitted 0 · allowed 0 · after E4 · PASS$",
                )
                # Break E5 rulings with an unruled E5 finding and verify E5 fails on E5-rulings.
                bad = make_rulings(rows=["| F-1 | E5 | MINOR |  |  |"])
                toy._write(root, WHERE, bad)
                code, out, _ = toy_full.stage(root, t, "E5", toy_full.standin())
                self.assertEqual(code, 1, out)
                self.assertRegex(out, r"(?m)^FAIL E5-rulings ")
                self.assertIn("RULING  ", out)
                self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)

    def test_r_tan_004_e5_rulings_uses_isolated_no_bytecode_flags(self):
        """R-TAN-004/3 (T-98): E5-rulings argv runs python with -I -B and leaves zero __pycache__ under skill copy."""
        cfg = self.load_cfg()
        with self.subTest(check="checks-json-argv"):
            e5_rulings = [c for c in cfg["stages"]["E5"]["checks"] if c["id"] == "E5-rulings"]
            self.assertEqual(len(e5_rulings), 1, "E5-rulings check missing from checks.json")
            argv = e5_rulings[0]["argv"]
            self.assertEqual(argv[1:3], ["-I", "-B"], argv)
            self.assertEqual(argv, EXPECTED_E5_RULINGS_ARGV)

        with self.subTest(check="no-pycache-after-e5"):
            with tempfile.TemporaryDirectory() as tmp:
                skill_copy = os.path.join(tmp, "skill")
                shutil.copytree(SKILL, skill_copy, ignore=shutil.ignore_patterns("__pycache__"))
                work = os.path.join(tmp, "work")
                os.makedirs(work)
                t = toy_full.prepared(work, ("E0", "E1", "E2", "E4"))
                argv = [
                    sys.executable, "-X", "utf8", "-B",
                    os.path.join(skill_copy, "scripts", "run_checks.py"),
                    "--skill", skill_copy, "--stage", "E5", "--workdir", work,
                    "--arg", "batch=" + t["batch"], "--arg", "inc=" + t["inc"],
                    "--arg", "model=" + toy_full.MODEL, "--arg", "base=" + t["base"],
                    "--arg", "src=" + t["src"],
                ]
                p = subprocess.run(argv, cwd=work, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
                self.assertRegex(p.stdout, r"(?m)^PASS E5-rulings ")
                pycaches = [h for h, dirs, _ in os.walk(skill_copy) if "__pycache__" in dirs]
                self.assertEqual(pycaches, [], f"bytecode written under skill copy: {pycaches}")


if __name__ == "__main__":
    unittest.main()
