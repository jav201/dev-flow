"""scan_rules.py: the rules of scan_check.py on strings and bytes (no CLI, no git, no file system). Standard library only.

Rules: HOME (account home path), DENY (deny-list pattern, Unicode case folding), UTF8, FFFD, CTRL, EOL, SIZE. This module holds the
home-path shapes, the deny-list form and matching, masking of printed text, the findings of one judged entry, the waiver line form,
and the waiver and print-cap arithmetic. scan_check.py reads git and files and calls these.
"""
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostile  # noqa: E402
import md_lines as M  # noqa: E402

RULES = ("HOME", "DENY", "UTF8", "FFFD", "CTRL", "EOL", "SIZE")
PRINT_CAP, DENY_CAP, DENY_MAX, DENY_MIN = 5, 65536, 500, 3
NAME = r"([^\W_](?:[\w.-]*\w)?)"
HOME_RE = re.compile(r"(?<![\w.-])(?:/home/|/Users/)NAME|(?<![\w.-])[A-Za-z]:(?:/|\\{1,2})(?i:users)(?:/|\\{1,2})NAME"
                     r"|(?<![\w.-])/mnt/[A-Za-z]/(?i:users)/NAME|(?<![\w.-])/[A-Za-z]/(?i:users)/NAME".replace("NAME", NAME))
CTRL_RE = re.compile(r"[\x00\x08\u202a-\u202e\u2066-\u2069]")
ESCAPED_RE = re.compile("[\udc80-\udcff][^\n]*")
WAIVER_RE = re.compile(r"^Scan: (HOME|UTF8|FFFD|CTRL|EOL|SIZE) `([^`]+)` \(([1-9][0-9]*)\) — (.+)\.$")
ATTEMPT_RE = re.compile(r"^scan:", re.I)
PLACEHOLDERS = frozenset(("user", "username", "name", "you", "me", "runner", "runneradmin", "public", "default", "shared", "example",
                          "linuxbrew", "ubuntu", "ec2-user", "vagrant"))
BINARY = frozenset(".png .jpg .jpeg .gif .webp .bmp .ico .pdf .zip .gz .tgz .bz2 .xz .7z .tar .jar .whl .woff .woff2 .ttf .otf .eot "
                   ".mp3 .mp4 .wav .ogg .webm .mov .pyc .so .dll .dylib .exe .bin .db .sqlite .sqlite3 .pkl .npy .npz .parquet .glb "
                   ".stl .xlsx .docx .pptx".split())
FFFD_BYTES = b"\xef\xbf\xbd"


def home_spans(text):
    """-> the (start, end) offsets of each account home path in text, sorted; the five shapes, no placeholder name."""
    return [m.span() for m in HOME_RE.finditer(text) if next(g for g in m.groups() if g).lower() not in PLACEHOLDERS]


def deny_hits(text, patterns):
    """-> the sorted deny-list lines of the patterns text holds (case-folded containment, nothing else)."""
    folded = text.casefold()
    return sorted(n for n, pat in patterns if pat.casefold() in folded)


def deny_lines(text, patterns):
    """-> {line: lowest deny-list line} for the lines of text that hold a pattern; only the patterns that hit are walked."""
    folded, lowest = text.casefold(), {}
    for n, pat in patterns:
        key = pat.casefold()
        pos, line, last = folded.find(key), 1, 0
        while pos >= 0:
            line += folded.count("\n", last, pos)
            last = pos
            lowest[line] = min(n, lowest.get(line, n))
            end = folded.find("\n", pos)
            pos = -1 if end < 0 else folded.find(key, end + 1)
    return lowest


def deny_spans(text, patterns):
    """-> the masking spans of the patterns in text (ignore-case matching); used by mask alone, decides no finding."""
    spans = []
    for _, pat in patterns:
        mask_rx = re.compile(re.escape(pat), re.IGNORECASE)
        spans += [m.span() for m in mask_rx.finditer(text)]
    return sorted(spans)


def mask(text, patterns):
    """-> text as printed: home and deny spans become <masked>, a leftover deny pattern masks the whole text, then each Cc or
    CTRL character becomes `?`."""
    shown, pos = [], 0
    for start, end in sorted(home_spans(text) + deny_spans(text, patterns)):
        if start < pos:
            pos = max(pos, end)
        else:
            shown += [text[pos:start], "<masked>"]
            pos = end
    shown = "".join(shown) + text[pos:]
    if deny_hits(shown, patterns):
        shown = "<masked>"
    return "".join("?" if unicodedata.category(c) == "Cc" or CTRL_RE.fullmatch(c) else c for c in shown)


def line_findings(raw):
    """-> [(rule, fixed text)] of one line's bytes: HOME, UTF8, FFFD, CTRL in that order, at most one per rule."""
    text, found = raw.decode("utf-8", "replace"), []
    if home_spans(text):
        found.append(("HOME", "account home path"))
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError:
        found.append(("UTF8", "bytes that are not valid UTF-8"))
    if FFFD_BYTES in raw:
        found.append(("FFFD", "replacement character U+FFFD"))
    ctrl = CTRL_RE.search(text)
    if ctrl:
        found.append(("CTRL", f"control character U+{ord(ctrl.group()):04X}"))
    return found


def parse_deny(data):
    """-> (patterns [(line, text)], fault): the deny-list form; the first fault wins (size, UTF-8, per line, count)."""
    if len(data) > DENY_CAP:
        return [], f"is larger than {DENY_CAP} bytes"
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return [], "is not valid UTF-8"
    patterns = []
    for n, line in enumerate(text.split("\n"), 1):
        line = (line[:-1] if line.endswith("\r") else line).strip(" ")
        if not line or line.startswith("#"):
            continue
        if len(line) < DENY_MIN:
            return [], f"line {n}: pattern shorter than {DENY_MIN} characters"
        if any(unicodedata.category(c) == "Cc" for c in line):
            return [], f"line {n}: pattern with a control character"
        patterns.append((n, line))
    return (patterns, None) if len(patterns) <= DENY_MAX else ([], f"holds more than {DENY_MAX} patterns")


def is_binary(name):
    """-> True when the suffix of the file name (lower-cased, a leading dot is no suffix) is in the closed binary list."""
    return os.path.splitext(os.path.basename(name))[1].lower() in BINARY


def _numbers(buf, offsets, lf):
    """-> the 1-based line numbers of ascending offsets in buf, counting lf between them (one pass over buf)."""
    n, last, out = 1, 0, []
    for off in offsets:
        n += buf.count(lf, last, off)
        last = off
        out.append(n)
    return out


def _find_all(data, needle):
    pos = data.find(needle)
    while pos >= 0:
        yield pos
        pos = data.find(needle, pos + 1)


def _invalid_lines(data):
    """-> the 1-based numbers of the lines that hold bytes that are not valid UTF-8, ascending: one strict decode, and only on a
    failure one decode that keeps each invalid byte as a lone surrogate (U+DC80 to U+DCFF); one match per invalid line, none kept."""
    try:
        data.decode("utf-8")
        return []
    except UnicodeDecodeError:
        text = data.decode("utf-8", "surrogateescape")
        return _numbers(text, (m.start() for m in ESCAPED_RE.finditer(text)), "\n")


def _candidates(data):
    """-> the sorted line numbers a line rule could hit (whole-text pre-tests), so a clean file costs no per-line work."""
    text = data.decode("utf-8", "replace")
    nums = _numbers(text, [s for s, _ in home_spans(text)], "\n") + _numbers(text, [m.start() for m in CTRL_RE.finditer(text)], "\n")
    nums += _numbers(data, _find_all(data, FFFD_BYTES), b"\n") + _invalid_lines(data)
    return sorted(set(nums))


def _text_findings(data, added, patterns):
    """-> [(line, rule, text)] of a text file: the line rules on the candidate lines, DENY on the decoded text, then EOL."""
    keep = None if added is None else set(added)
    nums = [k for k in _candidates(data) if keep is None or k in keep]
    lines = data.split(b"\n") if nums else []
    found = [(k, rule, txt) for k in nums for rule, txt in line_findings(lines[k - 1])]
    if patterns:
        found += [(k, "DENY", f"deny-list line {n}") for k, n in deny_lines(data.decode("utf-8", "replace"), patterns).items()
                  if keep is None or k in keep]
    crlf = data.count(b"\r\n")
    if (keep is None or keep) and crlf and data.count(b"\n") > crlf:
        found.append((0, "EOL", "both CRLF and LF line ends"))
    return found


def _whole(text, patterns):
    """-> [(0, rule, text)] of a binary file's bytes: HOME and DENY alone, whole."""
    found = [(0, "HOME", "account home path")] if home_spans(text) else []
    hits = deny_hits(text, patterns)
    return found + ([(0, "DENY", f"deny-list line {hits[0]}")] if hits else [])


def file_findings(path, kind, data, added, patterns):
    """-> [(line, rule, text)] of one judged entry; line 0 is a whole file or the path name. added None: a file added since the base or
    untracked (every line, the path name too); a list: the added lines of a changed tracked file."""
    found = []
    if added is None:
        hits = deny_hits(path, patterns)
        found += [(0, "DENY", f"deny-list line {hits[0]} in the path name")] if hits else []
    if kind == "link":
        text = data.decode("utf-8", "replace")
        found += [(1, rule, txt) for rule, txt in line_findings(data)]
        found += [(1, "DENY", f"deny-list line {n}") for n in deny_hits(text, patterns)[:1]]
    elif kind == "file" and is_binary(path):
        found += _whole(data.decode("utf-8", "replace"), patterns)
    elif kind == "file":
        found += _text_findings(data, added, patterns) if added is None or added else []
    return found


def waivers(where, lines, finds):
    """-> (waiver dicts, gaps) of one rulings record: a `Scan:` line at column 0 in the form, else a gap for every attempt."""
    bad, found, gaps = {n for n, _ in finds}, [], []
    for ln in lines:
        if ln.kind not in ("text", "field", "cont", "quote", "bad") or not M.forbids(ATTEMPT_RE, M.content(ln.text)):
            continue
        m = WAIVER_RE.match(ln.text) if ln.kind == "text" and ln.n not in bad else None
        if m and all(M.placeholder(r) is None and hostile.alpha_words(r) >= 3 for r in M.readings(m.group(4))):
            found.append({"rule": m.group(1), "path": m.group(2), "count": int(m.group(3)), "where": where, "n": ln.n})
        else:
            gaps.append(f"{where}:{ln.n}: waiver line is not in the waiver form")
    return found, gaps


def apply_waivers(findings, waived_by):
    """-> (kept, waived, gaps): each waiver compares its count with every finding of its rule at its exact path; a finding is
    dropped and counted once however many waivers name it."""
    index, dropped, gaps = {}, set(), []
    for i, f in enumerate(findings):
        index.setdefault((f[0], f[2]), []).append(i)
    for w in waived_by:
        hit, at = index.get((w["path"], w["rule"]), []), f"{w['where']}:{w['n']}"
        if not hit:
            gaps.append(f"{at}: waiver matches no finding")
        elif len(hit) == w["count"]:
            dropped.update(hit)
        else:
            gaps.append(f"{at}: waiver covers {w['count']} finding(s), the file has {len(hit)}")
    return [f for i, f in enumerate(findings) if i not in dropped], len(dropped), gaps


def cap_findings(kept):
    """-> the findings to print: per path (sorted) by line then rule, at most 5 per rule, then the remaining-count entries."""
    by_path, shown = {}, []
    for f in kept:
        by_path.setdefault(f[0], []).append(f)
    for path in sorted(by_path):
        seen = dict.fromkeys(RULES, 0)
        for f in sorted(by_path[path], key=lambda f: (f[1], RULES.index(f[2]))):
            seen[f[2]] += 1
            if seen[f[2]] <= PRINT_CAP:
                shown.append(f)
        shown += [(path, 0, r, f"{seen[r] - PRINT_CAP} more finding(s) not printed") for r in RULES if seen[r] > PRINT_CAP]
    return shown
