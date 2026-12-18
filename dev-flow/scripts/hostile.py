"""hostile.py: E1-5 outside-input hostile-content lint and shared pre-load record guard (no CLI). Standard library only.

Shared pre-load guard (R-TAN-011):
  record_fault(path) -> str | None
    Checks os.stat(path) and one bounded binary read of at most MAX_BYTES + 1 bytes before md_lines.load. Refuses a path
    that is not a regular file ("is not a regular file") or exceeds MAX_BYTES = 1048576 ("exceeds the 1048576-byte size
    limit"). OSError on stat or read (including missing files) returns None so the caller reports its own read error.

Shared text helper:
  alpha_words(reading) -> int
    Counts space-separated tokens of a markup reading that hold at least one Unicode letter (as req_lint.py).

E1-5 outside-input hostile-content lint (R-TAN-009, R-TAN-012):
  valid_hostile_waiver(lines) -> set[str]
    Reads plain-text lines (kind == "text", closed alphabet only) matching
    `E1-5: no outside input in <id>[, <id>] — <reason>.` in both md_lines readings with identical captured id lists, a
    raw reason free of any form of `trust` in either reading, and a non-placeholder reason of at least 3 alphabetic
    words in both readings. Returns the union of waived requirement ids.

  lint_hostile(doc, lines) -> list[tuple]
    Scans bracket-stripped statement views of active, non-broken requirements in doc.recs (never doc.slices) for
    SURFACE_RE via md_lines.forbids. Any waiver id not naming an active surface requirement is a finding at line 1.
    Satisfied globally iff any active, non-broken requirement matches CONDITION_RE in every view and its captured If
    condition matches both SURFACE_RE and HOSTILE_RE (everyday words and bare comparators count only inside hostile
    phrases, comparators bind only fitting units from 1 or a `limit`/`maximum`/`cap` phrase, `non-` joins
    `UTF-8`/`encoding`, hyphen-joined id tokens never count, and `..` matches a whole path segment; ordinary-sense
    phrases and business-rule byte or character counts are a declared limit with E3 as backstop) in both readings
    (md_lines.needs); the response clause never satisfies. Otherwise, each unwaived surface requirement
    (never waiving views matching INPUT_VERB_RE) produces one E1-5 finding at its own line naming the first surface word.

Every regex is evaluated strictly through md_lines.forbids / md_lines.needs (tests/test_word_rules.py).
"""
import os
import re
import stat
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import md_lines as M  # noqa: E402

MAX_BYTES = 1048576
SURFACE_RE = re.compile(
    r"\b(?:files?|paths?|arguments?|clipboards?|environments?|urls?|stdin|standard\s+input"
    r"|inputs?|folders?|director(?:y|ies)|uploads?)\b",
    re.I,
)
HOSTILE_RE = re.compile(
    r"(?:(?<![A-Za-z0-9]-)\b(?:oversized|(?:sizes?|bytes?|lengths?|depths?|lines?)\s+limits?|too\s+large|too\s+long"
    r"|outside\s+the|control\s+char(?:acter)?s?|nul|null\s+bytes?"
    r"|escape\s+(?:sequences?|char(?:acter)?s?|codes?)|ansi\s+escapes?"
    r"|(?:not\s+(?:valid\s+)?|invalid\s+|non-)(?:utf-8|encoding)"
    r"|(?:(?:more|greater|larger)\s+than|exceeds?)\s+[1-9][0-9,._]*\s*(?:bytes?|kib|mib|gib|kb|mb|gb)"
    r"|(?:longer|more|greater)\s+than\s+[1-9][0-9,._]*\s*char(?:acter)?s"
    r"|deeper\s+than\s+[1-9][0-9,._]*\s*levels"
    r"|(?:(?:larger|longer|deeper|greater|more)\s+than|exceeds?)\s+(?:the|its|a)\s+(?:[a-z-]+\s+)?(?:limit|maximum|cap)"
    r'''|malformed|non-printable|traversals?|symlinks?)\b(?!-[A-Za-z0-9])|(?<![^\s"'/\\(])\.\.(?![^\s"'/\\),;:]))''',
    re.I,
)
CONDITION_RE = re.compile(r"^if\s+(\S.*?),\s*then\s+the\s+system\s+shall\b", re.I)
INPUT_VERB_RE = re.compile(
    r"\b(?:read(?:s|ing)?|open(?:s|ed|ing)?|load(?:s|ed|ing)?|import(?:s|ed|ing)?|pars(?:e|es|ed|ing)"
    r"|accept(?:s|ed|ing)?|receiv(?:e|es|ed|ing)|given|tak(?:e|es|en|ing)|took)\b",
    re.I,
)
TRUST_RE = re.compile(r"\b(?:un|dis|mis|en)?trust[a-z]*\b", re.I)
WAIVER_RE = re.compile(
    r"^E1-5: no outside input in "
    r"((?:HLR|LLR|R)-[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*(?:, (?:HLR|LLR|R)-[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*)*)"
    r" — (.+)\.$"
)
UNWAIVED_MSG = (
    "active requirement {rid} names outside input '{word}' without an active hostile-content "
    "unwanted-event requirement or a valid E1-5 no-outside-input ruling (see references/forms.md for both vocabularies)"
)


def alpha_words(reading):
    """Count space-separated tokens of a markup reading carrying at least one Unicode letter."""
    return sum(any(c.isalpha() for c in w) for w in reading.split())


def record_fault(path):
    """Refuse a non-regular file or one over MAX_BYTES before reading; OSError falls through to the caller's load."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    if not stat.S_ISREG(st.st_mode):
        return "is not a regular file"
    if st.st_size > MAX_BYTES:
        return f"exceeds the {MAX_BYTES}-byte size limit"
    try:
        with open(path, "rb") as f:
            data = f.read(MAX_BYTES + 1)
    except OSError:
        return None
    if len(data) > MAX_BYTES:
        return f"exceeds the {MAX_BYTES}-byte size limit"
    return None


def valid_hostile_waiver(lines):
    """Collect waived requirement ids from valid plain-text E1-5 ruling lines."""
    waived = set()
    for ln in lines:
        if ln.kind != "text" or M.strange(ln.text):
            continue
        ms = M.needs(WAIVER_RE, ln.text)
        if not ms or ms[0].group(1) != ms[1].group(1):
            continue
        raw_reason = ln.text.partition("—")[2]
        if M.forbids(TRUST_RE, raw_reason):
            continue
        reasons = (ms[0].group(2), ms[1].group(2))
        if all(M.placeholder(r) is None and alpha_words(r) >= 3 for r in reasons):
            waived.update(ms[0].group(1).split(", "))
    return waived


def _stmt_forbids(rx, rec):
    for v in rec["views"]:
        ms = M.forbids(rx, v.get("statement", ""))
        if ms:
            return ms
    return []


def _cond_satisfies(rec):
    views = rec["views"]
    if not views:
        return False
    for v in views:
        ms = M.needs(CONDITION_RE, v.get("statement", ""))
        if not ms:
            return False
        if not all(M.needs(SURFACE_RE, m.group(1)) and M.needs(HOSTILE_RE, m.group(1)) for m in ms):
            return False
    return True


def lint_hostile(doc, lines):
    """E1-5: require hostile-content unwanted-event handling or a valid per-id waiver for active outside-input requirements."""
    active = [r for r in doc.recs if not r["withdrawn"] and not r["broken"]]
    surface = []
    for rec in active:
        ms = _stmt_forbids(SURFACE_RE, rec)
        if ms:
            surface.append((rec, ms[0].group(0).lower()))
    surface_ids = {r["id"] for r, _ in surface}
    waived = valid_hostile_waiver(lines)
    finds = [("E1-5", 1, f"E1-5 ruling names '{wid}', which is not an active requirement naming an outside input surface")
             for wid in sorted(waived) if wid not in surface_ids]
    if any(_cond_satisfies(rec) for rec in active):
        return finds
    for rec, word in surface:
        if rec["id"] in waived and not _stmt_forbids(INPUT_VERB_RE, rec):
            continue
        finds.append(("E1-5", rec["line"], UNWAIVED_MSG.format(rid=rec["id"], word=word)))
    return finds
