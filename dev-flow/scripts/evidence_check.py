"""evidence_check.py: a file of the increment whose name claims a passing run holds no failed run (stage E5).

  evidence_check.py --batch <batch> --inc <inc>

Judged: each regular file below the increment folder, at any depth, whose path below that folder holds a pass word (green, passed,
passing) and no red word (red, fail, failed, failing), the words being the maximal runs of a to z once A to Z are lowered. It holds no
failed-run line (suite_check.failed_run: unittest's FAILED status line or a pytest summary tail with a failed item), whatever the
colour codes, byte order marks, line ends or trailing white space; such a file that cannot be read, exceeds 1048576 bytes or holds a
NUL byte is a gap. A symbolic link, a FIFO, a socket or a device anywhere below the increment folder is a gap and is never opened; so
is a folder that cannot be listed and an increment folder that is no folder. The walk lists each folder once and each pass-named file
is opened once with no link followed. The text of a failed-run line is never printed.
Output: `EVIDENCE  <path>[:<line>]: <reason>` lines sorted by the bytes of their paths, `COUNTS {...}`, `evidence_check: ... · PASS|FAIL`.
Exit 0 with no gap line, 1 with one or more, 2 on a usage error.
"""
import json
import os
import posixpath
import re
import stat
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kept_io  # noqa: E402
import scan_rules  # noqa: E402
import suite_check  # noqa: E402
from stage_trace import Gap  # noqa: E402

USAGE = "usage: evidence_check.py --batch <batch> --inc <inc>"
PREFIX = "EVIDENCE  "
PASS_WORDS = ("green", "passed", "passing")
RED_WORDS = ("red", "fail", "failed", "failing")
LOWER = {c: c + 32 for c in range(ord("A"), ord("Z") + 1)}
WORD_RE = re.compile(r"[a-z]+")
LIMIT = 1048576
NOT_FOLDER = "is not a folder of the work tree"
KEEP = "keep only regular files and folders in the increment folder"
FAILED_FIX = "named as a pass and holds a failed run: save the passing run alone, or rename the file or its folder"
UNJUDGED = f"so it cannot be shown to hold no failed run: save the run as UTF-8 text of at most {LIMIT} bytes, or rename the file or its folder"
OPEN_FLAGS = (os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))


def pass_named(rel):
    """-> True when the name words of rel (the path below the increment folder) hold a pass word and no red word."""
    words = set(WORD_RE.findall(rel.translate(LOWER)))
    return any(w in words for w in PASS_WORDS) and not any(w in words for w in RED_WORDS)


def kind_of(entry):
    """-> `link`, `folder`, `file` or `other` for a scandir entry, no link followed."""
    if entry.is_symlink():
        return "link"
    if entry.is_dir(follow_symlinks=False):
        return "folder"
    return "file" if entry.is_file(follow_symlinks=False) else "other"


def folder_files(top, inc):
    """-> (files sorted by os.fsencode, faults as (path, line)): the regular files below the increment folder, each folder listed once
    with a stack and no recursion, nothing opened; a link, another kind of entry and a folder that cannot be listed are faults."""
    if kept_io.walk(top, inc) != "folder":
        return [], [(inc, f"{PREFIX}{inc}: {NOT_FOLDER}")]
    files, faults, stack = [], [], [inc]
    while stack:
        folder = stack.pop()
        try:
            with os.scandir(os.path.join(top, folder)) as it:
                entries = [(posixpath.join(folder, e.name), kind_of(e)) for e in it]
        except OSError:
            faults.append((folder, f"{PREFIX}{folder}: is a folder that cannot be listed"))
            continue
        for path, kind in entries:
            if kind == "folder":
                stack.append(path)
            elif kind == "file":
                files.append(path)
            else:
                text = "is a symbolic link" if kind == "link" else "is not a regular file or a folder"
                faults.append((path, f"{PREFIX}{path}: {text}: {KEEP}"))
    return sorted(files, key=os.fsencode), faults


def read_pass(top, path):
    """-> (data, fault): at most LIMIT + 1 bytes of the regular file at path, opened once with no link followed; fault is `` or the
    first of `cannot be read`, `exceeds the 1048576-byte size limit`, `holds a NUL byte`."""
    full = os.path.join(top, path)
    try:
        if not hasattr(os, "O_NOFOLLOW") and stat.S_ISLNK(os.lstat(full).st_mode):
            return None, "cannot be read"
        fd = os.open(full, OPEN_FLAGS)
        with os.fdopen(fd, "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                return None, "cannot be read"
            data = f.read(LIMIT + 1)
    except OSError:
        return None, "cannot be read"
    if len(data) > LIMIT:
        return None, f"exceeds the {LIMIT}-byte size limit"
    return (None, "holds a NUL byte") if b"\0" in data else (data, "")


def first_failed(text):
    """-> the line number (one plus the LF characters before it) of the first failed-run piece of text, or None."""
    number = 1
    for piece in text.splitlines(keepends=True):
        if suite_check.failed_run(piece):
            return number
        number += piece.count("\n")
    return None


def judge_file(top, path):
    """-> (failed, line): line is the gap line of path or None; failed is True when a failed-run line was found."""
    data, fault = read_pass(top, path)
    if fault:
        return False, f"{PREFIX}{path}: named as a pass and {fault}, {UNJUDGED}"
    number = first_failed(data.decode("utf-8", "replace"))
    if number is None:
        return False, None
    return True, f"{PREFIX}{path}:{number}: {FAILED_FIX}"


def judge(top, inc):
    """-> (counts, lines): the increment folder judged; lines are the folder faults and the file lines, sorted by the bytes of the path."""
    files, found = folder_files(top, inc)
    named = [p for p in files if pass_named(p[len(inc) + 1:])]
    failed = 0
    for path in named:
        bad, line = judge_file(top, path)
        failed += bad
        if line:
            found.append((path, line))
    found.sort(key=lambda pair: os.fsencode(pair[0]))
    return {"evidence_files": len(files), "pass_named": len(named), "failed_runs": failed}, [line for _, line in found]


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    opts = kept_io.options(sys.argv[1:] if argv is None else argv, ["--batch", "--inc"], False)
    if opts is None:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        top, _, rel, _ = kept_io.place(opts["--batch"], opts["--inc"], [])
    except Gap as e:
        counts, lines = {"evidence_files": 0, "pass_named": 0, "failed_runs": 0}, [f"{PREFIX}base: {e}"]
    else:
        counts, lines = judge(top, posixpath.normpath(posixpath.join(rel, opts["--inc"])))
    for line in lines:
        print(scan_rules.mask(line, []))
    print("COUNTS " + json.dumps(counts))
    print(f"evidence_check: {counts['evidence_files']} file(s), {counts['pass_named']} named as a pass, "
          f"{counts['failed_runs']} with a failed run, {len(lines)} gap(s) · " + ("FAIL" if lines else "PASS"))
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main())
