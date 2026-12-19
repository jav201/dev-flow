"""tests_check.py: every test file that reaches a module changed since the increment base runs by itself, and no test is lost.

  tests_check.py --batch <batch> --inc <inc> --src <src> --tests <tests> [--timeout <seconds, 1 to 86400>]

Judged: each test file that reaches a Python module of the source or tests folder changed since the increment base (an import read from
the parse tree, a string naming a reached file; rules in kept_rules.py) runs by itself from the top level through the `file_argv` of the
increment's suite.json, after one control run shows that `file_argv` runs no test for a file that does not exist; every test of a test
file at the base still exists or has a `Removed:` line in the increment's 03-rulings.md; no test name is bound twice in one body; every
Removed line names a removed test; a Python file added, changed or untracked since the base that cannot be read or parsed fails the check
(an unchanged one is skipped and counted in `unparsed`). Placement, git and the bounded reads are kept_io's. Output:
`TESTS  <path>[::<name>]: <reason>` lines (a run adds its last 15 output lines, indented), then `COUNTS {...}`, then
`tests_check: ... · PASS|FAIL`. Exit 0 with no gap line, 1 with one or more, 2 on a usage error.
"""
import json
import os
import posixpath
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kept_io  # noqa: E402
import kept_rules  # noqa: E402
import scan_check  # noqa: E402
import scan_rules  # noqa: E402
import suite_check  # noqa: E402
from stage_trace import Gap  # noqa: E402

USAGE = "usage: tests_check.py --batch <batch> --inc <inc> --src <src> --tests <tests> [--timeout <seconds, 1 to 86400>]"
PREFIX = "TESTS  "
SHARED = "{file} cannot name this test file alone (its base name is shared or holds *, ? or [): write {path} in file_argv"
NO_FILE_ARGV = 'has no "file_argv": add the command that runs one test file, with {file} for its base name or {path} for its path'


def sources(top, folders, judged):
    """-> (facts, files, gaps, unparsed): every Python file under the folders in the work tree, read once; a tree is dropped at once."""
    args = ["ls-files", "-z", "--cached", "--others", "--exclude-standard", "--full-name", "--"] + [f":(top,literal){f}" for f in folders]
    listed = scan_check.git_bytes(top, args).split(b"\0")
    paths = sorted({n.decode("utf-8", "surrogateescape") for n in listed if n.endswith(b".py")})
    facts, files, gaps, unparsed = {}, [], [], 0
    for path in paths:
        if kept_io.walk(top, path) == "missing":
            continue
        files.append(path)
        data, fault = kept_io.read_file(top, path, None)
        parsed = None
        if not fault:
            *keys, tree, fault = kept_rules.parse_source(data, path)
            parsed = (*keys, *kept_rules.test_names(tree, path)) if not fault else None
        if parsed:
            facts[path] = parsed
        elif path in judged:
            gaps.append(f"{PREFIX}{path}: {'cannot be read' if fault == 'is missing' else fault}")
        else:
            unparsed += 1
    return facts, files, gaps, unparsed


def suite_file(top, inc):
    """-> (file_argv, form, stream, gap line or None) of the increment's suite.json."""
    path = posixpath.join(inc, "suite.json")
    data, fault = kept_io.read_file(top, path, None)
    suite, message = (None, fault) if fault else suite_check.load_suite(data)
    if suite and suite[3] is None:
        message = NO_FILE_ARGV
    if message:
        return None, "", "", f"{PREFIX}{path}: {message}"
    return suite[3], suite[1], suite[2], None


def control_name(files, tests):
    """-> the control name: test_devflow_control_<n>.py, n the least whole number no Python file of the tests folder is named by."""
    taken = {posixpath.basename(p) for p in files if p.startswith(tests + "/")}
    n = 0
    while f"test_devflow_control_{n}.py" in taken:
        n += 1
    return f"test_devflow_control_{n}.py"


def fill(file_argv, name, path):
    """-> file_argv with its one placeholder replaced once: {file} by the base name, {path} by the path; the value is never re-read."""
    holder, value = ("{file}", name) if any("{file}" in x for x in file_argv) else ("{path}", path)
    return [x.replace(holder, value) for x in file_argv]


def alone(file_argv, importers, files, tests):
    """-> (importers {file} can name, gap lines): under {file}, a shared base name or one holding *, ? or [ is no name for one file."""
    if not any("{file}" in x for x in file_argv):
        return importers, []
    names = [posixpath.basename(p) for p in files if p.startswith(tests + "/")]
    keep, gaps = [], []
    for path in importers:
        name = posixpath.basename(path)
        if names.count(name) > 1 or any(c in name for c in "*?["):
            gaps.append(f"{PREFIX}{path}: {SHARED}")
        else:
            keep.append(path)
    return keep, gaps


def run_importers(top, inc, plan, files, tests, timeout):
    """-> (tests counted, gap lines): the control run once, then each importer from the top level, in path order."""
    (file_argv, form, stream), importers = plan
    control = control_name(files, tests)
    cmd = fill(file_argv, control, posixpath.join(tests, control))
    ran = suite_check.run_suite(cmd, form, stream, timeout, cwd=top)[0]
    if ran:
        return 0, [f"{PREFIX}{inc}/suite.json: file_argv ran {ran} test(s) for a test file that does not exist, so it does not run the file it is given"]
    items = [(f"{PREFIX}{p}", fill(file_argv, posixpath.basename(p), p), form, stream, top) for p in importers]
    return kept_io.run_all(items, timeout)


def importer_gaps(top, inc, changed, facts, files, tests, timeout):
    """-> (counts, gap lines): the importer test files of the changed modules, each run by itself after one control run."""
    found = kept_rules.importers([p for _, p in changed], facts, tests)
    counts = {"changed": len(changed), "importers": len(found), "importer_tests": 0}
    if not found:
        return counts, []
    file_argv, form, stream, gap = suite_file(top, inc)
    if gap:
        return counts, [gap]
    runnable, gaps = alone(file_argv, found, files, tests)
    if runnable:
        counts["importer_tests"], more = run_importers(top, inc, ((file_argv, form, stream), runnable), files, tests, timeout)
        gaps += more
    return counts, gaps


def base_names(top, base, path):
    """-> (the test names of the blob of path at the base, gap line or None): a blob that does not parse has none."""
    data, fault = kept_io.read_file(top, path, base)
    if fault == kept_io.TOO_BIG:
        return set(), f"{PREFIX}{path} at the increment base: {fault}"
    if fault:
        return set(), None
    *_, tree, fault = kept_rules.parse_source(data, path)
    return (kept_rules.test_names(tree, path)[0] if not fault else set()), None


def removed_names(top, base, changed, facts):
    """-> (removed names, gap lines): the names of each tests file modified or deleted since the base, less those of the work tree."""
    removed, gaps = set(), []
    for status, path in changed:
        if status not in "MD" or (status == "M" and path not in facts):
            continue
        names, gap = base_names(top, base, path)
        gaps += [gap] if gap else []
        removed |= names - (facts[path][2] if path in facts else set())
    return removed, gaps


def kept_gaps(top, base, inc, changed, facts):
    """-> (removed count, gap lines): unruled removals, shadowed tests, and the Removed lines that name nothing or are out of form."""
    removed, gaps = removed_names(top, base, changed, facts)
    record = posixpath.join(inc, "03-rulings.md")
    lines, finds, fault = kept_io.rulings(top, inc)
    ruled, bad = ({}, []) if fault else kept_rules.removed_lines(lines, finds, "test")
    gaps += [f"{PREFIX}{n}: removed since the increment base with no line Removed in {record}" for n in sorted(removed - set(ruled))]
    for status, path in changed:
        if status != "D" and path in facts:
            gaps += [f"{PREFIX}{n}: bound {k} times in one body, so the earlier test never runs" for n, k in sorted(facts[path][3].items())]
    gaps += [f"{PREFIX}{record}: {fault}"] if fault else []
    gaps += [f"{PREFIX}{record}:{ruled[n]}: the line Removed names no test removed since the increment base" for n in sorted(set(ruled) - removed)]
    gaps += [f"{PREFIX}{record}:{n}: a line Removed is not in the form" for n in bad]
    return len(removed), gaps


def judge(top, base, inc, rels, timeout):
    """-> (counts, gap lines): both folders listed, read, then the importers run and the kept tests compared."""
    src, tests = rels
    in_src, in_tests = kept_io.changed(top, base, src), kept_io.changed(top, base, tests)
    both = sorted(set(in_src) | set(in_tests), key=lambda e: (e[1], e[0]))
    facts, files, gaps, unparsed = sources(top, rels, {p for _, p in both})
    counts, more = importer_gaps(top, inc, both, facts, files, tests, timeout)
    removed, kept = kept_gaps(top, base, inc, in_tests, facts)
    counts.update({"tests_removed": removed, "unparsed": unparsed})
    return counts, gaps + more + kept


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    opts = kept_io.options(sys.argv[1:] if argv is None else argv, ["--batch", "--inc", "--src", "--tests"], True)
    if opts is None:
        print(USAGE, file=sys.stderr)
        return 2
    counts = dict.fromkeys(("changed", "importers", "importer_tests", "tests_removed", "unparsed"), 0)
    try:
        top, base, rel, rels = kept_io.place(opts["--batch"], opts["--inc"], [opts["--src"], opts["--tests"]])
    except Gap as e:
        lines = [f"{PREFIX}base: {e}"]
    else:
        try:
            counts, lines = judge(top, base, posixpath.normpath(posixpath.join(rel, opts["--inc"])), rels, int(opts["--timeout"]))
        except Gap as e:
            lines = [f"{PREFIX}git: {e}"]
    gaps = [x for x in lines if not x.startswith("    ")]
    for line in lines:
        print(scan_rules.mask(line, []))
    print("COUNTS " + json.dumps(counts))
    print(f"tests_check: {counts['changed']} changed module(s), {counts['importers']} importer(s), {counts['importer_tests']} test(s), "
          f"{counts['tests_removed']} removed, {len(gaps)} gap(s) · {'FAIL' if gaps else 'PASS'}")
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
