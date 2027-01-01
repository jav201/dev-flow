"""req_rules_extra.py: mechanical E1-8, E1-7, E1-11, and E0-3 slice-budget checks for req_lint.py (no CLI).

Standard library only. All word checks run through md_lines.forbids / md_lines.needs (O-1).
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostile as H  # noqa: E402
import md_lines as M  # noqa: E402
import req_parse as P  # noqa: E402

DEF_SEC_RE = re.compile(r"^#{1,6}\s+(?:definitions|glossary)\b", re.I)
MSG_EMIT_RE = re.compile(
    r"\b(?:emit|print|log|report|write|output|return|show|display)\s+"
    r"(?:an?\s+|the\s+)?(?:[a-z0-9_-]+\s+){0,2}(?:error|warning|diagnostic|notice|status|prompt|message)s?\b",
    re.I,
)
PLAT_RE = re.compile(
    r"\b(symlinks?|symbolic\s+links?|crlf|utf-8|bom|case-insensitive|windows|posix|backslashes|backslash|drive\s+letters?|fifos?)\b",
    re.I,
)
E1_7_ATTEMPT_RE = re.compile(r"^e1-7\s*:", re.I)
E1_11_ATTEMPT_RE = re.compile(r"^e1-11\s*:", re.I)
BUDGET_ATTEMPT_RE = re.compile(r"^budget\s*:", re.I)
E1_7_RE = re.compile(r"^E1-7:\s*([A-Za-z0-9._-]+)\s*\u2014\s*(.+)\.$")
E1_11_RE = re.compile(r"^E1-11:\s*([A-Za-z0-9._-]+)\s*\u2014\s*(.+)\.$")
BUDGET_RE = re.compile(r"^Budget:\s*([1-9][0-9]*)\s+files?\s*\u2014\s*(.+)\.$")
SRC_EXTS = (".py", ".rs", ".js", ".ts", ".tsx", ".jsx", ".go", ".c", ".cc", ".cpp", ".h", ".hpp", ".java", ".kt", ".rb", ".cs")
PLAT_ALIASES = {
    "symlink": ("symlink", "symbolic link", "lstat", "link"),
    "symlinks": ("symlink", "symbolic link", "lstat", "link"),
    "symbolic link": ("symlink", "symbolic link", "lstat", "link"),
    "symbolic links": ("symlink", "symbolic link", "lstat", "link"),
    "crlf": ("crlf", "line end", "eol"),
    "utf-8": ("utf-8", "utf8", "encoding"),
    "bom": ("bom", "utf-8", "encoding"),
    "case-insensitive": ("case-insensitive", "case", "filesystem", "windows", "macos"),
    "windows": ("windows", "win32", "cross-platform"),
    "posix": ("posix", "linux", "unix"),
    "backslash": ("backslash", "separator", "windows", "path"),
    "backslashes": ("backslash", "separator", "windows", "path"),
    "drive letter": ("drive", "windows", "path"),
    "drive letters": ("drive", "windows", "path"),
    "fifo": ("fifo", "special file", "regular file"),
    "fifos": ("fifo", "special file", "regular file"),
}


def _reason_ok(reason):
    return all(M.placeholder(r) is None and H.alpha_words(r) >= 3 for r in M.readings(reason))


def _load_waivers(req_path):
    """-> {'e1_7': set(id), 'e1_11': set(id), 'budget': int|None} from sibling 03-rulings.md."""
    out = {"e1_7": set(), "e1_11": set(), "budget": None}
    p = os.path.join(os.path.dirname(req_path) or ".", "03-rulings.md")
    if not os.path.isfile(p) or H.record_fault(p):
        return out
    try:
        lines, finds = M.load(p)
    except (OSError, UnicodeDecodeError):
        return out
    bad = {n for n, _ in finds}
    for ln in lines:
        if ln.kind != "text" or ln.n in bad:
            continue
        text = M.content(ln.text)
        if M.forbids(E1_7_ATTEMPT_RE, text) and (m := E1_7_RE.match(ln.text)) and _reason_ok(m.group(2)):
            out["e1_7"].add(m.group(1))
        elif M.forbids(E1_11_ATTEMPT_RE, text) and (m := E1_11_RE.match(ln.text)) and _reason_ok(m.group(2)):
            out["e1_11"].add(m.group(1))
        elif M.forbids(BUDGET_ATTEMPT_RE, text) and (m := BUDGET_RE.match(ln.text)) and _reason_ok(m.group(2)):
            out["budget"] = max(out["budget"] or 0, int(m.group(1)))
    return out


def _plan_text(req_path):
    parent = os.path.dirname(os.path.dirname(os.path.abspath(req_path)))
    plan = os.path.join(parent, "00-increments.md")
    if not os.path.isfile(plan) or H.record_fault(plan):
        return ""
    try:
        with open(plan, encoding="utf-8", errors="replace") as f:
            return f.read().lower()
    except OSError:
        return ""


def _has_code_span(raw):
    parts = raw.split("`")
    return any(s.strip() for s in parts[:len(parts) - 1 + len(parts) % 2][1::2])


def lint_definitions(doc, lines):
    """E1-8: no 'shall' inside Definitions or Glossary sections outside a requirement statement."""
    out, in_def = [], False
    for ln in lines:
        if ln.kind == "heading":
            in_def = bool(M.needs(DEF_SEC_RE, ln.text))
        elif in_def and ln.n not in doc.stmt and M.forbids(P.SHALL_RE, ln.text):
            out.append(("E1-8", ln.n, "'shall' in Definitions/Glossary section: write definitions without 'shall'"))
    return out


def lint_messages_and_platform(doc, waivers):
    """E1-7 (message literal/pattern in backticks) and E1-11 (platform-shaped inputs backed by plan Assumptions)."""
    out, plan = [], _plan_text(doc.path)
    for rec in (r for r in doc.recs if not r["withdrawn"] and not r["broken"]):
        raw = rec["fields"].get("statement", "")
        if not raw:
            continue
        if M.forbids(MSG_EMIT_RE, raw) and not _has_code_span(raw) and rec["id"] not in waivers["e1_7"]:
            out.append(("E1-7", rec["id"], "message-emission statement names no literal or pattern in backticks (or E1-7 waiver in 03-rulings.md)"))
        if plan and rec["id"] not in waivers["e1_11"]:
            hits = M.forbids(PLAT_RE, raw)
            if hits:
                kw = " ".join(hits[0].group(1).lower().split())
                aliases = PLAT_ALIASES.get(kw, (kw,))
                if not any(a in plan for a in aliases):
                    out.append(("E1-11", rec["id"], f"statement names platform-shaped input '{kw}' not covered in 00-increments.md Assumptions or E1-11 waiver"))
    return out


def _is_source_path(cell):
    tok = M.readings(cell)[0].strip().strip("`")
    if not tok or " " in tok:
        return ""
    norm = tok.replace("\\", "/").lstrip("./")
    base = norm.rsplit("/", 1)[-1].lower()
    if norm.startswith("tests/") or base.startswith("test_") or base.endswith(("_test.rs", "_test.py", "_test.go")):
        return ""
    return norm if (norm.lower().endswith(SRC_EXTS) or "/" in norm) else ""


def _slice_headers(lines):
    by_first = {}
    for tbl in M.tables(lines):
        data = [ln for ln in tbl[1:] if ln.role == "data" and ln.kind == "row"]
        if data:
            by_first[data[0].n] = [M.label(c) for c in M.cells(tbl[0].text)]
    return by_first


def lint_slice_budget(doc, lines, waivers):
    """E0-3: >4 distinct non-test source files in a Slice table require a Group column (each <=4) or Budget ruling."""
    out, headers = [], _slice_headers(lines)
    for hline, rows in doc.slices:
        if not rows:
            continue
        cols = headers.get(rows[0][0], [])
        fcol = next((i for i, h in enumerate(cols) if any(k in h for k in ("file", "path", "module"))), 1 if len(cols) >= 2 else 0)
        gcol = next((i for i, h in enumerate(cols) if any(k in h for k in ("group", "chunk", "sub-inc"))), None)
        files, by_group = set(), {}
        for _, text in rows:
            cs = M.cells(text)
            if fcol < len(cs) and (sp := _is_source_path(cs[fcol])):
                files.add(sp)
                if gcol is not None and gcol < len(cs):
                    by_group.setdefault(M.readings(cs[gcol])[0].strip(), set()).add(sp)
        if len(files) <= 4:
            continue
        if gcol is not None:
            groups = {k: v for k, v in by_group.items() if k}
            if len(groups) < 2 or any(len(v) > 4 for v in groups.values()):
                out.append(("E0-3", hline, f"slice names {len(files)} distinct source files (> 4): Group column must split into >= 2 groups of <= 4 files"))
        elif waivers["budget"] is None or waivers["budget"] < len(files):
            out.append(("E0-3", hline, f"slice names {len(files)} distinct source files (> 4) with no Group split or Budget ruling in 03-rulings.md"))
    return out


def check_extra(doc, lines):
    """-> extra (rule, where, msg) findings for req_lint.check."""
    waivers = _load_waivers(doc.path)
    return lint_definitions(doc, lines) + lint_messages_and_platform(doc, waivers) + lint_slice_budget(doc, lines, waivers)
