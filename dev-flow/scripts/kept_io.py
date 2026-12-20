"""kept_io.py: the input and output the three kept-work checks of stage E5 share (guards, tests, hand-backs). Not a command.

  options  the manual option parser (no abbreviation, no `=` form, no positional argument)
  place    the top level, the increment base and the folders as git names them
  changed  the Python files of a folder that differ from the increment base
  walk     the kind of a work-tree path, read with os.lstat on each part from the top level
  read_file, committed, rulings  bounded reads of a work-tree file, a blob, a record
  run_all  runs commands from the top level through suite_check.run_suite

Every git command runs as `git -C <top>` with `:(top,literal)` pathspecs, so the answer is the same from any folder of the
repository and under `diff.relative` or `log.showSignature`.
"""
import os
import posixpath
import re
import stat
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostile  # noqa: E402
import md_lines  # noqa: E402
import scan_check  # noqa: E402
import stage_trace  # noqa: E402
import suite_check  # noqa: E402

MAX_BYTES = hostile.MAX_BYTES
GUARDS = ".dev-flow/guards.json"
DEFAULT_TIMEOUT = "540"
MAX_TIMEOUT = 86400
BLOB_MODES = ("100644", "100755")
TOO_BIG = f"exceeds the {MAX_BYTES}-byte size limit"


def options(argv, required, timed):
    """-> {option: value} for argv read as option and value pairs, or None: each required option once with a non-empty value,
    `--timeout` once when timed (a whole number from 1 to 86400, no leading zero; 540 when absent), nothing else."""
    allowed = list(required) + (["--timeout"] if timed else [])
    opts, i = {}, 0
    while i < len(argv):
        if argv[i] not in allowed or argv[i] in opts or i + 1 >= len(argv) or not argv[i + 1]:
            return None
        opts[argv[i]], i = argv[i + 1], i + 2
    if any(r not in opts for r in required):
        return None
    if timed:
        opts.setdefault("--timeout", DEFAULT_TIMEOUT)
        if not re.fullmatch(r"[1-9][0-9]{0,4}", opts["--timeout"]) or int(opts["--timeout"]) > MAX_TIMEOUT:
            return None
    return opts


def walk(top, path):
    """-> `file`, `folder`, `missing` or `other` for path (from the top level, `/` separators): os.lstat on each part in turn,
    a link or a non-folder before the last part, or a last part that is a link or neither a file nor a folder, is `other`."""
    parts = [p for p in path.split("/") if p]
    if any(p in (".", "..") for p in parts):
        return "other"
    here = top
    for n, part in enumerate(parts):
        here = os.path.join(here, part)
        try:
            mode = os.lstat(here).st_mode
        except FileNotFoundError:
            return "missing"
        except OSError:
            return "other"
        if n < len(parts) - 1 and not stat.S_ISDIR(mode):
            return "other"
    if not parts:
        return "folder"
    return "file" if stat.S_ISREG(mode) else "folder" if stat.S_ISDIR(mode) else "other"


def from_top(top, path):
    """-> path named from the top level with no link below it resolved: the parts of the path as written after the shortest leading
    prefix whose real path is the top level (`.` when none); None when no prefix is the top level or a `..` has nothing to pop. A `..`
    pops the part before it, unless that path is a link, wherever it stands: a stage_trace.Gap (no lexical collapse of `<link>/..`).
    The path is anchored at its drive or share (`C:`, `\\\\server\\share`) and the root separator, and split on both separators."""
    drive, rest = os.path.splitdrive(os.path.join(os.getcwd(), path))
    cur, depth = [drive + os.sep], None
    for part in (rest.replace(os.altsep, os.sep) if os.altsep else rest).split(os.sep):
        if part in ("", "."):
            continue
        if part == "..":
            if len(cur) == 1:
                return None
            if os.path.islink(os.path.join(*cur)):
                raise stage_trace.Gap(f"{path} follows a symbolic link with ..: name the folder without it")
            cur.pop()
            depth = depth if depth is not None and len(cur) >= depth else None
            continue
        cur.append(part)
        if depth is None and os.path.realpath(os.path.join(*cur)) == top:
            depth = len(cur)
    return None if depth is None else posixpath.normpath("/".join(cur[depth:]) or ".")


def folder_rel(top, folder):
    """-> the folder as git names it; a stage_trace.Gap when it is outside the repository, the top level or no folder."""
    rel = from_top(top, folder)
    if rel is None or rel == ".." or rel.startswith("../"):
        raise stage_trace.Gap(f"{folder} is outside the repository")
    if rel == ".":
        raise stage_trace.Gap(f"{folder} is the repository top level: name a folder inside it")
    if walk(top, rel) != "folder":
        raise stage_trace.Gap(f"{folder} is not a folder")
    return rel


def place(batch, inc, folders):
    """-> (top, base, rel, rels): the real top level, the increment base, the batch folder named from the top level ("" for the top
    level itself; no link below it is resolved, so a linked batch folder stays a link for the walks) and each of folders as git names
    them; a stage_trace.Gap when one cannot be placed, a batch folder no prefix of whose path is the top level included."""
    top = scan_check.top_level()
    rel = from_top(top, batch)
    if rel is None:
        raise stage_trace.Gap(f"{batch} is outside the repository")
    base = stage_trace.increment_base(batch, inc)[0]
    return top, base, "" if rel == "." else rel, [folder_rel(top, f) for f in folders]


def decode(raw):
    return os.fsdecode(raw)


def changed(top, base, folder):
    """-> [(status, path)] sorted by path: the Python files under folder that differ from base (A, M, D) and the untracked,
    not ignored ones (?); a path deleted and untracked is one M. A stage_trace.Gap when git fails."""
    spec = f":(top,literal){folder}"
    diff = scan_check.git_bytes(top, ["diff", "-z", "--name-status", "--no-renames", "--no-relative", base, "--", spec]).split(b"\0")
    found = {}
    for code, name in zip(diff[0::2], diff[1::2]):
        found[decode(name)] = "A" if code[:1] == b"A" else "D" if code[:1] == b"D" else "M"
    for name in scan_check.git_bytes(top, ["ls-files", "-z", "--others", "--exclude-standard", "--full-name", "--", spec]).split(b"\0"):
        if name:
            path = decode(name)
            found[path] = "M" if found.get(path) == "D" else "?"
    return sorted(((s, p) for p, s in found.items() if p.endswith(".py")), key=lambda e: e[1])


def tree_entry(top, rev, path):
    """-> (mode, id, size) of the entry at path in rev, or None when there is none; a Gap when git fails."""
    out = scan_check.git_bytes(top, ["ls-tree", "-l", "-z", rev, "--", f":(top,literal){path}"])
    for item in out.split(b"\0"):
        meta, _, name = item.partition(b"\t")
        if name and decode(name) == path:
            mode, _, ident, size = meta.decode().split()
            return mode, ident, size
    return None


def work_bytes(top, path):
    """-> (data, fault) of a regular work-tree file read with no follow of a final link and at most MAX_BYTES + 1 bytes."""
    kind = walk(top, path)
    if kind != "file":
        return None, "is missing" if kind == "missing" else "is not a regular file"
    try:
        fd = os.open(os.path.join(top, path), os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        with os.fdopen(fd, "rb") as f:
            data = f.read(MAX_BYTES + 1)
    except OSError:
        return None, "cannot be read"
    return (None, TOO_BIG) if len(data) > MAX_BYTES else (data, "")


def read_file(top, path, rev):
    """-> (data, fault): a work-tree file (rev None) or the blob at path in rev, at most MAX_BYTES; fault is `is missing`,
    `is not a regular file`, `exceeds the 1048576-byte size limit` or `cannot be read`. A stage_trace.Gap when git fails."""
    if rev is None:
        return work_bytes(top, path)
    entry = tree_entry(top, rev, path)
    if entry is None:
        return None, "is missing"
    mode, ident, size = entry
    if mode not in BLOB_MODES:
        return None, "is not a regular file"
    if int(size) > MAX_BYTES:
        return None, TOO_BIG
    return scan_check.git_bytes(top, ["cat-file", "blob", ident]), ""


def committed(top, path):
    """-> "" when path is a regular blob of HEAD equal to the work-tree file, else the reason; a Gap when git fails."""
    entry = tree_entry(top, "HEAD", path)
    if entry is None:
        return "is not committed"
    if entry[0] not in BLOB_MODES:
        return "is not a regular file in the commit"
    ident = scan_check.git_bytes(top, ["hash-object", "--", path]).decode().strip()
    return "" if ident == entry[1] else "differs from its commit: commit it, then run the stage"


def rulings(top, inc):
    """-> (lines, finds, fault): the lines and reader findings of the rulings record of inc; a missing record holds no ruling."""
    path = posixpath.join(inc, "03-rulings.md")
    kind = walk(top, path)
    if kind == "missing":
        return [], [], ""
    full = os.path.join(top, path)
    fault = "is not a regular file" if kind != "file" else hostile.record_fault(full)
    if fault:
        return [], [], fault
    try:
        lines, finds = md_lines.load(full)
    except UnicodeDecodeError:
        return [], [], "is not valid UTF-8"
    except OSError:
        return [], [], "cannot be read"
    return lines, finds, ""


def run_all(items, timeout):
    """-> (tests, gaps): each item (label, argv, form, stream, folder) runs in order from its folder; gaps hold
    `<label>: <message>` for each message of a run and the indented output lines as they come."""
    total, gaps = 0, []
    for label, argv, form, stream, folder in items:
        tests, _, _, notes = suite_check.run_suite(argv, form, stream, timeout, cwd=folder)
        total += tests
        gaps += [n if n.startswith("    ") else f"{label}: {n}" for n in notes]
    return total, gaps
