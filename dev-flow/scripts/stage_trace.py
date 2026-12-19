"""stage_trace.py: the trace of a stage with the base derived from history, never typed (DF-1). Run it from the repository root.

  stage_trace.py --batch <batch> [--inc <inc>] -- <trace_check arguments>

Base of an increment = the parent of the first first-parent commit of HEAD that ADDS <batch>/<inc>/01-requirements.md. Gaps: <inc> is
not a plan row (or a plan gap); no commit holds the file; the commit is a root commit; the file was moved there or is a byte-identical copy of another file.
Without --inc (batch end) the base is the oldest increment base (an ancestor of all the others); none: gap. `--base` after `--` is a
usage error (exit 2). Output: `BASE  <where>: <sha> (parent of <commit>, which adds <file>)`, then trace_check's output and exit. A gap:
`BASE  <where>: <message>`, `COUNTS {"links": 0, "gaps": 1}`, `stage_trace: 1 gap(s) · FAIL`, exit 1.
"""
import os
import posixpath
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan_check  # noqa: E402
import trace_check  # noqa: E402

REQ_FILE = "01-requirements.md"
USAGE = "usage: stage_trace.py --batch <batch> [--inc <inc>] -- <trace_check arguments>"


class Gap(Exception):  # a reason the base cannot be placed: one `BASE` line, exit 1
    pass


def git(*args):
    """-> stdout lines of a git command; a Gap if git cannot run or fails."""
    try:
        run = subprocess.run(("git", "-c", "core.quotepath=off") + args, capture_output=True, text=True,
                             encoding="utf-8", errors="replace")
    except OSError as e:
        raise Gap(f"cannot run git: {e}") from e
    if run.returncode:
        raise Gap(f"git {args[0]} failed")
    return [line for line in run.stdout.splitlines() if line]


def plan_rows(batch):
    rows, gaps = plan_check.increments(batch)
    if gaps:
        raise Gap(gaps[0])
    return rows


def repo_relative(batch):
    """-> the batch folder as git names it (relative to the top level); a path leaving the repository is a Gap."""
    top = os.path.realpath(git("rev-parse", "--show-toplevel")[0])
    rel = os.path.relpath(os.path.realpath(batch), top).replace(os.sep, "/")
    if rel == ".." or rel.startswith("../"):
        raise Gap(f"{batch} is outside the repository")
    return rel


def increment_base(batch, inc):
    """-> (base sha, first commit, anchor) for `inc` of `batch`; a Gap when it cannot be placed. The diff has no pathspec: a move (-M) and a byte-identical copy
    (-C100%, from unmodified files too) need the whole diff; the line whose destination is the anchor must be an add."""
    anchor = posixpath.normpath(f"{repo_relative(batch)}/{inc}/{REQ_FILE}")
    if inc not in [r["name"] for r in plan_rows(batch)]:
        raise Gap(f"{batch}/{inc}: is not a row of the plan")
    log = git("log", "--no-show-signature", "--first-parent", "--reverse", "--format=%H", "--", f":(top,literal){anchor}")
    if not log:
        raise Gap(f"{anchor} is in no commit of HEAD: commit the work of E1 before this stage (REC-5)")
    first = log[0]
    if len(git("rev-list", "--parents", "-n", "1", first)[0].split()) < 2:
        raise Gap(f"{anchor} is added by the root commit: the increment has no commit before it")
    status = [c[0] for c in (ln.split("\t") for ln in git("diff", "--name-status", "--no-relative", "-M", "-C100%", "--find-copies-harder", first + "^1", first)) if c[-1] == anchor]
    if status != ["A"]:
        raise Gap(f"{anchor} was moved or copied into place at {first}: its base cannot be placed")
    return git("rev-parse", first + "^1")[0], first, anchor


def is_ancestor(old, new):
    run = subprocess.run(("git", "merge-base", "--is-ancestor", old, new), capture_output=True, text=True, encoding="utf-8")
    if run.returncode not in (0, 1):
        raise Gap("git merge-base failed")
    return run.returncode == 0


def batch_base(batch):
    """-> (base, first, anchor) of the oldest increment of the plan: the base that is an ancestor of all the others."""
    found = [increment_base(batch, r["name"]) for r in plan_rows(batch)]
    for cand in found:
        if all(is_ancestor(cand[0], other[0]) for other in found):
            return cand
    raise Gap(f"{batch}: the bases of the increments are not on one line of history: no batch base")


def split(argv):
    """-> (batch, inc, trace arguments) or None when the line is not in the form."""
    if "--" not in argv:
        return None
    mine, rest = argv[:argv.index("--")], argv[argv.index("--") + 1:]
    opts = {}
    while mine:
        if len(mine) < 2 or mine[0] not in ("--batch", "--inc") or mine[0] in opts or not mine[1]:
            return None
        opts[mine[0]], mine = mine[1], mine[2:]
    if "--batch" not in opts:
        return None
    return opts["--batch"], opts.get("--inc"), rest


def forwards_base(rest):  # --base, its `=` form or an abbreviation argparse would take for it
    return any(len(a.split("=")[0]) >= 3 and "--base".startswith(a.split("=")[0]) for a in rest if a.startswith("--"))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    argv = sys.argv[1:] if argv is None else argv
    parts = split(argv)
    if parts is None or forwards_base(parts[2]):
        print(USAGE + " (--base is derived, not given)", file=sys.stderr)
        return 2
    batch, inc, rest = parts
    where = f"{batch}/{inc}" if inc else batch
    try:
        base, first, anchor = increment_base(batch, inc) if inc else batch_base(batch)
    except Gap as e:
        print(f"BASE  {where}: {e}")
        print('COUNTS {"links": 0, "gaps": 1}')
        print("stage_trace: 1 gap(s) · FAIL")
        return 1
    print(f"BASE  {where}: {base} (parent of {first}, which adds {anchor})", flush=True)
    return trace_check.main(rest + ["--base", base])


if __name__ == "__main__":
    sys.exit(main())
