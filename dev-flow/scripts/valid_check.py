"""valid_check.py: checks the validation record (04-validation.md) of an increment (E5-3). Run it from the repository root.

  valid_check.py .dev-flow/<inc>/01-requirements.md

It reads 04-validation.md in the folder of the requirements file with md_lines.py, the closed line grammar: nothing is stripped or
skipped. A line the grammar cannot place (a comment, a tag, an entity, a `~~~` or indented fence, an indented or underlined heading, a
control character such as a form feed or U+2028) is the gap `VALID  <record>:<line>: <message>`, so the record is never read
differently from the page the reader sees. A section heading is a `heading` line only; a body is every non-blank line up to the next
heading, whatever its kind.

The record is plain: one title heading (the first heading of the file, before every section; optional) and the five sections, nothing
else at heading level (any other heading is a gap: write it as a bold line). Nothing but the title stands above the first section: the
first other line there is the gap `text above the first section` (blank lines and refused lines do not count; text under a later
refused heading is not judged). The title holds none of the five section names (whole words, any case). Every heading holds
printable ASCII and none of `* _ backtick ~ [ ]`. Each section is a heading whose title (runs of spaces collapsed, closing #s dropped, a number
`1. ` or `1) ` dropped
at the very start only, case-insensitive) is EXACTLY the name below: a title that starts with a name and holds more (`Verdict: PASS`) is
a gap, and the rest goes on the line below. Each section appears once and has a body. The judged line is the FIRST non-blank body line
of Verdict, Mutant score, Review verdicts and Not run, and it must be a plain line (a paragraph line or a list item at column 0;
not a fence line, code, a row, a quote, a field or a rule). It is read without ONE list marker and without leading `*`, `_` and
backticks, and it holds only the closed alphabet of md_lines.strange (printable ASCII and a short list of symbols; no `~`). Its first word
is a run of ASCII letters not followed by a letter, a digit or `_` (`PASS2` and `PASS_ED` are not `PASS`; `_PASS_` is). The judged line is
read twice, with its markup characters removed and with them turned into spaces: a verdict word and a ratio must hold in both
readings; a placeholder or an open word (`FAIL`, `BLOCKED`) in either one fails (`FA*IL*` holds FAIL, `PASS*2*` is not PASS):

  Verdict          first word PASS (upper case). FAIL: the verdict is FAIL. Anything else: not a verdict.
  Runs             the body cites at least one evidence path (below).
  Mutant score     starts with N/M in ASCII digits, 1 <= N <= M (`5/5 killed`; `0/5` and `6/5` fail).
  Review verdicts  first word PASS. BLOCKED or FAIL: an open verdict. Anything else: not a verdict.
  Not run          a real answer; `None.` is one. Empty after stripping symbols, or starting with tbd, todo, pending, to be or
                   fill in: a placeholder.

Evidence is what the reader sees as code: a code span (md_lines.spans) whose content holds `evidence/` in any letter case; the content is the
path and nothing else (`evidence/green.txt`). Whitespace anywhere in it, at its ends or inside, is a gap. A line inside a fenced block that
holds `evidence/` is a gap: cite it in a code span. Every cited path has no `..` and is in the HEAD commit (`git ls-tree -r -l HEAD`),
found from the record's folder or from the repository root. It must be one non-empty regular file: a wildcard (`*`, `?`, `[`) or a folder
is the gap `which is not one committed file`; a link or a submodule is `which is not a regular file`; an empty file is `which is an empty
file`. A file that is staged but not committed does not count. The record itself must be in the HEAD commit as a regular file and the same as the
file on disk (blob id of `git ls-tree` against `git hash-object`): `<record> is not committed`, `<record> is not a regular file in the commit`,
`<record> differs from its commit: commit it, then run the stage`. These are checked whenever the record exists, besides every other check.

Output: one line per gap, `VALID  <record>:<line>: <message>`, `VALID  <record>: section <Name> <fault>` or
`VALID  <record> cites <path>, <fault>`; then `COUNTS {"sections": <sections with no fault>, "evidence": <distinct paths cited>}`; then
the last line `valid_check: <k> of 5 sections, <n> evidence path(s), <g> gap(s) · PASS` (or FAIL).
Exit 0: no gap. 1: gaps (a missing record, a record that is not UTF-8 or that holds a refused line is a gap). 2: usage error, an
unreadable requirements path, or git failing.
"""
import json
import os
import posixpath
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chain_checks  # noqa: E402
import md_lines  # noqa: E402
import trace_check as T  # noqa: E402

SECTIONS = ("Verdict", "Runs", "Mutant score", "Review verdicts", "Not run")
NUMBER_RE = re.compile(r"[0-9]+[.)] ")
CLOSING_RE = re.compile(r"(?:^| )#+$")
HEAD_BAD_RE = re.compile(r"[*_`~\[\]]|[^ -~]")
PASS_RE_START = re.compile(r"^PASS(?![A-Za-z0-9_])")
FAIL_START = re.compile(r"^FAIL(?![A-Za-z0-9_])")
OPEN_START = re.compile(r"^(?:BLOCKED|FAIL)(?![A-Za-z0-9_])")
RATIO_START = re.compile(r"^([0-9]+)/([0-9]+)(?![0-9/])")
TITLE_NAME_RE = re.compile(r"\b(?:verdicts?|runs|mutant score|not run)\b", re.I)
TITLE_NAME = "the record's title holds a section name: a section heading is exactly its name"
EVIDENCE = "evidence/"
OTHER = "a heading that is neither the record's title nor one of its five sections: write it as a bold line"
ABOVE = "text above the first section: only the record's title heading stands there, move it into a section"
FENCED = "an evidence path inside a fenced block is not checked: cite it in a code span"


def title_of(text):
    """The title of a heading line: spaces collapsed, closing #s and a number (`1. ` or `1) ` at the very start) dropped, lower case."""
    title = CLOSING_RE.sub("", " ".join(w for w in text.lstrip("#").split(" ") if w)).strip()
    number = NUMBER_RE.match(title)
    return (title[number.end():] if number else title).strip().lower()


def read_heading(line):
    """-> (section name or None, gap message or None) for one `heading` line (L-2)."""
    title = title_of(line.text)
    name = next((n for n in SECTIONS if title.startswith(n.lower())), None)
    if HEAD_BAD_RE.search(line.text):
        return name, "a heading holds markup or a character outside ASCII: write the title as plain text"
    if name and title != name.lower():
        return name, f"the title of section {name} holds more than its name: put the rest on the line below"
    return name, None


def split_sections(lines):
    """-> ({section: [body Lines, ...]}, [(n, message)]): one body list per time the section's heading appears, and the gaps of
    the headings. A section starts at a `heading` line and its body is every non-blank line up to the next `heading`."""
    found, gaps, cur, seen, above, mute = {}, [], None, False, True, False
    for line in lines:
        if line.kind == "heading":
            cur, msg = read_heading(line)
            if not (msg or cur):
                msg = OTHER if seen else (TITLE_NAME if md_lines.forbids(TITLE_NAME_RE, line.text.lstrip("#")) else None)
            mute = mute or (seen and not cur)
            seen = True
            above = above and not cur
            if msg:
                gaps.append((line.n, msg))
            if cur:
                found.setdefault(cur, []).append([])
        elif cur and line.kind != "blank":
            found[cur][-1].append(line)
        elif above and not mute and line.kind not in ("blank", "bad"):
            gaps.append((line.n, ABOVE))
            mute = True
    return found, gaps


def cites(line):
    """The evidence paths a line cites: the code spans that hold `evidence/`, each exactly as written."""
    return [span for span in md_lines.spans(line) if EVIDENCE in span.lower()]


def judged(line):
    """The judged line, as the reader sees it: one list marker dropped; the helpers then read it with its markup removed and
    with it turned into spaces (a word, a ratio or a placeholder must hold in both readings)."""
    return md_lines.content(line.text)


def verdict_fault(name, line, words):
    if md_lines.needs(PASS_RE_START, line):
        return ""
    if md_lines.forbids(words, line):
        return "holds FAIL" if name == "Verdict" else "holds an open verdict"
    return "does not start with PASS or FAIL" if name == "Verdict" else "does not start with PASS, BLOCKED or FAIL"


def section_fault(name, body):
    """The fault of one section's body (its non-blank Lines), or ''."""
    if not body:
        return "has no body"
    if name == "Runs":
        return "" if any(cites(line) for line in body) else "cites no evidence path"
    if body[0].kind != "text":
        return "does not start with a plain line"
    line = judged(body[0])
    odd = md_lines.strange(line)
    if odd:
        return f"holds character U+{ord(odd):04X} in its first line"
    if name == "Verdict":
        return verdict_fault(name, line, FAIL_START)
    if name == "Review verdicts":
        return verdict_fault(name, line, OPEN_START)
    if name == "Mutant score":
        ms = md_lines.needs(RATIO_START, line)
        return "" if ms and all(1 <= int(m.group(1)) <= int(m.group(2)) for m in ms) else "does not start with N/M, 1 <= N <= M"
    return "starts with a placeholder" if any(md_lines.placeholder(r, record=True) for r in md_lines.readings(line)) else ""


def section_gaps(record, found):
    """-> (gap lines, number of sections with no fault)."""
    gaps, good = [], 0
    for name in SECTIONS:
        bodies = found.get(name, [])
        if not bodies:
            fault = "is missing"
        elif len(bodies) > 1:
            fault = "appears twice"
        else:
            fault = section_fault(name, bodies[0])
        if fault:
            gaps.append(f"{record}: section {name} {fault}")
        else:
            good += 1
    return gaps, good


def evidence_fault(path, folder, tracked):
    """The fault of one cited path, or ''. It must be one non-empty file in the HEAD commit: no wildcard, not a folder.
    `tracked` maps each committed path to its size, as text ('' when the entry is not a regular file)."""
    if ".." in path:
        return "which contains '..'"
    if any(c in path for c in "*?["):
        return "which is not one committed file"
    where = (posixpath.normpath(posixpath.join(folder, path)), posixpath.normpath(path))
    kept = next((w for w in where if w in tracked), None)
    if kept and not tracked[kept]:
        return "which is not a regular file"
    if kept:
        return "which is an empty file" if tracked[kept] == "0" else ""
    return "which is not one committed file" if any(T.committed(w, tracked) for w in where) else "which is not committed"


def size_of(meta):
    """The size field of one `git ls-tree -l` entry; '' for a link, a submodule or any entry that is not a regular file."""
    fields = meta.split()
    return fields[-1] if fields[0] in ("100644", "100755") else ""


def has_space(path):
    return any(c.isspace() for c in path)


def evidence_gaps(record, cited, tracked):
    gaps = [f"{record} cites '{p}', a path with a space in it" for p in cited if has_space(p)]
    faults = [(p, evidence_fault(p, posixpath.dirname(record), tracked)) for p in cited if not has_space(p)]
    return gaps + [f"{record} cites {p}, {fault}" for p, fault in faults if fault]


def commit_gaps(record, tree):
    """The gaps of the record file against the HEAD commit (REC-3, REC-4): committed, a regular file, the same as on disk."""
    meta = tree.get(record)
    if not meta:
        return [f"{record} is not committed"]
    fields = meta.split()
    if fields[0] not in ("100644", "100755"):
        return [f"{record} is not a regular file in the commit"]
    if fields[2] != T.git("hash-object", "--", record)[0]:
        return [f"{record} differs from its commit: commit it, then run the stage"]
    return []


def check_record(record):
    """-> (gap lines, sections with no fault, evidence paths cited)."""
    if not os.path.isfile(record):
        return [f"{record} is missing"], 0, 0
    tree = {path: meta for meta, _, path in (line.partition("\t") for line in T.git("ls-tree", "-r", "-l", "HEAD"))}
    gaps, good, cited = check_text(record, tree)
    return commit_gaps(record, tree) + gaps, good, cited


def check_text(record, tree):
    """-> (gap lines, sections with no fault, evidence paths cited) of the record's text."""
    try:
        lines, finds = md_lines.load(record)
    except UnicodeDecodeError:
        return [f"{record} is not valid UTF-8"], 0, 0
    except OSError as e:
        return [f"{record} cannot be read: {e.strerror}"], 0, 0
    found, heads = split_sections(lines)
    fenced = [(line.n, FENCED) for line in lines if line.kind == "code" and EVIDENCE in line.text.lower()]
    gaps, good = section_gaps(record, found)
    gaps = [f"{record}:{n}: {msg}" for n, msg in sorted(finds + heads + fenced)] + gaps
    cited = sorted({p for line in lines for p in cites(line)})
    if cited:
        gaps += evidence_gaps(record, cited, {path: size_of(meta) for path, meta in tree.items()})
    gaps += chain_checks.valid_crosscheck_gaps(record, found)
    return gaps, good, len(cited)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: valid_check.py <01-requirements.md>", file=sys.stderr)
        return 2
    req = os.path.relpath(args[0]).replace("\\", "/")
    if not os.path.isfile(req):
        print(f"valid_check: cannot read {req}", file=sys.stderr)
        return 2
    try:
        gaps, good, cited = check_record(posixpath.join(posixpath.dirname(req), "04-validation.md"))
    except T.Fail as e:
        print(f"valid_check: {e}", file=sys.stderr)
        return 2
    for gap in gaps:
        print(f"VALID  {gap}")
    print("COUNTS " + json.dumps({"sections": good, "evidence": cited}))
    print(f"valid_check: {good} of {len(SECTIONS)} sections, {cited} evidence path(s), {len(gaps)} gap(s) · "
          + ("FAIL" if gaps else "PASS"))
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
