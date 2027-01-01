"""req_lint.py: lints a requirements file against the E1 rules of dev-flow (SKILL.md). Standard library only.

  req_lint.py <01-requirements.md> [--max N]      (N: active requirements before the E0-3 notice, default 80)

Exit 0: no finding. 1: findings, one line each, `FAIL <RULE> <where>: <message>`. 2: usage error or unreadable file.
The last two lines are `COUNTS {...}` and the summary. `INFO E0-3 ...` is a notice, never a failure.
Format of the file: md_lines.py (the closed line grammar: every line it cannot place is a finding) and req_parse.py
(a table or a block per requirement; a story is `As a ..., I want ...`; a "Withdrawn" mark counts only directly after
the id on its definition line; a final story bracket holds only US- ids).

Rules (each FAIL unless noted):
  PARSE  nothing is skipped: a line the grammar refuses (tag, comment, character reference, link, `~`, `~~~` fence,
         setext underline, table without delimiter row or with another cell count, indented line that continues
         nothing, invisible or combining character ...), unknown column or label, repeated id or field, a field
         outside a requirement, a line in a requirement block that is no field or holds a label of its own, `shall`
         outside a statement, a requirement, a withdrawn mark or a US- id that trace_check.py reads differently, a story
         bracket holding more than US- ids, no requirement at all; and here: an id the reader sees leading a heading, a
         data row, a quote line, or a text or field line behind markup or a bracket (md_lines.lead, .visible) that is
         not the id the line defines, or a heading that names an id it does not define (M-2); a definition whose id
         runs on into `_`, `*`, a backtick or a letter (K-9); a bold-lead definition in the middle of a paragraph
         (K-10); a character outside printable ASCII without `~` plus the closed list md_text.ALPHABET (in quotes and
         code spans too) in a statement, story or negative control (active requirements), a slice row, a definition
         line (the id cell of a table row), a heading, a row's first cell or a lead token starting `*` or `_` (K-12, M-7)
Values: each rule reads a statement, story, threshold, control or slice cell twice (M-1, md_lines.readings: `*` and
backticks removed, or each one a space); a rule that forbids fails on either reading, one that needs needs both; a
finding is printed once. An id is named only when not glued to a letter, digit, `_` or `-` (M-6). Every word rule, and
`shall` on any line, reads through md_lines.forbids / needs (O-1; tests/test_word_rules.py holds the form).
  REC-1  the file defines a user story (the story form above); every requirement names a US- id the file defines
  E1-1   one `shall`, directly after "the system", and a word with a letter after it
  E1-2   one of the five EARS forms; a second condition is any of when, while, if, unless, whenever, provided,
         "as long as", "so long as", "in case" anywhere but as the first word, or `, where` before `the system shall`.
         The list is closed: until, once, after, before, every time and other wordings are not judged here
  E1-3   no "only when"
  E1-6   no call form, test name or source file name in a statement
  E1-9   pass threshold is N/M (1 <= N <= M) or a comparator (>= <= > < = and the unicode pair) and a number, in ASCII
         digits not followed by another digit, never `>= 0`; a negative control, leading symbols stripped, that does
         not start with a placeholder (tbd todo n/a na none pending, to be, fill in) and holds at least 3 words that
         carry a letter
  E1-12  a defined parent P with children P.x is withdrawn and its children are .1 to .n, n >= 2 (a dotted id whose
         parent the file does not define is no split); a heading with the word "slice" is followed by a table whose
         rows have 2+ cells, none empty or a placeholder, and name an active requirement the file defines
  E1-7/8/11 & E0-3  extra rules in req_rules_extra.py; INFO E0-3 over --max active requirements
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostile as H  # noqa: E402
import md_lines as M  # noqa: E402
import req_parse as P  # noqa: E402
import req_rules_extra as E  # noqa: E402
import trace_check as T  # noqa: E402

SHALL_RE = P.SHALL_RE
FORMS = [re.compile(p, re.I) for p in (r"^the\s+system\s+shall\b", r"^(?:when|while|where)\s+\S.*?,\s*the\s+system\s+shall\b",
                                       r"^if\s+\S.*?,\s*then\s+the\s+system\s+shall\b")]
LATE_COND_RE = re.compile(r"^.+?\b(when|while|if|unless|whenever|provided|as\s+long\s+as|so\s+long\s+as|in\s+case)\b", re.I | re.S)
SYS_RE = re.compile(r"\bthe\s+system\s+shall\b", re.I)
RESPONSE_RE = re.compile(r"\bthe\s+system\s+shall\b.*?[^\W\d_]", re.I | re.S)
LATE_WHERE_RE = re.compile(r"^(?:(?!\bthe\s+system\s+shall\b).)*?,\s*where\b(?=.*\bthe\s+system\s+shall\b)", re.I | re.S)
ONLY_WHEN_RE = re.compile(r"\bonly\s+when\b", re.I)
CALL_RE = re.compile(r"\b[A-Za-z_]\w*\((?!s\))")
TEST_RE = re.compile(r"\btest_\w+")
FILE_RE = re.compile(r"(?<!\w)[\w./\\-]*\.(?:py|js|ts|tsx|jsx|c|h|cc|cpp|hpp|rs|go|java|kt|rb|cs|sh|ps1)(?!\w)", re.I)
RATIO_RE = re.compile(r"^([0-9]++)\s*/\s*([0-9]++)(?!\d)")
BOUND_RE = re.compile(r"^(>=|<=|≥|≤|>|<|=)\s*([0-9]++(?:\.[0-9]++)?+)(?!\d)")
IDS = T.REQ + ("US-",)
LEADS = "{0} leads the line in a form that defines nothing: write '### {0}', '**{0}**' or '- **{0}**'"
ID_END_RE = re.compile(r"$| | *\||\*\*(?![A-Za-z0-9])|[.:,;)](?: |$|\*\*(?![A-Za-z0-9]))")


def lint_story(ids, doc):
    if not ids:
        return [("REC-1", "names no US- id")]
    return [("REC-1", f"names {i}, which the file does not define") for i in ids if i not in doc.stories]


def lint_names(st):
    ids = [m.group(0) for m in M.forbids(T.ID_RE, st) if m.group(0).startswith(("TC-", "AT-"))]
    hits = [("call form", M.forbids(CALL_RE, st)), ("test name", M.forbids(TEST_RE, st)), ("source file name", M.forbids(FILE_RE, st))]
    found = [(w, ms[0].group(0)) for w, ms in hits if ms] + [("test id", i) for i in ids[:1]]
    return [("E1-6", f"statement names a {w}: {t}") for w, t in found]


def lint_statement(st):
    if not st:
        return [("E1-1", "has no statement")]
    out = []
    k, head = len(M.forbids(SHALL_RE, st)), M.needs(SYS_RE, st)
    if k != 1:
        out.append(("E1-1", f"statement holds {k} 'shall', needs exactly 1"))
    elif not head:
        out.append(("E1-1", "'shall' is not directly preceded by 'the system'"))
    elif not M.needs(RESPONSE_RE, st):
        out.append(("E1-1", "no response after 'shall'"))
    if k >= 1 and not any(M.needs(f, st) for f in FORMS):
        out.append(("E1-2", "statement matches none of the five EARS forms"))
    late = M.forbids(LATE_COND_RE, st)
    late = " ".join(late[0].group(1).lower().split()) if late else ("where" if M.forbids(LATE_WHERE_RE, st) else None)
    if late:
        out.append(("E1-2", f"a second condition ('{late}'): one form per requirement"))
    if M.forbids(ONLY_WHEN_RE, st):
        out.append(("E1-3", "statement holds 'only when': split it into two requirements"))
    return out + lint_names(st)


def lint_threshold(th):
    if th is None:
        return [("E1-9", "no pass threshold field")]
    r, b = M.needs(RATIO_RE, th), M.needs(BOUND_RE, th)
    if r:
        ok = all(1 <= int(m[1]) <= int(m[2]) for m in r)
        return [] if ok else [("E1-9", f"pass threshold {r[0][0]} is not 1 <= N <= M")]
    if b and not any(m[1] in (">=", "≥") and float(m[2]) == 0 for m in b):
        return []
    return [("E1-9", "pass threshold is neither N/M (1 <= N <= M) nor a comparator and a number (>= 0 is always true)")]


def lint_measure(f):
    ctl = f.get("control")
    out = lint_threshold(f.get("threshold"))
    if ctl is None:
        return out + [("E1-9", "no negative control field")]
    why = M.placeholder(ctl)
    if why:
        out.append(("E1-9", f"negative control {why}"))
    elif sum(any(c.isalpha() for c in w) for w in ctl.split()) < 3:
        out.append(("E1-9", "negative control holds fewer than 3 words that carry a letter"))
    return out


def lint_split(doc):
    kids, out = {}, []
    for rid in doc.byid:
        pid, _, suffix = rid.rpartition(".")
        if pid in doc.byid:
            kids.setdefault(pid, []).append(suffix)
    for pid, sfx in kids.items():
        ks = sorted(int(x) for x in sfx if x.isdecimal())
        if not doc.byid[pid]["withdrawn"]:
            out.append(("E1-12", pid, f"has children {sorted(sfx)} and is still active: withdraw it"))
        if len(ks) != len(sfx):
            out.append(("E1-12", pid, f"children must be {pid}.1 to {pid}.n: non-numeric suffix in {sorted(sfx)}"))
        elif ks != list(range(1, len(ks) + 1)) or len(ks) < 2:
            out.append(("E1-12", pid, f"children must be {pid}.1 to {pid}.n with n >= 2, found {ks}"))
    return out


def lint_slice_row(doc, n, text):
    """E1-12 on both readings of every cell (M-1): a placeholder in either fails, a named active requirement is needed in
    both."""
    cs = M.cells(text)
    if len(cs) < 2:
        return [("E1-12", n, "slice row has fewer than 2 cells")]
    out = []
    for i in (0, 1):
        reads = [M.readings(c)[i] for c in cs]
        out += [(k, "is empty or a placeholder") for k, c in enumerate(reads, 1) if M.placeholder(c)]
        known = [x for x in P.NAMED_RE.findall(" | ".join(reads)) if x in doc.byid]
        if not known:
            out.append((0, "names no requirement the file defines"))
        elif all(doc.byid[x]["withdrawn"] for x in known):
            out.append((0, "names no active requirement the file defines"))
    return [("E1-12", n, f"slice row's cell {k} {m}" if k else f"slice row {m}") for k, m in dict.fromkeys(out)]


def lint_slice(doc):
    out = [] if doc.slices else [("E1-12", 1, "no heading holds the word 'slice'")]
    for hline, rows in doc.slices:
        if rows is None:
            out.append(("E1-12", hline, "no table follows the slice heading"))
        elif not rows:
            out.append(("E1-12", hline, "the slice table has no data row"))
        for n, text in rows or []:
            out += lint_slice_row(doc, n, text)
    return out


def lint_lead(doc, ln):
    """M-2: an id that leads a heading, a data row, a quote line, or a text or field line behind markup or a bracket, as
    the reader sees it, is the id the line defines; a heading that names an id anywhere defines one."""
    tok = M.lead(ln)
    m = T.ID_RE.match(M.visible(tok))
    rid = m.group(0) if m and m.group(0).startswith(IDS) else None
    if ln.role in ("head", "delim") or (ln.kind in ("text", "field") and tok == M.visible(tok)):
        rid = None
    if rid and doc.deflines.get(ln.n) != rid:
        return ("PARSE", ln.n, LEADS.format(rid))
    named = [x for x in T.ID_RE.findall(M.readings(ln.text)[0]) if x.startswith(IDS)] if ln.kind == "heading" else []
    if named and ln.n not in doc.deflines:
        return ("PARSE", ln.n, f"{named[0]} is named in a heading that defines nothing: write '### {named[0]}' or take it out")
    return None


def lint_line(doc, lines, ln):
    """K-9 (an id ends cleanly), M-2 (the visible lead), K-10 (a bold-lead definition starts a paragraph): one each."""
    rid = doc.deflines.get(ln.n)
    after = ln.text[T.DEF_RE.match(ln.text).end(2):] if rid else ""
    if rid and not ID_END_RE.match(after):
        return [("PARSE", ln.n, f"{rid} is followed by '{after[0]}': an id ends at a space, a '.', a ':' or the closing bold")]
    lead = lint_lead(doc, ln)
    if lead:
        return [lead]
    above = lines[ln.n - 2].kind if ln.n > 1 else "blank"
    if rid and ln.kind in ("text", "field") and not M.MARKER_RE.match(ln.text) and above not in ("blank", "heading", "rule"):
        return [("PARSE", ln.n, f"{rid} is defined in the middle of a paragraph: put a blank line above it")]
    return []


def named(c, where):
    return f"character {c!r} (U+{ord(c):04X}) in the {where}: remove it" if ord(c) < 128 else f"character U+{ord(c):04X} in the {where}: write it in ASCII"


def line_scan(doc, ln):
    """M-7: (the part of a placed line the closed alphabet holds for, its name)."""
    tok = M.lead(ln)
    if ln.n in doc.scan:
        return doc.scan[ln.n], "definition line"
    if ln.kind == "heading":
        return ln.text, "heading"
    if ln.kind == "row":
        return tok, "first cell of the row"
    return (tok, "lead of the line") if tok.startswith(("*", "_")) else ("", "")


def lint_alphabet(doc, lines):
    """K-12, M-7: the statement, story and negative control of an active requirement, every slice row, and the parts of
    the lines line_scan names hold only the closed alphabet. One finding per value or line."""
    out = []
    for rec in (r for r in doc.recs if not r["withdrawn"]):
        for key, what in (("statement", "statement"), ("story", "story"), ("control", "negative control")):
            c = M.strange(rec["fields"].get(key, ""))
            if c:
                out.append(("PARSE", rec["id"], named(c, what)))
    seen = set()
    for _, rows in doc.slices:
        seen.update(n for n, _ in rows or [])
        out += [("PARSE", n, named(M.strange(text), "slice row")) for n, text in rows or [] if M.strange(text)]
    for ln in (x for x in lines if x.n not in seen and x.kind != "bad"):
        part, what = line_scan(doc, ln)
        if M.strange(part):
            out.append(("PARSE", ln.n, named(M.strange(part), what)))
    return out


def check(doc, lines):
    finds, ears = list(doc.finds), 0
    for ln in lines:
        finds += lint_line(doc, lines, ln)
    finds += lint_alphabet(doc, lines)
    if not doc.stories:
        finds.append(("REC-1", 1, "the file defines no user story"))
    for rec in doc.recs:
        if rec["withdrawn"] or rec["broken"]:
            continue
        got = [g for v in rec["views"] for g in lint_story(v["stories"], doc) + lint_statement(v.get("statement")) + lint_measure(v)]
        got = list(dict.fromkeys(got))
        finds += [(r, rec["id"], m) for r, m in got]
        ears += not any(r in ("E1-1", "E1-2") for r, _ in got)
    return finds + lint_split(doc) + lint_slice(doc) + H.lint_hostile(doc, lines) + E.check_extra(doc, lines), ears


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    head, rest = __doc__.split("\n", 1)
    ap = argparse.ArgumentParser(description=head, epilog=rest, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", help="the 01-requirements.md to lint")
    ap.add_argument("--max", type=int, default=80, help="active requirements before the E0-3 notice (default 80)")
    a = ap.parse_args(argv)
    if fault := H.record_fault(a.file):
        doc, finds, ears = P.Doc(a.file), [("PARSE", 1, fault)], 0
    else:
        try:
            lines, grammar = M.load(a.file)
        except (OSError, UnicodeDecodeError) as e:
            print(f"req_lint: cannot read {a.file}: {e}", file=sys.stderr)
            return 2
        doc = P.load(a.file, lines, grammar)
        finds, ears = check(doc, lines)
    for rule, where, msg in finds:
        print(f"FAIL {rule} {where if isinstance(where, str) else f'{doc.path}:{where}'}: {msg}")
    active = [r for r in doc.recs if not r["withdrawn"]]
    warn = int(len(active) > a.max)
    if warn:
        print(f"INFO E0-3 {len(active)} active requirements, over {a.max}: split the increment on a user-visible boundary")
    rows = sum(len(r) for _, r in doc.slices if r)
    counts = {"us": len(doc.stories), "req": len(active), "ears": ears, "slice": rows, "warnings": warn}
    print("COUNTS " + json.dumps(counts))
    print(f"req_lint: {counts['us']} US, {len(active)} active requirements ({len(doc.recs) - len(active)} withdrawn), "
          f"{ears} EARS, slice {rows}, {len(finds)} finding(s), {warn} warning(s) · {'FAIL' if finds else 'PASS'}")
    return 1 if finds else 0


if __name__ == "__main__":
    sys.exit(main())
