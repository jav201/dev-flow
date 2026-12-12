"""The extraction-fault and hardening cases of graph_check.py, split from test_graph_check.py to keep each module short."""

import json
import os
import subprocess
import sys
import unittest
from unittest import mock

from test_graph_check import GOOD_EXTRACT, GRAPH, GraphBase, NODES, ONE, PLAN, graph_check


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
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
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


if __name__ == '__main__':
    unittest.main()
