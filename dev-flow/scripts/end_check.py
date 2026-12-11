"""end_check.py: checks the end of a batch (END-2, END-6; failure F5). Run it from the repository root.

  end_check.py --codewire <checkout> --canon <file> <batch>

<batch> is the batch folder (`.dev-flow` for a single batch). It checks, in this order:

  1 the increment plan: plan_check.increments(<batch>); its gaps are gaps here
  2 each listed increment has <batch>/<name>/01-requirements.md, and each folder of <batch> that holds a 01-requirements.md is in
    the list (so the files the END trace reads are exactly the planned increments)
  3 each listed increment has a sealed PASS record of each of E1, E2, E4 and E5, and a record of E3 that exists is PASS too:
    stage_record.stage_fault(<skill folder>, <stage>, <name>, <batch>/stages); a fault is the gap `<name>: stage <id> <fault>`
    (a FAIL record of any of these stages is a gap; the skill folder is the parent of this script's folder)
  4 <batch>/extract/extract.json passes graph_check.extract_fault (END-2) with the node names the lint at <checkout> parses from
    the graph of every listed increment (a lint failure is a gap)
  5 <batch>/05-corrections.md exists and is not empty (a batch with no failure writes the line `No failures.`)
  6 <file> (the canon) is not inside <batch> (`the canon is a file of the batch`); a canon that does not exist is left to the trace

Output: one line per gap `END  <where>: <message>`; then `COUNTS {"increments": n, "records": <records read and passed>}`; then
`end_check: <n> increment(s), <r> record(s), <g> gap(s) · PASS` (or FAIL).
Exit 0: no gap. 1: gaps. 2: usage error (the three arguments are owed) or no lint at <checkout>.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_check  # noqa: E402
import plan_check  # noqa: E402
import stage_record  # noqa: E402

SKILL = os.path.dirname(HERE)


def folder_gaps(batch, names):
    """Gaps between the listed increments and the folders that hold a requirements file (check 2)."""
    gaps = []
    for name in names:
        path = os.path.join(batch, name, "01-requirements.md")
        if not os.path.isfile(path):
            gaps.append(f"{path}: is missing for the listed increment {name}")
    try:
        found = sorted(d for d in os.listdir(batch) if os.path.isfile(os.path.join(batch, d, "01-requirements.md")))
    except OSError as e:
        return gaps + [f"{batch}: cannot be listed ({e.strerror})"]
    gaps += [f"{os.path.join(batch, d)}: holds 01-requirements.md but is not an increment of 00-increments.md" for d in found if d not in names]
    return gaps


def record_gaps(batch, names):
    """-> (gaps, number of records read and passed) (check 3)."""
    gaps, passed = [], 0
    records = os.path.join(batch, "stages")
    for name in names:
        for stage in ("E1", "E2", "E3", "E4", "E5"):
            if stage == "E3" and not os.path.exists(stage_record.record_path(records, stage, name)):
                continue
            fault = stage_record.stage_fault(SKILL, stage, name, records)
            if fault:
                gaps.append(f"{batch}/stages: {name}: stage {stage} {fault}")
            else:
                passed += 1
    return gaps, passed


def canon_gaps(batch, canon):
    """Check 6: the canon is not a file of the batch."""
    root, path = os.path.realpath(batch), os.path.realpath(canon)
    return [f"{canon}: the canon is a file of the batch"] if os.path.commonpath([root, path]) == root else []


def node_names(lint, batch, names):
    """-> (node names of every listed increment's graph, gaps)."""
    found, gaps = [], []
    for name in names:
        graph = os.path.join(batch, name, "graph.md")
        if not os.path.isfile(graph):
            gaps.append(f"{graph}: is missing for the listed increment {name}")
            continue
        got, bad = graph_check.graph_names(lint, graph)
        found += got
        gaps += bad
    return found, gaps


def file_gaps(batch, nodes):
    """Checks 4 and 5: the extraction list and the corrections record."""
    gaps = []
    extract = os.path.join(batch, "extract", "extract.json")
    fault = graph_check.extract_fault(extract, nodes)
    if fault:
        gaps.append(f"{extract}: {fault}")
    corrections = os.path.join(batch, "05-corrections.md")
    if not os.path.isfile(corrections):
        gaps.append(f"{corrections}: is missing (a batch with no failure writes `No failures.`)")
    elif os.path.getsize(corrections) == 0 or not _text(corrections).strip():
        gaps.append(f"{corrections}: is empty (a batch with no failure writes `No failures.`)")
    return gaps


def _text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def check(lint, batch, canon):
    """-> (gaps, counts)."""
    rows, gaps = plan_check.increments(batch)
    names = [r["name"] for r in rows]
    gaps = gaps + folder_gaps(batch, names)
    more, passed = record_gaps(batch, names)
    nodes, lint_gaps = node_names(lint, batch, names)
    owed = () if lint_gaps else nodes
    gaps = gaps + more + lint_gaps + file_gaps(batch, owed) + canon_gaps(batch, canon)
    return gaps, {"increments": len(names), "records": passed}


def options(args):
    """-> (codewire, canon, batch) of `--codewire X --canon Y <batch>` in any order, or None."""
    given, rest, i = {}, [], 0
    while i < len(args):
        if args[i] in ("--codewire", "--canon") and i + 1 < len(args) and args[i] not in given:
            given[args[i]] = args[i + 1]
            i += 2
        elif args[i].startswith("-"):
            return None
        else:
            rest.append(args[i])
            i += 1
    return (given["--codewire"], given["--canon"], rest[0]) if len(given) == 2 and len(rest) == 1 else None


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    given = options(sys.argv[1:] if argv is None else argv)
    if given is None:
        print("usage: end_check.py --codewire <checkout> --canon <file> <batch>", file=sys.stderr)
        return 2
    codewire, canon, batch = given
    lint = os.path.join(codewire, "tools", "codewire_lint.py")
    if not os.path.isfile(lint):
        print(f"end_check: no Code-Wire lint at {lint}: pass the checkout with --arg codewire=<folder>", file=sys.stderr)
        return 2
    gaps, counts = check(lint, batch.rstrip("/") or batch, canon)
    for gap in gaps:
        print(f"END  {gap}")
    print("COUNTS " + json.dumps(counts))
    print(f"end_check: {counts['increments']} increment(s), {counts['records']} record(s), {len(gaps)} gap(s) · "
          + ("FAIL" if gaps else "PASS"))
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
