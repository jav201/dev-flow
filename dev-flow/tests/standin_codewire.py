"""Test support: a small stand-in for the Code-Wire lint, with the same CLI and exit codes, and a good graph for the toy.

  install(folder) writes <folder>/tools/codewire_lint.py and returns the folder.

The stand-in reads a graph text in the real notation: under `## Nodes`, blocks separated by a blank line (a name line, then
`key: value` lines; keys req, in, out, func, examples (repeatable), module). Any other line there is "not read". Other sections
are not judged. It prints `<graph>:<line>: not read: <text>` lines and a count line, writes the --json parse, and exits 1 when a
line is not read or there is no node.
"""
import os

GRAPH = """\
# Gauge kit graph

## Nodes

render_needle
req: R-GAUGE-001, R-GAUGE-002
in: float angle
out: float needle
func: turns the reading into a needle angle
examples: (T-1) angle `90` -> needle `90`
module: gaugekit/dial.py

hold_reading
req: R-GAUGE-003
in: float last
out: float held
func: keeps the last reading while the pipeline is paused
examples: (T-3) last `5` -> held `5`
module: gaugekit/pipeline.py

mark_invalid
req: R-GAUGE-004, R-GAUGE-005
in: float value
out: bool invalid
func: marks a reading that is out of range
examples: (T-4) value `-1` -> invalid True
examples: (T-5) value `3` -> invalid False
module: gaugekit/marks.py

## Edges

render_needle.needle ──▶ hold_reading.last
"""

LINT = '''\
import json
import sys

KEYS = ("req", "in", "out", "func", "examples", "module")


def parse(text):
    nodes, unread, cur, nodes_on = [], [], None, False
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("## "):
            nodes_on, cur = line == "## Nodes", None
        elif not nodes_on or line.startswith("# "):
            continue
        elif not line.strip():
            cur = None
        elif cur is None and ":" not in line:
            cur = {"name": line.strip(), "reqs": [], "examples": [], "in": None, "out": None, "func": None, "module": None}
            nodes.append(cur)
        elif cur is not None and line.partition(":")[0] in KEYS:
            key, _, value = line.partition(":")
            value = value.strip()
            if key == "req":
                cur["reqs"] += [r.strip() for r in value.split(",") if r.strip()]
            elif key == "examples":
                cur["examples"].append(value)
            else:
                cur[key] = value
        else:
            unread.append({"line": n, "text": line})
    return {"nodes": nodes, "unread": unread}


def main(argv):
    if not argv or (len(argv) not in (1, 3)) or (len(argv) == 3 and argv[1] != "--json"):
        print("usage: codewire_lint.py GRAPH.md [--json parse.json]", file=sys.stderr)
        return 2
    with open(argv[0], encoding="utf-8") as f:
        result = parse(f.read())
    if len(argv) == 3:
        with open(argv[2], "w", encoding="utf-8") as f:
            json.dump(result, f)
    for w in result["unread"]:
        print(f"{argv[0]}:{w['line']}: not read: {w['text']}")
    print(f"not read={len(result['unread'])} nodes={len(result['nodes'])}")
    if not result["nodes"]:
        print("no node: the text has no block in `## Nodes` that the parser can read")
    return 1 if result["unread"] or not result["nodes"] else 0


sys.exit(main(sys.argv[1:]))
'''


def install(folder):
    tools = os.path.join(folder, "tools")
    os.makedirs(tools, exist_ok=True)
    with open(os.path.join(tools, "codewire_lint.py"), "w", encoding="utf-8", newline="\n") as f:
        f.write(LINT)
    return folder
