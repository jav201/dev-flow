"""plan_check.py: checks the increment plan of a batch (E0-4, REC-6; failures F2, F26). Run it from the repository root.

  plan_check.py <batch> [--inc <name>]

Successive batches nest under `.dev-flow/<name>/` (`.dev-flow` for a single batch): any path component starting with `.dev-flow`
(case-insensitive) other than exact `.dev-flow` (such as `.dev-flow-v2`) is a gap (REC-6). Custom non-`.dev-flow` batch paths remain valid.

It reads <batch>/00-increments.md with md_lines.py, the closed line grammar: every reader finding (a tab, a comment, a tag, a
refused line) is a gap of this check, and every value is read in both readings of md_lines (what must hold, what must not).

The file must be a regular file of at most 1048576 bytes and holds exactly two tables; any third table is a gap.
Table 1 header is `Increment | Stories | Scope | Order | Shared interfaces` (case-insensitive, markup removed), >= 1 row:

  Increment          matches [a-z0-9][a-z0-9._-]*; each name once
  Stories            one or more story ids US-... (the id grammar of trace_check), separated by `, `, none twice in a cell
  Scope              not empty, not a placeholder (tbd, todo, n/a, none, pending, to be, fill in)
  Order              ASCII digits without a leading zero; the orders are exactly 1..N, each once
  Shared interfaces  not empty; `none` is an answer; a placeholder (tbd, todo, pending, to be, fill in) is a gap

Sections: one `## Read-back` heading with no whole-value placeholder line outside code spans and at least one plain-text
line of >= 5 alphabetic words in both readings; one `## Assumptions` heading with Table 2 directly under it (only blank
lines between heading and header `Assumption | Probe | Observed output | Verdict | Ruling`), >= 3 rows. Per assumption:
Assumption >= 3 alphabetic words (not placeholder); Probe has a non-placeholder code span (>= 2 visible chars) or relative
path:line; Observed output is non-empty, not a whole-value placeholder or bare rubber-stamp outside code spans, and has a
digit, code span, or relative path:line; Verdict is TRUE, FALSE, or UNDECIDABLE; Ruling on FALSE/UNDECIDABLE is >= 3
alphabetic words and not a prefix placeholder (`none` fails; on TRUE only an active placeholder fails).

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
import hostile  # noqa: E402
import md_lines  # noqa: E402
import trace_check as T  # noqa: E402

FILE = "00-increments.md"
HEADER = ("Increment", "Stories", "Scope", "Order", "Shared interfaces")
ASSUMP_HEADER = ("Assumption", "Probe", "Observed output", "Verdict", "Ruling")
STORY = "US-" + T.ID.split("-", 1)[1]
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
STORIES_RE = re.compile(rf"^{STORY}(?:, {STORY})*$")
STORY_FIND_RE = re.compile(STORY)
ORDER_RE = re.compile(r"^[1-9][0-9]*$")
HEAD_RES = tuple(re.compile("^" + re.escape(h) + "$", re.I) for h in HEADER)
ASSUMP_HEAD_RES = tuple(re.compile("^" + re.escape(h) + "$", re.I) for h in ASSUMP_HEADER)
WHOLE_PLACEHOLDER_RE = re.compile(r"^(?:tbd|todo|n/a|na|none|pending|to\s+be|fill\s+in)\.?$", re.I)
OBS_PLACEHOLDER_RE = re.compile(
    r"^(?:tbd|todo|n/a|na|none|pending|to\s+be|fill\s+in|ok|yes|checked|verified|confirmed)\.?$", re.I)
PATH_LINE_RE = re.compile(
    r"(?<![A-Za-z0-9_./\\:~-])(?:\.?[A-Za-z0-9_-][A-Za-z0-9_.-]*/[A-Za-z0-9_./-]*[A-Za-z0-9_-]"
    r"|(?:[A-Za-z0-9_-]+\.)+[A-Za-z][A-Za-z0-9]{0,7}):[1-9][0-9]*(?:-[1-9][0-9]*)?(?![A-Za-z0-9_/-])")
DIGIT_RE = re.compile(r"[0-9]")
VERDICT_RE = re.compile(r"^(?:TRUE|FALSE|UNDECIDABLE)$")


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


def code_spans(s):
    """Return paired backtick code-span contents from a cell or line."""
    parts = s.split("`")
    return parts[:len(parts) - 1 + len(parts) % 2][1::2]


def has_code_span(s):
    """True when s holds a non-empty backtick code span."""
    return any(sp.strip() for sp in code_spans(s))


def section_lines(lines, title):
    """Find level-2 headings matching title in both readings, and return lines after the first up to the next heading."""
    rx = re.compile(r"^## " + re.escape(title) + r"$", re.I)
    hits = [(i, ln) for i, ln in enumerate(lines) if ln.kind == "heading" and md_lines.needs(rx, ln.text)]
    if not hits:
        return [], []
    start = hits[0][0] + 1
    end = next((i for i in range(start, len(lines)) if lines[i].kind == "heading"), len(lines))
    return [ln for _, ln in hits], lines[start:end]


def readback_gaps(where, lines):
    """Validate single ## Read-back heading, no whole-value placeholder line, and >= 1 line of >= 5 alphabetic words."""
    heads, body = section_lines(lines, "Read-back")
    if not heads:
        return [f"{where}: missing section Read-back"]
    gaps = [f"{where}:{h.n}: duplicate section Read-back" for h in heads[1:]]
    good = False
    for ln in body:
        if ln.kind != "text":
            continue
        text = md_lines.content(ln.text)
        if not has_code_span(text) and md_lines.forbids(WHOLE_PLACEHOLDER_RE, text):
            gaps.append(f"{where}:{ln.n}: Read-back is a placeholder")
        if min(hostile.alpha_words(r) for r in md_lines.readings(text)) >= 5:
            good = True
    if not good:
        gaps.append(f"{where}:{heads[0].n}: Read-back holds no plain-text line of at least 5 alphabetic words")
    return gaps


def probe_ok(cell):
    """True when Probe holds a non-placeholder code span (>= 2 visible chars) or relative path:line in both readings."""
    if any(len(sp.strip()) >= 2 and judged(sp) is None for sp in code_spans(cell)):
        return True
    return bool(md_lines.needs(PATH_LINE_RE, cell))


def assumption_row_faults(cells):
    """-> [faults] for one five-cell Assumptions row across both markup readings."""
    faults = []
    p0 = judged(cells[0])
    if p0:
        faults.append(f"Assumption {p0}")
    elif min(hostile.alpha_words(r) for r in md_lines.readings(cells[0])) < 3:
        faults.append("Assumption holds fewer than 3 alphabetic words")
    p1 = judged(cells[1])
    if p1:
        faults.append(f"Probe {p1}")
    elif not probe_ok(cells[1]):
        faults.append("Probe lacks a code-span command or path:line reference")
    span, reads = has_code_span(cells[2]), md_lines.readings(cells[2])
    if not span and not all(reads):
        faults.append("Observed output is empty")
    elif not span and md_lines.forbids(OBS_PLACEHOLDER_RE, cells[2]):
        faults.append("Observed output is a placeholder")
    elif not (span or md_lines.needs(DIGIT_RE, cells[2]) or md_lines.needs(PATH_LINE_RE, cells[2])):
        faults.append("Observed output lacks a digit, code span, or path:line reference")
    verdict = value(VERDICT_RE, cells[3])
    if verdict is None:
        faults.append(f"Verdict '{cells[3]}' is not one of TRUE, FALSE, UNDECIDABLE")
    elif verdict in ("FALSE", "UNDECIDABLE"):
        p4 = judged(cells[4], record=False)
        if p4:
            faults.append(f"Ruling {p4} on a {verdict} row")
        elif min(hostile.alpha_words(r) for r in md_lines.readings(cells[4])) < 3:
            faults.append(f"Ruling holds fewer than 3 alphabetic words on a {verdict} row")
    elif any(md_lines.placeholder(r, record=True) == "is a placeholder" for r in md_lines.readings(cells[4])):
        faults.append("Ruling is a placeholder on a TRUE row")
    return faults


def assumptions_gaps(where, lines, found):
    """Validate single ## Assumptions heading, 5-column table directly under it, >= 3 valid rows, and no third table."""
    heads, _ = section_lines(lines, "Assumptions")
    gaps = [f"{where}:{t[0].n}: a third table: the file holds exactly two" for t in found[2:]]
    if not heads:
        gaps.append(f"{where}: missing section Assumptions")
    else:
        gaps += [f"{where}:{h.n}: duplicate section Assumptions" for h in heads[1:]]
    if len(found) < 2:
        return gaps + [f"{where}: missing the Assumptions table"]
    table = found[1]
    if heads:
        hi = lines.index(heads[0]) if heads[0] in lines else heads[0].n - 1
        ti = lines.index(table[0]) if table[0] in lines else table[0].n - 1
        if ti <= hi or not all(ln.kind == "blank" for ln in lines[hi + 1:ti]):
            gaps.append(f"{where}:{table[0].n}: the Assumptions table must stand directly under Assumptions")
    hcells = md_lines.cells(table[0].text)
    if not (len(hcells) == len(ASSUMP_HEADER) and all(md_lines.needs(rx, c) for rx, c in zip(ASSUMP_HEAD_RES, hcells))):
        gaps.append(f"{where}:{table[0].n}: the header is not {' | '.join(ASSUMP_HEADER)}")
        if len(hcells) != len(ASSUMP_HEADER):
            return gaps
    data = [ln for ln in table[1:] if ln.role == "data"]
    if len(data) < 3:
        gaps.append(f"{where}:{table[0].n}: the Assumptions table holds {len(data)} row(s), needs at least 3")
    for idx, line in enumerate(data, 1):
        if line.kind == "row":
            gaps += [f"{where}:{line.n}: assumption {idx}: {f}" for f in assumption_row_faults(md_lines.cells(line.text))]
    return gaps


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
    fault = hostile.record_fault(where)
    if fault:
        return [], prefix + [f"{where}: {fault}"]
    try:
        lines, finds = md_lines.load(where)
    except UnicodeDecodeError:
        return [], prefix + [f"{where}: is not valid UTF-8"]
    except OSError as e:
        return [], prefix + [f"{where}: cannot be read ({e.strerror})"]
    gaps = prefix + [f"{where}:{n}: {msg}" for n, msg in finds]
    found = md_lines.tables(lines)
    more, rows = table_gaps(where, found[0]) if found else ([f"{where}: holds no table"], [])
    return rows, gaps + more + readback_gaps(where, lines) + assumptions_gaps(where, lines, found)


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
