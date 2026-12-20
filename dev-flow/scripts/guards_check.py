"""guards_check.py: the law guards the repository declares run and pass, and none is removed or changed without a ruling (stage E5).

  guards_check.py --batch <batch> --inc <inc> [--timeout <seconds, 1 to 86400>]        (default 540)

`.dev-flow/guards.json` holds `{"guards": [{"name": ..., "argv": [...], "form": ..., "stream": ...}]}`, `{"guards": []}` for none.
Each guard runs from the repository top level as an argument list, no shell, standard input closed, and must exit 0 with a count of
one test or more in its declared form and stream (the counting rules of suite_check.py). A guard of the file at the increment base
that is gone from the work-tree file, or runs another `argv`, needs a line `Removed guard: `<name>` — <reason>.` in the increment's
03-rulings.md; every such line must name one. A file missing, out of form, a link, too large, or unreadable at either place fails
the check before anything runs.

Output: `GUARD  <where>: <message>` lines (a failing run's last 15 lines follow, indented), `COUNTS {...}`, then
`guards_check: <n> guard(s), <t> test(s), <r> removed, <g> gap(s) · PASS|FAIL`. Exit 0: no gap. 1: gaps. 2: usage error.
"""
import json
import os
import posixpath
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kept_io  # noqa: E402
import kept_rules  # noqa: E402
import scan_rules  # noqa: E402
from stage_trace import Gap  # noqa: E402

USAGE = "usage: guards_check.py --batch <batch> --inc <inc> [--timeout <seconds, 1 to 86400>]"
FILE = kept_io.GUARDS
MISSING = ('is missing: declare the law guards as {"guards": [{"name": "<name>", "argv": ["<program>", "<argument>"], '
           '"form": "unittest", "stream": "stderr"}]}, or {"guards": []} for none')
ZERO = {"guards": 0, "guard_tests": 0, "guards_removed": 0}


def read_guards(top, rev, where):
    """-> (guards by name or None, gap lines): the guards file of the work tree (rev None) or at rev; a file missing at the base
    holds no guard, a file missing in the work tree is a gap."""
    data, fault = kept_io.read_file(top, FILE, rev)
    if fault == "is missing" and rev is not None:
        return {}, []
    if fault == "is missing":
        fault = MISSING
    guards, reason = ([], fault) if fault else kept_rules.parse_guards(data)
    if reason:
        return None, [f"GUARD  {FILE}{where}: {reason}"]
    return {g["name"]: g for g in guards}, []


def removed_guards(base, work):
    """-> the names of the guards of base that are absent from work or run another argv, in base order."""
    return [n for n, g in base.items() if n not in work or work[n]["argv"] != g["argv"]]


def ruling_gaps(top, inc, removed):
    """-> (gap lines, ruled names): the unruled removals, the stale Removed-guard lines and the attempts out of form."""
    path = posixpath.join(inc, "03-rulings.md")
    lines, finds, fault = kept_io.rulings(top, inc)
    ruled, bad = kept_rules.removed_lines(lines, finds, "guard")
    gaps = [f"GUARD  {path}: {fault}"] if fault else []
    gaps += [f"GUARD  {n}: removed or changed since the increment base with no line Removed guard in {path}"
             for n in removed if n not in ruled]
    marked = [(no, "the line Removed guard names no guard removed or changed since the increment base")
              for n, no in ruled.items() if n not in removed]
    marked += [(no, "a line Removed guard is not in the form") for no in bad]
    return gaps + [f"GUARD  {path}:{no}: {text}" for no, text in sorted(marked)]


def judge_guards(top, base, inc, timeout):
    """-> (counts, gap lines): reads the guards file of the work tree and of base, judges each removal against the rulings of inc
    (the increment folder from the top level), then runs every guard of the work tree from the top level."""
    work, gaps = read_guards(top, None, "")
    before, more = read_guards(top, base, " at the increment base")
    if work is None or before is None:
        return dict(ZERO), gaps + more
    removed = removed_guards(before, work)
    gaps += ruling_gaps(top, inc, removed)
    items = [(f"GUARD  {n}", g["argv"], g["form"], g["stream"], top) for n, g in work.items()]
    tests, run_gaps = kept_io.run_all(items, timeout)
    return {"guards": len(work), "guard_tests": tests, "guards_removed": len(removed)}, gaps + run_gaps


def judge(opts):
    """-> (counts, gap lines) of one run: a placement fault or a git fault ends it with its one line."""
    try:
        top, base, rel, _ = kept_io.place(opts["--batch"], opts["--inc"], [])
    except Gap as e:
        return dict(ZERO), [f"GUARD  base: {e}"]
    try:
        return judge_guards(top, base, posixpath.normpath(posixpath.join(rel, opts["--inc"])), int(opts["--timeout"]))
    except Gap as e:
        return dict(ZERO), [f"GUARD  git: {e}"]


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    opts = kept_io.options(sys.argv[1:] if argv is None else argv, ["--batch", "--inc"], True)
    if opts is None:
        print(USAGE, file=sys.stderr)
        return 2
    counts, gaps = judge(opts)
    for line in gaps:
        print(scan_rules.mask(line, []))
    count = sum(not g.startswith("    ") for g in gaps)
    print("COUNTS " + json.dumps(counts))
    print(f"guards_check: {counts['guards']} guard(s), {counts['guard_tests']} test(s), {counts['guards_removed']} removed, "
          f"{count} gap(s) · " + ("FAIL" if count else "PASS"))
    return 1 if count else 0


if __name__ == "__main__":
    sys.exit(main())
