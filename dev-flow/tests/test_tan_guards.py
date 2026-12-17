"""Batch tan commit 1, pre-load guards (R-TAN-011) and dual-reading guards (R-TAN-012) for plan_check and req_lint."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

import test_word_rules
import toy
from tan_fixtures import (BADGE_ONE, P4_R783718, PLAN_WHERE, ROW_FALSE, ROW_PATH, ROW_TRUE, SCRIPTS,
                          PlanCase, exact_e1_5, lineno, make_plan, make_row, run_plan, run_req_lint)

CAP = 1048576


def pad_to_exact_bytes(base, target):
    """Pad a valid markdown document with clean prose lines under a Notes section to exact UTF-8 byte length."""
    prefix = base.rstrip("\n") + "\n\n## Notes\n\n"
    chunk = "Alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu.\n"
    parts = [prefix]
    cur = len(prefix.encode("utf-8"))
    while target - cur > len(chunk) + 20:
        parts.append(chunk)
        cur += len(chunk)
    rem = target - cur
    assert rem >= 2, f"unexpected remainder {rem}"
    parts.append("a" * (rem - 2) + ".\n")
    out = "".join(parts)
    assert len(out.encode("utf-8")) == target
    return out


class PreloadGuardTests(unittest.TestCase):
    """R-TAN-011: Non-regular and oversized record file guard in plan_check.py and req_lint.py."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.batch = os.path.join(self.root, ".dev-flow")
        os.makedirs(self.batch)
        self.plan_path = os.path.join(self.batch, "00-increments.md")
        self.req_path = os.path.join(self.root, "req.md")

    @unittest.skipIf(os.name == "nt", "POSIX non-regular device /dev/zero")
    def test_r_tan_011_non_regular_file_refused_without_hanging(self):
        """R-TAN-011/1 (T-69, T-83): `/dev/zero` is refused before load by plan_check (CLI and increments) and req_lint."""
        os.symlink("/dev/zero", self.plan_path)
        try:
            code, out, err = run_plan(self.root, timeout=2)
        except subprocess.TimeoutExpired:
            self.fail("plan_check.py hung reading non-regular /dev/zero")
        self.assertEqual((code, err), (1, ""), out)
        self.assertIn(f"PLAN  {PLAN_WHERE}: is not a regular file", out.splitlines())

        probe = f"import json, sys; sys.path.insert(0, {SCRIPTS!r}); import plan_check; print(json.dumps(plan_check.increments('.dev-flow')))"
        try:
            p = subprocess.run([sys.executable, "-I", "-B", "-c", probe], cwd=self.root,
                               capture_output=True, text=True, encoding="utf-8", timeout=2)
        except subprocess.TimeoutExpired:
            self.fail("plan_check.increments hung reading non-regular /dev/zero")
        self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout)
        self.assertEqual(json.loads(p.stdout), [[], [f"{PLAN_WHERE}: is not a regular file"]])

        try:
            code, out, err = run_req_lint(self.root, "/dev/zero", timeout=2)
        except subprocess.TimeoutExpired:
            self.fail("req_lint.py hung reading non-regular /dev/zero")
        self.assertEqual((code, err), (1, ""), out)
        self.assertIn("FAIL PARSE /dev/zero:1: is not a regular file", out.splitlines())

    def test_r_tan_011_oversized_file_refused_before_load(self):
        """R-TAN-011/2 (T-23, T-37): 1048577-byte invalid-UTF-8 file fails with size limit before body decode."""
        payload = b"\xff" * (CAP + 1)
        with open(self.plan_path, "wb") as f:
            f.write(payload)
        code, out, err = run_plan(self.root)
        self.assertEqual((code, err), (1, ""), out)
        self.assertIn(f"PLAN  {PLAN_WHERE}: exceeds the 1048576-byte size limit", out.splitlines())
        self.assertNotIn("UTF-8", out)

        sys.path.insert(0, SCRIPTS)
        import plan_check  # noqa: E402
        rows, gaps = plan_check.increments(self.batch)
        self.assertEqual(rows, [])
        self.assertEqual(gaps, [self.batch.replace("\\", "/") + "/00-increments.md: exceeds the 1048576-byte size limit"])

        with open(self.req_path, "wb") as f:
            f.write(payload)
        code, out, err = run_req_lint(self.root, "req.md")
        self.assertEqual((code, err), (1, ""), out)
        self.assertIn("FAIL PARSE req.md:1: exceeds the 1048576-byte size limit", out.splitlines())

    def test_r_tan_011_size_boundary_and_missing_file(self):
        """R-TAN-011 (T-38): exact 1048576-byte valid files pass; missing files keep exit 2 (req_lint) and cannot-be-read (plan)."""
        # Missing files keep pre-existing handling.
        code, out, _ = run_plan(self.root)
        self.assertEqual(code, 1, out)
        self.assertIn("cannot be read", out)
        code, out, _ = run_req_lint(self.root, "absent.md")
        self.assertEqual(code, 2, out)

        # Exact 1048576-byte boundary passes for both scripts.
        plan_text = pad_to_exact_bytes(make_plan(), CAP)
        with open(self.plan_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(plan_text)
        self.assertEqual(os.path.getsize(self.plan_path), CAP)
        code, out, err = run_plan(self.root)
        self.assertEqual((code, err), (0, ""), out)

        req_text = pad_to_exact_bytes(toy.REQ, CAP)
        with open(self.req_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(req_text)
        self.assertEqual(os.path.getsize(self.req_path), CAP)
        code, out, err = run_req_lint(self.root, "req.md")
        self.assertEqual((code, err), (0, ""), out)


class DualReadingTests(PlanCase):
    """R-TAN-012: Word-rule law guard and dual-reading checks against markup-hidden tokens."""

    def test_r_tan_012_word_rules_law_guard_catches_raw_regex(self):
        """R-TAN-012/1: test_word_rules.MODULES includes plan_check.py and hostile.py; raw regex calls fail offences()."""
        self.assertIn("plan_check.py", test_word_rules.MODULES)
        self.assertIn("hostile.py", test_word_rules.MODULES)
        self.assertEqual(test_word_rules.offences(test_word_rules.read("plan_check.py"), "plan_check.py"), [])
        for mod, snippet in (
            ("plan_check.py", "import re\nWHOLE_PLACEHOLDER_RE = re.compile('tbd')\nWHOLE_PLACEHOLDER_RE.search(t)\n"),
            ("hostile.py", "import re\nSURFACE_RE = re.compile('file')\nSURFACE_RE.search(t)\n"),
        ):
            with self.subTest(module=mod):
                self.assertTrue(test_word_rules.offences(snippet, mod))

    def test_r_tan_012_plan_markup_splits_fail(self):
        """R-TAN-012/2 (T-2, T-6, T-7, T-12, T-16): markup-split tokens in headings, Read-back, Probe, Observed, Verdict, Ruling fail."""
        # T-2 split headings
        self.assert_plan_gap(make_plan(readback_heading="## Read-**back**"), f"PLAN  {PLAN_WHERE}: missing section Read-back")
        self.assert_plan_gap(make_plan(assumptions_heading="## Assump**tions**"), f"PLAN  {PLAN_WHERE}: missing section Assumptions")
        # T-6 split Read-back placeholder
        t6 = make_plan(readback="T**BD**.")
        self.assert_plan_gap(t6, f"PLAN  {PLAN_WHERE}:{lineno(t6, 'T**BD**.')}: Read-back is a placeholder")
        # T-7 split 1-word-joined Read-back
        t7 = make_plan(readback="a*b*c*d*e")
        code, out, err = self.check_plan(t7)
        self.assertEqual((code, err), (1, ""), out)
        self.assertRegex(out, rf"(?m)^PLAN  {re.escape(PLAN_WHERE)}:\d+: Read-back holds no plain-text line of at least 5 alphabetic words$")
        # T-12 split Probe path:line, split Observed stamp, T-16 split Verdict, split Ruling placeholder
        cell_cases = (
            ("T-12-probe", make_row("Skill fits under L4", "dev-flow/scripts/plan_check.py**:**127", "9975 bytes", "TRUE", "none"),
             "Probe lacks a code-span command or path:line reference"),
            ("obs-stamp", make_row("Skill fits under L4", "`wc -c dev-flow/SKILL.md`", "ch**ecked**", "TRUE", "none"),
             "Observed output is a placeholder"),
            ("T-16-verdict", make_row("Skill fits under L4", "`wc -c dev-flow/SKILL.md`", "9975 bytes", "TR**UE**", "none"),
             "Verdict 'TR**UE**' is not one of TRUE, FALSE, UNDECIDABLE"),
            ("ruling-true", make_row("Skill fits under L4", "`wc -c dev-flow/SKILL.md`", "9975 bytes", "TRUE", "T**BD**"),
             "Ruling is a placeholder on a TRUE row"),
            ("ruling-false", make_row("Skill fits under L4", "`wc -c dev-flow/SKILL.md`", "9975 bytes", "FALSE", "n**one**"),
             "Ruling is a placeholder on a FALSE row"),
        )
        for label, row, fault in cell_cases:
            with self.subTest(case=label):
                text = make_plan(rows=[row, ROW_FALSE, ROW_PATH])
                line = lineno(text, row)
                self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{line}: assumption 1: {fault}")

    def test_r_tan_012_req_markup_splits_fail(self):
        """R-TAN-012/2 (T-27, T-34): markup-split surface word, hostile word, input verb, waiver marker, and trust stem fail E1-5."""
        req_path = os.path.join(self.root, "req.md")

        def run_doc(text):
            with open(req_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            return run_req_lint(self.root, "req.md")

        # T-34: markup-split surface word f**i**le still triggers E1-5.
        t34 = BADGE_ONE.replace("the file badge", "the f**i**le badge", 1)
        code, out, err = run_doc(t34)
        self.assertEqual((code, err), (1, ""), out)
        self.assertIn(exact_e1_5("req.md", lineno(t34, "| R-BADGE-001 |"), "R-BADGE-001", "file"), out.splitlines())

        # Markup-split hostile word over**sized** and markup-split surface word in hostile If do not satisfy E1-5.
        for label, row in (
            ("split-hostile", "| R-IMPORT-008 | If the file is over**sized**, then the system shall reject it. [US-1] | 1/1 | a mutant that accepts huge files |"),
            ("split-surface-in-if", "| R-IMPORT-008 | If the f**i**le is oversized, then the system shall reject it. [US-1] | 1/1 | a mutant that accepts huge files |"),
        ):
            with self.subTest(case=label):
                lines = P4_R783718.splitlines()
                idx = max(i for i, ln in enumerate(lines) if ln.startswith("| R-"))
                lines.insert(idx + 1, row)
                text = "\n".join(lines) + "\n"
                code, out, err = run_doc(text)
                self.assertEqual((code, err), (1, ""), out)
                self.assertIn(exact_e1_5("req.md", lineno(text, "| R-IMPORT-001 |"), "R-IMPORT-001", "file"), out.splitlines())

        # T-27 split waiver marker, split trust stem, and split input verb r**e**ads.
        waiver_cases = (
            ("T-27-waiver", BADGE_ONE, "E1-5: no *out*side input in R-BADGE-001 — the word file names a display badge."),
            ("split-trust", BADGE_ONE, "E1-5: no outside input in R-BADGE-001 — files come from tr**ust**ed export."),
            ("split-verb", BADGE_ONE.replace("The system shall display the file badge in the status bar.",
                                             "When the tool r**e**ads the file, the system shall show the count.", 1),
             "E1-5: no outside input in R-BADGE-001 — the word file names a display badge."),
        )
        for label, base, ruling in waiver_cases:
            with self.subTest(case=label):
                text = base.replace("## Slice", "## Rulings\n\n" + ruling + "\n\n## Slice", 1)
                code, out, err = run_doc(text)
                self.assertEqual((code, err), (1, ""), out)
                self.assertIn(exact_e1_5("req.md", lineno(text, "| R-BADGE-001 |"), "R-BADGE-001", "file"), out.splitlines())


if __name__ == "__main__":
    unittest.main()
