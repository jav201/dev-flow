"""comments_rules.py: pure rules for comments_check.py on bytes, strings, and parsed rulings (no CLI, git, or filesystem).

Standard library only. Validates UTF-8, NUL, bare CR, and Python tokenization without invoking file encoding cookies;
classifies COMMENT tokens against the closed built-in allowlist and seven closed tool-pragma families; parses and
reconciles exact-count Comment: <KIND> rulings from 03-rulings.md; caps findings per file.
"""
import io
import os
import posixpath
import re
import sys
import tokenize
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostile  # noqa: E402
import md_lines as M  # noqa: E402
import scan_rules  # noqa: E402

PRINT_CAP = 5
ALLOWED = "allowed"
DISALLOWED = "DISALLOWED"
PRAGMA_KINDS = ("NOQA", "TYPE_IGNORE", "PRAGMA", "FMT", "PYLINT", "PYRIGHT", "NOSEC")
LINE_KINDS = ("text", "field", "cont", "quote", "bad")

SHEBANG_RE = re.compile(r"^#! */[^\s]+(?: +[^\s]+){0,3} *$")
COOKIE_RE = re.compile(r"^# *(?:-\*- *)?coding[:=] *[-_.A-Za-z0-9]+(?: *-\*-)? *$")
HEADER_RE = re.compile(
    r"^(?:"
    r"# SPDX-License-Identifier: +\(?[A-Za-z0-9.+-]+\)?(?: +(?:AND|OR|WITH) +\(?[A-Za-z0-9.+-]+\)?)* *"
    r"|# SPDX-FileCopyrightText: +\S.{0,119}"
    r"|# Copyright (?:\(c\) |\u00a9 )?[0-9]{4}(?:-[0-9]{4})?(?:[ ,].{1,100})?"
    r"|# Licensed under the [A-Za-z0-9. -]{3,80}"
    r")$"
)
_REQ_ID = r"(?:R|HLR|LLR)-(?:[A-Z0-9]{1,8}-)?[0-9]+(?:\.[0-9]+)*"
REQ_TAG_RE = re.compile(rf"^# *(?:(?i:req): *)?{_REQ_ID}(?:(?: *, *| +){_REQ_ID})* *$")
PRAGMA_RE = re.compile(
    r"^# *(?:"
    r"(?P<NOQA>(?i:noqa)(?:: *[A-Z]+[0-9]+(?: *, *[A-Z]+[0-9]+)*)?)"
    r"|(?P<TYPE_IGNORE>type: *ignore(?:\[ *[A-Za-z0-9_-]+(?: *, *[A-Za-z0-9_-]+)* *\])?)"
    r"|(?P<PRAGMA>pragma: *no +(?:cover|branch))"
    r"|(?P<FMT>fmt: *(?:off|on|skip))"
    r"|(?P<PYLINT>pylint: *(?:disable|enable)=[A-Za-z0-9_-]+(?:,[A-Za-z0-9_-]+)*)"
    r"|(?P<PYRIGHT>pyright: *ignore(?:\[ *[A-Za-z0-9_-]+(?: *, *[A-Za-z0-9_-]+)* *\])?)"
    r"|(?P<NOSEC>nosec(?:(?:: *| +)B[0-9]+(?: *, *B[0-9]+)*)?)"
    r") *$"
)
ATTEMPT_RE = re.compile(r"^comment:", re.I)
RULING_RE = re.compile(
    r"^Comment: (NOQA|TYPE_IGNORE|PRAGMA|FMT|PYLINT|PYRIGHT|NOSEC) `([^`]+)` \(([1-9][0-9]*)\) \u2014 (.+)\.$"
)


def extract_comments(data):
    """-> ([(line, col, text)], fault) for Python source bytes, never invoking PEP 263 codecs."""
    if b"\x00" in data:
        return [], "contains NUL byte"
    if data.count(b"\r") != data.count(b"\r\n"):
        return [], "contains bare CR"
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return [], "is not valid UTF-8"
    comments = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.ERRORTOKEN or (tok.type == tokenize.OP and tok.exact_type == tokenize.OP):
                return [], "cannot tokenize Python source"
            if tok.type == tokenize.COMMENT:
                comments.append((tok.start[0], tok.start[1], tok.string))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return [], "cannot tokenize Python source"
    return comments, ""


def classify_comment(line, col, text):
    """-> 'allowed', one of PRAGMA_KINDS, or 'DISALLOWED' for a single COMMENT token."""
    if any(unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") for c in text) or scan_rules.CTRL_RE.search(text):
        return DISALLOWED
    if line == 1 and col == 0 and SHEBANG_RE.fullmatch(text):
        return ALLOWED
    if line in (1, 2) and col == 0 and COOKIE_RE.fullmatch(text):
        return ALLOWED
    if 1 <= line <= 10 and col == 0 and HEADER_RE.fullmatch(text):
        return ALLOWED
    if REQ_TAG_RE.fullmatch(text):
        return ALLOWED
    m = PRAGMA_RE.fullmatch(text)
    if m:
        return m.lastgroup
    return DISALLOWED


def file_findings(path, data, added):
    """-> (findings [(path, line, kind)], total_comments, allowed_count, fault) for one Python file."""
    comments, fault = extract_comments(data)
    if fault:
        return [], 0, 0, fault
    keep = None if added is None else set(added)
    findings, total, allowed = [], 0, 0
    for line, col, text in comments:
        if keep is not None and line not in keep:
            continue
        total += 1
        kind = classify_comment(line, col, text)
        if kind == ALLOWED:
            allowed += 1
        else:
            findings.append((path, line, kind))
    return findings, total, allowed, ""


def _canonical_path(path):
    """-> True when path is a canonical relative POSIX path without wildcards or traversal."""
    if not path or path.startswith("/") or any(c in path for c in "\\*?["):
        return False
    if ".." in path.split("/"):
        return False
    return posixpath.normpath(path) == path and path != "."


def parse_rulings(where, lines, finds):
    """-> (ruling dicts, gap lines) for Comment: lines in one 03-rulings.md record."""
    bad, found, gaps = {n for n, _ in finds}, [], []
    for ln in lines:
        if ln.kind not in LINE_KINDS or not M.forbids(ATTEMPT_RE, M.content(ln.text)):
            continue
        m = RULING_RE.match(ln.text) if ln.kind == "text" and ln.n not in bad else None
        if (
            m
            and _canonical_path(m.group(2))
            and all(M.placeholder(r) is None and hostile.alpha_words(r) >= 3 for r in M.readings(m.group(4)))
        ):
            found.append(
                {"kind": m.group(1), "path": m.group(2), "count": int(m.group(3)), "where": where, "n": ln.n}
            )
        else:
            gaps.append(f"{where}:{ln.n}: comment ruling line is not in the comment ruling form")
    return found, gaps


def apply_rulings(findings, rulings):
    """-> (kept, ruled, gaps): waive exact-count pragma findings per (kind, path); never waive DISALLOWED."""
    index, seen, dropped, gaps = {}, set(), set(), []
    for i, f in enumerate(findings):
        if f[2] in PRAGMA_KINDS:
            index.setdefault((f[0], f[2]), []).append(i)
    for r in rulings:
        key, at = (r["kind"], r["path"]), f"{r['where']}:{r['n']}"
        if key in seen:
            gaps.append(f"{at}: duplicate comment ruling for {r['kind']} {r['path']}")
            continue
        seen.add(key)
        hits = index.get((r["path"], r["kind"]), [])
        if not hits:
            gaps.append(f"{at}: comment ruling matches no tool pragma")
        elif len(hits) == r["count"]:
            dropped.update(hits)
        else:
            gaps.append(f"{at}: comment ruling covers {r['count']} pragma(s), the file has {len(hits)}")
    return [f for i, f in enumerate(findings) if i not in dropped], len(dropped), gaps


def _message(kind):
    """-> display message for a finding kind."""
    return "disallowed comment" if kind == DISALLOWED else f"unruled tool pragma ({kind})"


def cap_findings(kept):
    """-> [(path, line, message)] sorted by path and ascending line, capped at PRINT_CAP per file."""
    by_path, shown = {}, []
    for f in kept:
        by_path.setdefault(f[0], []).append(f)
    for path in sorted(by_path):
        items = sorted(by_path[path], key=lambda f: (f[1], f[2]))
        shown += [(path, line, _message(kind)) for _, line, kind in items[:PRINT_CAP]]
        if len(items) > PRINT_CAP:
            shown.append((path, 0, f"{len(items) - PRINT_CAP} more finding(s) not printed"))
    return shown
