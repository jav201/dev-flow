"""case_check.py: checks the test-case files of an increment (REC-2, F1). Run it from the repository root.

  case_check.py <batch>/<inc>

It reads every 02-test-cases*.md of that folder with md_lines.py, the closed line grammar (a reader finding is a gap; every value is
read in both readings). No such file is a gap. A result is never typed in a case file: it comes from the test run.
A line outside the tables (a list line, a paragraph, a heading) that names a requirement id (an HLR-, LLR- or R- id of trace_check,
with or without `/<n>`, in either reading) is the gap `a requirement is named outside the case tables: a result comes from the run`:
requirement ids live in the tables only; free text that names none is fine.

Every table of a case file is a case table. Its header is exactly `Case | Example | Test | Full or partial`, in this order
(case-insensitive, markup removed). A cell outside the four is the gap
`column '<x>' is not a case column: a result comes from the test run, never from a typed column (REC-2)`; four known names in
another order, one missing or one twice is the one gap `the header is not exactly Case | Example | Test | Full or partial`.
Per data row:

  case             `<requirement id>/<n>`: HLR-, LLR- or R- id of trace_check, `/`, ASCII digits
  full or partial  exactly `full` or `partial`
  test             no white space in it
  every cell       not empty (a column the grammar refuses still has its cells judged)

At least one data row over all the files. A file that cannot be read is a gap.

Output: one line per gap `CASES  <where>: <message>`; then `COUNTS {"cases": <data rows>}`; then
`case_check: <n> case(s) in <f> file(s), <g> gap(s) · PASS` (or FAIL).
Exit 0: no gap. 1: gaps. 2: usage error (not exactly one folder argument).
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import md_lines  # noqa: E402
import trace_check as T  # noqa: E402

COLUMNS = ("case", "example", "test", "full or partial")
COLUMN_RE = re.compile("^(?:" + "|".join(COLUMNS) + ")$", re.I)
CASE_RE = re.compile(r"^(?:HLR|LLR|R)-" + T.ID.split("-", 1)[1] + r"/[0-9]+$")
OUTSIDE_RE = re.compile(r"(?<![A-Za-z0-9-])(?:HLR|LLR|R)-" + T.ID.split("-", 1)[1])
OUTSIDE = "a requirement is named outside the case tables: a result comes from the run"
KIND_RE = re.compile(r"^(?:full|partial)$")
NO_SPACE_RE = re.compile(r"^\S+$")
NOT_EXACT = "the header is not exactly Case | Example | Test | Full or partial"
NOT_COLUMN = "column '{}' is not a case column: a result comes from the test run, never from a typed column (REC-2)"


def header_gaps(where, head):
    """-> (the column of each cell: a name of COLUMNS, or None, [gap messages])."""
    names, gaps = [], []
    for cell in md_lines.cells(head.text):
        name = md_lines.readings(cell)[0].lower() if md_lines.needs(COLUMN_RE, cell) else None
        names.append(name)
        if name is None:
            gaps.append(f"{where}:{head.n}: " + NOT_COLUMN.format(md_lines.readings(cell)[0]))
    if None not in names and tuple(names) != COLUMNS:
        gaps.append(f"{where}:{head.n}: {NOT_EXACT}")
    return names, gaps


def cell_fault(name, cell):
    """The fault of one cell of a known column, or None."""
    if not md_lines.readings(cell)[0] or not md_lines.readings(cell)[1]:
        return "is empty"
    if name == "case" and not md_lines.needs(CASE_RE, cell):
        return "is not <requirement id>/<n>"
    if name == "full or partial" and not md_lines.needs(KIND_RE, cell):
        return "is not exactly full or partial"
    if name == "test" and not md_lines.needs(NO_SPACE_RE, cell):
        return "holds a space"
    return None


def row_gaps(where, names, line):
    cells = md_lines.cells(line.text)
    subject = md_lines.readings(cells[names.index("case")])[0] if "case" in names else "?"
    out = []
    for name, cell in zip(names, cells):
        fault = cell_fault(name, cell) if name else ("is empty" if not md_lines.readings(cell)[0] else None)
        if fault:
            out.append(f"{where}:{line.n}: case '{subject}': cell '{name or 'unknown'}' {fault}")
    return out


def check_file(path):
    """-> (gap lines, data rows) of one case file."""
    try:
        lines, finds = md_lines.load(path)
    except UnicodeDecodeError:
        return [f"{path}: is not valid UTF-8"], 0
    except OSError as e:
        return [f"{path}: cannot be read ({e.strerror})"], 0
    gaps, rows = [f"{path}:{n}: {msg}" for n, msg in finds], 0
    gaps += [f"{path}:{ln.n}: {OUTSIDE}" for ln in lines if not ln.role and md_lines.forbids(OUTSIDE_RE, ln.text)]
    for table in md_lines.tables(lines):
        names, more = header_gaps(path, table[0])
        gaps += more
        for line in (ln for ln in table[1:] if ln.role == "data" and ln.kind == "row"):
            rows += 1
            gaps += row_gaps(path, names, line) if len(md_lines.cells(line.text)) == len(names) else []
    return gaps, rows


def check(folder):
    """-> (gap lines, data rows, files read)."""
    files = sorted(glob.glob(os.path.join(glob.escape(folder), "02-test-cases*.md")))
    if not files:
        return [f"{folder}: holds no 02-test-cases*.md"], 0, 0
    gaps, rows = [], 0
    for path in files:
        more, n = check_file(path)
        gaps, rows = gaps + more, rows + n
    if not rows:
        gaps.append(f"{folder}: the case files hold no data row")
    return gaps, rows, len(files)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1 or args[0].startswith("-"):
        print("usage: case_check.py <batch>/<inc>", file=sys.stderr)
        return 2
    gaps, rows, files = check(args[0])
    for gap in gaps:
        print(f"CASES  {gap}")
    print("COUNTS " + json.dumps({"cases": rows}))
    print(f"case_check: {rows} case(s) in {files} file(s), {len(gaps)} gap(s) · " + ("FAIL" if gaps else "PASS"))
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
