"""rulings_check.py: checks the rulings record of an increment (E3-5, E5-2, E5-3, F8). Run it from the repository root.

  rulings_check.py --stage E3|E5 <batch>/<inc>

It checks <batch>/<inc>/03-rulings.md with hostile.record_fault (regular file of at most 1048576 bytes) before reading it
with md_lines.py, the closed line grammar: a reader finding (a tab, a comment, a tag, a refused line) is a gap, and every
value is read in both readings. The text outside the table is free apart from the stage lines below. A missing file is a
gap. Displayed paths use `/` on every platform.

The file holds at most one table (a second one is a gap). Its header is exactly `Id | Stage | Severity | Ruling | Where`
(case-insensitive, markup removed). Every row, whatever its stage:

  Id        `F-<digits>` (a review finding) or a requirement id (HLR-, LLR-, R-) with an optional `/<digits>` (a negative control)
  Stage     exactly one of E1, E3, E4, E5; the pair (Id, Stage) once
  Severity  exactly one of BLOCKER, MAJOR, MINOR
  Ruling    empty, or exactly one of fixed, removed, rejected, deferred, equivalent; `equivalent` only on a negative-control id
  Where     empty only for MINOR; when filled, not a placeholder (tbd, todo, n/a, none, pending, to be, fill in)

--stage E3 or E5: the rows whose Stage matches are the findings. With none, the file must hold the exact plain-text line
`<stage>: no findings.`; with findings, that line is a gap. Gaps of the stage: a finding with an empty Ruling; a BLOCKER or
MAJOR ruled `deferred` (still open); a BLOCKER or MAJOR with an empty Where. Role lines (plain text at column 0, outside
fences and tables): `<stage> builder: <model>` (one per distinct stage builder; duplicates and bare `Builder:` fail),
`Conductor: <model>` (at most one), `<stage> reviewer: <label> (<model>)` (non-placeholder label). A 1-2 token prefix before
`:` holding a character outside the closed alphabet is a gap. Each model maps by the lowercased segment after the last `/`
against the closed family prefix table (unlisted fails closed). At least one `<stage> reviewer` matches the conductor family,
and each `<stage> builder` family has at least one `<stage> reviewer` of another family.

Public function: rulings(folder) -> (rows, gaps). rows: dicts {"id", "stage", "severity", "ruling", "where", "n"} for every
data row (cell text as read, line number n); gaps: strings `<where>: <message>` for pre-load, reader, table and rows only
(not stage closure or role lines, so E4 mutant_check stays green before E5 review lines exist).

Output: one line per gap `RULING  <where>: <message>`; then `COUNTS {"findings": <stage rows>, "major": <stage BLOCKER or
MAJOR rows>, "ruled": <stage rows with a ruling>}`; then `rulings_check: <f> finding(s), <m> major, <r> ruled, <g> gap(s) ·
PASS` (or FAIL). Exit 0: no gap. 1: gaps. 2: usage error (no folder, a stage other than E3 or E5).
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostile  # noqa: E402
import md_lines  # noqa: E402
import trace_check as T  # noqa: E402

FILE = "03-rulings.md"
HEADER = ("Id", "Stage", "Severity", "Ruling", "Where")
HEAD_RES = tuple(re.compile("^" + re.escape(h) + "$", re.I) for h in HEADER)
ID_RE = re.compile(r"^(?:F-[0-9]+|(?:HLR|LLR|R)-" + T.ID.split("-", 1)[1] + r"(?:/[0-9]+)?)$")
STAGE_RE = re.compile(r"^(?:E1|E3|E4|E5)$")
SEVERITY_RE = re.compile(r"^(?:BLOCKER|MAJOR|MINOR)$")
RULING_RE = re.compile(r"^(?:fixed|removed|rejected|deferred|equivalent)$")
MODEL_TOK = r"[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*"
BUILDER_RE = re.compile(rf"^(E3|E5) builder: ({MODEL_TOK})$")
CONDUCTOR_RE = re.compile(rf"^Conductor: ({MODEL_TOK})$")
REVIEWER_RE = re.compile(rf"^(E3|E5) reviewer: ([A-Za-z0-9][A-Za-z0-9._ -]*?[A-Za-z0-9]|[A-Za-z0-9]) \(({MODEL_TOK})\)$")
ROLE_PREFIX_RE = re.compile(r"^(Builder|Conductor|E3 builder|E5 builder|E3 reviewer|E5 reviewer):", re.I)
NO_FINDINGS_RE = {"E3": re.compile(r"^E3: no findings\.$"), "E5": re.compile(r"^E5: no findings\.$")}
FAMILY_PREFIXES = (
    ("claude", "claude", True), ("gemini", "gemini", True), ("gpt", "openai", True),
    ("openai", "openai", True), ("deepseek", "deepseek", True), ("kimi", "kimi", True),
    ("qwen", "qwen", True), ("o1", "openai", False), ("o3", "openai", False), ("o4", "openai", False),
    ("o5", "openai", False), ("llama", "meta", True), ("meta", "meta", True), ("mistral", "mistral", True),
    ("codestral", "mistral", True), ("grok", "xai", True), ("cohere", "cohere", True), ("command", "cohere", True),
)


def _where(folder):
    return folder.replace("\\", "/").rstrip("/") + "/" + FILE
def model_family(model):
    seg = model.rsplit("/", 1)[-1].lower()
    for prefix, family, allow_digit in FAMILY_PREFIXES:
        if seg.startswith(prefix) and (not (tail := seg[len(prefix):]) or tail[0] in "._-" or (allow_digit and "0" <= tail[0] <= "9")):
            return family
    return None
def vocab(rx, cell):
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


def _parse_role(where, stage, tag, ln, st, gaps):
    spec = {
        f"{stage.lower()} builder": (BUILDER_RE, f"{stage} builder", f"{stage} builder: <model>", "bad_builder", stage, 2),
        "conductor": (CONDUCTOR_RE, "Conductor", "Conductor: <model>", "bad_conductor", None, 1),
        f"{stage.lower()} reviewer": (REVIEWER_RE, f"{stage} reviewer", f"{stage} reviewer: <label> (<model>)", "bad_reviewer", stage, 3),
    }.get(tag)
    if spec is None:
        return
    rx, role, form, bad_key, need_stage, m_grp = spec
    ms = md_lines.needs(rx, ln.text) if ln.kind == "text" else []
    if not (ms and (need_stage is None or ms[0].group(1) == need_stage)):
        st[bad_key] = True
        gaps.append(f"{where}:{ln.n}: {role} line is not in the form '{form}'")
        return
    model = ms[0].group(m_grp)
    if tag == "conductor":
        st["conductors"] += 1
        if st["conductors"] > 1:
            gaps.append(f"{where}:{ln.n}: more than one Conductor line")
    elif m_grp == 2:
        key = model.lower()
        if key in st["builders"]:
            gaps.append(f"{where}:{ln.n}: duplicate {role} model '{model}'")
        st["builders"].add(key)
    else:
        st["reviewers"] += 1
        bad_lbl = next((m.group(2) for m in ms if md_lines.placeholder(m.group(2))), None)
        if bad_lbl is not None:
            gaps.append(f"{where}:{ln.n}: {role} label '{bad_lbl}' is a placeholder")
    fam = model_family(model)
    if fam is None:
        gaps.append(f"{where}:{ln.n}: {'conductor' if tag == 'conductor' else role} model '{model}' is not in a recognized model family")
    elif tag == "conductor":
        st["conductor_fam"] = fam if st["conductor_fam"] is None else st["conductor_fam"]
    else:
        st["builder_fams" if m_grp == 2 else "rev_fams"].add(fam)


def review_model_gaps(where, stage, lines):
    """Validate <stage> builder, Conductor, and <stage> reviewer lines and cross-family rules across both readings."""
    st = {"builders": set(), "builder_fams": set(), "bad_builder": False, "conductors": 0, "conductor_fam": None,
          "bad_conductor": False, "reviewers": 0, "rev_fams": set(), "bad_reviewer": False}
    gaps = []
    for ln in lines:
        if ln.kind not in ("text", "field"):
            continue
        rest = md_lines.content(ln.text)
        if ":" not in rest:
            continue
        prefix = rest.split(":", 1)[0]
        if 1 <= len(prefix.split()) <= 2 and (bad := md_lines.strange(prefix)) is not None:
            gaps.append(f"{where}:{ln.n}: character U+{ord(bad):04X} before the colon: write role lines in plain ASCII")
            continue
        pm = md_lines.forbids(ROLE_PREFIX_RE, rest)
        if not pm:
            continue
        tag = pm[0].group(1).lower()
        if tag == "builder":
            gaps.append(f"{where}:{ln.n}: Builder line names no stage: write 'E3 builder: <model>' or 'E5 builder: <model>'")
        else:
            _parse_role(where, stage, tag, ln, st, gaps)
    if not st["builders"] and not st["bad_builder"]:
        gaps.append(f"{where}: missing line {stage} builder: <model>")
    if not st["conductors"] and not st["bad_conductor"]:
        gaps.append(f"{where}: missing line Conductor: <model>")
    if st["reviewers"] or not st["bad_reviewer"]:
        if st["conductor_fam"] is not None and st["conductor_fam"] not in st["rev_fams"]:
            gaps.append(f"{where}: no {stage} reviewer matches the conductor model family")
        if st["builder_fams"] and not all(st["rev_fams"] - {bf} for bf in st["builder_fams"]):
            gaps.append(f"{where}: no {stage} reviewer differs from the builder model family")
    return gaps


def read(folder):
    """-> (rows, gaps, lines) of <folder>/03-rulings.md; lines is [] when the file cannot be read."""
    path, where = os.path.join(folder, FILE), _where(folder)
    fault = hostile.record_fault(path)
    if fault:
        return [], [f"{where}: {fault}"], []
    try:
        lines, finds = md_lines.load(path)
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


def _e3_where_gaps(folder, where, found):
    names = ("01-requirements.md", "graph.md", "interfaces.md")
    docs = [os.path.join(folder, f) for f in names if os.path.isfile(os.path.join(folder, f)) and not hostile.record_fault(os.path.join(folder, f))]
    if not docs:
        return []
    parts = [" ".join(names).lower()]
    for p in docs:
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                parts.append(f.read().lower())
        except OSError:
            pass
    corpus, gaps = "\n".join(parts), []
    for r in (x for x in found if x["severity"] in ("BLOCKER", "MAJOR") and x["ruling"] in ("fixed", "removed") and x["where"].strip()):
        toks = [t.lower() for t in "".join(c if c.isalnum() or c in "._/-" else " " for c in r["where"]).split() if len(t) >= 3]
        if not any(t in corpus for t in toks):
            gaps.append(f"{where}:{r['n']}: finding '{r['id']}': Where '{r['where']}' names no artifact, ID, or node in 01-requirements.md/graph.md/interfaces.md")
    return gaps


def stage_gaps(where, stage, rows, lines, folder=None):
    """The gaps of stage E3 or E5 on top of the structural ones."""
    found = [r for r in rows if r["stage"] == stage]
    no_line = f"{stage}: no findings."
    said = [ln for ln in lines if ln.kind == "text" and md_lines.needs(NO_FINDINGS_RE[stage], ln.text)]
    gaps = []
    if not found and not said:
        gaps.append(f"{where}: no {stage} row and no line `{no_line}`: a stage with no finding says so")
    if found and said:
        gaps.append(f"{where}:{said[0].n}: the line `{no_line}` stands with {len(found)} {stage} row(s)")
    for r in found:
        subject = f"{where}:{r['n']}: finding '{r['id']}'"
        if not r["ruling"]:
            gaps.append(f"{subject}: has no ruling")
        if r["severity"] in ("BLOCKER", "MAJOR") and r["ruling"] == "deferred":
            gaps.append(f"{subject}: is a {r['severity']} ruled deferred, so it is still open")
    if stage == "E3" and folder:
        gaps += _e3_where_gaps(folder, where, found)
    gaps += review_model_gaps(where, stage, lines)
    return gaps, found


def parse_args(argv):
    ap = argparse.ArgumentParser(prog="rulings_check.py", allow_abbrev=False, description="check <batch>/<inc>/03-rulings.md (E3-5, E5-2, E5-3)")
    ap.add_argument("--stage", required=True, choices=("E3", "E5"))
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
    if lines or not gaps:
        more, found = stage_gaps(_where(a.folder), a.stage, rows, lines, folder=a.folder)
        gaps += more
    counts = {"findings": len(found), "major": sum(r["severity"] in ("BLOCKER", "MAJOR") for r in found), "ruled": sum(bool(r["ruling"]) for r in found)}
    for gap in gaps:
        print(f"RULING  {gap}")
    print("COUNTS " + json.dumps(counts))
    print(f"rulings_check: {counts['findings']} finding(s), {counts['major']} major, {counts['ruled']} ruled, {len(gaps)} gap(s) · " + ("FAIL" if gaps else "PASS"))
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
