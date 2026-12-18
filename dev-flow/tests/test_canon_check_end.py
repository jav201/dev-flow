"""canon_check.py stage END (END-3; failures F25, F26) and plan_check.py batch nesting (REC-6; failure F26): duplicate defs,
chronological batch headings, missing folded requirements/stories, subsystem allow-list, and wired END stage."""
import json
import os
import posixpath
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import toy_full  # noqa: E402
from tan_fixtures import ASSUMPTIONS_DELIM, ASSUMPTIONS_HEADER, ROW_FALSE, ROW_PATH, ROW_TRUE  # noqa: E402

CANON_SCRIPT = os.path.join(HERE, os.pardir, "scripts", "canon_check.py")
PLAN_SCRIPT = os.path.join(HERE, os.pardir, "scripts", "plan_check.py")

GOOD_REQ = """\
# Requirements, increment 1

## User stories

**US-1.** As an operator, I want gauge logs exported, so that audits pass.

## Requirements

### R-EXP-001 CSV export header

- **Story:** US-1
- **Statement:** When exporting CSV, the system shall emit a header row.
- **Pass threshold:** >= 1
- **Negative control:** a mutant that omits the header
"""

GOOD_CANON = """\
# Gauge Kit — Canonical Requirements

## Modules

| Module | Section |
|---|---|
| S1 | Export & Format |
| S2 | Batch Processing |

## User stories

**US-1.** As an operator, I want gauge logs exported, so that audits pass.

## S1 — Export & Format

### R-EXP-001 CSV export header

- **Story:** US-1
- **Statement:** When exporting CSV, the system shall emit a header row.
- **Pass threshold:** >= 1
- **Negative control:** a mutant that omits the header

## S2 — Batch Processing

## API v2 Endpoints

## OAuth 2.0 Flow
"""


class CanonEnd(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.write(".dev-flow/v2/inc-1/01-requirements.md", GOOD_REQ)
        self.write("REQUIREMENTS.md", GOOD_CANON)

    def write(self, rel, text):
        path = os.path.join(self.root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def run_canon(self, canon="REQUIREMENTS.md", batch=".dev-flow/v2"):
        argv = [sys.executable, "-I", "-B", CANON_SCRIPT, "--stage", "END", "--canon", canon, "--batch", batch]
        p = subprocess.run(argv, cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout, p.stderr

    def test_clean_subsystem_canon_passes_with_legitimate_subsystem_names(self):
        """END-3 / B1: subsystem titles ('Batch Processing', 'API v2 Endpoints') and reqs R-BATCH-001/R-INC-001 pass."""
        extra = (
            "\n### R-BATCH-001 Queue batch jobs\n\n- **Story:** US-1\n"
            "\n### R-INC-001 Increment counter\n\n- **Story:** US-1\n"
            "\n- R-EXP-001 — prose bullet reference is not a duplicate\n"
        )
        self.write("REQUIREMENTS.md", GOOD_CANON + extra)
        code, out, err = self.run_canon()
        self.assertEqual((code, err), (0, ""), out)
        lines = out.splitlines()
        self.assertEqual(json.loads(lines[-2][7:]), {"canon": 3, "canon_dups": 0, "batch_headings": 0})
        self.assertEqual(lines[-1], "canon_check: END, 3 canon req(s), 0 duplicate(s), 0 batch heading(s), 0 gap(s) · PASS")

    def test_duplicate_requirement_definitions_fail_across_forms(self):
        """END-3 / F25: repeating a requirement id in any heading/list/table/bold/bare form fails with both line numbers."""
        variants = (
            "\n### R-EXP-001 Second copy\n",
            "\n### **R-EXP-001** Bold heading\n",
            "\n### `R-EXP-001` Code heading\n",
            "\n| R-EXP-001 | Duplicate table row | >= 1 | mutant |\n",
            "\n**R-EXP-001** Duplicate bold lead.\n",
            "\n- `R-EXP-001`: Backtick bullet\n",
            "\n1. **R-EXP-001** Numbered item\n",
            "\n- R-EXP-001\n",
        )
        for extra in variants:
            with self.subTest(extra=extra.strip()):
                self.write("REQUIREMENTS.md", GOOD_CANON + extra)
                code, out, _ = self.run_canon()
                self.assertEqual(code, 1, out)
                self.assertIn("duplicate requirement definition 'R-EXP-001' (first defined at line 16)", out)

    def test_duplicate_user_story_definition_fails_while_story_references_pass(self):
        """END-3 / F25: defining US-1 twice fails; citing `- **Story:** US-1` in multiple requirements passes."""
        self.write("REQUIREMENTS.md", GOOD_CANON + "\n**US-1.** Duplicate story.\n")
        code, out, _ = self.run_canon()
        self.assertEqual(code, 1, out)
        self.assertIn("duplicate user story definition 'US-1' (first defined at line 12)", out)
        extra_req = "\n### R-EXP-002 JSON export\n\n- **Story:** US-1\n"
        self.write("REQUIREMENTS.md", GOOD_CANON + extra_req)
        self.assertEqual(self.run_canon()[0], 0)

    def test_chronological_batch_headings_fail(self):
        """END-3 / F26: leading, trailing, styled, indented, and compact batch/version/release/sprint/date headings fail."""
        bad_headings = (
            "## INC-1 — Core", "## INC1 — Compact", "## INC_1 — Underscore",
            "## V1.0 INC-1 — Export & Format", "## V2.4 INC-2 — Cloud",
            "## Batch v2 INC-1", "## Batch 3 — Alerts", "## Batch_2 — Export",
            "## Increment 2 — Search", "## v2.1 — Directory Creation",
            "## **V2.1** — History", "## [v2.1] History", "## History Persistence (v2.1)",
            "## Release 2.3 — Plugins", "## History — Release-2.3",
            "## Version-2.0 — History", "## Sprint 4 — Polish", "## History — Sprint 4",
            "## 2026-12-15 — Additions", "## History (2026-12-15)", "   ## Batch v2 INC-1",
        )
        for heading in bad_headings:
            with self.subTest(heading=heading):
                self.write("REQUIREMENTS.md", GOOD_CANON + f"\n{heading}\n")
                code, out, _ = self.run_canon()
                self.assertEqual(code, 1, out)
                self.assertIn("chronological batch/increment heading", out)

    def test_fences_indented_code_bom_and_empty_canon_fail_closed(self):
        """B2 / m2: closed fences ignored; unclosed fence, 4-space fence spoof, BOM heading, and empty canon fail."""
        self.write("REQUIREMENTS.md", GOOD_CANON + "\n```markdown\n## Batch v2 INC-1\n### R-EXP-001\n```\n")
        self.assertEqual(self.run_canon()[0], 0)
        self.write("REQUIREMENTS.md", GOOD_CANON + "\n    ```\n## Batch v2 INC-1\n")
        self.assertEqual(self.run_canon()[0], 1)
        self.write("REQUIREMENTS.md", GOOD_CANON + "\n```\n## Batch v2 INC-1\n")
        code, out, _ = self.run_canon()
        self.assertEqual(code, 1, out)
        self.assertIn("unclosed code fence", out)
        self.write("REQUIREMENTS.md", "\ufeff# V1.0 INC-1\n" + GOOD_CANON)
        self.assertEqual(self.run_canon()[0], 1)
        self.write("REQUIREMENTS.md", "")
        self.write(".dev-flow/v2/inc-1/01-requirements.md", "")
        code, out, _ = self.run_canon()
        self.assertEqual(code, 1, out)
        self.assertIn("no requirement (HLR-, LLR-, R-) defined", out)

    def test_missing_requirement_or_story_from_canon_fails(self):
        """END-3: an active batch requirement or batch story (when canon holds stories) absent from canon fails."""
        self.write("REQUIREMENTS.md", GOOD_CANON.replace("R-EXP-001", "R-OTHER-001"))
        code, out, _ = self.run_canon()
        self.assertEqual(code, 1, out)
        self.assertIn("active requirement 'R-EXP-001'", out)
        self.write("REQUIREMENTS.md", GOOD_CANON.replace("**US-1.**", "**US-99.**"))
        code, out, _ = self.run_canon()
        self.assertEqual(code, 1, out)
        self.assertIn("user story 'US-1'", out)

    def test_intra_batch_collision_and_missing_canon_fail(self):
        """END-3: colliding active ids across increments fail END; a missing canon file fails END."""
        self.write(".dev-flow/v2/inc-2/01-requirements.md", GOOD_REQ)
        code, out, _ = self.run_canon()
        self.assertEqual(code, 1, out)
        self.assertIn("requirement id 'R-EXP-001' collides with increment 'inc-1'", out)
        self.assertEqual(self.run_canon(canon="NO_SUCH.md")[0], 1)


class BatchNestingAndWiredEnd(unittest.TestCase):
    # 0.5.0 (T2, migration F-15): a plan needs `## Read-back` and `## Assumptions` to pass, so only REC-6 decides here.
    PLAN = ("# Increment plan\n\n| Increment | Stories | Scope | Order | Shared interfaces |\n|---|---|---|---|---|\n| inc-1 | US-1 | Core | 1 | none |\n"
            "\n## Read-back\n\nThis plan nests every batch under the dev-flow folder.\n\n## Assumptions\n\n"
            + "\n".join((ASSUMPTIONS_HEADER, ASSUMPTIONS_DELIM, ROW_TRUE, ROW_FALSE, ROW_PATH)) + "\n")

    def test_plan_check_refuses_sibling_dev_flow_folders_and_allows_nested(self):
        """REC-6 / F26: `.dev-flow` and `.dev-flow/v2` and `alt-batch` pass; `.dev-flow-v2`, `.dev-flow-v2.4`, `.dev-flow_2` fail."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for batch, want in ((".dev-flow", 0), (".dev-flow/v2", 0), ("alt-batch", 0),
                            (".dev-flow-v2", 1), (".dev-flow-v2.4", 1), (".dev-flow_2", 1),
                            (".Dev-Flow-v2", 1), ("./.dev-flow-v2/", 1)):
            with self.subTest(batch=batch):
                norm = posixpath.normpath(batch)
                folder = os.path.join(tmp.name, *norm.split("/"))
                os.makedirs(folder, exist_ok=True)
                with open(os.path.join(folder, "00-increments.md"), "w", encoding="utf-8", newline="\n") as f:
                    f.write(self.PLAN)
                p = subprocess.run([sys.executable, "-I", "-B", PLAN_SCRIPT, batch], cwd=tmp.name,
                                   capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(p.returncode, want, p.stdout + p.stderr)
                if want == 1:
                    self.assertIn("sibling batch folder", p.stdout)
                    self.assertIn("use .dev-flow/<name>", p.stdout)

    def test_e0_wired_refuses_sibling_dev_flow_folder(self):
        """REC-6 / F26: `run_checks.py --stage E0 --arg batch=.dev-flow-v2` fails on E0-plan."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        t = toy_full.prepared(tmp.name, ())
        cw = toy_full.standin()
        os.makedirs(os.path.join(tmp.name, ".dev-flow-v2"), exist_ok=True)
        with open(os.path.join(tmp.name, ".dev-flow-v2", "00-increments.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(self.PLAN)
        code, out, _ = toy_full.stage(tmp.name, dict(t, batch=".dev-flow-v2"), "E0", cw)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL E0-plan ")
        self.assertIn("sibling batch folder '.dev-flow-v2'", out)

    def test_end_canon_wired_through_run_checks(self):
        """END-3 / F25, F26: duplicate id or batch heading in REQUIREMENTS.md fails `run_checks.py --stage END` on END-canon."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        t = toy_full.prepared(tmp.name, ("E0", "E1", "E2", "E3", "E4", "E5"))
        cw = toy_full.standin()
        canon = os.path.join(tmp.name, "REQUIREMENTS.md")
        with open(canon, "a", encoding="utf-8", newline="\n") as f:
            f.write("\n## Batch v2 INC-1\n\n- R-GAUGE-001\n")
        toy_full.commit(tmp.name, "bad canon")
        code, out, _ = toy_full.stage(tmp.name, t, "END", cw)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL END-canon ")
        self.assertIn("chronological batch/increment heading 'Batch v2 INC-1'", out)
        self.assertIn("duplicate requirement definition 'R-GAUGE-001'", out)


if __name__ == "__main__":
    unittest.main()
