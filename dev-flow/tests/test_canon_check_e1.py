"""canon_check.py stage E1 and CLI usage (E1-13, F25): requirement id uniqueness against the file itself,
sibling increments in the same batch, and formal definitions in REQUIREMENTS.md (with E1 ruling override)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import toy_full  # noqa: E402

SCRIPT = os.path.join(HERE, os.pardir, "scripts", "canon_check.py")

REQ_INC1 = """\
# Requirements, increment 1

## User stories

**US-1.** As an operator, I want alerts logged, so that incidents are visible.

## Requirements

### R-ALERT-001 Log threshold breach

- **Story:** US-1
- **Statement:** When a reading exceeds the limit, the system shall log an alert.
- **Pass threshold:** >= 1
- **Negative control:** a mutant that drops the alert log

### R-ALERT-002 Clear alert

- **Story:** US-1
- **Statement:** When the reading returns below the limit, the system shall clear the alert.
- **Pass threshold:** >= 1
- **Negative control:** a mutant that keeps the alert set
"""

CANON_FORMAL = """\
# Gauge Kit — Canonical Requirements

## User stories

**US-1.** As an operator, I want exports clean, so that audits pass.

## Export & Format

### R-EXP-001 CSV header

- **Story:** US-1
- **Statement:** When exporting CSV, the system shall emit a header row.
- **Pass threshold:** >= 1
- **Negative control:** a mutant that drops the header

| Id | Requirement | Pass threshold | Negative control |
|---|---|---|---|
| R-EXP-002 | When exporting JSON, the system shall emit valid JSON. [US-1] | >= 1 | a mutant that drops commas |

**R-EXP-003** The system shall flush exports on close.

- **R-EXP-004** — Withdrawn
"""


class CanonE1(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.write(".dev-flow/v2/inc-1/01-requirements.md", REQ_INC1)

    def write(self, rel, text):
        path = os.path.join(self.root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def run_check(self, *args):
        argv = [sys.executable, "-I", "-B", SCRIPT] + list(args)
        p = subprocess.run(argv, cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout, p.stderr

    def e1(self, canon="REQUIREMENTS.md", batch=".dev-flow/v2", inc="inc-1"):
        return self.run_check("--stage", "E1", "--canon", canon, "--batch", batch, "--inc", inc)

    def test_first_batch_without_canon_passes(self):
        """E1-13: a repo's first batch has no REQUIREMENTS.md yet and passes E1 with 0 collisions."""
        code, out, err = self.e1()
        self.assertEqual((code, err), (0, ""), out)
        lines = out.splitlines()
        self.assertEqual(json.loads(lines[-2][7:]), {"collisions": 0})
        self.assertEqual(lines[-1], "canon_check: E1, 2 active req(s), 0 collision(s), 0 gap(s) · PASS")

    def test_disjoint_canon_and_bare_bullet_canon_pass(self):
        """E1-13: disjoint formal canon ids pass; bare bullet lists (non-formal placeholders) do not block E1."""
        self.write("REQUIREMENTS.md", CANON_FORMAL + "\n- R-ALERT-001\n")
        code, out, _ = self.e1()
        self.assertEqual(code, 0, out)
        self.assertTrue(out.splitlines()[-1].endswith("· PASS"))

    def test_internal_duplicate_id_fails(self):
        """E1-13: defining the same requirement id twice inside 01-requirements.md fails E1."""
        dup = REQ_INC1 + "\n### R-ALERT-001 Duplicate title\n\n- **Story:** US-1\n"
        self.write(".dev-flow/v2/inc-1/01-requirements.md", dup)
        code, out, _ = self.e1()
        self.assertEqual(code, 1, out)
        self.assertIn("duplicate requirement definition 'R-ALERT-001'", out)
        self.assertIn("first defined at line 9", out)

    def test_sibling_increment_collision_fails(self):
        """E1-13: two increments in the same batch defining the same active requirement id fail E1."""
        self.write(".dev-flow/v2/inc-2/01-requirements.md", REQ_INC1.replace("R-ALERT-002", "R-ALERT-003"))
        code, out, _ = self.e1()
        self.assertEqual(code, 1, out)
        self.assertIn("requirement id 'R-ALERT-001' is already defined in sibling increment 'inc-2'", out)

    def test_formal_canon_collisions_fail_across_all_definition_forms(self):
        """E1-13 / F25: heading, bold/backtick heading, list item, table row, bold lead, and withdrawn defs all collide."""
        extra = (
            "\n### **R-EXP-005** Bold heading\n"
            "\n### `R-EXP-006` Code heading\n"
            "\n- `R-EXP-007`: Backtick bullet\n"
            "\n1. **R-EXP-008** Numbered bold item\n"
        )
        self.write("REQUIREMENTS.md", CANON_FORMAL + extra)
        for rid in ("R-EXP-001", "R-EXP-002", "R-EXP-003", "R-EXP-004",
                    "R-EXP-005", "R-EXP-006", "R-EXP-007", "R-EXP-008"):
            with self.subTest(rid=rid):
                self.write(".dev-flow/v2/inc-1/01-requirements.md", REQ_INC1.replace("R-ALERT-001", rid))
                code, out, _ = self.e1()
                self.assertEqual(code, 1, out)
                self.assertIn(f"requirement id '{rid}' is already defined in REQUIREMENTS.md:", out)

    def test_e1_ruling_overrides_canon_collision_while_other_stages_do_not(self):
        """E1-13: Stage=E1 with Ruling fixed/removed overrides collision; E3, empty, deferred, or rejected fails."""
        self.write("REQUIREMENTS.md", CANON_FORMAL)
        self.write(".dev-flow/v2/inc-1/01-requirements.md", REQ_INC1.replace("R-ALERT-001", "R-EXP-001"))
        ruling_head = "# Rulings\n\n| Id | Stage | Severity | Ruling | Where |\n|---|---|---|---|---|\n"
        for bad_row in (
            "| R-EXP-001 | E3 | MINOR | fixed | `REQUIREMENTS.md` |\n",
            "| R-EXP-001 | E1 | MINOR |  | `REQUIREMENTS.md` |\n",
            "| R-EXP-001 | E1 | MINOR | deferred | `REQUIREMENTS.md` |\n",
            "| R-EXP-001 | E1 | MINOR | rejected | `REQUIREMENTS.md` |\n",
        ):
            self.write(".dev-flow/v2/inc-1/03-rulings.md", ruling_head + bad_row)
            self.assertEqual(self.e1()[0], 1, bad_row)
        self.write(".dev-flow/v2/inc-1/03-rulings.md", ruling_head + "| R-EXP-001 | E1 | MINOR | fixed | `REQUIREMENTS.md` |\n")
        code, out, _ = self.e1()
        self.assertEqual(code, 0, out)
        self.assertIn("0 collision(s), 0 gap(s) · PASS", out)

    def test_fenced_blocks_empty_file_bom_and_trailing_slash_inc(self):
        """B2 / m2: closed fences ignored; unclosed fence or empty req file fails closed; BOM and inc-1/ work."""
        self.write("REQUIREMENTS.md", "# Canon\n\n```markdown\n### R-ALERT-001 Example in code fence\n```\n")
        self.assertEqual(self.e1(inc="inc-1/")[0], 0)
        self.write("REQUIREMENTS.md", "# Canon\n\n```markdown\n### R-ALERT-001 Unclosed\n")
        code, out, _ = self.e1()
        self.assertEqual(code, 1, out)
        self.assertIn("unclosed code fence", out)
        self.write("REQUIREMENTS.md", "\ufeff### R-ALERT-001 BOM collision\n")
        self.assertEqual(self.e1()[0], 1)
        self.write("REQUIREMENTS.md", CANON_FORMAL)
        self.write(".dev-flow/v2/inc-1/01-requirements.md", "# Empty requirements\n")
        code, out, _ = self.e1()
        self.assertEqual(code, 1, out)
        self.assertIn("no active requirement", out)

    def test_non_utf8_and_missing_files_fail_closed(self):
        """E1-13: missing requirements file or non-UTF-8 canon fails cleanly with exit 1."""
        self.assertEqual(self.e1(inc="missing")[0], 1)
        with open(os.path.join(self.root, "REQUIREMENTS.md"), "wb") as f:
            f.write(b"\xff\xfe bad utf8")
        code, out, _ = self.e1()
        self.assertEqual(code, 1, out)
        self.assertIn("is not valid UTF-8", out)

    def test_usage_errors_exit_2(self):
        """CLI contract: missing required flags, E1 without --inc, END with --inc, unknown or duplicate flags exit 2."""
        bad_calls = [
            [],
            ["--stage", "E1", "--canon", "REQUIREMENTS.md", "--batch", ".dev-flow/v2"],
            ["--stage", "END", "--canon", "REQUIREMENTS.md", "--batch", ".dev-flow/v2", "--inc", "inc-1"],
            ["--stage", "E2", "--canon", "REQUIREMENTS.md", "--batch", ".dev-flow/v2", "--inc", "inc-1"],
            ["--stage", "E1", "--canon", "", "--batch", ".dev-flow/v2", "--inc", "inc-1"],
            ["--stage", "E1", "--canon", "R.md", "--canon", "R.md", "--batch", ".dev-flow", "--inc", "inc-1"],
            ["--stage", "E1", "--canon", "R.md", "--batch", ".dev-flow", "--inc", "inc-1", "--extra", "x"],
        ]
        for argv in bad_calls:
            with self.subTest(argv=argv):
                code, _, err = self.run_check(*argv)
                self.assertEqual(code, 2, err)
                self.assertIn("usage:", err)


class E1WiredStage(unittest.TestCase):
    def test_e1_canon_wired_through_run_checks(self):
        """E1-13 / F25: colliding formal canon id fails `run_checks.py --stage E1` on E1-canon; `--arg canon=` reaches it."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        t = toy_full.prepared(tmp.name, ("E0",))
        cw = toy_full.standin()
        custom = os.path.join(tmp.name, "CUSTOM-CANON.md")
        with open(custom, "w", encoding="utf-8", newline="\n") as f:
            f.write("# Canon\n\n## Dial\n\n### R-GAUGE-001 Already taken\n")
        code, out, _ = toy_full.stage(tmp.name, t, "E1", cw, "--arg", "canon=CUSTOM-CANON.md")
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL E1-canon ")
        self.assertIn("requirement id 'R-GAUGE-001' is already defined in CUSTOM-CANON.md:5", out)


if __name__ == "__main__":
    unittest.main()
