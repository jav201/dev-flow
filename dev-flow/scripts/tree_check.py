"""tree_check.py: at stage E5 and at the batch end the work tree is committed apart from this stage's record.

  tree_check.py --batch <batch> --record <path>

Run from the repository top level (a run from another folder is one fault line). Judged, in this order: git status of the whole repository
in its machine form (every untracked file alone, renames not paired, submodules not ignored, whatever the four settings that would hide
them say), every file git ignores below the batch folder, and every index entry flagged assume-unchanged or skip-worktree with its file
present (a path that cannot be looked at counts as present: only a missing file or a missing folder on the way is absent). An entry
whose path is the `--record` value is allowed in any state; the step log is an ordinary entry, so a grown one is `modified` until it is
committed with the fix. An ignored or flagged path is never allowed.
Git runs as `git -C <top>` through scan_check.git_bytes, so the answer is the same from any folder of the repository.
Output: `TREE  <path>: <state>` lines (state: untracked, added, modified, deleted, conflict, ignored, hidden), `COUNTS {...}`,
`tree_check: ... · PASS|FAIL`. Exit 0 with no gap line, 1 with one or more, 2 on a usage error.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kept_io  # noqa: E402
import scan_check  # noqa: E402
import scan_rules  # noqa: E402
import stage_spec  # noqa: E402
from stage_trace import Gap  # noqa: E402

PREFIX = "TREE  "
STATUS = ["status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames", "--ignore-submodules=none"]
CONFLICTS = frozenset({"DD", "AU", "UD", "UA", "DU", "AA", "UU"})
TOP = "run the stage from the repository top level"
USAGE = ("usage: tree_check.py --batch <batch> --record <path> "
         "(paths from the top level: no empty, . or .. part, no backslash, no control character)")


def _pieces(top, args):
    """-> the NUL-separated pieces of a git output, an empty last piece dropped."""
    out = scan_check.git_bytes(top, args).split(b"\0")
    return out[:-1] if out and not out[-1] else out


def listed(top):
    """-> [(xy, path)] of git status in git's order; a Gap `git status failed`."""
    return [(kept_io.decode(p[:2]), kept_io.decode(p[3:])) for p in _pieces(top, STATUS)]


def ignored(top, batch):
    """-> the files below batch that an ignore rule hides, each alone, in git's order; a Gap `git ls-files failed`."""
    args = ["ls-files", "-z", "-o", "-i", "--exclude-standard", "--", f":(top,literal){batch}"]
    return [kept_io.decode(p) for p in _pieces(top, args)]


ABSENT = (FileNotFoundError, NotADirectoryError)


def _present(top, path):
    """-> False only when the path is missing or a folder on the way is a file; any other failure to look (no right to read a folder,
    a name too long, a link loop) leaves the path present, so the check never hides what it could not see."""
    try:
        os.lstat(os.path.join(top, path))
    except ABSENT:
        return False
    except OSError:
        pass
    return True


def flagged(top):
    """-> the index entries hidden by assume-unchanged (lower-case tag) or skip-worktree (tag S) with the file present, in git's order."""
    found = []
    for piece in _pieces(top, ["ls-files", "-z", "-v"]):
        tag, path = kept_io.decode(piece[:1]), kept_io.decode(piece[2:])
        if tag.islower() or (tag == "S" and _present(top, path)):
            found.append(path)
    return found


def state_word(xy):
    """-> the state word of a status, a letter counted in either column: conflict, deleted, added, else modified."""
    if xy == "??":
        return "untracked"
    if xy in CONFLICTS:
        return "conflict"
    return "deleted" if "D" in xy else "added" if "A" in xy else "modified"


def tree_lines(entries, ignored_paths, flagged_paths, record):
    """-> (lines, counts): the entries not allowed, then the ignored paths, then the flagged ones, each `TREE  <path>: <state>`."""
    lines, allowed = [], 0
    for xy, path in entries:
        if path == record:
            allowed += 1
        else:
            lines.append(f"{PREFIX}{path}: {state_word(xy)}")
    lines += [f"{PREFIX}{p}: ignored" for p in ignored_paths] + [f"{PREFIX}{p}: hidden" for p in flagged_paths]
    return lines, {"uncommitted": len(lines), "allowed": allowed}


def judge(opts):
    """-> (lines, counts) for the checked options; a Gap when the top level or git fails."""
    top = scan_check.top_level()
    if os.path.realpath(os.getcwd()) != top:
        raise Gap(TOP)
    entries = listed(top)
    hidden_ignored, hidden_flagged = ignored(top, opts["--batch"]), flagged(top)
    return tree_lines(entries, hidden_ignored, hidden_flagged, opts["--record"])


def _options(argv):
    opts = kept_io.options(argv, ["--batch", "--record"], False)
    if opts is None:
        return None
    try:
        for name, value in opts.items():
            stage_spec.plain_path(name, value)
    except ValueError:
        return None
    return opts


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    opts = _options(sys.argv[1:] if argv is None else argv)
    if opts is None:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        lines, counts = judge(opts)
    except Gap as e:
        lines, counts = [f"{PREFIX}git: {e}"], {"uncommitted": 0, "allowed": 0}
    for line in lines:
        print(scan_rules.mask(line, []))
    print("COUNTS " + json.dumps(counts))
    verdict = "FAIL" if lines else "PASS"
    print(f"tree_check: {counts['uncommitted']} path(s) not committed, {counts['allowed']} allowed, {len(lines)} gap(s) · {verdict}")
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main())
