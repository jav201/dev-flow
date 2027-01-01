"""handback_check.py: each worker's hand-back is a committed file of the increment and every item it did not run reaches the record.

  handback_check.py --batch <batch> --inc <inc>

Judged: the increment folder holds at least one hand-back file `handback-<role>.md` in the work tree (one that HEAD holds and the work tree
lost is a gap, its versions still carried), each equal to its commit, valid UTF-8 and free of the characters the record reader refuses.
Each holds one or more lines `Not run: <item>` at column 0 (or `Not run: None.`). A title (`## Not run`, `5. NOT RUN`, `**Not run:**`)
is no such line, and a part (the lines after a title up to a heading, a whole bold line, another title or a higher column-0 number) holds
only such lines. An attempt, a line that reads as `not run` with `:`, `(`, a dash or a qualifier and a colon after it, once a tab, a
no-break space, quote, heading, list, number and task markers are stripped, is a gap. The text of each Not run line other than `None.`,
and in every version of a hand-back committed after the increment base (a deleted one included) of each attempt and part line too, occurs
in the Not run section of the committed 04-validation.md. No ruling clears a gap.
Git runs as `git -C <top>` from the top level (kept_io, scan_check.git_bytes), a work-tree read walks its path with lstat (kept_io.walk).
Output: `HANDBACK  <path>[:<line>]: <reason>` lines (never a hand-back's text), `COUNTS {...}`, `handback_check: ... · PASS|FAIL`.
Exit 0 with no gap line, 1 with one or more, 2 on a usage error.
"""
import json
import os
import posixpath
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import handback_lines  # noqa: E402
import history_port_check  # noqa: E402
import kept_io  # noqa: E402
import md_lines  # noqa: E402
import scan_check  # noqa: E402
import scan_rules  # noqa: E402
import suite_check  # noqa: E402
import valid_check  # noqa: E402
from stage_trace import Gap  # noqa: E402

USAGE = "usage: handback_check.py --batch <batch> --inc <inc>"
PREFIX = "HANDBACK  "
RECORD = "04-validation.md"
NAME_RE = re.compile(r"handback-[a-z0-9-]{1,40}\.md")
GREEN_RE = re.compile(r"\bGREEN\b")
COVERAGE_RE = re.compile(r"\b(?:full|partial)\b", re.I)
EXAMPLES_HDR_RE = re.compile(r"(?:^|\n)\s*(?:#{1,6}\s+|[-*]\s+)?\*{0,2}examples\*{0,2}\s*:", re.I)
EX_OUTCOME_RE = re.compile(r"\b(?:held|did\s+not\s+hold|could\s+not\s+run)\b", re.I)
TRACE_ZERO_RE = re.compile(r"trace_check:[^\n]*\b0\s+gap\(s\)", re.I)
TRACE_MENTION_RE = re.compile(r"\btrace_check\b|^trace\s*:", re.I)
E4_ROLE_ATTEMPT_RE = re.compile(r"^e4\s+(?:implementer|tester)\s*:", re.I)
E4_ROLE_RE = re.compile(r"^E4 (implementer|tester):\s*(.+)$")
REGULAR = ("100644", "100755")
NOT_RUN = handback_lines.NOT_RUN
PART_GAP = "under the Not run part every line is a line Not run: <item>"
FORM_GAP = "a line Not run starts at column 0 with Not run, a colon and a space"
NONE_GAP = "holds no line Not run: write one line Not run: <item> per item, or Not run: None."
NO_FILE = "no hand-back file: save each worker's final message as handback-<role>.md in the increment folder and commit it"
NOT_FOLDER = "is not a folder of the work tree"


def split_lines(text):
    """-> the lines of a text: split on LF, a CR right before an LF dropped; the part after the last LF is the last line."""
    parts = text.split("\n")
    return [p[:-1] if p.endswith("\r") else p for p in parts[:-1]] + [parts[-1]]


def tree_entries(top, rev, folder, long):
    """-> [(mode, type, id, size or None, path)] of the entries directly in folder at rev: `git ls-tree -z [-l] <rev> -- <folder>/`."""
    args = ["ls-tree", "-z"] + (["-l"] if long else []) + [rev, "--", f":(top,literal){folder}/"]
    found = []
    for rec in scan_check.git_bytes(top, args).split(b"\0"):
        meta, _, path = rec.partition(b"\t")
        fields = meta.decode("ascii", "replace").split()
        if len(fields) >= 3 and path:
            size = int(fields[3]) if long and len(fields) > 3 and fields[3].isdigit() else None
            found.append((fields[0], fields[1], fields[2], size, path.decode("utf-8", "surrogateescape")))
    return found


def loose_name(name):
    """-> True when the name, lower-cased with `-`, `_` and spaces removed, starts with `handback`."""
    return name.lower().replace("-", "").replace("_", "").replace(" ", "").startswith("handback")


def entry_names(top, inc):
    """-> the sorted names directly in the increment folder, in the work tree and in the HEAD commit, that look like a hand-back."""
    try:
        with os.scandir(os.path.join(top, inc)) as it:
            names = {e.name for e in it}
    except OSError:
        names = set()
    names |= {posixpath.basename(p) for *_, p in tree_entries(top, "HEAD", inc, False) if posixpath.dirname(p) == inc}
    return sorted(n for n in names if loose_name(n))


def refused(path, lines):
    """-> the gap lines, one per line holding a character the record reader refuses (the first of that line)."""
    found = []
    for n, line in enumerate(lines, 1):
        bad = next((c for c in line if md_lines.invisible(c)), None)
        if bad is not None:
            found.append(f"{PREFIX}{path}:{n}: character U+{ord(bad):04X} (invisible or combining): remove it")
    return found


def read_lines(top, path):
    """-> (lines or None, gap lines) of one hand-back file of the work tree: work tree, commit, UTF-8, refused characters."""
    data, fault = kept_io.read_file(top, path, None)
    fault = fault or kept_io.committed(top, path)
    if fault:
        return None, [f"{PREFIX}{path}: {'is missing from the work tree' if fault == 'is missing' else fault}"]
    try:
        lines = split_lines(data.decode("utf-8"))
    except UnicodeDecodeError:
        return None, [f"{PREFIX}{path}: is not valid UTF-8"]
    gaps = refused(path, lines)
    return (None if gaps else lines), gaps


def handbacks(top, inc):
    """-> (judged [(path, lines)] sorted, gap lines): the hand-back files of the increment folder, each read and checked."""
    if kept_io.walk(top, inc) != "folder":
        return [], [f"{PREFIX}{inc}: {NOT_FOLDER}"]
    judged, gaps, have = [], [], False
    for name in entry_names(top, inc):
        path = posixpath.join(inc, name)
        if not NAME_RE.fullmatch(name):
            gaps.append(f"{PREFIX}{path}: is not a hand-back name: write handback-<role>.md")
            continue
        if kept_io.walk(top, path) == "missing":
            gaps.append(f"{PREFIX}{path}: is missing from the work tree")  # its committed versions are judged as any other
            continue
        have = True
        lines, more = read_lines(top, path)
        gaps += more
        if lines is not None:
            judged.append((path, lines))
    if not have:
        gaps.append(f"{PREFIX}{inc}: {NO_FILE}")
    return judged, gaps


def blob_lines(data):
    """-> the lines of a version, split as a hand-back's and each refused character removed, or None when it is not UTF-8."""
    try:
        lines = split_lines(data.decode("utf-8"))
    except UnicodeDecodeError:
        return None
    return ["".join(c for c in line if not md_lines.invisible(c)) for line in lines]


def version_of(top, label, entry):
    """-> (lines or None, gap or None) of one blob entry of a commit."""
    mode, _, blob, size, _path = entry
    if mode not in REGULAR:
        return None, f"{PREFIX}{label}: is not a regular file in the commit"
    if size is None or size > kept_io.MAX_BYTES:
        return None, f"{PREFIX}{label}: exceeds the {kept_io.MAX_BYTES}-byte size limit"
    lines = blob_lines(scan_check.git_bytes(top, ["cat-file", "blob", blob]))
    return lines, (None if lines is not None else f"{PREFIX}{label}: is not valid UTF-8")


def handback_versions(top, base, inc, judged):
    """-> (versions [(path, commit, lines)] oldest first, gap lines): each distinct blob a commit after base holds at a hand-back path."""
    log = scan_check.git_bytes(top, ["log", "--no-show-signature", "--full-history", "--reverse", "--format=%H", "--no-renames",
                                     f"{base}..HEAD", "--", f":(top,literal){inc}/"])
    seen = {(p, i) for _, _, i, _, p in tree_entries(top, "HEAD", inc, True) if p in judged}
    versions, gaps = [], []
    for commit in log.decode("ascii", "replace").split():
        for entry in tree_entries(top, commit, inc, True):
            path = entry[4]
            if posixpath.dirname(path) != inc or not NAME_RE.fullmatch(posixpath.basename(path)) or (path, entry[2]) in seen:
                continue
            seen.add((path, entry[2]))
            lines, gap = version_of(top, f"{path} at {commit[:12]}", entry)
            if gap:
                gaps.append(gap)
            else:
                versions.append((path, commit, lines))
    return versions, gaps


def record_text(top, inc):
    """-> (the Not run text of the committed validation record or None, gap lines): non-blank lines of its first Not run section, joined."""
    path = posixpath.join(inc, RECORD)
    data, fault = kept_io.read_file(top, path, None)
    fault = fault or kept_io.committed(top, path)
    if not fault:
        try:
            data.decode("utf-8")
            lines, _ = md_lines.load(os.path.join(top, path))
        except UnicodeDecodeError:
            fault = "is not valid UTF-8"
        except OSError:
            fault = "cannot be read"
    if fault:
        return None, [f"{PREFIX}{path}: {'is missing from the work tree' if fault == 'is missing' else fault}"]
    found, _ = valid_check.split_sections(lines)
    first = found.get("Not run", [[]])[0]
    return " ".join(" ".join(line.text for line in first).split()), []


def carried(item, texts, kind):
    """-> True when the item needs no carry or the record holds it: a strict item as written, the others with markup removed."""
    return not item or item == "None." or item in texts[0 if kind == "strict" else 1]


def not_run_gaps(label, lines, text, record, form):
    """-> (count of Not run lines other than None., gap lines): form false also carries attempt and part items; text None judges no carry."""
    texts = None if text is None else (text, md_lines.readings(text)[0])
    count, gaps, seen = 0, [], False
    for n, (kind, item) in enumerate(handback_lines.classify(lines), 1):
        if form and kind in ("attempt", "part"):
            gaps.append(f"{PREFIX}{label}:{n}: {FORM_GAP if kind == 'attempt' else PART_GAP}")
        if kind == "strict":
            seen = True
            if not item and form:
                gaps.append(f"{PREFIX}{label}:{n}: the line Not run is empty")
            count += 1 if form and item and item != "None." else 0
        if texts is not None and (kind == "strict" or (kind in ("attempt", "part") and not form)) and not carried(item, texts, kind):
            gaps.append(f"{PREFIX}{label}:{n}: the line Not run is not in the Not run section of {record}")
    if form and not seen:
        gaps.append(f"{PREFIX}{label}: {NONE_GAP}")
    return count, gaps


def _role_gaps(top, inc, judged):
    """Role-specific hand-back checks: false-GREEN rejection, tester trace_check, reviewer coverage, implementer examples, distinct E4 roles."""
    gaps, inc_dir = [], os.path.join(top, inc)
    has_cases = os.path.isdir(inc_dir) and any(f.startswith("02-test-cases") and f.endswith(".md") for f in os.listdir(inc_dir))
    for path, hlines in judged:
        body, base = "\n".join(hlines), posixpath.basename(path)
        if md_lines.forbids(GREEN_RE, body) and any(suite_check.failed_run(ln) for ln in hlines):
            gaps.append(f"{PREFIX}{path}: claims GREEN alongside a failing test summary line")
        if base.startswith("handback-tester") and (has_cases or any(md_lines.forbids(TRACE_MENTION_RE, ln) for ln in hlines)):
            if not md_lines.forbids(TRACE_ZERO_RE, body):
                gaps.append(f"{PREFIX}{path}: tester hand-back must report `trace_check:` with `0 gap(s)`")
        elif base.startswith("handback-reviewer") and not md_lines.forbids(COVERAGE_RE, body):
            gaps.append(f"{PREFIX}{path}: reviewer hand-back must state `full` or `partial` coverage")
        elif base.startswith("handback-implementer") and md_lines.forbids(EXAMPLES_HDR_RE, body) and not md_lines.forbids(EX_OUTCOME_RE, body):
            gaps.append(f"{PREFIX}{path}: implementer hand-back with Examples: must state held, did not hold, or could not run")
    rlines, finds, rfault = kept_io.rulings(top, inc)
    if not rfault:
        roles, bad = {}, {n for n, _ in finds}
        for ln in rlines:
            if ln.kind == "text" and ln.n not in bad and md_lines.forbids(E4_ROLE_ATTEMPT_RE, md_lines.content(ln.text)):
                if m := E4_ROLE_RE.match(ln.text):
                    roles[m.group(1)] = m.group(2).strip().lower()
        if "implementer" in roles and "tester" in roles and roles["implementer"] == roles["tester"]:
            gaps.append(f"{PREFIX}{inc}/03-rulings.md: E4 implementer and E4 tester must be distinct")
    return gaps


def judge(top, base, inc):
    """-> (counts, gap lines): hand-backs of the work tree, then the validation record, then the committed versions."""
    judged, lines = handbacks(top, inc)
    count = 0
    if kept_io.walk(top, inc) == "folder":
        record = posixpath.join(inc, RECORD)
        text, more = record_text(top, inc)
        lines += more
        for path, hlines in judged:
            n, more = not_run_gaps(path, hlines, text, record, True)
            count, lines = count + n, lines + more
        lines += _role_gaps(top, inc, judged)
        lines += [f"{PREFIX}{g}" for g in history_port_check.portability_gaps(top, base, inc, scan_check.git_bytes)]
        versions, more = handback_versions(top, base, inc, {p for p, _ in judged})
        lines += more
        for path, commit, vlines in versions:
            lines += not_run_gaps(f"{path} at {commit[:12]}", vlines, text, record, False)[1]
    return {"handbacks": len(judged), "not_run": count}, lines


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    opts = kept_io.options(sys.argv[1:] if argv is None else argv, ["--batch", "--inc"], False)
    if opts is None:
        print(USAGE, file=sys.stderr)
        return 2
    counts = {"handbacks": 0, "not_run": 0}
    try:
        top, base, rel, _ = kept_io.place(opts["--batch"], opts["--inc"], [])
    except Gap as e:
        lines = [f"{PREFIX}base: {e}"]
    else:
        try:
            counts, lines = judge(top, base, posixpath.normpath(posixpath.join(rel, opts["--inc"])))
        except Gap as e:
            counts, lines = {"handbacks": 0, "not_run": 0}, [f"{PREFIX}git: {e}"]
    for line in lines:
        print(scan_rules.mask(line, []))
    print("COUNTS " + json.dumps(counts))
    verdict = "FAIL" if lines else "PASS"
    print(f"handback_check: {counts['handbacks']} hand-back(s), {counts['not_run']} Not run line(s), {len(lines)} gap(s) · {verdict}")
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main())
