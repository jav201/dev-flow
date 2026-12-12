"""rulings_check.py: checks the rulings record of an increment (E3-5, F8). Run it from the repository root.

  rulings_check.py --stage E3 <batch>/<inc>

It reads <batch>/<inc>/03-rulings.md with md_lines.py, the closed line grammar: a reader finding (a tab, a comment, a tag, a refused
line) is a gap, and every value is read in both readings. The text outside the table is free. A missing file is a gap.

The file holds at most one table (a second one is a gap). Its header is exactly `Id | Stage | Severity | Ruling | Where`
(case-insensitive, markup removed). Every row, whatever its stage:

  Id        `F-<digits>` (a review finding) or a requirement id (HLR-, LLR-, R-) with an optional `/<digits>` (a negative control)
  Stage     exactly one of E1, E3, E4, E5; the pair (Id, Stage) once
  Severity  exactly one of BLOCKER, MAJOR, MINOR
  Ruling    empty, or exactly one of fixed, removed, rejected, deferred, equivalent; `equivalent` only on a negative-control id
  Where     empty only for MINOR; when filled, not a placeholder (tbd, todo, n/a, none, pending, to be, fill in)

--stage E3 (the only stage the CLI takes): the rows whose Stage is E3 are the findings. With none, the file must hold the text line
exactly `E3: no findings.`; with findings, that line is a gap. Gaps of the stage: a finding with an empty Ruling; a BLOCKER or MAJOR
ruled `deferred` (it is still open); a BLOCKER or MAJOR with an empty Where.

Public function: rulings(folder) -> (rows, gaps). rows: dicts {"id", "stage", "severity", "ruling", "where", "n"} for every data row
(cell text as read, line number n); gaps: strings `<where>: <message>` for the table and the rows, not for a stage.

Output: one line per gap `RULING  <where>: <message>`; then `COUNTS {"findings": <E3 rows>, "major": <E3 BLOCKER or MAJOR rows>,
"ruled": <E3 rows with a ruling>}`; then `rulings_check: <f> finding(s), <m> major, <r> ruled, <g> gap(s) · PASS` (or FAIL).
Exit 0: no gap. 1: gaps. 2: usage error (no folder, a stage other than E3).
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import md_lines  # noqa: E402
import trace_check as T  # noqa: E402

FILE = "03-rulings.md"
HEADER = ("Id", "Stage", "Severity", "Ruling", "Where")
HEAD_RES = tuple(re.compile("^" + re.escape(h) + "$", re.I) for h in HEADER)
ID_RE = re.compile(r"^(?:F-[0-9]+|(?:HLR|LLR|R)-" + T.ID.split("-", 1)[1] + r"(?:/[0-9]+)?)$")
STAGE_RE = re.compile(r"^(?:E1|E3|E4|E5)$")
SEVERITY_RE = re.compile(r"^(?:BLOCKER|MAJOR|MINOR)$")
RULING_RE = re.compile(r"^(?:fixed|removed|rejected|deferred|equivalent)$")
NO_FINDINGS_RE = re.compile(r"^E3: no findings\.$")
NO_FINDINGS = "E3: no findings."


def vocab(rx, cell):
    """The text of a cell when it fits rx in both readings, else None."""
    return md_lines.readings(cell)[0] if md_lines.needs(rx, cell) else None


def row_faults(row, cells):
    """The faults of one row (all stages): a list of messages."""
    faults = []
    for key, rx, what in (("id", ID_RE, "is not F-<digits> or <requirement id>[/<digits>]"),
                          ("stage", STAGE_RE, "is not one of E1, E3, E4, E5"),
                          ("severity", SEVERITY_RE, "is not one of BLOCKER, MAJOR, MINOR")):
        if not vocab(rx, cells[HEADER.index(key.capitalize())]):
            faults.append(f"{key.capitalize()} '{row[key]}' {what}")
    if row["ruling"] and not vocab(RULING_RE, cells[3]):
        faults.append(f"Ruling '{row['ruling']}' is not empty or one of fixed, removed, rejected, deferred, equivalent")
    elif row["ruling"] == "equivalent" and row["id"].startswith("F-"):
        faults.append("Ruling 'equivalent' is only for a negative-control id, not a review finding")
    if row["where"] and any(md_lines.placeholder(r) for r in md_lines.readings(cells[4])):
        faults.append("Where is a placeholder")
    if not row["where"] and row["severity"] != "MINOR":
        faults.append(f"Where is empty on a {row['severity']} row (only MINOR may leave it empty)")
    return faults


def table_gaps(where, table):
    """-> (rows, gaps) of the one table."""
    head = md_lines.cells(table[0].text)
    if len(head) != len(HEADER) or not all(md_lines.needs(rx, c) for rx, c in zip(HEAD_RES, head)):
        return [], [f"{where}:{table[0].n}: the header is not `{' | '.join(HEADER)}`"]
    rows, gaps, seen = [], [], set()
    for line in (ln for ln in table[1:] if ln.role == "data" and ln.kind == "row"):
        cells = md_lines.cells(line.text)
        r = [md_lines.readings(c)[0] for c in cells]
        row = {"id": r[0], "stage": r[1], "severity": r[2], "ruling": r[3], "where": r[4], "n": line.n}
        rows.append(row)
        pair = (row["id"], row["stage"])
        if pair in seen:
            gaps.append(f"{where}:{line.n}: row '{row['id']}' Stage '{row['stage']}' appears twice")
        seen.add(pair)
        gaps += [f"{where}:{line.n}: row '{row['id']}' Stage '{row['stage']}': {f}" for f in row_faults(row, cells)]
    return rows, gaps


def read(folder):
    """-> (rows, gaps, lines) of <folder>/03-rulings.md; lines is [] when the file cannot be read."""
    where = os.path.join(folder, FILE)
    try:
        lines, finds = md_lines.load(where)
    except UnicodeDecodeError:
        return [], [f"{where}: is not valid UTF-8"], []
    except OSError as e:
        return [], [f"{where}: cannot be read ({e.strerror})"], []
    gaps = [f"{where}:{n}: {msg}" for n, msg in finds]
    found, rows = md_lines.tables(lines), []
    gaps += [f"{where}:{t[0].n}: a second table: the file holds at most one" for t in found[1:]]
    if found:
        rows, more = table_gaps(where, found[0])
        gaps += more
    return rows, gaps, lines


def rulings(folder):
    """-> (rows, gaps) of <folder>/03-rulings.md, for mutant_check."""
    rows, gaps, _ = read(folder)
    return rows, gaps


def stage_gaps(where, rows, lines):
    """The gaps of stage E3 on top of the structural ones."""
    found = [r for r in rows if r["stage"] == "E3"]
    said = [ln for ln in lines if ln.kind == "text" and md_lines.needs(NO_FINDINGS_RE, ln.text)]
    gaps = []
    if not found and not said:
        gaps.append(f"{where}: no E3 row and no line `{NO_FINDINGS}`: a stage with no finding says so")
    if found and said:
        gaps.append(f"{where}:{said[0].n}: the line `{NO_FINDINGS}` stands with {len(found)} E3 row(s)")
    for r in found:
        subject = f"{where}:{r['n']}: finding '{r['id']}'"
        if not r["ruling"]:
            gaps.append(f"{subject}: has no ruling")
        if r["severity"] in ("BLOCKER", "MAJOR") and r["ruling"] == "deferred":
            gaps.append(f"{subject}: is a {r['severity']} ruled deferred, so it is still open")
    return gaps, found


def parse_args(argv):
    ap = argparse.ArgumentParser(prog="rulings_check.py", allow_abbrev=False, description="check <batch>/<inc>/03-rulings.md (E3-5)")
    ap.add_argument("--stage", required=True, choices=("E3",))
    ap.add_argument("folder")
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
    rows, gaps, lines = read(a.folder)
    found = []
    if lines:
        more, found = stage_gaps(os.path.join(a.folder, FILE), rows, lines)
        gaps += more
    counts = {"findings": len(found), "major": sum(r["severity"] in ("BLOCKER", "MAJOR") for r in found),
              "ruled": sum(bool(r["ruling"]) for r in found)}
    for gap in gaps:
        print(f"RULING  {gap}")
    print("COUNTS " + json.dumps(counts))
    print(f"rulings_check: {counts['findings']} finding(s), {counts['major']} major, {counts['ruled']} ruled, "
          f"{len(gaps)} gap(s) · " + ("FAIL" if gaps else "PASS"))
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
