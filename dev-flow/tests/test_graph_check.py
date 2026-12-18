"""graph_check.py (E2-3, E2-5, E2-6; F5, F6, F7): the good toy graph passes with its exact counts; each rule has a known-bad
state made by ONE asserted change of the good one, expected by tag and subject with exit 1. The Code-Wire lint is the stand-in
of standin_codewire.py (the real tool is another repository and is not in CI)."""
import json
import os
import sys
import unittest

import standin_codewire as W
import test_stage_checks as S

GRAPH = os.path.join(S.SKILL, "scripts", "graph_check.py")
sys.path.insert(0, os.path.join(S.SKILL, "scripts"))
import graph_check  # noqa: E402

PLAN = """\
# Increments

| Increment | Stories | Scope | Order | Shared interfaces |
|---|---|---|---|---|
{rows}

## Read-back

This plan sets out the gauge kit increments and verifies its premises.

## Assumptions

| Assumption | Probe | Observed output | Verdict | Ruling |
|---|---|---|---|---|
| Gauge package exposes dial helper | `gaugekit/dial.py:1` | Line 1 defines `render_needle` | TRUE | n/a |
| Pipeline keeps the last reading | `gaugekit/pipeline.py:1` | Line 1 defines `hold_reading` | TRUE | n/a |
| Marks module flags bad values | `gaugekit/marks.py:1` | Line 1 defines `mark_invalid` | TRUE | n/a |
"""
ONE = "| inc-1 | US-1, US-2 | The dial | 1 | none |"
TWO = "| inc-0 | US-1 | The pipeline | 1 | none |\n| inc-1 | US-2 | The dial | 2 | none |"
NODES = ("render_needle", "hold_reading", "mark_invalid")
GOOD_EXTRACT = {"marks": [], "graph_nodes": [{"module": "gaugekit/x.py", "name": n} for n in NODES], "calls": [], "findings": [{"n": 1}, {"n": 2}], "parse_failures": []}
LAST = "graph_check: 3 node(s), 4 example(s), 5 requirement(s), 0 gap(s) · PASS"


class GraphBase(S.Toy):
    def setUp(self):
        super().setUp()
        self.cw = W.install(os.path.join(self.root, "cw"))
        self.put(".dev-flow/00-increments.md", PLAN.format(rows=ONE))
        self.put(".dev-flow/inc-1/graph.md", W.GRAPH)

    def put(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def run_gc(self, inc="inc-1", cw=None, *extra):
        args = ["--codewire", cw or self.cw] if cw != "" else []
        return self.sh([sys.executable, "-I", GRAPH, *args, *extra, ".dev-flow", inc])

    def bad(self, *needles, inc="inc-1", cw=None):
        code, out, _ = self.run_gc(inc, cw)
        self.assertEqual(code, 1, out)
        self.gap(out, "GRAPH", *needles)
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        return out

    def lint(self, body):
        """A stand-in variant: a lint with another behaviour, in its own checkout folder."""
        tools = os.path.join(self.root, "cw2", "tools")
        os.makedirs(tools, exist_ok=True)
        with open(os.path.join(tools, "codewire_lint.py"), "w", encoding="utf-8", newline="\n") as f:
            f.write("import json, sys\n" + body)
        return os.path.join(self.root, "cw2")

    def graph_edit(self, fn):
        self.edit(".dev-flow/inc-1/graph.md", fn)


class GoodState(GraphBase, unittest.TestCase):
    def test_good_graph_passes_with_exact_counts(self):
        """E2-6 / F7: the good toy passes; its counts and last line are exact."""
        code, out, _ = self.run_gc()
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        self.assertEqual(json.loads(lines[-2][7:]), {"nodes": 3, "examples": 4, "req": 5, "extract": 0})
        self.assertEqual(lines[-1], LAST)

    def test_withdrawn_requirement_needs_no_node(self):
        """E2-6 / F7: R-GAUGE-006 is withdrawn in the toy and no node names it; the good state shows that is no gap."""
        code, out, _ = self.run_gc()
        self.assertEqual(code, 0, out)
        self.assertNotIn("R-GAUGE-006", out)


class UsageAndLint(GraphBase, unittest.TestCase):
    def test_no_codewire_option_is_usage_error(self):
        """E2-5 / F5: without --codewire there is no lint to run: exit 2, never PASS."""
        code, out, _ = self.run_gc(cw="")
        self.assertEqual(code, 2)
        self.assertNotIn("PASS", out)

    def test_checkout_without_lint_exits_2_with_no_pass(self):
        """E2-5 / F5: a --codewire folder without the lint fails closed: exit 2, the message, no PASS anywhere."""
        empty = os.path.join(self.root, "nolint")
        os.makedirs(empty)
        code, out, err = self.run_gc(cw=empty)
        self.assertEqual(code, 2)
        self.assertIn("graph_check: no Code-Wire lint at", err)
        self.assertIn("--arg codewire=<folder>", err)
        self.assertNotIn("PASS", out + err)

    def test_line_the_lint_does_not_read_is_a_gap(self):
        """E2-5 / F5: any line the lint does not read fails the graph; the gap carries the lint's line."""
        self.graph_edit(lambda t: t.replace("module: gaugekit/dial.py\n", "module: gaugekit/dial.py\nstray words here\n"))
        out = self.bad("the lint exited 1")
        self.gap(out, "GRAPH", "lint:", "not read: stray words here")

    def test_missing_graph_is_a_gap(self):
        """E2-5 / F5: no graph.md is a gap, not a skipped check."""
        os.remove(os.path.join(self.root, ".dev-flow/inc-1/graph.md"))
        self.bad("graph.md is missing")

    def test_parse_of_another_shape_is_a_gap(self):
        """E2-5 / F5: a lint whose parse has another shape is refused, never read loosely."""
        cw = self.lint("json.dump({'nodes': 'many', 'unread': []}, open(sys.argv[3], 'w'))\n")
        self.bad("the lint's parse has a shape this check does not know", cw=cw)

    def test_node_without_reqs_list_is_another_shape(self):
        """E2-5 / F5: one node with a string for `reqs` is another shape."""
        cw = self.lint("json.dump({'nodes': [{'name': 'a', 'reqs': 'R-1', 'examples': ['x']}], 'unread': []}, open(sys.argv[3], 'w'))\n")
        self.bad("shape this check does not know", cw=cw)

    def test_lint_exit_zero_without_json_is_a_gap(self):
        """E2-5 / F5: a lint that exits 0 and writes no parse proves nothing: a gap."""
        cw = self.lint("print('all good')\n")
        out = self.bad("the lint wrote no parse", cw=cw)
        self.gap(out, "GRAPH", "lint: all good")

    def test_unread_in_the_parse_is_a_gap_even_when_exit_is_zero(self):
        """E2-5 / F5: a non-empty `unread` fails even if the lint's exit code says 0."""
        cw = self.lint("json.dump({'nodes': [], 'unread': [{'line': 3, 'text': 'odd'}]}, open(sys.argv[3], 'w'))\n")
        self.bad("not read by the lint: {'line': 3, 'text': 'odd'}", cw=cw)

    def test_lint_that_cannot_run_is_a_gap(self):
        """E2-5 / F5: a lint with a syntax error exits non-zero: a gap, never a pass."""
        self.bad("the lint exited", cw=self.lint("this is not python\n"))


class Requirements(GraphBase, unittest.TestCase):
    def test_requirement_with_no_node_is_a_gap(self):
        """E2-6 / F7: an active requirement no node names fails."""
        self.graph_edit(lambda t: t.replace("req: R-GAUGE-004, R-GAUGE-005", "req: R-GAUGE-004"))
        self.bad("R-GAUGE-005 has no node with an example")

    def test_requirement_whose_only_node_has_no_example_is_a_gap(self):
        """E2-6 / F7: a node with no example does not cover its requirement."""
        self.graph_edit(lambda t: t.replace("examples: (T-3) last `5` -> held `5`\n", ""))
        self.bad("R-GAUGE-003 has no node with an example")

    def test_requirements_file_without_active_requirement_is_a_gap(self):
        """E2-6 / F7: a requirements file with nothing active inspects nothing: a gap."""
        self.edit(self.req, lambda t: "# Empty\n")
        self.bad("has no active requirement")

    def test_missing_requirements_file_is_a_gap(self):
        """E2-6 / F7: no 01-requirements.md is a gap."""
        os.remove(os.path.join(self.root, self.req))
        self.bad("01-requirements.md cannot be read")


class Extraction(GraphBase, unittest.TestCase):
    def two(self):
        self.put(".dev-flow/00-increments.md", PLAN.format(rows=TWO))
        self.put(".dev-flow/inc-0/graph.md", W.GRAPH)

    def extract(self, data):
        self.put(".dev-flow/inc-1/extract/extract.json", data if isinstance(data, str) else json.dumps(data))

    def test_earlier_graph_with_extract_passes_and_counts_findings(self):
        """E2-3 / F6: the good twin: an earlier increment has a graph and a good extract.json; extract counts its findings."""
        self.two()
        self.extract(GOOD_EXTRACT)
        code, out, _ = self.run_gc()
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(out.splitlines()[-2][7:])["extract"], 2)

    def test_typed_empty_extract_is_a_gap(self):
        """E2-3 / F6 (R-2): the five lists, each empty, is no extraction of the earlier graph: a gap naming graph_nodes."""
        self.two()
        self.extract({k: [] for k in graph_check.LIST_KEYS})
        self.bad("extract.json", "graph_nodes")

    def test_extract_missing_one_node_is_a_gap_naming_it(self):
        """E2-3 / F6 (R-2): the extract holds two of the three nodes the lint parses from the earlier graph: a gap naming the third."""
        self.two()
        self.extract(dict(GOOD_EXTRACT, graph_nodes=[{"module": "m", "name": n} for n in NODES[:2]]))
        self.bad("extract.json", "misses the node mark_invalid")

    def test_lint_failure_on_the_earlier_graph_is_a_gap(self):
        """E2-3 / F6 (R-2): the lint cannot read the earlier graph: a gap on that graph, never a pass on the names it did not get."""
        self.two()
        self.extract(GOOD_EXTRACT)
        self.put(".dev-flow/inc-0/graph.md", "# no node here\n")
        self.bad("inc-0/graph.md", "the lint exited 1")

    def test_earlier_graph_without_extract_is_a_gap(self):
        """E2-3 / F6: an earlier increment has a graph.md and this one has no extract.json."""
        self.two()
        self.bad("extract/extract.json", "is missing")

    def test_extract_with_parse_failure_is_a_gap(self):
        """E2-3 / F6: a parse_failures entry fails the extraction."""
        self.two()
        self.extract(dict(GOOD_EXTRACT, parse_failures=[{"file": "a.py"}]))
        self.bad("extract.json", "1 parse failure(s)")

    def test_extract_that_is_not_json_is_a_gap(self):
        """E2-3 / F6: a typed or broken extract.json is refused."""
        self.two()
        self.extract("not json")
        self.bad("extract.json", "is not UTF-8 JSON")

    def test_earlier_increment_without_graph_needs_no_extract(self):
        """E2-3 / F6: the twin: the earlier increment has no graph.md, so no extract is due."""
        self.put(".dev-flow/00-increments.md", PLAN.format(rows=TWO))
        code, out, _ = self.run_gc()
        self.assertEqual(code, 0, out)

    def test_increment_missing_from_the_list_is_a_gap(self):
        """E2-3 / F6: <inc> that 00-increments.md does not list is a gap."""
        self.bad("inc-9 is not an increment", inc="inc-9")

    def test_plan_gap_is_a_gap_here(self):
        """E2-3 / F6: a plan that plan_check refuses is a gap of this check."""
        self.put(".dev-flow/00-increments.md", "# nothing\n")
        self.bad("00-increments.md")


if __name__ == "__main__":
    unittest.main()
