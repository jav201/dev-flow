"""canon_check.py: checks requirement-id uniqueness at E1 (E1-13) and canon structure at END (END-3; failures F25, F26, F27).

  canon_check.py --stage E1  --canon <file> --batch <batch> --inc <inc>
  canon_check.py --stage END --canon <file> --batch <batch>

Run from repository root. Closed CommonMark code fences (0..3 spaces, ``` or ~~~) are skipped; an unclosed fence fails.
Stage E1 (E1-13): >=1 active req (HLR-/LLR-/R-) in <batch>/<inc>/01-requirements.md; no duplicate inside it or sibling
increments; if <file> exists, no active id collides with a formal definition in <file> unless 03-rulings.md has a Stage=E1
row with Ruling `fixed` or `removed`.
Stage END (END-3): <file> exists, is valid UTF-8, defines >=1 requirement, has zero duplicate requirement/US definitions
and zero chronological batch/increment/release/version/sprint/date headings, and covers every active batch requirement
(and every batch US- story when <file> defines any US-), with no active id colliding across increments.
Output: `CANON  <where>: <message>` per gap, `COUNTS {...}`, `canon_check: ... · PASS|FAIL`. Exit: 0 pass, 1 gaps, 2 usage.
"""
import glob
import json
import os
import posixpath
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hostile  # noqa: E402
import rulings_check  # noqa: E402
import trace_check as T  # noqa: E402

OPTIONS = ("--stage", "--canon", "--batch", "--inc")
REQ_FILE, RULINGS_FILE = "01-requirements.md", "03-rulings.md"
E1_RULINGS = ("fixed", "removed")

FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
HEADING_RE = re.compile(r"^ {0,3}#{1,6}[ \t]+(.*?)[ \t]*#*[ \t]*$")
HEAD_DEF_RE = re.compile(r"^ {0,3}#{1,6}[ \t]+(?:\*\*|`)?(" + T.ID + r")(?![A-Za-z0-9/])")
ITEM_DEF_RE = re.compile(
    r"^ {0,3}(?:(?:[-*+]|\d+[.)])[ \t]+(?:\*\*|`)|\*\*|\|[ \t]*(?:\*\*|`)?)(" + T.ID + r")(?![A-Za-z0-9/])"
)
BARE_DEF_RE = re.compile(r"^ {0,3}[-*][ \t]+(" + T.ID + r")(?:[ \t]*(?:—|–|-)[ \t]*withdrawn)?[ \t]*$", re.I)
STRIP_INLINE_RE = re.compile(r"[*`_\[\]]+")
BATCH_HEADING_RES = (
    re.compile(r"(?<![A-Za-z0-9-])inc(?:rement)?[-_\s]*\d+(?![A-Za-z0-9])", re.I),
    re.compile(r"(?<![A-Za-z0-9-])batch[-_\s]*(?:v?\d[\w.-]*|[a-z0-9._-]*\d[\w.-]*)(?![A-Za-z0-9])", re.I),
    re.compile(r"(?<![A-Za-z0-9-])(?:release|version|sprint)[-_\s]+v?\d+(?:\.\d+)*(?![A-Za-z0-9])", re.I),
    re.compile(r"^\s*\(?v\d+(?:\.\d+)*\)?(?![A-Za-z0-9])", re.I),
    re.compile(r"(?:^|\s)\(?v\d+\.\d+(?:\.\d+)*\)?\s*$", re.I),
    re.compile(r"(?<![0-9])\d{4}-\d{2}-\d{2}(?![0-9])"),
)


def _posix(path):
    return path.replace("\\", "/")

def _join(*parts):
    return "/".join(p.strip("/") if i else p.rstrip("/") for i, p in enumerate(parts))

def is_batch_heading(title):
    """True when a heading title looks like a chronological batch/increment/release/sprint/date section."""
    return any(rx.search(STRIP_INLINE_RE.sub("", title).strip()) for rx in BATCH_HEADING_RES)

def _is_fence_close(line, char, length):
    m = re.match(r"^ {0,3}(" + re.escape(char) + r"+)[ \t]*$", line)
    return bool(m and len(m.group(1)) >= length)


def scan_file(path):
    """Scan markdown outside closed CommonMark fences -> (reqs, stories, headings, parse_gaps)."""
    reqs, stories, headings, parse_gaps = [], [], [], []
    fence, shown = None, _posix(path)
    with open(path, encoding="utf-8") as f:
        for lineno, raw in enumerate(f, 1):
            line = raw.rstrip("\r\n")
            if lineno == 1 and line.startswith("\ufeff"):
                line = line[1:]
            if fence is not None:
                if _is_fence_close(line, fence[0], fence[1]):
                    fence = None
                continue
            fo = FENCE_OPEN_RE.match(line)
            if fo and (fo.group(1)[0] != "`" or "`" not in fo.group(2)):
                fence = (fo.group(1)[0], len(fo.group(1)), lineno)
                continue
            hm = HEADING_RE.match(line)
            dm = HEAD_DEF_RE.match(line) if hm else ITEM_DEF_RE.match(line)
            if dm:
                ident, formal = dm.group(1), True
            else:
                if hm:
                    headings.append((lineno, hm.group(1)))
                bm = BARE_DEF_RE.match(line)
                if not bm:
                    continue
                ident, formal = bm.group(1), False
            if ident.startswith(T.REQ):
                reqs.append((ident, lineno, bool(T.GONE_RE.search(line)), formal))
            elif ident.startswith("US-"):
                stories.append((ident, lineno, formal))
            elif hm:
                headings.append((lineno, hm.group(1)))
    if fence is not None:
        parse_gaps.append(f"{shown}:{fence[2]}: unclosed code fence")
    return reqs, stories, headings, parse_gaps


def _read_scan(path, max_bytes=hostile.MAX_BYTES):
    shown = _posix(path)
    if fault := hostile.record_fault(path, max_bytes):
        return None, f"{shown}: {fault}"
    try:
        return scan_file(path), None
    except UnicodeDecodeError:
        return None, f"{shown}: is not valid UTF-8"
    except OSError as e:
        return None, f"{shown}: cannot be read ({e.strerror})"


def _active_req_map(reqs):
    first, dups, withdrawn = {}, [], set()
    for rid, ln, gone, _ in reqs:
        if rid in first:
            dups.append((rid, first[rid], ln))
        else:
            first[rid] = ln
        if gone:
            withdrawn.add(rid)
    return {rid: ln for rid, ln in first.items() if rid not in withdrawn}, dups


def _index_unique(items, label, canon_p, gaps):
    first, dups = {}, 0
    for ident, ln in items:
        if ident in first:
            gaps.append(f"{canon_p}:{ln}: duplicate {label} definition '{ident}' (first defined at line {first[ident]})")
            dups += 1
        else:
            first[ident] = ln
    return first, dups


def _e1_rulings(inc_dir):
    if not os.path.isfile(os.path.join(inc_dir, RULINGS_FILE)):
        return set(), []
    rows, gaps = rulings_check.rulings(inc_dir)
    if gaps:
        return set(), [_posix(g) for g in gaps]
    return {r["id"] for r in rows if r["stage"] == "E1" and r["ruling"] in E1_RULINGS}, []


def _batch_req_files(batch, skip_inc=None):
    batch_p = _posix(batch).rstrip("/") or _posix(batch)
    skip = _posix(skip_inc).strip("/") if skip_inc is not None else None
    out = []
    for p in sorted(glob.glob(posixpath.join(glob.escape(batch_p), "*", REQ_FILE))):
        p_posix = _posix(p)
        inc_name = posixpath.basename(posixpath.dirname(p_posix))
        if skip is None or inc_name != skip:
            out.append((inc_name, p_posix))
    return out


def check_e1(canon, batch, inc):
    """Stage E1: non-empty active reqs, no internal/sibling duplicates, no unruled formal canon collisions."""
    batch_p, inc_norm = (_posix(batch).rstrip("/") or _posix(batch)), _posix(inc).strip("/")
    inc_p, canon_p = _join(batch_p, inc_norm), _posix(canon)
    req_p = _join(inc_p, REQ_FILE)
    gaps, collisions = [], 0

    scanned, err = _read_scan(req_p)
    if err:
        return [err], {"collisions": 0}, 0
    gaps.extend(scanned[3])
    active, dups = _active_req_map(scanned[0])
    if not active:
        gaps.append(f"{req_p}: no active requirement (HLR-, LLR-, R-) defined")
    for rid, first_ln, dup_ln in dups:
        gaps.append(f"{req_p}:{dup_ln}: duplicate requirement definition '{rid}' (first defined at line {first_ln})")
        collisions += 1

    for sib_inc, sib_path in _batch_req_files(batch_p, skip_inc=inc_norm):
        sib_scan, sib_err = _read_scan(sib_path)
        if sib_err:
            gaps.append(sib_err)
            continue
        gaps.extend(sib_scan[3])
        sib_active, _ = _active_req_map(sib_scan[0])
        for rid, ln in active.items():
            if rid in sib_active:
                gaps.append(f"{req_p}:{ln}: requirement id '{rid}' is already defined in sibling increment '{sib_inc}' ({sib_path}:{sib_active[rid]})")
                collisions += 1

    if os.path.exists(canon) or os.path.islink(canon):
        c_scan, c_err = _read_scan(canon, hostile.MAX_CANON_BYTES)
        if c_err:
            gaps.append(c_err)
        else:
            gaps.extend(c_scan[3])
            canon_formal = {}
            for rid, ln, _, formal in c_scan[0]:
                if formal and rid not in canon_formal:
                    canon_formal[rid] = ln
            hits = [(rid, ln, canon_formal[rid]) for rid, ln in active.items() if rid in canon_formal]
            if hits:
                ruled, r_gaps = _e1_rulings(inc_p)
                gaps.extend(r_gaps)
                for rid, ln, c_ln in hits:
                    if rid not in ruled:
                        gaps.append(f"{req_p}:{ln}: requirement id '{rid}' is already defined in {canon_p}:{c_ln} "
                                    f"(pick a new id or record an E1 fixed/removed ruling in {inc_p}/{RULINGS_FILE})")
                        collisions += 1
    return gaps, {"collisions": collisions}, len(active)


def check_end(canon, batch):
    """Stage END: non-empty canon, zero duplicate req/US defs, zero chronological headings, full batch coverage."""
    batch_p, canon_p = (_posix(batch).rstrip("/") or _posix(batch)), _posix(canon)
    gaps, bad_headings = [], 0

    c_scan, c_err = _read_scan(canon, hostile.MAX_CANON_BYTES)
    if c_err:
        return [c_err], {"canon": 0, "canon_dups": 0, "batch_headings": 0}
    c_reqs, c_stories, c_headings, p_gaps = c_scan
    gaps.extend(p_gaps)
    canon_req_first, r_dups = _index_unique([(r, ln) for r, ln, _, _ in c_reqs], "requirement", canon_p, gaps)
    if not canon_req_first:
        gaps.append(f"{canon_p}: no requirement (HLR-, LLR-, R-) defined")
    canon_story_first, s_dups = _index_unique([(u, ln) for u, ln, _ in c_stories], "user story", canon_p, gaps)
    for ln, title in c_headings:
        if is_batch_heading(title):
            gaps.append(f"{canon_p}:{ln}: chronological batch/increment heading '{title}' "
                        f"(organize {canon_p} by subsystem/module, not by batch or increment)")
            bad_headings += 1

    inc_files = _batch_req_files(batch_p)
    if not inc_files:
        gaps.append(f"{batch_p}: no increment {REQ_FILE} found under {batch_p}")
    else:
        seen_batch_reqs, missing_stories = {}, set()
        for inc_name, req_path in inc_files:
            r_scan, r_err = _read_scan(req_path)
            if r_err:
                gaps.append(r_err)
                continue
            gaps.extend(r_scan[3])
            active, _ = _active_req_map(r_scan[0])
            for rid, ln in active.items():
                if rid in seen_batch_reqs:
                    prev_inc, prev_path, prev_ln = seen_batch_reqs[rid]
                    gaps.append(f"{req_path}:{ln}: requirement id '{rid}' collides with increment '{prev_inc}' ({prev_path}:{prev_ln})")
                else:
                    seen_batch_reqs[rid] = (inc_name, req_path, ln)
                if rid not in canon_req_first:
                    gaps.append(f"{canon_p}: active requirement '{rid}' from {req_path} is not defined in {canon_p}")
            if canon_story_first:
                for us, _, _ in r_scan[1]:
                    if us not in canon_story_first and us not in missing_stories:
                        missing_stories.add(us)
                        gaps.append(f"{canon_p}: user story '{us}' from {req_path} is not defined in {canon_p}")
        if not seen_batch_reqs:
            gaps.append(f"{batch_p}: no active requirement found under {batch_p}")
    return gaps, {"canon": len(canon_req_first), "canon_dups": r_dups + s_dups, "batch_headings": bad_headings}


def parse_args(args):
    given, i = {}, 0
    while i < len(args):
        if args[i] in OPTIONS and i + 1 < len(args) and args[i] not in given:
            given[args[i]], i = args[i + 1], i + 2
        else:
            return None
    stage, canon, batch, inc = (given.get(k) for k in OPTIONS)
    if stage not in ("E1", "END") or not canon or not batch:
        return None
    if (stage == "E1" and (not inc or not _posix(inc).strip("/"))) or (stage == "END" and inc is not None):
        return None
    return stage, canon, batch, inc

def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parsed = parse_args(sys.argv[1:] if argv is None else argv)
    if parsed is None:
        print("usage: canon_check.py --stage E1|END --canon <file> --batch <batch> [--inc <inc>]", file=sys.stderr)
        return 2
    stage, canon, batch, inc = parsed
    if stage == "E1":
        gaps, counts, n_active = check_e1(canon, batch, inc)
        summary = f"canon_check: E1, {n_active} active req(s), {counts['collisions']} collision(s), {len(gaps)} gap(s)"
    else:
        gaps, counts = check_end(canon, batch)
        summary = (f"canon_check: END, {counts['canon']} canon req(s), {counts['canon_dups']} duplicate(s), "
                   f"{counts['batch_headings']} batch heading(s), {len(gaps)} gap(s)")
    for gap in gaps:
        print(f"CANON  {gap}")
    print("COUNTS " + json.dumps(counts))
    print(f"{summary} · " + ("FAIL" if gaps else "PASS"))
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
