"""Batch tan commit 2, T1 pre-load guard (R-TAN-011) and dual-reading guard (R-TAN-012) tests for rulings_check.py."""
import json
import os
import subprocess
import sys
import unittest

import test_word_rules
from tan_fixtures_t1 import (CAP, INC, SCRIPTS, WHERE, RulingsT1Case, counts_of, lineno, make_rulings,
                             pad_to_exact_bytes, run_rulings)


class RulingsPreloadGuardTests(RulingsT1Case):
    """R-TAN-011: Non-regular and oversized record file guard in rulings_check.py."""

    def test_r_tan_011_rulings_dir_non_regular_refused(self):
        """R-TAN-011/1: a directory at 03-rulings.md is refused as not a regular file by CLI and rulings()."""
        os.mkdir(self.path)
        for stage in ("E3", "E5"):
            with self.subTest(stage=stage):
                code, out, err = run_rulings(self.root, "--stage", stage, INC)
                self.assertEqual((code, err), (1, ""), out)
                ruling_lines = [ln for ln in out.splitlines() if ln.startswith("RULING  ")]
                self.assertEqual(ruling_lines, [f"RULING  {WHERE}: is not a regular file"], out)
                self.assertEqual(counts_of(out), {"findings": 0, "major": 0, "ruled": 0})
                self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)

        sys.path.insert(0, SCRIPTS)
        import rulings_check  # noqa: E402
        rows, gaps = rulings_check.rulings(self.inc_dir)
        expected_where = self.inc_dir.replace("\\", "/").rstrip("/") + "/03-rulings.md"
        self.assertEqual(rows, [])
        self.assertEqual(gaps, [f"{expected_where}: is not a regular file"])

    @unittest.skipIf(os.name == "nt", "POSIX non-regular device /dev/zero")
    def test_r_tan_011_rulings_dev_zero_refused_without_hanging(self):
        """R-TAN-011/1 (T-97): `/dev/zero` symlink at 03-rulings.md is refused before load without hanging."""
        os.symlink("/dev/zero", self.path)
        for stage in ("E3", "E5"):
            with self.subTest(stage=stage):
                try:
                    code, out, err = run_rulings(self.root, "--stage", stage, INC, timeout=2)
                except subprocess.TimeoutExpired:
                    self.fail(f"rulings_check.py --stage {stage} hung reading non-regular /dev/zero")
                self.assertEqual((code, err), (1, ""), out)
                ruling_lines = [ln for ln in out.splitlines() if ln.startswith("RULING  ")]
                self.assertEqual(ruling_lines, [f"RULING  {WHERE}: is not a regular file"], out)
                self.assertEqual(counts_of(out), {"findings": 0, "major": 0, "ruled": 0})

        probe = f"import json, sys; sys.path.insert(0, {SCRIPTS!r}); import rulings_check; print(json.dumps(rulings_check.rulings({INC!r})))"
        try:
            p = subprocess.run([sys.executable, "-I", "-B", "-c", probe], cwd=self.root,
                               capture_output=True, text=True, encoding="utf-8", timeout=2)
        except subprocess.TimeoutExpired:
            self.fail("rulings_check.rulings hung reading non-regular /dev/zero")
        self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout)
        self.assertEqual(json.loads(p.stdout), [[], [f"{WHERE}: is not a regular file"]])

    def test_r_tan_011_rulings_oversized_refused_before_load(self):
        """R-TAN-011/2 (T-51): 1048577-byte invalid-UTF-8 03-rulings.md fails size limit before body decode."""
        with open(self.path, "wb") as f:
            f.write(b"\xff" * (CAP + 1))
        for stage in ("E3", "E5"):
            with self.subTest(stage=stage):
                code, out, err = run_rulings(self.root, "--stage", stage, INC)
                self.assertEqual((code, err), (1, ""), out)
                ruling_lines = [ln for ln in out.splitlines() if ln.startswith("RULING  ")]
                self.assertEqual(ruling_lines, [f"RULING  {WHERE}: exceeds the 1048576-byte size limit"], out)
                self.assertNotIn("UTF-8", out)

        sys.path.insert(0, SCRIPTS)
        import rulings_check  # noqa: E402
        rows, gaps = rulings_check.rulings(self.inc_dir)
        expected_where = self.inc_dir.replace("\\", "/").rstrip("/") + "/03-rulings.md"
        self.assertEqual(rows, [])
        self.assertEqual(gaps, [f"{expected_where}: exceeds the 1048576-byte size limit"])

    def test_r_tan_011_rulings_exact_size_boundary_and_missing(self):
        """R-TAN-011: exact 1048576-byte valid 03-rulings.md passes E3 and E5; missing file keeps cannot be read."""
        # Missing file keeps pre-existing read-error handling.
        code, out, err = run_rulings(self.root, "--stage", "E5", INC)
        self.assertEqual((code, err), (1, ""), out)
        ruling_lines = [ln for ln in out.splitlines() if ln.startswith("RULING  ")]
        self.assertEqual(len(ruling_lines), 1, out)
        self.assertIn("cannot be read", ruling_lines[0])

        # Exact 1048576-byte valid record passes E3, E5, and rulings().
        base = make_rulings(
            reviewers=("E3 reviewer: design (claude-opus-5-5)", "E5 reviewer: code (claude-opus-5-5)"),
            extra_lines=("E3: no findings.", "E5: no findings."),
        )
        padded = pad_to_exact_bytes(base, CAP)
        self.write_rulings(padded)
        self.assertEqual(os.path.getsize(self.path), CAP)
        for stage in ("E3", "E5"):
            with self.subTest(stage=stage):
                code, out, err = run_rulings(self.root, "--stage", stage, INC)
                self.assertEqual((code, err), (0, ""), out)
                self.assertTrue(out.splitlines()[-1].endswith("· PASS"), out)
        sys.path.insert(0, SCRIPTS)
        import rulings_check  # noqa: E402
        rows, gaps = rulings_check.rulings(self.inc_dir)
        self.assertEqual((rows, gaps), ([], []))


class RulingsDualReadingTests(RulingsT1Case):
    """R-TAN-012: Word-rule law guard and dual-reading checks against markup-hidden tokens in rulings_check.py."""

    def test_r_tan_012_word_rules_law_guard_covers_rulings_check(self):
        """R-TAN-012/1: test_word_rules.MODULES includes rulings_check.py and catches raw regex calls there."""
        self.assertIn("rulings_check.py", test_word_rules.MODULES)
        self.assertEqual(test_word_rules.offences(test_word_rules.read("rulings_check.py"), "rulings_check.py"), [])
        bad_snippets = (
            "import re\nBUILDER_RE = re.compile('^Builder:')\nBUILDER_RE.search(t)\n",
            "import re\nREVIEWER_RE = re.compile('^E5 reviewer:')\nREVIEWER_RE.match(t)\n",
            "import re\nNO_FINDINGS_RE = re.compile('^E5: no findings\\.$')\nNO_FINDINGS_RE.search(t)\n",
        )
        for snippet in bad_snippets:
            with self.subTest(snippet=snippet):
                self.assertTrue(test_word_rules.offences(snippet, "rulings_check.py"))

    def test_r_tan_012_rulings_markup_splits_fail(self):
        """R-TAN-012/2 (T-49): markup-split E3 builder, Conductor, reviewer model, placeholder label, and no-findings line fail."""
        # T-49: split E3 builder model token and split keyword both fail form and suppress missing.
        for raw in ("E3 builder: *cla*ude-sonnet-5-5", "E3 **bu**ilder: gemini-flash"):
            with self.subTest(builder=raw):
                text = make_rulings(builders=(), raw_role_lines=(raw,),
                                    reviewers=("E3 reviewer: design (claude-opus-5-5)",),
                                    extra_lines=("E3: no findings.",))
                line = lineno(text, raw)
                self.assert_gap(
                    "E3", text,
                    f"RULING  {WHERE}:{line}: E3 builder line is not in the form 'E3 builder: <model>'",
                    absent=("missing line E3 builder: <model>",),
                )

        # Split Conductor model token fails form and suppresses missing.
        raw_cond = "Conductor: *cla*ude-opus-5-5"
        text = make_rulings(conductors=(), raw_role_lines=(raw_cond,), extra_lines=("E5: no findings.",))
        line = lineno(text, raw_cond)
        self.assert_gap(
            "E5", text,
            f"RULING  {WHERE}:{line}: Conductor line is not in the form 'Conductor: <model>'",
            absent=("missing line Conductor: <model>",),
        )

        # Split E5 reviewer model token fails form.
        raw_rev = "E5 reviewer: code (*cla*ude-opus-5-5)"
        text = make_rulings(reviewers=(), raw_role_lines=(raw_rev,), extra_lines=("E5: no findings.",))
        line = lineno(text, raw_rev)
        self.assert_gap("E5", text, f"RULING  {WHERE}:{line}: E5 reviewer line is not in the form 'E5 reviewer: <label> (<model>)'")

        # Markup-split placeholder reviewer label (`T**BD**` caught in joined reading; `to**be**` caught in spaced reading).
        raw_tbd = "E5 reviewer: T**BD** (claude-opus-5-5)"
        text = make_rulings(reviewers=(raw_tbd,), extra_lines=("E5: no findings.",))
        line = lineno(text, raw_tbd)
        self.assert_gap("E5", text, f"RULING  {WHERE}:{line}: E5 reviewer label 'TBD' is a placeholder")

        raw_tobe = "E5 reviewer: to**be** (claude-opus-5-5)"
        text = make_rulings(reviewers=(raw_tobe,), extra_lines=("E5: no findings.",))
        line = lineno(text, raw_tobe)
        code, out, err = self.check_stage("E5", text)
        self.assertEqual((code, err), (1, ""), out)
        matches = [ln for ln in out.splitlines() if ln.startswith(f"RULING  {WHERE}:{line}: E5 reviewer label ") and ln.endswith(" is a placeholder")]
        self.assertTrue(matches, out)

        # Markup-split `E5: no findings.` and `E3: no findings.` do not satisfy required no-findings line.
        for stage, raw in (("E5", "E5: no **find**ings."), ("E5", "E5: no **findings**."), ("E3", "E3: no **find**ings.")):
            with self.subTest(stage=stage, line=raw):
                text = make_rulings(reviewers=(f"{stage} reviewer: review (claude-opus-5-5)",), extra_lines=(raw,))
                self.assert_gap(stage, text, f"RULING  {WHERE}: no {stage} row and no line `{stage}: no findings.`: a stage with no finding says so")


if __name__ == "__main__":
    unittest.main()
