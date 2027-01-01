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
import rust_rules  # noqa: E402
import scan_check  # noqa: E402
import scan_rules  # noqa: E402
import suite_check  # noqa: E402
from stage_trace import Gap  # noqa: E402

USAGE = "usage: tests_check.py --batch <batch> --inc <inc> --src <src> --tests <tests> [--timeout <seconds, 1 to 86400>]"
PREFIX = "TESTS  "
SHARED = "{file} cannot name this test file alone (its base name is shared or holds *, ? or [): write {path} in file_argv"
SHARED_STEM = "{stem} cannot name this test file alone (its stem is shared or holds *, ? or [): write {path} in file_argv"
NO_FILE_ARGV = 'has no "file_argv": add the command that runs one test file, with {file} for its base name, {stem} for its stem, or {path} for its path'


def _parse_any(data, path):
    if path.endswith(".rs"):
        *keys, names, shadowed, fault = rust_rules.parse_rust_source(data, path)
        return ((*keys, names, shadowed) if not fault else None), fault
    *keys, tree, fault = kept_rules.parse_source(data, path)
    return ((*keys, *kept_rules.test_names(tree, path)) if not fault else None), fault


def sources(top, folders, judged):
    """-> (facts, files, gaps, unparsed): every Python and Rust file under the folders in the work tree, read once."""
    args = ["ls-files", "-z", "--cached", "--others", "--exclude-standard", "--full-name", "--"] + [f":(top,literal){f}" for f in folders]
    listed = scan_check.git_bytes(top, args).split(b"\0")
    paths = sorted({n.decode("utf-8", "surrogateescape") for n in listed if n.endswith((b".py", b".rs"))})
    facts, files, gaps, unparsed = {}, [], [], 0
    for path in paths:
        if kept_io.walk(top, path) == "missing":
            continue
        files.append(path)
        data, fault = kept_io.read_file(top, path, None)
        parsed = None
        if not fault:
            parsed, fault = _parse_any(data, path)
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
    """-> the control name: test_devflow_control_<n>.py (or .rs for Rust-only tests folders)."""
    in_tests = [p for p in files if p.startswith(tests + "/")]
    ext = ".rs" if in_tests and all(p.endswith(".rs") for p in in_tests) else ".py"
    taken = {posixpath.basename(p) for p in in_tests}
    n = 0
    while f"test_devflow_control_{n}{ext}" in taken:
        n += 1
    return f"test_devflow_control_{n}{ext}"


def fill(file_argv, name, path):
    """-> file_argv with its one placeholder replaced once: {file}, {path}, or {stem}."""
    if any("{file}" in x for x in file_argv):
        holder, value = "{file}", name
    elif any("{stem}" in x for x in file_argv):
        holder, value = "{stem}", posixpath.splitext(name)[0]
    else:
        holder, value = "{path}", path
    return [x.replace(holder, value) for x in file_argv]


def alone(file_argv, importers, files, tests):
    """-> (importers {file}/{stem} can name, gap lines): shared base/stem or glob chars require {path}."""
    use_file = any("{file}" in x for x in file_argv)
    use_stem = any("{stem}" in x for x in file_argv)
    if not (use_file or use_stem):
        return importers, []
    in_tests = [posixpath.basename(p) for p in files if p.startswith(tests + "/")]
    keys = [posixpath.splitext(n)[0] for n in in_tests] if use_stem else in_tests
    keep, gaps = [], []
    for path in importers:
        name = posixpath.basename(path)
        key = posixpath.splitext(name)[0] if use_stem else name
        if keys.count(key) > 1 or any(c in name for c in "*?["):
            gaps.append(f"{PREFIX}{path}: {SHARED_STEM if use_stem else SHARED}")
        else:
            keep.append(path)
    return keep, gaps


def run_importers(top, inc, plan, files, tests, timeout, skipped_ruled=()):
    """-> (tests counted, gap lines, waived_skipped set): control run once, then each importer in path order."""
    (file_argv, form, stream), importers = plan
    control = control_name(files, tests)
    cmd = fill(file_argv, control, posixpath.join(tests, control))
    ran = suite_check.run_suite(cmd, form, stream, timeout, cwd=top)[0]
    if ran:
        return 0, [f"{PREFIX}{inc}/suite.json: file_argv ran {ran} test(s) for a test file that does not exist, so it does not run the file it is given"], set()
    total, gaps, waived = 0, [], set()
    for p in importers:
        got, skipped, _, more = suite_check.run_suite(fill(file_argv, posixpath.basename(p), p), form, stream, timeout, cwd=top)
        if p in skipped_ruled and more == [suite_check.NOTHING] and skipped > 0:
            waived.add(p)
            continue
        total += got
        gaps += [m if m.startswith("    ") else f"{PREFIX}{p}: {m}" for m in more]
    return total, gaps, waived


def importer_gaps(top, inc, changed, facts, files, tests, timeout):
    """-> (counts, gap lines): the importer test files of the changed modules, each run by itself after one control run."""
    py_found = kept_rules.importers([p for _, p in changed], facts, tests)
    rs_found = rust_rules.rust_importers([p for _, p in changed], facts, tests, rust_rules.crate_names_of(top))
    found = sorted(set(py_found) | set(rs_found))
    counts = {"changed": len(changed), "importers": len(found), "importer_tests": 0}
    lines, finds, rfault = kept_io.rulings(top, inc)
    s_ruled, s_bad = ({}, []) if rfault else rust_rules.skipped_lines(lines, finds)
    record = posixpath.join(inc, "03-rulings.md")
    rgaps = [f"{PREFIX}{record}:{n}: a line Skipped is not in the form" for n in s_bad]
    if not found:
        rgaps += [f"{PREFIX}{record}:{s_ruled[p]}: the line Skipped names no host-skipped importer test file" for p in sorted(s_ruled)]
        return counts, rgaps
    file_argv, form, stream, gap = suite_file(top, inc)
    if gap:
        return counts, [gap] + rgaps
    runnable, gaps = alone(file_argv, found, files, tests)
    waived = set()
    if runnable:
        counts["importer_tests"], more, waived = run_importers(top, inc, ((file_argv, form, stream), runnable), files, tests, timeout, s_ruled)
        gaps += more
    rgaps += [f"{PREFIX}{record}:{s_ruled[p]}: the line Skipped names no host-skipped importer test file" for p in sorted(set(s_ruled) - waived)]
    return counts, gaps + rgaps


def base_names(top, base, path):
    """-> (the test names of the blob of path at the base, gap line or None): a blob that does not parse has none."""
    data, fault = kept_io.read_file(top, path, base)
    if fault == kept_io.TOO_BIG:
        return set(), f"{PREFIX}{path} at the increment base: {fault}"
    if fault:
        return set(), None
    parsed, p_fault = _parse_any(data, path)
    return (parsed[2] if not p_fault and parsed else set()), None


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


def _changed_any(top, base, folder):
    """-> [(status, path)] for .py and .rs files under folder differing from base plus untracked ones."""
    spec = f":(top,literal){folder}"
    diff = scan_check.git_bytes(top, ["diff", "-z", "--name-status", "--no-renames", "--no-relative", base, "--", spec]).split(b"\0")
    found = {kept_io.decode(n): ("A" if c[:1] == b"A" else "D" if c[:1] == b"D" else "M") for c, n in zip(diff[0::2], diff[1::2]) if n}
    for name in scan_check.git_bytes(top, ["ls-files", "-z", "--others", "--exclude-standard", "--full-name", "--", spec]).split(b"\0"):
        if name:
            p = kept_io.decode(name)
            found[p] = "M" if found.get(p) == "D" else "?"
    return sorted(((s, p) for p, s in found.items() if p.endswith((".py", ".rs"))), key=lambda e: e[1])


def judge(top, base, inc, rels, timeout):
    """-> (counts, gap lines): both folders listed, read, then the importers run and the kept tests compared."""
    src, tests = rels
    in_src, in_tests = _changed_any(top, base, src), _changed_any(top, base, tests)
    both = sorted(set(in_src) | set(in_tests), key=lambda e: (e[1], e[0]))
    facts, files, gaps, unparsed = sources(top, rels, {p for _, p in both})
    counts, more = importer_gaps(top, inc, both, facts, files, tests, timeout)
    kept_scope = sorted(set(in_tests) | {(s, p) for s, p in in_src if p.endswith(".rs")}, key=lambda e: (e[1], e[0]))
    removed, kept = kept_gaps(top, base, inc, kept_scope, facts)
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
