"""Tests for Increment 3: E1-8, E1-7, E1-11, E0-3 slice budget, E2-1/E2-2 stubs, E1-10 examples, E2-4/E2-6 interfaces/owners, E2-3 extract rulings, E0-2 UI prototype."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

TESTS = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(TESTS), "scripts")
sys.path.insert(0, TESTS)
import standin_codewire  # noqa: E402
import toy  # noqa: E402
import toy_full  # noqa: E402


def _write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _run(root, script, *args):
    return subprocess.run(
        [sys.executable, "-I", "-B", os.path.join(SCRIPTS, script), *args],
        cwd=root, env=toy.isolated_env(), capture_output=True, text=True, encoding="utf-8",
    )


class ReqRulesExtraTest(unittest.TestCase):
    def _base_batch(self):
        root = tempfile.mkdtemp(prefix="df-req-extra-")
        self.addCleanup(toy.rmtree_force, root)
        _write(root, ".dev-flow/00-increments.md", toy_full.PLAN)
        _write(root, ".dev-flow/inc-1/01-requirements.md", toy.REQ)
        return root

    def test_e1_8_shall_in_definitions_fails(self):
        root = self._base_batch()
        _write(root, ".dev-flow/inc-1/01-requirements.md",
               toy.REQ + "\n## Definitions\n\nA gauge shall mean a dial readout.\n")
        res = _run(root, "req_lint.py", ".dev-flow/inc-1/01-requirements.md")
        self.assertEqual(res.returncode, 1)
        self.assertIn("FAIL E1-8", res.stdout)

    def test_e1_7_message_emission_requires_literal_or_waiver(self):
        root = self._base_batch()
        bad = toy.REQ.replace(
            "the system shall mark the gauge invalid.",
            "the system shall emit an error message.",
        )
        _write(root, ".dev-flow/inc-1/01-requirements.md", bad)
        res = _run(root, "req_lint.py", ".dev-flow/inc-1/01-requirements.md")
        self.assertEqual(res.returncode, 1)
        self.assertIn("FAIL E1-7 R-GAUGE-004", res.stdout)

        # Adding backtick pattern clears E1-7
        good = toy.REQ.replace(
            "the system shall mark the gauge invalid.",
            "the system shall emit an error message `ERR: out of range`.",
        )
        _write(root, ".dev-flow/inc-1/01-requirements.md", good)
        self.assertEqual(_run(root, "req_lint.py", ".dev-flow/inc-1/01-requirements.md").returncode, 0)

        # Or E1-7 waiver in 03-rulings.md clears E1-7
        _write(root, ".dev-flow/inc-1/01-requirements.md", bad)
        _write(root, ".dev-flow/inc-1/03-rulings.md",
               "# Rulings\n\nE1-7: R-GAUGE-004 \u2014 exact text comes from upstream platform catalog.\n")
        self.assertEqual(_run(root, "req_lint.py", ".dev-flow/inc-1/01-requirements.md").returncode, 0)

    def test_e1_11_platform_input_requires_plan_assumption_or_waiver(self):
        root = self._base_batch()
        bad = toy.REQ.replace(
            "If a reading is out of range,",
            "If a symlink target is missing,",
        )
        _write(root, ".dev-flow/inc-1/01-requirements.md", bad)
        res = _run(root, "req_lint.py", ".dev-flow/inc-1/01-requirements.md")
        self.assertEqual(res.returncode, 1)
        self.assertIn("FAIL E1-11 R-GAUGE-004", res.stdout)

        _write(root, ".dev-flow/inc-1/03-rulings.md",
               "# Rulings\n\nE1-11: R-GAUGE-004 \u2014 symlink probe runs during increment two setup.\n")
        self.assertEqual(_run(root, "req_lint.py", ".dev-flow/inc-1/01-requirements.md").returncode, 0)

    def test_e0_3_slice_budget_over_four_files(self):
        root = self._base_batch()
        five = toy.REQ + "| extra_a | gaugekit/a.py | R-GAUGE-001 |\n| extra_b | gaugekit/b.py | R-GAUGE-002 |\n"
        _write(root, ".dev-flow/inc-1/01-requirements.md", five)
        res = _run(root, "req_lint.py", ".dev-flow/inc-1/01-requirements.md")
        self.assertEqual(res.returncode, 1)
        self.assertIn("FAIL E0-3", res.stdout)

        # Budget ruling waives >4 files
        _write(root, ".dev-flow/inc-1/03-rulings.md",
               "# Rulings\n\nBudget: 5 files \u2014 cohesive five-module refactor approved by operator.\n")
        self.assertEqual(_run(root, "req_lint.py", ".dev-flow/inc-1/01-requirements.md").returncode, 0)

        # Or Group column splits into <=4 per group
        os.remove(os.path.join(root, ".dev-flow/inc-1/03-rulings.md"))
        grouped = toy.REQ.replace(
            "| Function | File | Requirements |\n|---|---|---|\n"
            "| render_needle | gaugekit/dial.py | R-GAUGE-001, R-GAUGE-002 |\n"
            "| hold_reading | gaugekit/pipeline.py | R-GAUGE-003 |\n"
            "| mark_invalid | gaugekit/marks.py | R-GAUGE-004, R-GAUGE-005 |",
            "| Function | File | Requirements | Group |\n|---|---|---|---|\n"
            "| render_needle | gaugekit/dial.py | R-GAUGE-001, R-GAUGE-002 | A |\n"
            "| hold_reading | gaugekit/pipeline.py | R-GAUGE-003 | A |\n"
            "| mark_invalid | gaugekit/marks.py | R-GAUGE-004 | A |\n"
            "| extra_a | gaugekit/a.py | R-GAUGE-005 | B |\n"
            "| extra_b | gaugekit/b.py | R-GAUGE-005 | B |",
        )
        _write(root, ".dev-flow/inc-1/01-requirements.md", grouped)
        self.assertEqual(_run(root, "req_lint.py", ".dev-flow/inc-1/01-requirements.md").returncode, 0)


class DesignAndGraphGatesTest(unittest.TestCase):
    def _toy_at_e1(self):
        root = tempfile.mkdtemp(prefix="df-design-")
        self.addCleanup(toy.rmtree_force, root)
        t = toy_full.prepared(root, ("E0", "E1"))
        return root, t, toy_full.standin()

    def test_e2_1_uncommitted_stub_and_design_dir_code_fail(self):
        root, _, cw = self._toy_at_e1()
        # Clean at E1 -> graph_check PASS
        res = _run(root, "graph_check.py", "--codewire", cw, ".dev-flow", "inc-1")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        # Uncommitted source file at pre-code E2 -> FAIL
        _write(root, "gaugekit/stub.py", "def todo(): pass\n")
        res = _run(root, "graph_check.py", "--codewire", cw, ".dev-flow", "inc-1")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("uncommitted source/manifest change", res.stdout)
        os.remove(os.path.join(root, "gaugekit/stub.py"))

        # Stub file inside .dev-flow/inc-1/ -> FAIL
        _write(root, ".dev-flow/inc-1/draft.rs", "fn stub() {}\n")
        res = _run(root, "graph_check.py", "--codewire", cw, ".dev-flow", "inc-1")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("code or manifest stub", res.stdout)

    def test_e1_10_example_data_ref_and_e2_4_interfaces_and_e0_2_ui(self):
        root, _, cw = self._toy_at_e1()
        # Missing data: reference -> FAIL
        _write(root, ".dev-flow/inc-1/graph.md", standin_codewire.GRAPH + "\n- data: examples/sample.json\n")
        res = _run(root, "graph_check.py", "--codewire", cw, ".dev-flow", "inc-1")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("E1-10", res.stdout)

        # Create non-empty example data -> PASS
        _write(root, ".dev-flow/inc-1/examples/sample.json", '{"angle": 90}\n')
        res = _run(root, "graph_check.py", "--codewire", cw, ".dev-flow", "inc-1")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        # Non-none Shared interfaces + UI scope require interfaces.md + UI prototype
        plan = toy_full.PLAN.replace(
            "| inc-1 | US-1, US-2 | The dial follows the reading and marks a bad one | 1 | none |",
            "| inc-1 | US-1, US-2 | Build dashboard web ui for dial readings | 1 | gauge_api |",
        )
        _write(root, ".dev-flow/00-increments.md", plan)
        res = _run(root, "graph_check.py", "--codewire", cw, ".dev-flow", "inc-1")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("E2-4", res.stdout)
        self.assertIn("E0-2", res.stdout)

        _write(root, ".dev-flow/inc-1/interfaces.md", "# Shared interfaces\n\nGauge API exposes render_needle contract.\n")
        _write(root, ".dev-flow/inc-1/ui-proto.html", "<html><body>Dial</body></html>\n")
        _write(root, ".dev-flow/inc-1/03-rulings.md",
               toy_full.RULINGS + "\nUI prototype: `.dev-flow/inc-1/ui-proto.html` \u2014 dark high-contrast dial layout chosen.\n")
        res = _run(root, "graph_check.py", "--codewire", cw, ".dev-flow", "inc-1")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_e2_3_blocking_extract_finding_requires_ruling(self):
        root = tempfile.mkdtemp(prefix="df-ext-rul-")
        self.addCleanup(toy.rmtree_force, root)
        sys.path.insert(0, SCRIPTS)
        import design_checks  # noqa: E402
        ext = os.path.join(root, ".dev-flow/inc-2/extract/extract.json")
        _write(root, ".dev-flow/inc-2/extract/extract.json", json.dumps({
            "marks": [], "graph_nodes": [{"name": "a"}], "calls": [],
            "findings": [
                {"kind": "info_edge", "node": "a"},
                {"kind": "drift_missing", "node": "render_needle"},
            ],
            "parse_failures": [],
        }))
        gaps = design_checks.extract_ruling_gaps(ext, os.path.join(root, ".dev-flow"), "inc-2")
        self.assertEqual(len(gaps), 1)
        self.assertIn("render_needle", gaps[0])

        _write(root, ".dev-flow/inc-2/extract/RULING.md",
               "# Extract ruling\n\nrender_needle moved to dial module intentionally.\n")
        self.assertEqual(design_checks.extract_ruling_gaps(ext, os.path.join(root, ".dev-flow"), "inc-2"), [])


if __name__ == "__main__":
    unittest.main()
