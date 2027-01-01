"""rust_rules.py: pure Rust lexer, kept-test/importer analyzer, #[cfg(test)] extractor, and Rust comment/pragma rules.

Standard library only. Handles raw strings (r#"..."#), byte/C strings, char/byte-char literals vs lifetimes,
line comments (// vs /// and //! rustdoc), and nested block comments.
"""
import os, posixpath, re, sys, unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comments_rules, hostile, md_lines as M, scan_rules  # noqa: E402

ALLOWED, DISALLOWED, LINE_KINDS = comments_rules.ALLOWED, comments_rules.DISALLOWED, comments_rules.LINE_KINDS
RUST_PRAGMA_KINDS = comments_rules.PRAGMA_KINDS + ("ALLOW",)
SHEBANG_RE = re.compile(r"^#! */[^\s]+(?: +[^\s]+){0,3} *$")
RS_HEADER_RE = re.compile(
    r"^(?:// SPDX-License-Identifier: +\(?[A-Za-z0-9.+-]+\)?(?: +(?:AND|OR|WITH) +\(?[A-Za-z0-9.+-]+\)?)* *"
    r"|// SPDX-FileCopyrightText: +\S.{0,119}|// Copyright (?:\(c\) |\u00a9 )?[0-9]{4}(?:-[0-9]{4})?(?:[ ,].{1,100})?"
    r"|// Licensed under the [A-Za-z0-9. -]{3,80})$")
_REQ_ID = r"(?:R|HLR|LLR)-(?:[A-Z0-9]{1,8}-)?[0-9]+(?:\.[0-9]+)*"
RS_REQ_TAG_RE = re.compile(rf"^// *(?:(?i:req): *)?{_REQ_ID}(?:(?: *, *| +){_REQ_ID})* *$")
RS_FMT_RE = re.compile(r"^// *rustfmt::skip *$")
RS_ALLOW_ATTR_RE = re.compile(r"#!?\[ *allow\([^)\n]+\) *\]")
RS_FMT_ATTR_RE = re.compile(r"#!?\[ *rustfmt::skip *\]")
ALLOW_ATTEMPT_RE = re.compile(r"^comment:\s*allow\b", re.I)
ALLOW_RULING_RE = re.compile(r"^Comment: ALLOW `([^`]+)` \(([1-9][0-9]*)\) \u2014 (.+)\.$")
SKIPPED_ATTEMPT_RE = re.compile(r"^skipped\s*:", re.I)
SKIPPED_RULING_RE = re.compile(r"^Skipped: `([^`]+)` \u2014 (.+)\.$")
MOD_DECL_RE = re.compile(r"\b(?:pub(?:\([^)]*\))?\s+)?mod\s+([A-Za-z_][A-Za-z0-9_]*)\s*;")
USE_STMT_RE = re.compile(r"\b(?:pub(?:\([^)]*\))?\s+)?use\s+([^;]+);")
IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
TEST_ATTR_RE = re.compile(r"#\[\s*(?:core::prelude::v1::|std::prelude::v1::)?(?:test|tokio::test|async_std::test|rstest)\b")
CFG_TEST_RE = re.compile(r"#\[\s*cfg\s*\(\s*(?:test|all\s*\([^)]*\btest\b[^)]*\))\s*\)\s*\]")
MOD_OPEN_RE = re.compile(r"\b(?:pub(?:\([^)]*\))?\s+)?mod\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{")
FN_HEAD_RE = re.compile(r"\b(?:pub(?:\([^)]*\))?\s+)?(?:default\s+|const\s+|async\s+|unsafe\s+|extern(?:\s+\"[^\"]*\")?\s+)*fn\s+([A-Za-z_][A-Za-z0-9_]*)\b")
SLASH_RE = re.compile(r"[/\\]")
PKG_NAME_RE = re.compile(r'(?m)^\s*name\s*=\s*"([A-Za-z0-9_-]+)"')


def _ident_prev(t, i):
    return i > 0 and (t[i - 1].isalnum() or t[i - 1] == "_")
def _blank(s):
    return "".join("\n" if c == "\n" else " " for c in s)
def _advance(s, line, col):
    nl = s.count("\n")
    return (line + nl, len(s) - s.rfind("\n") - 1) if nl else (line, col + len(s))


def _scan_block(t, i):
    n, d, j = len(t), 1, i + 2
    while j < n and d > 0:
        d += (t[j:j + 2] == "/*") - (t[j:j + 2] == "*/")
        j += 2 if t[j:j + 2] in ("/*", "*/") else 1
    if d != 0:
        return i, "", "", "unterminated Rust block comment"
    raw = t[i:j]
    k = "doc" if (raw.startswith("/**") and not raw.startswith("/***") and raw != "/**/") or raw.startswith("/*!") else "block"
    return j, k, raw, ""
def _scan_string(t, i):
    n = len(t)
    if not _ident_prev(t, i) and (t[i:i + 2] in ("br", "cr") or t[i] == "r"):
        j, h = i + (2 if t[i:i + 2] in ("br", "cr") else 1), 0
        while j < n and t[j] == "#":
            h, j = h + 1, j + 1
        if j < n and t[j] == '"':
            close = '"' + "#" * h
            end = t.find(close, j + 1)
            return (i, "", "unterminated Rust raw string") if end < 0 else (end + len(close), t[j + 1:end], "")
    if t[i] == '"' or (t[i] in ("b", "c") and i + 1 < n and t[i + 1] == '"' and not _ident_prev(t, i)):
        j, body = i + (2 if t[i] in ("b", "c") else 1), []
        while j < n and t[j] != '"':
            step = 2 if t[j] == "\\" and j + 1 < n else 1
            body.append(t[j:j + step])
            j += step
        return (i, "", "unterminated Rust string") if j >= n else (j + 1, "".join(body), "")
    return None
def _scan_char(t, i):
    n = len(t)
    q = i + 1 if t[i] == "b" and i + 1 < n and t[i + 1] == "'" and not _ident_prev(t, i) else (i if t[i] == "'" else -1)
    if q < 0:
        return None
    if q + 2 < n and t[q + 1] == "\\":
        end = t.find("'", q + 2)
        return end + 1 if 0 < end - q <= 12 and "\n" not in t[q:end] else None
    return q + 3 if q + 2 < n and t[q + 2] == "'" and t[q + 1] != "\n" else None


def _scan_step(t, i, line, col, code, comments, strings):
    two = t[i:i + 2]
    if two == "//":
        end = t.find("\n", i)
        raw = t[i:len(t) if end < 0 else end]
        k = "doc" if (raw.startswith("///") and not raw.startswith("////")) or raw.startswith("//!") else "line"
        comments.append((line, col, k, raw))
        code.append(" " * len(raw))
        return i + len(raw), line, col + len(raw), ""
    if two == "/*":
        j, k, raw, fault = _scan_block(t, i)
        if fault:
            return i, line, col, fault
        comments.append((line, col, k, raw))
        code.append(_blank(raw))
        return j, *_advance(raw, line, col), ""
    if (st := _scan_string(t, i)) is not None:
        j, inner, fault = st
        if fault:
            return i, line, col, fault
        strings.append(inner)
        code.append(_blank(t[i:j]))
        return j, *_advance(t[i:j], line, col), ""
    if (ce := _scan_char(t, i)) is not None:
        code.append(" " * (ce - i))
        return ce, line, col + (ce - i), ""
    code.append(t[i])
    return i + 1, *((line + 1, 0) if t[i] == "\n" else (line, col + 1)), ""


def scan_rust(text):
    """-> (code_text, comments [(line, col, kind, raw)], strings [str], fault)."""
    n, i, line, col, code, comments, strings = len(text), 0, 1, 0, [], [], []
    while i < n:
        i, line, col, fault = _scan_step(text, i, line, col, code, comments, strings)
        if fault:
            return "", [], [], fault
    return "".join(code), comments, strings, ""
def decode_rust(data):
    if b"\x00" in data:
        return "", "contains NUL byte"
    if data.count(b"\r") != data.count(b"\r\n"):
        return "", "contains bare CR"
    try:
        return data.decode("utf-8-sig"), ""
    except UnicodeDecodeError:
        return "", "is not valid UTF-8"
def matching_brace(code, open_pos):
    depth = 0
    for i in range(open_pos, len(code)):
        depth += (code[i] == "{") - (code[i] == "}")
        if depth == 0:
            return i
    return -1
def cfg_test_spans(code):
    spans = []
    for m in CFG_TEST_RE.finditer(code):
        brace, semi = code.find("{", m.end()), code.find(";", m.end())
        if semi != -1 and (brace == -1 or semi < brace):
            spans.append((m.start(), semi + 1))
        elif brace != -1 and (end := matching_brace(code, brace)) != -1:
            spans.append((m.start(), end + 1))
    return spans
def cfg_test_text(data):
    text, fault = decode_rust(data)
    code, _, _, sfault = ("", [], [], fault) if fault else scan_rust(text)
    return "" if sfault else "\n".join(text[a:b] for a, b in cfg_test_spans(code))


def src_cfg_test_texts(src_roots):
    out = []
    for root in src_roots:
        for dp, dirs, files in (os.walk(root) if os.path.isdir(root) else ()):
            dirs[:] = [d for d in dirs if d != "target" and not d.startswith(".")]
            for name in (f for f in files if f.endswith(".rs")):
                try:
                    with open(os.path.join(dp, name), "rb") as f:
                        if s := cfg_test_text(f.read()):
                            out.append(s)
                except OSError:
                    pass
    return out
def _rust_test_names(code, path):
    names, counts, stack, pending, i, n = set(), {}, [], False, 0, len(code)
    while i < n:
        ch = code[i]
        if ch in "{}":
            stack.append("") if ch == "{" else (stack.pop() if stack else None)
            pending, i = False, i + 1
        elif ch == "#" and (m := TEST_ATTR_RE.match(code, i)):
            pending, i = True, m.end()
        elif m := MOD_OPEN_RE.match(code, i):
            stack.append(m.group(1))
            pending, i = False, m.end()
        elif m := FN_HEAD_RE.match(code, i):
            prefix = "::".join(s for s in stack if s)
            qual = f"{path}::{prefix}::{m.group(1)}" if prefix else f"{path}::{m.group(1)}"
            if pending:
                names.add(qual)
                counts[qual], pending = counts.get(qual, 0) + 1, False
            i = m.end()
        else:
            i += 1
    return names, {k: v for k, v in counts.items() if v > 1}
def parse_rust_source(data, path):
    text, fault = decode_rust(data)
    if fault:
        return set(), set(), set(), {}, fault
    code, _, raw_strings, fault = scan_rust(text)
    if fault:
        return set(), set(), set(), {}, "does not parse"
    imports = {m.group(1) for m in MOD_DECL_RE.finditer(code)}
    for m in USE_STMT_RE.finditer(code):
        imports.update(t for t in IDENT_RE.findall(m.group(1)) if t not in ("self", "super", "as", "pub"))
    return imports, {SLASH_RE.split(s)[-1] for s in raw_strings if s}, *_rust_test_names(code, path), ""
def crate_names_of(top):
    try:
        with open(os.path.join(top, "Cargo.toml"), encoding="utf-8", errors="replace") as f:
            return {m.group(1).replace("-", "_") for m in PKG_NAME_RE.finditer(f.read())}
    except OSError:
        return set()
def rust_importers(changed, facts, tests, crate_names=()):
    reached = {p for p in changed if p.endswith(".rs")}
    if not reached:
        return []
    names, bases, pending = set(), set(), list(reached)
    while pending:
        for p in pending:
            stem, parts = posixpath.splitext(posixpath.basename(p))[0], posixpath.splitext(p)[0].split("/")
            names |= set(crate_names) | ({parts[-2]} if stem == "mod" and len(parts) >= 2 else ({"crate"} if stem in ("lib", "main") else {stem}))
            bases.add(posixpath.basename(p))
        pending = [p for p, (imp, strs, _, _) in facts.items()
                   if p.endswith(".rs") and p not in reached and (imp & names or strs & (names | bases))]
        reached.update(pending)
    folder = tests.rstrip("/") + "/"
    return sorted(p for p in reached if p in facts and p.endswith(".rs") and p.startswith(folder)
                  and "/" not in p[len(folder):] and bool(facts[p][2]))


def _classify_rs_comment(line, col, raw):
    if any(unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") for c in raw) or scan_rules.CTRL_RE.search(raw):
        return DISALLOWED
    if (line == 1 and col == 0 and SHEBANG_RE.fullmatch(raw)) or (1 <= line <= 10 and col == 0 and RS_HEADER_RE.fullmatch(raw)) or RS_REQ_TAG_RE.fullmatch(raw):
        return ALLOWED
    return "FMT" if RS_FMT_RE.fullmatch(raw) else DISALLOWED
def rust_file_findings(path, data, added):
    """-> (findings [(path, line, kind)], total, allowed, fault) for one Rust .rs file."""
    text, fault = decode_rust(data)
    code, comments, _, sfault = ("", [], [], fault) if fault else scan_rust(text)
    if sfault:
        return [], 0, 0, fault or "cannot tokenize Rust source"
    keep, findings, total, allowed = (None if added is None else set(added)), [], 0, 0
    for line, col, kind, raw in comments:
        if kind != "doc" and (keep is None or line in keep):
            total += 1
            v = _classify_rs_comment(line, col, raw)
            allowed, findings = allowed + (v == ALLOWED), findings + ([] if v == ALLOWED else [(path, line, v)])
    for lno, cline in enumerate(code.splitlines(), 1):
        if keep is None or lno in keep:
            n_a, n_f = len(RS_ALLOW_ATTR_RE.findall(cline)), len(RS_FMT_ATTR_RE.findall(cline))
            total += n_a + n_f
            findings += [(path, lno, "ALLOW")] * n_a + [(path, lno, "FMT")] * n_f
    return findings, total, allowed, ""
def parse_comment_rulings(where, lines, finds):
    """-> (rulings, gaps) supporting Python comments_rules kinds and Rust `Comment: ALLOW`."""
    bad = {n for n, _ in finds}
    allow = [ln for ln in lines if ln.kind in LINE_KINDS and M.forbids(ALLOW_ATTEMPT_RE, M.content(ln.text))]
    found, gaps = comments_rules.parse_rulings(where, [ln for ln in lines if ln not in allow], finds)
    for ln in allow:
        m = ALLOW_RULING_RE.match(ln.text) if ln.kind == "text" and ln.n not in bad else None
        if m and comments_rules._canonical_path(m.group(1)) and all(M.placeholder(r) is None and hostile.alpha_words(r) >= 3 for r in M.readings(m.group(3))):
            found.append({"kind": "ALLOW", "path": m.group(1), "count": int(m.group(2)), "where": where, "n": ln.n})
        else:
            gaps.append(f"{where}:{ln.n}: comment ruling line is not in the comment ruling form")
    return found, gaps


def apply_comment_rulings(findings, rulings):
    """-> (kept, ruled, gaps) across Python pragma kinds plus Rust ALLOW."""
    py_k, py_r, gaps = comments_rules.apply_rulings([f for f in findings if f[2] != "ALLOW"], [r for r in rulings if r["kind"] != "ALLOW"])
    rs_f = [f for f in findings if f[2] == "ALLOW"]
    by_p, seen, drop = {}, set(), set()
    for i, f in enumerate(rs_f):
        by_p.setdefault(f[0], []).append(i)
    for r in (r for r in rulings if r["kind"] == "ALLOW"):
        at, hits = f"{r['where']}:{r['n']}", by_p.get(r["path"], [])
        if r["path"] in seen:
            gaps.append(f"{at}: duplicate comment ruling for ALLOW {r['path']}")
        elif not hits:
            seen.add(r["path"])
            gaps.append(f"{at}: comment ruling matches no tool pragma")
        elif len(hits) == r["count"]:
            seen.add(r["path"])
            drop.update(hits)
        else:
            seen.add(r["path"])
            gaps.append(f"{at}: comment ruling covers {r['count']} pragma(s), the file has {len(hits)}")
    return py_k + [f for i, f in enumerate(rs_f) if i not in drop], py_r + len(drop), gaps


def skipped_lines(lines, finds):
    """-> (ruled {path: line_no}, bad [line_no]) for `Skipped: `<path>` — <reason>.` rulings (R-09)."""
    refused, ruled, bad = {n for n, _ in finds}, {}, []
    for ln in lines:
        if ln.kind in LINE_KINDS and M.forbids(SKIPPED_ATTEMPT_RE, M.content(ln.text)):
            m = SKIPPED_RULING_RE.match(ln.text) if ln.kind == "text" and ln.n not in refused else None
            if m and all(M.placeholder(r) is None and hostile.alpha_words(r) >= 3 for r in M.readings(m.group(2))):
                ruled.setdefault(m.group(1), ln.n)
            else:
                bad.append(ln.n)
    return ruled, bad
