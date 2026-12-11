"""req_parse.py: reads a requirements file into records for req_lint.py (no CLI). Standard library only.

The file is first read by md_lines.py, the closed line grammar: every line gets one kind, and a line the grammar
refuses is a PARSE finding with its line number (tags, comments, character references, links, `~~`, `~~~` fences,
setext underlines, tables without a delimiter row or with a row of another cell count, indented lines that continue
nothing, invisible or combining characters ...). This module then reads records from the placed lines only.

Ids come from trace_check.py. A requirement (HLR-, LLR-, R-) or a user story (US-) is defined by a heading, a text or
field line, or a table data row that starts with its id; a definition on any other line is not read: on a quote line
req_lint's visible-lead rule (M-2) reports it, on a continuation, code or a refused line the by-line audit and the
comparison with trace_check.parse do.
Withdrawn: the mark counts only directly after the id on its definition line: the id, closing markup (* `), a dash
(em, en or hyphen); the rest of the line must then start with the whole word "Withdrawn" (any case) in both readings
of M-1: `| R-W-1 — Withdrawn |`, `### R-W-1 — Withdrawn`, `**R-W-1** - withdrawn`; `Withdrawn*al*` and `With*drawn*` are
not it. The same words anywhere else do not withdraw the requirement for this lint; trace_check.py then disagrees and
that is a PARSE finding. The en dash is read, but req_lint refuses it on a definition line (M-7).
User story: defined only by a definition line (or table row) that holds `As a` or `As an` and, after it, `I want`
(markup stripped, case-insensitive): `**US-1.** As a gauge reader, I want the dial, so that I see it.` A US- line
without that sentence (a trace-table row `| US-1 | R-W-1 |`) defines no story.
After reading, the requirement ids, the withdrawn requirement ids and the US- ids defined are compared with
trace_check.parse; each id in a difference is a PARSE finding. So are, for each active requirement, the ids of every
kind that one tool reads under it and the other does not (P-1: the lint ends a block at a rule or a table, trace_check not).

Shape 1, a table: the head row is the header, its cells (case-insensitive) only id (first) · requirement | statement ·
pass threshold | threshold · negative control · story | user story | us. Story ids may end the statement in a bracket that
holds nothing but US- ids separated by commas and spaces (`[US-1, US-2]`); a final bracket with a US- id and anything
else is a PARSE finding; one with no US- id is statement text.
  | ID    | Statement                                     | Pass threshold | Negative control  | Story |
  | R-W-1 | When a widget is added, the system shall list it. | 3/3        | mutant drops it   | US-1  |
Shape 2, a block: a heading, text or field line defines the id; the block runs to the next definition, heading, rule
or table, or a refused line that trace_check reads as a heading or a definition. Inside it a line is blank, a field
`- **Statement:** The system shall ...`, or an indented continuation of a field that holds no label of its own (M-4);
any other line is a PARSE finding (a refused line already carries one). Labels: statement | requirement · story | user story | traceability · pass
threshold | threshold · negative control (may carry a parenthesis) · read, not checked: acceptance test(s), verified
by, rationale, note(s), example(s).
The first table after a heading that holds the word "slice" (and defines no id) is the slice table.

`rec["fields"]` keeps the raw values (the alphabet rule reads them); `rec["views"]` holds their two readings (M-1,
md_lines.readings), each with the story bracket cut and `stories`: the US- ids named, never glued to a letter, a digit,
`_` or `-` (M-6). The alphabet, id and line rules (K-9, K-10, K-12, M-2, M-7) are req_lint.py's. Nothing unrecognised
is skipped: every input this module cannot place becomes a PARSE finding in `Doc.finds`; `Doc.deflines` maps each
definition line it read to its id, `Doc.scan` to the part of it the alphabet rule reads.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import md_lines as M  # noqa: E402
import trace_check as T  # noqa: E402

COLS = {"id": "id", "requirement": "statement", "statement": "statement", "pass threshold": "threshold",
        "threshold": "threshold", "negative control": "control", "story": "story", "user story": "story", "us": "story"}
LABELS = {"requirement": "statement", "statement": "statement", "story": "story", "user story": "story",
          "traceability": "story", "pass threshold": "threshold", "threshold": "threshold", "negative control": "control"}
READ = {"acceptance test", "acceptance tests", "verified by", "rationale", "note", "notes", "example", "examples"}
SIGNAL = {"requirement", "statement", "pass threshold", "threshold", "negative control"}
SHALL_RE = re.compile(r"\bshall\b", re.I)
SLICE_RE = re.compile(r"\bslice\b", re.I)
BRACKET_RE = re.compile(r"\s*\[([^\]]*)\]\s*$")
STORY_RE = re.compile(r"\bas\s+an?\b.*\bi\s+want\b", re.I)
GONE_RE = re.compile(r"[*`]*\s*[—–-]\s*")
WORD_RE = re.compile(r"^\s*withdrawn\b", re.I)
BRACKET = "the bracket at the end of the statement holds more than US- ids"
SEP_RE = re.compile(r" *, *| +")
NAMED_RE = re.compile(r"(?<![A-Za-z0-9_-])(?>" + T.ID + r")(?![A-Za-z0-9_-])")
cells, label = M.cells, M.label


class Doc:
    def __init__(self, path):
        self.path = path
        self.recs, self.byid = [], {}
        self.stories, self.usdefs, self.stmt = set(), set(), set()
        self.finds, self.slices = [], []
        self.deflines, self.scan = {}, {}

    def add(self, rule, where, msg):
        self.finds.append((rule, where, msg))


class Walk:
    """Where the reading stands: the open requirement block, its open field, a slice heading waiting for its table."""
    def __init__(self):
        self.cur = self.fld = self.want = None


def define(doc, rid, n, text):
    doc.deflines[n], doc.scan[n] = rid, text
    if rid.startswith("US-"):
        doc.usdefs.add(rid)
        if M.needs(STORY_RE, text):
            doc.stories.add(rid)
    elif rid.startswith(T.REQ):
        gone = GONE_RE.match(text, T.DEF_RE.match(text).end(2))
        rec = {"id": rid, "line": n, "withdrawn": bool(gone and M.needs(WORD_RE, text[gone.end():])), "fields": {}, "broken": False, "lines": [text]}
        if rid in doc.byid:
            doc.add("PARSE", rid, f"defined twice (lines {doc.byid[rid]['line']} and {n})")
        else:
            doc.byid[rid] = rec
            doc.recs.append(rec)
        return rec
    return None


def field(doc, rec, ln):
    m = M.FIELD_RE.match(ln.text)
    name = label(m.group(1))
    fld = LABELS.get(name) or ("read" if name in READ else None)
    if fld is None:
        doc.add("PARSE", ln.n, f"unknown field label '{m.group(1).strip()}' in {rec['id']}")
        return ""
    if fld in rec["fields"] and fld != "read":
        doc.add("PARSE", rec["id"], f"field '{name}' repeated (line {ln.n})")
        rec["broken"] = True
    rec["fields"][fld] = m.group(2).strip(" ")
    if fld == "statement":
        doc.stmt.add(ln.n)
    return fld


def in_block(doc, rec, ln, fld):
    """One line inside an open block -> the field a following continuation belongs to (None: none, '': an unread one)."""
    if ln.kind == "blank":
        return None
    if ln.kind == "bad":
        return ""
    if ln.kind == "field":
        return field(doc, rec, ln)
    if ln.kind == "cont" and M.FIELD_RE.match(M.content(ln.text)):
        doc.add("PARSE", ln.n, "a labelled line indented under a field: a field starts at column 0")
        return ""
    if ln.kind == "cont" and fld is not None:
        if fld:
            rec["fields"][fld] += " " + ln.text.strip(" ")
        if fld == "statement":
            doc.stmt.add(ln.n)
        return fld
    doc.add("PARSE", ln.n, f"text in {rec['id']} that is no field (a field is '- **Label:** value')")
    return None


def orphan(doc, ln):
    m = M.FIELD_RE.match(ln.text)
    if LABELS.get(label(m.group(1)), "story") != "story":
        doc.add("PARSE", ln.n, f"field '{m.group(1).strip()}' outside a requirement")


def req_row(doc, cols, ln):
    m = T.DEF_RE.match(ln.text)
    if not m or not m.group(2).startswith(T.REQ + ("US-",)):
        doc.add("PARSE", ln.n, "row of a requirement table does not start with a requirement or US- id")
    rec = define(doc, m.group(2), ln.n, ln.text) if m else None
    if rec is None:
        return
    doc.stmt.add(ln.n)
    doc.scan[ln.n] = cells(ln.text)[0]
    for k, v in zip(cols, cells(ln.text)):
        if k not in (None, "statement") and M.forbids(SHALL_RE, v):
            doc.add("PARSE", ln.n, f"'shall' in the {k} cell, outside the statement")
        if k and k != "id":
            rec["fields"][k] = v


def table(doc, head, data):
    hcells = cells(head.text)
    defs = [T.DEF_RE.match(ln.text) for ln in data]
    if not (any(m and m.group(2).startswith(T.REQ) for m in defs) or SIGNAL & {label(c) for c in hcells}):
        for m, ln in zip(defs, data):
            if m and m.group(2).startswith("US-"):
                define(doc, m.group(2), ln.n, ln.text)
        return
    cols = [COLS.get(label(c)) for c in hcells]
    bad = [c for c, k in zip(hcells, cols) if k is None]
    known = [k for k in cols if k]
    if bad:
        doc.add("PARSE", head.n, "unknown table column(s): " + ", ".join(f"'{c}'" for c in bad))
    if cols[0] != "id":
        doc.add("PARSE", head.n, "the first column of a requirement table must be 'id'")
    if len(set(known)) != len(known):
        doc.add("PARSE", head.n, "a requirement table repeats a column")
    for ln in data:
        req_row(doc, cols, ln)


def rows(doc, w, run):
    """A table closes any open block. A table whose head row is refused is not read (its head carries the finding)."""
    w.cur = w.fld = None
    head = run[0] if run[0].kind == "row" else None
    data = [ln for ln in run if ln.role == "data" and ln.kind == "row"] if head else []
    if w.want is not None:
        doc.slices.append((w.want, [(ln.n, ln.text) for ln in data]))
        w.want = None
    elif head:
        table(doc, head, data)


def closes(ln):
    """A heading or a rule ends a block; so does a refused line that trace_check reads as a heading or a definition, so
    that no field after it is credited to the block before it."""
    if ln.kind == "bad":
        return bool(T.HEAD_RE.match(ln.text) or T.DEF_RE.match(ln.text))
    return ln.kind in ("heading", "rule")


def step(doc, w, ln):
    m = T.DEF_RE.match(ln.text) if ln.kind in ("heading", "text", "field") else None
    if ln.kind == "heading" and w.want is not None:
        doc.slices.append((w.want, None))
        w.want = None
    if ln.kind == "heading" and not m and M.forbids(SLICE_RE, ln.text):
        w.want = ln.n
    if m:
        w.cur, w.fld = define(doc, m.group(2), ln.n, ln.text), None
    elif closes(ln):
        w.cur = w.fld = None
    elif w.cur is not None:
        w.cur["lines"].append(ln.text)
        w.fld = in_block(doc, w.cur, ln, w.fld)
    elif ln.kind == "field":
        orphan(doc, ln)


def parse(doc, lines):
    w = Walk()
    for run in M.runs(lines):
        if run[0].role:
            rows(doc, w, run)
        else:
            step(doc, w, run[0])
    if w.want is not None:
        doc.slices.append((w.want, None))


def story_ids(inner):
    """The ids of a story bracket that holds nothing but US- ids separated by commas and spaces, else None."""
    ids = SEP_RE.split(inner.strip(" "))
    return ids if all(T.ID_RE.fullmatch(i) and i.startswith("US-") for i in ids) else None


def view(doc, rec, i):
    """Reading i of M-1 (0 joined, 1 spaced) of the values: the story bracket taken off the statement, `stories` the US-
    ids the story and the bracket name (M-6). A bracket finding is added once, whichever reading finds it."""
    f = {k: M.readings(v)[i] for k, v in rec["fields"].items()}
    ids = NAMED_RE.findall(f.get("story", ""))
    m = BRACKET_RE.search(f.get("statement", ""))
    if m and any(x.startswith("US-") for x in NAMED_RE.findall(m.group(1))):
        if story_ids(m.group(1)) is None and ("PARSE", rec["id"], BRACKET) not in doc.finds:
            doc.add("PARSE", rec["id"], BRACKET)
        elif story_ids(m.group(1)) is not None:
            ids += story_ids(m.group(1))
            f["statement"] = f["statement"][:m.start()].rstrip(" ")
    f["stories"] = [x for x in dict.fromkeys(ids) if x.startswith("US-")]
    return f


def compare(doc):
    blocks, gone, _ = T.parse([doc.path])
    ids = {i for i in blocks if i.startswith(T.REQ)}
    pairs = [("requirement defined", set(doc.byid), ids),
             ("withdrawn", {r["id"] for r in doc.recs if r["withdrawn"]}, {g for g in gone if g.startswith(T.REQ)}),
             ("user story defined", doc.usdefs, {i for i in blocks if i.startswith("US-")})]
    for what, mine, theirs in pairs:
        for rid in sorted(mine ^ theirs):
            side = "the lint only" if rid in mine else "trace_check.py only"
            doc.add("PARSE", rid, f"read differently by trace_check.py ({what}, by {side})")
    for rec in (r for r in doc.recs if not r["withdrawn"]):
        theirs = set(blocks.get(rec["id"], ()))
        mine = {i for text in rec["lines"] for i in T.ID_RE.findall(text)}
        for a, b, who, other in ((theirs, mine, "the trace check", "the lint"), (mine, theirs, "the lint", "the trace check")):
            if a - b:
                doc.add("PARSE", doc.path, f"{rec['id']}: {who} reads {', '.join(sorted(a - b))} under this requirement and {other}"
                                           " does not: put the id inside the requirement or take it out")


def audit(doc, lines):
    for ln in lines:
        if ln.n not in doc.stmt and M.forbids(SHALL_RE, ln.text):
            doc.add("PARSE", ln.n, "'shall' outside the statement of a defined requirement")
        m = T.DEF_RE.match(ln.text)
        if m and m.group(2).startswith(T.REQ) and ln.n not in doc.deflines:
            doc.add("PARSE", ln.n, f"{m.group(2)} is defined on a line the lint did not read")
    if not doc.byid:
        doc.add("PARSE", 1, "the file defines no requirement")
    compare(doc)


def load(path, lines, finds=()):
    """lines, finds: what md_lines.load returned for path."""
    doc = Doc(path)
    for n, msg in finds:
        doc.add("PARSE", n, msg)
    parse(doc, lines)
    audit(doc, lines)
    for rec in doc.recs:
        rec["views"] = [view(doc, rec, 0), view(doc, rec, 1)]
    return doc
