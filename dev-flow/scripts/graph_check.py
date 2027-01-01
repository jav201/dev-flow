"""graph_check.py: checks the Code-Wire graph of an increment (E2-3, E2-5, E2-6; failures F5, F6, F7).

  graph_check.py --codewire <checkout> <batch> <inc>

`<checkout>` is a Code-Wire checkout: `<checkout>/tools/codewire_lint.py` must be a file, otherwise exit 2 with
`graph_check: no Code-Wire lint at <path>: pass the checkout with --arg codewire=<folder>` and nothing on stdout.
The lint runs as `python -I <lint> <batch>/<inc>/graph.md --json <file>` (no shell, stdin closed, 120 s). A non-zero exit,
a timeout or no JSON written is a gap that carries the lint's lines (E2-5: any line fails). The parse must be an object with
`nodes` (a list of objects with `name` str, `reqs` list of str, `examples` list) and `unread` (a list); another shape is the gap
`the lint's parse has a shape this check does not know`; a non-empty `unread` is a gap.

Every active requirement of `<batch>/<inc>/01-requirements.md` (ids by trace_check, withdrawn ones skipped) must be named in
`reqs` by at least one node whose `examples` is not empty (E2-6). A file with no active requirement is a gap (nothing inspected).

Extraction (E2-3): `plan_check.increments(<batch>)` gives the increments; its gaps are gaps here and `<inc>` must be in the list.
When an increment with a lower order has a `graph.md`, `<batch>/<inc>/extract/extract.json` must exist and pass
`extract_fault(path, names)`: a JSON object whose keys `marks`, `graph_nodes`, `calls`, `findings`, `parse_failures` are lists,
`parse_failures` is empty, `graph_nodes` is not empty and each of its items is an object with a string `name`, and every name in
`names` is among them (the reason names the first one missing). For E2 `names` are the nodes the lint parses from the graph of
each increment with a lower order (the lint runs on each; a lint failure there is a gap). `extract_fault` and `graph_names` are
public (end_check uses them).

Output: one line per gap `GRAPH  <where>: <message>`, then `COUNTS {"nodes", "examples", "req", "extract"}` (extract = findings
in extract.json, 0 when none is due), then `graph_check: <n> node(s), <e> example(s), <r> requirement(s), <g> gap(s) · PASS|FAIL`.
Exit 0: no gap. 1: gaps. 2: usage error or no lint.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design_checks  # noqa: E402
import trace_check as T  # noqa: E402

LIST_KEYS = ("marks", "graph_nodes", "calls", "findings", "parse_failures")
SHAPE = "the lint's parse has a shape this check does not know"


def extract_fault(path, names=()):
    """-> '' when `path` is a good extract.json that names every node of `names`, else one reason."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except OSError as e:
        return f"cannot be read: {e.strerror}"
    except ValueError:
        return "is not UTF-8 JSON"
    if not isinstance(data, dict):
        return "is not a JSON object"
    bad = [k for k in LIST_KEYS if not isinstance(data.get(k), list)]
    if bad:
        return "has no list under " + ", ".join(bad)
    if data["parse_failures"]:
        return f"has {len(data['parse_failures'])} parse failure(s)"
    nodes = data["graph_nodes"]
    if not nodes or not all(isinstance(n, dict) and isinstance(n.get("name"), str) for n in nodes):
        return "has an empty graph_nodes list or an item of it with no string name"
    have = {n["name"] for n in nodes}
    return next((f"misses the node {x} of the graph" for x in names if x not in have), "")


def run_lint(lint, graph):
    """-> (parse or None, gap messages). The lint runs once, alone, with its output captured."""
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "parse.json")
        try:
            run = subprocess.run([sys.executable, "-I", "-B", lint, graph, "--json", out], capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=120)
        except subprocess.TimeoutExpired:
            return None, ["the lint timed out after 120 s"]
        except OSError as e:
            return None, [f"the lint cannot start: {e.strerror}"]
        lines = [f"lint: {x}" for x in (run.stdout + run.stderr).splitlines() if x.strip()][:30]
        if run.returncode:
            return None, [f"the lint exited {run.returncode}"] + lines
        if not os.path.isfile(out):
            return None, ["the lint wrote no parse (no JSON)"] + lines
        try:
            with open(out, encoding="utf-8") as f:
                return json.load(f), []
        except (OSError, ValueError):
            return None, ["the lint's parse is not UTF-8 JSON"]


def node_ok(n):
    return (isinstance(n, dict) and isinstance(n.get("name"), str) and isinstance(n.get("examples"), list)
            and isinstance(n.get("reqs"), list) and all(isinstance(r, str) for r in n["reqs"]))


def shape_ok(parse):
    return (isinstance(parse, dict) and isinstance(parse.get("unread"), list) and isinstance(parse.get("nodes"), list)
            and all(node_ok(n) for n in parse["nodes"]))


def graph_names(lint, graph):
    """-> (node names the lint parsed from `graph`, gap messages); a lint failure is a gap and no names."""
    parse, found = run_lint(lint, graph)
    gaps = [f"{graph}: {m}" for m in found]
    if parse is not None and not shape_ok(parse):
        gaps.append(f"{graph}: {SHAPE}")
    if gaps or parse is None:
        return [], gaps
    return [n["name"] for n in parse["nodes"]], []


def active_reqs(path):
    """-> (active requirement ids, gap messages) of a requirements file."""
    try:
        blocks, gone, _ = T.parse([path])
    except (OSError, UnicodeDecodeError) as e:
        return [], [f"{path} cannot be read: {getattr(e, 'strerror', None) or 'not valid UTF-8'}"]
    active = sorted(i for i in blocks if i.startswith(T.REQ) and i not in gone)
    return active, ([] if active else [f"{path} has no active requirement: nothing to check"])


def parse_gaps(parse, graph, active):
    if not shape_ok(parse):
        return [f"{graph}: {SHAPE}"]
    gaps = [f"{graph}: not read by the lint: {u}" for u in parse["unread"]]
    named = {r for n in parse["nodes"] if n["examples"] for r in n["reqs"]}
    return gaps + [f"{graph}: {r} has no node with an example" for r in active if r not in named]


def extract_gaps(lint, batch, inc):
    """-> (gap messages, findings in extract.json, 0 when none is due)."""
    import plan_check
    rows, gaps = plan_check.increments(batch)
    mine = next((r for r in rows if r["name"] == inc), None)
    if mine is None:
        return gaps + [f"{inc} is not an increment of {batch}/00-increments.md"], 0
    order = mine["order"]
    earlier = [r["name"] for r in rows if order is not None and r["order"] is not None and r["order"] < order]
    graphs = [f"{batch}/{name}/graph.md" for name in earlier if os.path.isfile(f"{batch}/{name}/graph.md")]
    if not graphs:
        return gaps, 0
    names, lint_gaps = [], []
    for graph in graphs:
        got, bad = graph_names(lint, graph)
        names += got
        lint_gaps += bad
    if lint_gaps:
        return gaps + lint_gaps, 0
    path = f"{batch}/{inc}/extract/extract.json"
    fault = extract_fault(path, names) if os.path.isfile(path) else "is missing: an earlier increment has a graph (E2-3)"
    if fault:
        return gaps + [f"{path} {fault}"], 0
    with open(path, encoding="utf-8") as f:
        n_findings = len(json.load(f)["findings"])
    return gaps + design_checks.extract_ruling_gaps(path, batch, inc), n_findings


def check(lint, batch, inc):
    """-> (gaps, counts)."""
    where, graph = f"{batch}/{inc}", f"{batch}/{inc}/graph.md"
    active, gaps = active_reqs(where + "/01-requirements.md")
    counts = {"nodes": 0, "examples": 0, "req": len(active), "extract": 0}
    parse = None
    if not os.path.isfile(graph):
        gaps.append(f"{graph} is missing")
    else:
        parse, found = run_lint(lint, graph)
        gaps += [f"{graph}: {m}" for m in found]
        if parse is not None:
            gaps += parse_gaps(parse, graph, active)
            if shape_ok(parse):
                counts["nodes"] = len(parse["nodes"])
                counts["examples"] = sum(len(n["examples"]) for n in parse["nodes"])
    more, counts["extract"] = extract_gaps(lint, batch, inc)
    return gaps + more + design_checks.check_design(batch, inc, graph, parse if shape_ok(parse) else None), counts


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="graph_check.py")
    ap.add_argument("--codewire", required=True)
    ap.add_argument("batch")
    ap.add_argument("inc")
    a = ap.parse_args(argv)
    lint = os.path.join(a.codewire, "tools", "codewire_lint.py")
    if not os.path.isfile(lint):
        print(f"graph_check: no Code-Wire lint at {lint}: pass the checkout with --arg codewire=<folder>", file=sys.stderr)
        return 2
    try:
        gaps, counts = check(lint, a.batch.rstrip("/"), a.inc)
    except T.Fail as e:
        print(f"graph_check: {e}", file=sys.stderr)
        return 2
    for gap in gaps:
        print(f"GRAPH  {gap}")
    print("COUNTS " + json.dumps(counts))
    print(f"graph_check: {counts['nodes']} node(s), {counts['examples']} example(s), {counts['req']} requirement(s), "
          f"{len(gaps)} gap(s) · " + ("FAIL" if gaps else "PASS"))
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
