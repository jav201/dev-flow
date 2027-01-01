"""comments_check.py: enforces the strict Python code-comments allowlist across a batch (E4, E5, END).

  comments_check.py --batch <batch> --src <src>

Derives the batch base from the parent of the first first-parent commit adding <batch>/00-increments.md,
judges every added, untracked non-ignored, or deleted-then-untracked .py file under <src> (all lines) and
the added lines of every modified tracked .py file under <src>, reconciles exact-count Comment: <KIND>
rulings across listed increments' 03-rulings.md files, and prints masked COMMENT lines, COUNTS JSON, and a
PASS/FAIL summary line. Exit 0 with no gap, 1 with one or more gaps, 2 on usage error.
"""
import errno
import json
import os
import posixpath
import stat
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comments_rules  # noqa: E402
import hostile  # noqa: E402
import kept_io  # noqa: E402
import md_lines  # noqa: E402
import plan_check  # noqa: E402
import rust_rules  # noqa: E402
import scan_check  # noqa: E402
import scan_rules  # noqa: E402
from stage_trace import Gap  # noqa: E402

USAGE = "usage: comments_check --batch <batch> --src <src>"
PREFIX = "COMMENT  "
MAX_BYTES = kept_io.MAX_BYTES
TOO_BIG = kept_io.TOO_BIG
OPEN_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_NOFOLLOW", 0)
    | getattr(os, "O_NONBLOCK", 0)
    | getattr(os, "O_BINARY", 0)
)


def parse_args(argv):
    """-> {'batch', 'src'} or None after printing USAGE to stderr."""
    opts = kept_io.options(argv, ("--batch", "--src"), False)
    if opts is None:
        print(USAGE, file=sys.stderr)
        return None
    return {"batch": opts["--batch"], "src": opts["--src"]}


def read_source(top, path):
    """-> (bytes, '') or (None, fault) for a regular work-tree file up to MAX_BYTES bytes."""
    kind = kept_io.walk(top, path)
    if kind == "missing":
        return None, "cannot be read"
    if kind != "file":
        return None, "is not a regular file"
    try:
        fd = os.open(os.path.join(top, path), OPEN_FLAGS)
        with os.fdopen(fd, "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                return None, "is not a regular file"
            data = f.read(MAX_BYTES + 1)
    except OSError as e:
        return None, "is not a regular file" if e.errno == errno.ELOOP else "cannot be read"
    return (None, TOO_BIG) if len(data) > MAX_BYTES else (data, "")


def select_files(top, base, src_rel):
    """-> [(status, path)] sorted by path for .py files under src_rel (A, M, or ?)."""
    spec = f":(top,literal){src_rel}"
    diff = scan_check.git_bytes(
        top,
        ["diff", "-z", "--name-status", "--no-renames", "--no-relative", "--ignore-submodules=none", base, "--", spec],
    ).split(b"\0")
    found = {}
    for code, name in zip(diff[0::2], diff[1::2]):
        if name and not code.startswith(b"D"):
            found[kept_io.decode(name)] = "A" if code.startswith(b"A") else "M"
    others = scan_check.git_bytes(
        top,
        ["ls-files", "-z", "--others", "--exclude-standard", "--full-name", "--", spec],
    ).split(b"\0")
    for name in others:
        if name:
            found[kept_io.decode(name)] = "?"
    return sorted(((s, p) for p, s in found.items() if p.endswith((".py", ".rs"))), key=lambda e: e[1])


def read_rulings(top, rel, incs):
    """-> (rulings, gaps) from 03-rulings.md across listed increments in plan order."""
    found, gaps = [], []
    for inc in incs:
        inc_rel = posixpath.normpath(f"{rel}/{inc}")
        where = posixpath.normpath(f"{inc_rel}/03-rulings.md")
        lines, finds, fault = kept_io.rulings(top, inc_rel)
        if fault:
            gaps.append(f"{where}: {fault}")
            continue
        more, bad = rust_rules.parse_comment_rulings(where, lines, finds)
        found += more
        gaps += bad
    return found, gaps


def judge_files(top, base, selected):
    """-> (findings, faults, total_comments, allowed_count); per-file faults never stop remaining files."""
    findings, faults, total, allowed = [], [], 0, 0
    for status, path in selected:
        data, fault = read_source(top, path)
        if fault:
            faults.append((path, fault))
            continue
        added = None if status in ("A", "?") else scan_check.added_lines(top, base, path)
        if path.endswith(".rs"):
            found, count, ok, fault = rust_rules.rust_file_findings(path, data, added)
        else:
            found, count, ok, fault = comments_rules.file_findings(path, data, added)
        if fault:
            faults.append((path, fault))
            continue
        findings += found
        total += count
        allowed += ok
    return findings, faults, total, allowed


def _counts(py_files, comments, allowed, ruled, gaps):
    """-> COUNTS dictionary."""
    return {
        "py_files": py_files,
        "comments": comments,
        "comments_allowed": allowed,
        "comments_ruled": ruled,
        "gaps": gaps,
    }


def _fault(where, reason):
    """-> (lines, counts) for an early base/src/git fault."""
    return [scan_rules.mask(f"{PREFIX}{where}: {reason}", [])], _counts(0, 0, 0, 0, 1)


def _read_plan(top, plan):
    """-> (rows, gaps) for <plan> under <top>, reporting repo-relative <plan> without checking <top>'s ancestors."""
    full = os.path.join(top, plan)
    fault = hostile.record_fault(full)
    if fault:
        return [], [f"{plan}: {fault}"]
    try:
        lines, finds = md_lines.load(full)
    except UnicodeDecodeError:
        return [], [f"{plan}: is not valid UTF-8"]
    except OSError as e:
        return [], [f"{plan}: cannot be read ({e.strerror})"]
    gaps = [f"{plan}:{n}: {msg}" for n, msg in finds]
    found = md_lines.tables(lines)
    more, rows = plan_check.table_gaps(plan, found[0]) if found else ([f"{plan}: holds no table"], [])
    return rows, gaps + more + plan_check.readback_gaps(plan, lines) + plan_check.assumptions_gaps(plan, lines, found)


def _place_batch(top, batch):
    """-> (rel, base, incs): validate batch folder, plan file, plan contents, and derive batch base."""
    rel = kept_io.folder_rel(top, batch)
    plan = posixpath.normpath(f"{rel}/00-increments.md")
    kind = kept_io.walk(top, plan)
    if kind != "file":
        raise Gap(f"{plan} is missing" if kind == "missing" else f"{plan} is not a regular file")
    path_gap = plan_check.batch_path_gap(rel)
    if path_gap:
        raise Gap(path_gap)
    rows, gaps = _read_plan(top, plan)
    if gaps:
        raise Gap(gaps[0])
    first = scan_check.git_bytes(
        top,
        ["log", "--no-show-signature", "--first-parent", "--reverse", "--format=%H", "--", f":(top,literal){plan}"],
    ).split(b"\n")[0].decode().strip()
    if not first:
        raise Gap(f"{plan} is in no commit of HEAD: commit the work of E0 before this stage (REC-5)")
    if len(scan_check.git_bytes(top, ["rev-list", "--parents", "-n", "1", first]).split()) < 2:
        base = scan_check.git_bytes(top, ["hash-object", "-t", "tree", "--stdin"]).decode().strip()
    else:
        base = scan_check.git_bytes(top, ["rev-parse", first + "^1"]).decode().strip()
    return rel, base, [r["name"] for r in rows]


def _path_lines(shown, faults):
    """-> masked COMMENT lines for file faults and capped findings, sorted by path."""
    by = {path: [(0, why)] for path, why in faults}
    for path, line, msg in shown:
        by.setdefault(path, []).append((line, msg))
    out = []
    for path in sorted(by):
        for line, msg in by[path]:
            raw = f"{PREFIX}{path}:{line}: {msg}" if line else f"{PREFIX}{path}: {msg}"
            out.append(scan_rules.mask(raw, []))
    return out


def _ruling_order(gap, wheres):
    """-> sort key (plan_index, line_no) for a rulings gap."""
    at = next(i for i, w in enumerate(wheres) if gap.startswith(w + ":"))
    tail = gap[len(wheres[at]) + 1:].split(":", 1)[0]
    return at, int(tail) if tail.isdigit() else 0


def check_batch(batch, src):
    """-> (lines, counts): judge batch-scoped Python source comments and reconcile pragma rulings."""
    try:
        top = scan_check.top_level()
        rel, base, incs = _place_batch(top, batch)
    except Gap as e:
        return _fault("base", str(e))
    try:
        src_rel = kept_io.folder_rel(top, src)
    except Gap as e:
        return _fault("src", str(e))
    try:
        selected = select_files(top, base, src_rel)
        findings, faults, total, allowed = judge_files(top, base, selected)
    except Gap as e:
        return _fault("git", str(e))
    rulings, rgaps = read_rulings(top, rel, incs)
    kept, ruled, more = rust_rules.apply_comment_rulings(findings, rulings)
    wheres = [posixpath.normpath(f"{rel}/{i}/03-rulings.md") for i in incs]
    lines = _path_lines(comments_rules.cap_findings(kept), faults)
    lines += [
        scan_rules.mask(f"{PREFIX}{g}", [])
        for g in sorted(rgaps + more, key=lambda g: _ruling_order(g, wheres))
    ]
    return lines, _counts(len(selected), total, allowed, ruled, len(lines))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    opts = parse_args(sys.argv[1:] if argv is None else argv)
    if opts is None:
        return 2
    lines, counts = check_batch(opts["batch"], opts["src"])
    for line in lines:
        print(line)
    print("COUNTS " + json.dumps(counts))
    verdict = "FAIL" if counts["gaps"] else "PASS"
    print(
        f"comments_check: {counts['py_files']} file(s), {counts['comments']} comment(s), "
        f"{counts['comments_allowed']} allowed, {counts['comments_ruled']} ruled, "
        f"{counts['gaps']} gap(s) \u00b7 {verdict}"
    )
    return 1 if counts["gaps"] else 0


if __name__ == "__main__":
    sys.exit(main())
