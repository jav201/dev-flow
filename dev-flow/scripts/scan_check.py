"""scan_check.py: what a batch adds to the work tree holds no account home path, no deny-list pattern and no corrupted bytes.

  scan_check.py --batch <batch> [--deny <file>]

One scope for every stage: the repository top level is placed first and every git command, judged file and rulings record is read from
there. The batch base is the parent of the first first-parent commit of HEAD that adds <batch>/00-increments.md (the empty tree for a
root commit). Judged: every line of each file added since the base and of each untracked file git does not ignore, the added lines of
each other changed tracked file, and the path name of each added or untracked file. The rules live in scan_rules.py. The deny list is
`git rev-parse --git-path info/dev-flow-deny` (never committed) or the file --deny names. A `Scan:` line with its count in the
03-rulings.md of an increment the plan lists waives findings. Output: `SCAN  <path>[:<line>]: <RULE>: <text>` lines, then
`COUNTS {...}`, then `scan_check: ... · PASS|FAIL`. Exit 0 with no `SCAN` line, 1 with one or more, 2 on a usage error.
"""
import json
import os
import posixpath
import stat
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostile  # noqa: E402
import md_lines  # noqa: E402
import scan_rules  # noqa: E402
import stage_trace  # noqa: E402
from stage_trace import Gap  # noqa: E402

USAGE = "usage: scan_check.py --batch <batch> [--deny <file>]"
SIZE_CAP = 16777216
DENY_READ = 65537
SIZE_TEXT = f"larger than {SIZE_CAP} bytes, not read"


def parse_args(argv):
    """-> {"batch", "deny"} or 2 after the usage line on standard error: each option once with a value, nothing else."""
    opts, i = {}, 0
    while i < len(argv):
        if argv[i] not in ("--batch", "--deny") or argv[i] in opts or i + 1 >= len(argv) or not argv[i + 1]:
            print(USAGE, file=sys.stderr)
            return 2
        opts[argv[i]], i = argv[i + 1], i + 2
    if "--batch" not in opts:
        print(USAGE, file=sys.stderr)
        return 2
    return {"batch": opts["--batch"], "deny": opts.get("--deny")}


def git_bytes(top, args):
    """-> stdout bytes of `git -C <top> -c core.quotepath=off <args>`: no shell, stdin closed; a Gap `git <command> failed`."""
    cmd = ["git", "-C", top, "-c", "core.quotepath=off", *args]
    try:
        run = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except OSError as e:
        raise Gap(f"git {args[0]} failed") from e
    if run.returncode:
        raise Gap(f"git {args[0]} failed")
    return run.stdout


def top_level():
    """-> the real path of the repository top level, from the working folder; a Gap when git cannot say."""
    found = stage_trace.git("rev-parse", "--show-toplevel")
    if not found:
        raise Gap("git rev-parse failed")
    return os.path.realpath(found[0])


def plan_base(top, batch):
    """-> (rel, base): the batch folder as git names it, and the parent of the first commit adding its plan (empty tree for a root)."""
    rel = stage_trace.repo_relative(batch)
    plan = posixpath.normpath(f"{rel}/00-increments.md")
    first = git_bytes(top, ["log", "--no-show-signature", "--first-parent", "--reverse", "--format=%H", "--", f":(literal){plan}"]).split(b"\n")[0].decode().strip()
    if not first:
        raise Gap(f"{plan} is in no commit of HEAD: commit the work of E0 before this stage (REC-5)")
    if len(git_bytes(top, ["rev-list", "--parents", "-n", "1", first]).split()) < 2:
        return rel, git_bytes(top, ["hash-object", "-t", "tree", "--stdin"]).decode().strip()
    return rel, git_bytes(top, ["rev-parse", first + "^1"]).decode().strip()


def judged_paths(top, base):
    """-> [(path, status)] sorted: A (added since the base), M (changed, not deleted) and ? (untracked, not ignored)."""
    diff = git_bytes(top, ["diff", "-z", "--name-status", "--no-renames", "--no-relative", "--ignore-submodules=none", base]).split(b"\0")
    found = {}
    for code, name in zip(diff[0::2], diff[1::2]):
        if not code.startswith(b"D"):
            found[name.decode("utf-8", "surrogateescape")] = "A" if code.startswith(b"A") else "M"
    others = git_bytes(top, ["ls-files", "-z", "--others", "--exclude-standard", "--full-name"]).split(b"\0")
    found.update({n.decode("utf-8", "surrogateescape"): "?" for n in others if n})
    return sorted(found.items())


def _hunk_lines(header):
    """-> the work-tree line numbers a hunk header `@@ -a[,b] +c[,d] @@` adds (none when d is 0)."""
    start, _, count = header.split(b" ")[2].lstrip(b"+").partition(b",")
    return range(int(start), int(start) + (int(count) if count else 1))


def added_lines(top, base, path):
    """-> the work-tree numbers of the lines git reports as added for one changed tracked path, read as a stream of at most 65536 bytes."""
    cmd = ["git", "-C", top, "-c", "core.quotepath=off", "diff", "-a", "-U0", "--inter-hunk-context=0", "--no-renames", "--no-relative",
           "--no-ext-diff", "--no-textconv", "--no-color", base, "--", f":(literal){path}"]
    try:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except OSError as e:
        raise Gap("git diff failed") from e
    found, starts = [], True
    with proc:
        for chunk in iter(lambda: proc.stdout.readline(65536), b""):
            if starts and chunk.startswith(b"@@ "):
                found += _hunk_lines(chunk)
            starts = chunk.endswith(b"\n")
    if proc.returncode:
        raise Gap("git diff failed")
    return found


def read_entry(top, path):
    """-> (kind, data) of one judged path, never following a link: link, file, big, dir, other or gone."""
    full = os.path.join(top, path)
    try:
        st = os.lstat(full)
        if stat.S_ISLNK(st.st_mode):
            return "link", os.fsencode(os.readlink(full))
        if stat.S_ISDIR(st.st_mode):
            return "dir", b""
        if not stat.S_ISREG(st.st_mode):
            return "other", b""
        if st.st_size > SIZE_CAP:
            return "big", b""
        with open(full, "rb") as f:
            data = f.read(SIZE_CAP + 1)
    except OSError:
        return "gone", b""
    return ("big", b"") if len(data) > SIZE_CAP else ("file", data)


def _default_place(top):
    """-> the default deny-list path git gives, or None when no entry exists there; OSError or Gap when it cannot be looked at."""
    place = git_bytes(top, ["rev-parse", "--git-path", "info/dev-flow-deny"]).decode("utf-8", "surrogateescape").rstrip("\n")
    path = os.path.join(top, place)
    try:
        os.lstat(path)
    except FileNotFoundError:
        return None
    return path


def read_deny(top, explicit):
    """-> (patterns, fault): the list --deny names, else the git folder's info/dev-flow-deny (no entry: no patterns, no fault)."""
    try:
        path = explicit if explicit is not None else _default_place(top)
        if path is None:
            return [], None
        if not stat.S_ISREG(os.stat(path).st_mode):
            return [], "is not a regular file"
        with open(path, "rb") as f:
            data = f.read(DENY_READ)
    except (OSError, Gap):
        return [], "cannot be read"
    return scan_rules.parse_deny(data)


def _record(path, where):
    """-> (lines, finds, fault) of one rulings record: the guard first, then the reader."""
    fault = hostile.record_fault(path)
    if fault:
        return [], [], f"{where}: {fault}"
    try:
        return (*md_lines.load(path), None)
    except UnicodeDecodeError:
        return [], [], f"{where}: is not valid UTF-8"
    except OSError:
        return [], [], f"{where}: cannot be read"


def _is_linked(folder, path):
    """-> None when there is no record, True when the folder or the record is a symbolic link (the folder first, so a link with nothing
    behind it counts), else False."""
    for entry in (folder, path):
        try:
            mode = os.lstat(entry).st_mode
        except (FileNotFoundError, NotADirectoryError):
            return None
        if stat.S_ISLNK(mode):
            return True
    return False


def read_waivers(top, rel, incs):
    """-> (waivers, gaps) from the 03-rulings.md of each listed increment, in plan order; a link or an unreadable record is a gap."""
    found, gaps = [], []
    for inc in incs:
        where = posixpath.normpath(f"{rel}/{inc}/03-rulings.md")
        folder, path = os.path.join(top, rel, inc), os.path.join(top, rel, inc, "03-rulings.md")
        try:
            links = _is_linked(folder, path)
        except OSError:
            gaps.append(f"{where}: cannot be read")
            continue
        if links is None:
            continue
        lines, finds, fault = (([], [], f"{where}: is not a regular file") if links else _record(path, where))
        if fault:
            gaps.append(fault)
            continue
        more, bad = scan_rules.waivers(where, lines, finds)
        found, gaps = found + more, gaps + bad
    return found, gaps


def judge(top, base, paths, patterns):
    """-> (findings [(path, line, rule, text)], faults [(path, reason)]); a fault never stops the other paths."""
    findings, faults = [], []
    for path, status in paths:
        kind, data = read_entry(top, path)
        if kind in ("gone", "other"):
            faults.append((path, "cannot be read" if kind == "gone" else "not a regular file"))
            continue
        added = None if status in "A?" else (added_lines(top, base, path) if kind == "file" and not scan_rules.is_binary(path) else [])
        findings += [(path, *f) for f in scan_rules.file_findings(path, kind, data, added, patterns)]
        if kind == "big":
            findings.append((path, 0, "SIZE", SIZE_TEXT))
    return findings, faults


def _counts(files, patterns, waived, gaps):
    return {"scanned": files, "patterns": patterns, "waived": waived, "gaps": gaps}


def _fault(kind, reason, patterns):
    """-> (lines, counts) of a run that ends at one fault line; the reason is masked with the patterns read so far."""
    return [f"SCAN  {kind}: {scan_rules.mask(reason, patterns)}"], _counts(0, len(patterns), 0, 1)


def _path_lines(shown, faults, patterns):
    """-> the SCAN lines of the judged paths, sorted by path (masked as printed): its read fault, then its findings in print order."""
    by = {path: [(0, why)] for path, why in faults}
    for path, line, rule, text in shown:
        by.setdefault(path, []).append((line, f"{rule}: {text}"))
    out = []
    for path in sorted(by):
        name = scan_rules.mask(path, patterns)
        out += [f"SCAN  {name}:{line}: {text}" if line else f"SCAN  {name}: {text}" for line, text in by[path]]
    return out


def _ruling_order(gap, wheres):
    """-> the sort key of a rulings gap: its record's place in the plan, then its line."""
    at = next(i for i, w in enumerate(wheres) if gap.startswith(w))
    tail = gap[len(wheres[at]):].lstrip(":").split(":")[0]
    return at, int(tail) if tail.isdigit() else 0


def scan(batch, deny):
    """-> (lines, counts): top level, deny list, base, judged paths, waivers, print cap, in that order; a fault ends the run."""
    try:
        top = top_level()
    except Gap as e:
        return _fault("base", str(e), [])
    patterns, fault = read_deny(top, deny)
    if fault:
        return _fault("deny list", fault, [])
    try:
        rel, base = plan_base(top, batch)
        incs = [r["name"] for r in stage_trace.plan_rows(batch)]
    except Gap as e:
        return _fault("base", str(e), patterns)
    try:
        paths = judged_paths(top, base)
        findings, faults = judge(top, base, paths, patterns)
    except Gap as e:
        return _fault("git", str(e), patterns)
    found, gaps = read_waivers(top, rel, incs)
    kept, waived, more = scan_rules.apply_waivers(findings, found)
    wheres = [posixpath.normpath(f"{rel}/{i}/03-rulings.md") for i in incs]
    lines = _path_lines(scan_rules.cap_findings(kept), faults, patterns)
    lines += ["SCAN  " + scan_rules.mask(g, patterns) for g in sorted(gaps + more, key=lambda g: _ruling_order(g, wheres))]
    return lines, _counts(len(paths), len(patterns), waived, len(lines))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    opts = parse_args(sys.argv[1:] if argv is None else argv)
    if isinstance(opts, int):
        return opts
    lines, counts = scan(opts["batch"], opts["deny"])
    for line in lines:
        print(line)
    print("COUNTS " + json.dumps(counts))
    verdict = "FAIL" if counts["gaps"] else "PASS"
    print(f"scan_check: {counts['scanned']} file(s), {counts['patterns']} pattern(s), {counts['waived']} waived, "
          f"{counts['gaps']} gap(s) · {verdict}")
    return 1 if counts["gaps"] else 0


if __name__ == "__main__":
    sys.exit(main())
