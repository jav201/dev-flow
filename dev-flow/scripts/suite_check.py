"""suite_check.py: runs the increment's test suite and checks it ran tests (E4-4, E4-6, END; failure F12).

  suite_check.py <batch>/<inc> [--timeout SECONDS]        (default 540)
  suite_check.py --batch <batch> [--timeout SECONDS]

Reads `<batch>/<inc>/suite.json`: a JSON object with exactly the key `argv`, a list of one or more non-empty strings; anything
else is a gap. The argv runs from the current folder, no shell, stdin closed. A gap when: the command cannot start; it times out
(a timeout is never a pass); it exits non-zero (its last 15 lines follow, each prefixed by four spaces); or its output shows no
count of tests run in one of the closed forms, `Ran <n> test(s) in` (unittest), `<n> passed` (pytest), or a line exactly
`TESTS <n>`, with n >= 1. For the unittest form the count comes from the LAST run of the output: its last `Ran <n>` line and the last
status line after it (`OK`, `OK (...)`, `FAILED (...)`); tests = n minus the `skipped=<k>` and the `expected failures=<e>` of that
status line. A count of 0 after that is the gap `no test passed: every test was skipped or expected to fail`.

--batch <batch>: the suite of every increment of the plan (plan_check.increments) runs; a listed increment with no suite.json is a
gap; a plan that cannot be read is a gap; the same argv runs once. COUNTS sum over the distinct commands. The argument <batch>/<inc>
and --batch together are a usage error.

Output: one line per gap `SUITE  <where>: <message>`, then `COUNTS {"tests": n, "skipped": k, "expected": e}` (`tests` is the count
after the subtraction), then `suite_check: <n> test(s), <g> gap(s) · PASS|FAIL`. Exit 0: no gap. 1: gaps. 2: usage error.
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan_check  # noqa: E402

UNITTEST_RE = re.compile(r"^Ran ([0-9]+) tests? in ", re.M)
PYTEST_RE = re.compile(r"\b([0-9]+) passed\b")
EXACT_RE = re.compile(r"^TESTS ([0-9]+)$", re.M)
FORMS = (PYTEST_RE, EXACT_RE)
STATUS_RE = re.compile(r"^(?:OK|FAILED)(?: \(([^)\n]*)\))?$", re.M)
SKIPPED_RE = re.compile(r"\bskipped=([0-9]+)")
EXPECTED_RE = re.compile(r"\bexpected failures=([0-9]+)")
NOTHING = "no test passed: every test was skipped or expected to fail"


def read_argv(path):
    """-> (argv or None, gap message)."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except OSError as e:
        return None, f"cannot be read: {e.strerror}"
    except ValueError:
        return None, "is not UTF-8 JSON"
    if not isinstance(data, dict) or list(data) != ["argv"]:
        return None, 'must be a JSON object with exactly the key "argv"'
    argv = data["argv"]
    if not isinstance(argv, list) or not argv or not all(isinstance(x, str) and x for x in argv):
        return None, '"argv" must be a list of one or more non-empty strings'
    return argv, ""


def count_tests(output):
    """-> (tests, skipped, expected failures): the count of a closed form (unittest's: the last run, minus skipped and expected), or 0."""
    runs = list(UNITTEST_RE.finditer(output))
    ran = skipped = expected = 0
    if runs:
        ran = int(runs[-1].group(1))
        status = [m for m in STATUS_RE.finditer(output) if m.start() > runs[-1].start()]
        note = (status[-1].group(1) or "") if status else ""
        skipped = sum(int(m.group(1)) for m in SKIPPED_RE.finditer(note))
        expected = sum(int(m.group(1)) for m in EXPECTED_RE.finditer(note))
    other = max((int(m.group(1)) for form in FORMS for m in form.finditer(output)), default=0)
    return max(max(ran - skipped - expected, 0), other), min(skipped, ran), min(expected, ran - min(skipped, ran))


def run_suite(argv, timeout):
    """-> (tests, skipped, expected failures, gap messages)."""
    try:
        run = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace",
                             stdin=subprocess.DEVNULL, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 0, 0, 0, [f"the suite timed out after {timeout} s"]
    except OSError as e:
        return 0, 0, 0, [f"the suite cannot start: {e.strerror}"]
    output = run.stdout + run.stderr
    tests, skipped, expected = count_tests(output)
    gaps = []
    if run.returncode:
        gaps.append(f"the suite exited {run.returncode}")
        gaps += ["    " + x for x in output.splitlines()[-15:]]
    if tests < 1 and (skipped or expected):
        gaps.append(NOTHING)
    elif tests < 1:
        gaps.append("the suite output shows no count of tests run (Ran <n> tests in, <n> passed, or TESTS <n>), or the count is 0")
    return tests, skipped, expected, gaps


def folder_suites(folders):
    """-> (the (folder, path, argv) of each distinct command in first-seen order, gaps as (where, message))."""
    seen, runs, gaps = set(), [], []
    for folder in folders:
        path = os.path.join(folder, "suite.json").replace("\\", "/")
        cmd, fault = read_argv(path)
        if cmd is None:
            gaps.append((path, fault))
        elif tuple(cmd) not in seen:
            seen.add(tuple(cmd))
            runs.append((path, cmd))
    return runs, gaps


def batch_folders(batch):
    """-> (the folder of each increment of the plan, gaps as (where, message))."""
    rows, faults = plan_check.increments(batch)
    return [os.path.join(batch, r["name"]) for r in rows], [(batch, f) for f in faults]


def check(folders, timeout):
    """-> (tests, skipped, expected, gaps as (where, message))."""
    runs, gaps = folder_suites(folders)
    total = [0, 0, 0]
    for path, cmd in runs:
        *counts, more = run_suite(cmd, timeout)
        total = [a + b for a, b in zip(total, counts)]
        gaps += [(path, m) for m in more]
    return (*total, gaps)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="suite_check.py")
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--batch")
    ap.add_argument("--timeout", type=int, default=540)
    a = ap.parse_args(argv)
    if a.timeout < 1 or (a.folder is None) == (a.batch is None):
        print("suite_check: give <batch>/<inc> or --batch <batch> (not both), and --timeout of at least 1", file=sys.stderr)
        return 2
    folders, gaps = ([a.folder], []) if a.batch is None else batch_folders(a.batch)
    tests, skipped, expected, more = check(folders, a.timeout)
    gaps += more
    if a.batch is not None and not folders and not gaps:
        gaps.append((a.batch, "the plan lists no increment"))
    for where, gap in gaps:
        print(gap if gap.startswith("    ") else f"SUITE  {where}: {gap}")
    print("COUNTS " + json.dumps({"tests": tests, "skipped": skipped, "expected": expected}))
    print(f"suite_check: {tests} test(s), {sum(not g.startswith('    ') for _, g in gaps)} gap(s) · "
          + ("FAIL" if gaps else "PASS"))
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
