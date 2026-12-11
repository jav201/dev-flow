"""graph_check.py (E2-3, E2-5, E2-6; F5, F6, F7): the good toy graph passes with its exact counts; each rule has a known-bad
state made by ONE asserted change of the good one, expected by tag and subject with exit 1. The Code-Wire lint is the stand-in
of standin_codewire.py (the real tool is another repository and is not in CI)."""
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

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


class ExtractFault(unittest.TestCase):
    def fault(self, text, names=()):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "extract.json")
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            return graph_check.extract_fault(path, names)

    def test_good_extract_has_no_fault(self):
        """E2-3 / F6: the good form has no fault."""
        self.assertEqual(self.fault(json.dumps(GOOD_EXTRACT)), "")

    def test_each_key_must_be_a_list(self):
        """E2-3 / F6: a missing key or a non-list is a fault, one per key."""
        for key in graph_check.LIST_KEYS:
            self.assertIn(key, self.fault(json.dumps({k: v for k, v in GOOD_EXTRACT.items() if k != key})))
            self.assertIn(key, self.fault(json.dumps(dict(GOOD_EXTRACT, **{key: "x"}))))

    def test_typed_empty_lists_are_a_fault(self):
        """E2-3 / F6 (R-2): an extract with the five keys, each an empty list, names no node: a fault, with or without nodes owed."""
        typed = {k: [] for k in graph_check.LIST_KEYS}
        for names in ((), NODES):
            self.assertIn("graph_nodes", self.fault(json.dumps(typed), names))

    def test_node_items_need_a_string_name(self):
        """E2-3 / F6 (R-2): an item of graph_nodes that is not an object or has no string name is a fault."""
        for item in ("a", 3, {"module": "m"}, {"name": 5}):
            with self.subTest(item=item):
                self.assertIn("graph_nodes", self.fault(json.dumps(dict(GOOD_EXTRACT, graph_nodes=[item]))))

    def test_first_missing_node_is_named(self):
        """E2-3 / F6 (R-2): a node the lint parsed that the extract does not name is a fault naming the first one; all named is none."""
        self.assertEqual(self.fault(json.dumps(GOOD_EXTRACT), list(NODES)), "")
        self.assertIn("ghost_gauge", self.fault(json.dumps(GOOD_EXTRACT), ["hold_reading", "ghost_gauge", "other"]))
        self.assertNotIn("other", self.fault(json.dumps(GOOD_EXTRACT), ["hold_reading", "ghost_gauge", "other"]))

    def test_not_an_object_and_missing_file(self):
        """E2-3 / F6: a list is not an object; a missing file is a fault, never an exception."""
        self.assertEqual(self.fault("[]"), "is not a JSON object")
        self.assertIn("cannot be read", graph_check.extract_fault(os.path.join("no", "such", "file.json")))


GOOD_NODE = {"name": "a", "reqs": [f"R-GAUGE-00{n}" for n in range(1, 6)], "examples": ["x"]}


class Hardening(GraphBase, unittest.TestCase):
    """Oracle-control additions: each test below fails on a one-line mutant of graph_check.py that the tests above let live."""

    def parse_lint(self, parse):
        return self.lint(f"json.dump({parse!r}, open(sys.argv[3], 'w'))\n")

    def in_root(self):
        old = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, old)

    def test_good_node_alone_passes(self):
        """E2-6 / F7 (twin of the shape tests): the one-node parse used below, with nothing broken, passes."""
        code, out, _ = self.run_gc(cw=self.parse_lint({"nodes": [GOOD_NODE], "unread": []}))
        self.assertEqual(code, 0, out)

    def test_each_defect_of_the_parse_is_another_shape(self):
        """E2-5 / F5: no `unread` key, a node with no name, a non-string in `reqs`, `examples` that is not a list and a node that is
        not an object are each the shape gap, never read loosely and never a crash."""
        bad = {"no unread key": {"nodes": [GOOD_NODE]},
               "node without name": {"nodes": [{k: v for k, v in GOOD_NODE.items() if k != "name"}], "unread": []},
               "req that is a number": {"nodes": [dict(GOOD_NODE, reqs=GOOD_NODE["reqs"] + [7])], "unread": []},
               "examples as text": {"nodes": [dict(GOOD_NODE, examples="x")], "unread": []},
               "node that is text": {"nodes": [GOOD_NODE, "a"], "unread": []}}
        for what, parse in bad.items():
            with self.subTest(what=what):
                code, out, err = self.run_gc(cw=self.parse_lint(parse))
                self.assertEqual((code, err), (1, ""), out)
                self.gap(out, "GRAPH", "the lint's parse has a shape this check does not know")

    def test_lint_runs_isolated(self):
        """E2-5 / F5: the lint runs under `python -I`: a lint that refuses to run unless isolated is satisfied."""
        body = ("if not sys.flags.isolated:\n    sys.exit(3)\n"
                f"json.dump({{'nodes': [{GOOD_NODE!r}], 'unread': []}}, open(sys.argv[3], 'w'))\n")
        code, out, _ = self.run_gc(cw=self.lint(body))
        self.assertEqual(code, 0, out)

    def test_lint_runs_with_stdin_closed(self):
        """E2-5 / F5: the lint's stdin is closed: a lint that reads stdin to the end finishes although the caller keeps its own stdin
        open (an inherited stdin would hang it)."""
        body = f"sys.stdin.read()\njson.dump({{'nodes': [{GOOD_NODE!r}], 'unread': []}}, open(sys.argv[3], 'w'))\n"
        cw = self.lint(body)
        p = subprocess.Popen([sys.executable, "-I", GRAPH, "--codewire", cw, ".dev-flow", "inc-1"], cwd=self.root,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for pipe in (p.stdin, p.stdout, p.stderr):
            self.addCleanup(pipe.close)
        self.addCleanup(p.kill)
        self.assertEqual(p.wait(timeout=30), 0, p.stdout.read())

    def test_lint_runs_for_at_most_120_seconds(self):
        """E2-5 / F5: the lint is given a 120 s limit, no shell."""
        seen = {}
        real = subprocess.run

        def spy(*args, **kw):
            seen.update(kw, argv=args[0])
            return real(*args, **kw)
        with mock.patch.object(graph_check.subprocess, "run", spy):
            graph_check.run_lint(os.path.join(self.cw, "tools", "codewire_lint.py"), os.path.join(self.root, ".dev-flow/inc-1/graph.md"))
        self.assertEqual(seen["timeout"], 120)
        self.assertIsNot(seen.get("shell"), True)

    def test_lint_timeout_is_a_gap_never_a_pass(self):
        """E2-5 / F5: a lint that outlasts its limit leaves a gap in the increment's check (no parse is not a pass)."""
        self.in_root()
        lint = os.path.join(self.cw, "tools", "codewire_lint.py")
        with mock.patch.object(graph_check.subprocess, "run", side_effect=subprocess.TimeoutExpired("lint", 120)):
            gaps, _ = graph_check.check(lint, ".dev-flow", "inc-1")
        self.assertTrue(any("the lint timed out" in g for g in gaps), gaps)

    def test_lint_that_cannot_start_is_a_gap_never_a_pass(self):
        """E2-5 / F5: a lint the system cannot start leaves a gap in the increment's check."""
        self.in_root()
        lint = os.path.join(self.cw, "tools", "codewire_lint.py")
        with mock.patch.object(graph_check.subprocess, "run", side_effect=OSError(2, "No such file")):
            gaps, _ = graph_check.check(lint, ".dev-flow", "inc-1")
        self.assertTrue(any("the lint cannot start" in g for g in gaps), gaps)

    def test_lint_lines_on_stderr_are_carried(self):
        """E2-5 / F5: the gap of a failing lint carries what the lint wrote on stderr too (a traceback lives there)."""
        out = self.bad("the lint exited 1", cw=self.lint("print('boom on stderr', file=sys.stderr)\nsys.exit(1)\n"))
        self.gap(out, "GRAPH", "lint: boom on stderr")

    def test_requirements_that_are_not_utf8_are_a_gap(self):
        """E2-6 / F7: a requirements file that is not UTF-8 is a gap naming it, never a crash."""
        with open(os.path.join(self.root, self.req), "wb") as f:
            f.write(b"\xff\xfe broken\n")
        code, out, err = self.run_gc()
        self.assertEqual((code, err), (1, ""), out)
        self.gap(out, "GRAPH", "01-requirements.md cannot be read", "not valid UTF-8")

    def test_plan_gap_with_the_increment_listed_is_a_gap(self):
        """E2-3 / F6: a plan that fails plan_check but still lists inc-1 (orders 2 where 1 is owed) is a gap of this check, and the
        gap is the plan's, not `not an increment`."""
        self.put(".dev-flow/00-increments.md", PLAN.format(rows=ONE.replace("| 1 |", "| 2 |")))
        out = self.bad("00-increments.md")
        self.assertNotIn("is not an increment", out)

    def test_every_extract_key_must_be_a_list(self):
        """E2-3 / F6: each of marks, graph_nodes, calls, findings, parse_failures is required, named here and not read from the
        script (a key dropped from the script's own tuple must not drop its check)."""
        for key in ("marks", "graph_nodes", "calls", "findings", "parse_failures"):
            with self.subTest(key=key):
                data = {k: v for k, v in GOOD_EXTRACT.items() if k != key}
                with open(os.path.join(self.root, "x.json"), "w", encoding="utf-8") as f:
                    json.dump(data, f)
                self.assertEqual(graph_check.extract_fault(os.path.join(self.root, "x.json")), f"has no list under {key}")


if __name__ == "__main__":
    unittest.main()
