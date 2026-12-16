"""plan_check.py: checks the increment plan of a batch (E0-4, REC-6; failures F2, F26). Run it from the repository root.

  plan_check.py <batch> [--inc <name>]

Successive batches nest under `.dev-flow/<name>/` (`.dev-flow` for a single batch): any path component starting with `.dev-flow`
(case-insensitive) other than exact `.dev-flow` (such as `.dev-flow-v2`) is a gap (REC-6). Custom non-`.dev-flow` batch paths remain valid.

It reads <batch>/00-increments.md with md_lines.py, the closed line grammar: every reader finding (a tab, a comment, a tag, a
refused line) is a gap of this check, and every value is read in both readings of md_lines (what must hold, what must not).

The file holds exactly one table; any other table is a gap. Its header is exactly (case-insensitive, markup removed)
`Increment | Stories | Scope | Order | Shared interfaces`, with at least one data row. Per row:

  Increment          matches [a-z0-9][a-z0-9._-]*; each name once
  Stories            one or more story ids US-... (the id grammar of trace_check), separated by `, `, none twice in a cell
  Scope              not empty, not a placeholder (tbd, todo, n/a, none, pending, to be, fill in)
  Order              ASCII digits without a leading zero; the orders are exactly 1..N, each once
  Shared interfaces  not empty; `none` is an answer; a placeholder (tbd, todo, pending, to be, fill in) is a gap

--inc <name>: a gap unless <name> is a row. A missing or unreadable file is a gap.

Public function: increments(batch) -> (rows, gaps). rows: dicts {"name", "stories", "order"} in file order (order is an int, or
None when the cell is not digits); gaps: strings `<where>: <message>`.

Output: one line per gap `PLAN  <where>: <message>`; then `COUNTS {"increments": n, "stories": <distinct story ids>}`; then
`plan_check: <n> increment(s), <s> stor(ies), <g> gap(s) · PASS` (or FAIL).
Exit 0: no gap. 1: gaps. 2: usage error (no <batch>, a bad option).
"""
import argparse
import json
import os
import posixpath
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import md_lines  # noqa: E402
import trace_check as T  # noqa: E402

FILE = "00-increments.md"
HEADER = ("Increment", "Stories", "Scope", "Order", "Shared interfaces")
STORY = "US-" + T.ID.split("-", 1)[1]
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
STORIES_RE = re.compile(rf"^{STORY}(?:, {STORY})*$")
STORY_FIND_RE = re.compile(STORY)
ORDER_RE = re.compile(r"^[1-9][0-9]*$")
HEAD_RES = tuple(re.compile("^" + re.escape(h) + "$", re.I) for h in HEADER)


def value(rx, cell):
    """The text of a cell when it fits rx in both readings, else None."""
    return md_lines.readings(cell)[0] if md_lines.needs(rx, cell) else None


def judged(cell, record=False):
    """The placeholder fault of a cell in either reading, or None."""
    return next((p for p in map(lambda r: md_lines.placeholder(r, record=record), md_lines.readings(cell)) if p), None)


def header_gap(where, line):
    cells = md_lines.cells(line.text)
    if len(cells) == len(HEADER) and all(md_lines.needs(rx, c) for rx, c in zip(HEAD_RES, cells)):
        return None
    return f"{where}:{line.n}: the header is not `{' | '.join(HEADER)}`"


def stories_of(cell):
    ok = value(STORIES_RE, cell)
    if ok is None:
        return [], f"Stories '{cell}' is not one or more US- ids separated by ', '"
    ids = ok.split(", ")
    dup = sorted({i for i in ids if ids.count(i) > 1})
    return ids, (f"Stories repeats {', '.join(dup)}" if dup else None)


def row_faults(cells):
    """-> (row dict, [faults]) for one data row of five cells."""
    name = value(NAME_RE, cells[0])
    faults = [] if name else [f"Increment '{cells[0]}' is not [a-z0-9][a-z0-9._-]*"]
    ids, fault = stories_of(cells[1])
    faults += [fault] if fault else []
    if judged(cells[2]):
        faults.append(f"Scope {judged(cells[2])}")
    order = value(ORDER_RE, cells[3])
    if order is None:
        faults.append(f"Order '{cells[3]}' is not ASCII digits without a leading zero")
    if judged(cells[4], record=True):
        faults.append(f"Shared interfaces {judged(cells[4], record=True)}")
    return {"name": name or cells[0], "stories": ids, "order": int(order) if order else None}, faults


def set_gaps(where, rows):
    names = [r["name"] for r in rows]
    gaps = [f"{where}: increment '{n}' appears twice" for n in sorted({n for n in names if names.count(n) > 1})]
    orders = sorted(r["order"] for r in rows if r["order"] is not None)
    if orders != list(range(1, len(rows) + 1)):
        gaps.append(f"{where}: the orders are {', '.join(map(str, orders)) or 'none'}, not exactly 1..{len(rows)}")
    return gaps


def table_gaps(where, table):
    gaps = [g for g in [header_gap(where, table[0])] if g]
    if len(md_lines.cells(table[0].text)) != len(HEADER):
        return gaps, []
    data = [ln for ln in table[1:] if ln.role == "data"]
    if not data:
        return gaps + [f"{where}:{table[0].n}: the table has no data row"], []
    rows = []
    for line in data:
        if line.kind != "row":
            continue
        row, faults = row_faults(md_lines.cells(line.text))
        rows.append(row)
        gaps += [f"{where}:{line.n}: increment '{row['name']}': {f}" for f in faults]
    return gaps + set_gaps(where, rows), rows


def batch_path_gap(batch):
    """REC-6: refuse sibling `.dev-flow-*` batch folders; successive batches nest under `.dev-flow/<name>/`."""
    shown = batch.replace("\\", "/")
    parts = [p for p in posixpath.normpath(shown).split("/") if p and p != "."]
    bad = next((p for p in parts if p.lower().startswith(".dev-flow") and p != ".dev-flow"), None)
    if bad is None:
        return None
    return f"{shown}: sibling batch folder '{bad}' is not nested under .dev-flow/ (use .dev-flow/<name>)"


def increments(batch):
    """-> (rows, gaps) of <batch>/00-increments.md."""
    shown = batch.replace("\\", "/")
    where = f"{shown}/{FILE}"  # printed: `/` on every platform
    path_gap = batch_path_gap(batch)
    prefix = [path_gap] if path_gap else []
    try:
        lines, finds = md_lines.load(where)
    except UnicodeDecodeError:
        return [], prefix + [f"{where}: is not valid UTF-8"]
    except OSError as e:
        return [], prefix + [f"{where}: cannot be read ({e.strerror})"]
    gaps = prefix + [f"{where}:{n}: {msg}" for n, msg in finds]
    found = md_lines.tables(lines)
    if not found:
        return [], gaps + [f"{where}: holds no table"]
    gaps += [f"{where}:{t[0].n}: a second table: the file holds exactly one" for t in found[1:]]
    more, rows = table_gaps(where, found[0])
    return rows, gaps + more


def parse_args(argv):
    ap = argparse.ArgumentParser(prog="plan_check.py", allow_abbrev=False, description="check <batch>/00-increments.md (E0-4)")
    ap.add_argument("batch")
    ap.add_argument("--inc")
    try:
        return ap.parse_args(argv)
    except SystemExit as e:
        return e.code or 2


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = parse_args(sys.argv[1:] if argv is None else argv)
    if isinstance(a, int):
        return a
    rows, gaps = increments(a.batch)
    if a.inc is not None and a.inc not in [r["name"] for r in rows]:
        shown = a.batch.replace("\\", "/")
        gaps.append(f"{shown}/{FILE}: increment '{a.inc}' is not a row")
    stories = {s for r in rows for s in r["stories"]}
    for gap in gaps:
        print(f"PLAN  {gap}")
    print("COUNTS " + json.dumps({"increments": len(rows), "stories": len(stories)}))
    print(f"plan_check: {len(rows)} increment(s), {len(stories)} stor(ies), {len(gaps)} gap(s) · " + ("FAIL" if gaps else "PASS"))
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
