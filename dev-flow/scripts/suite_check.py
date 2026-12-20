"""suite_check.py: runs the increment's test suite and checks it ran tests (E4-4, E4-6, END; failure F12; review R-4).

  suite_check.py <batch>/<inc> [--timeout SECONDS]        (default 540)
  suite_check.py --batch <batch> [--timeout SECONDS]

Reads `<batch>/<inc>/suite.json`: a JSON object with exactly the keys `argv`, a list of one or more non-empty strings with no control
character, `form`, one of the strings `unittest`, `pytest`, `line`, and `stream`, `stdout` or `stderr`: the stream the count is read from. The pairs are
closed: unittest+stdout, unittest+stderr, pytest+stdout, line+stdout, line+stderr. The key `file_argv` may also be there (the tests check
runs it, this check never does): its form is checked, the command that runs one test file. A key written twice anywhere in the file, a
missing or third key, or any other value is a gap and the command is not run. The argv runs from the current
folder, no shell, stdin closed. A gap when: the command cannot start; it times out (a timeout is never a pass); it exits non-zero
(its last 15 lines follow, each prefixed by four spaces); or the ONE form the file declares shows no count of n >= 1 tests run.
The count is read from the declared form and the declared stream only: the argv is never read to choose them, nothing in the output
changes which, and the other stream is never read for the count (it still shows in the 15 last lines of a non-zero exit).
  unittest: the LAST `Ran <n> test(s) in` line of the declared stream; the first non-empty line after it must be a status line (`OK`,
    `OK (...)`; `FAILED (...)` is a gap whatever the exit code) and gives `skipped=<k>` and `expected failures=<e>`; tests = n minus both. No `Ran` line, or another
    line after it, is a gap; status lines further down are not read.
  pytest: the last non-empty line of stdout (the declared stream), colour codes removed, must be pytest's summary line (optional `=` bar, items
    `<n> <word>` or `<n> <word> <word>` joined by `, `, ` in <s>s`, optional ` (h:mm:ss)`, optional bar); tests = the `passed` item, skipped = the
    `skipped` item, expected = the `xfailed` item (exactly those words), no subtraction. An item whose last word is `failed`, `error` or `errors` is a gap whatever the exit code. Any other last line is a gap.
  line: the lines exactly `TESTS <n>` of the declared stream; exactly one gives tests = n; none or more than one is a gap (a runner with
    another output is wrapped to print one line `TESTS <n>`, n = the tests that passed, and declared `line`).
A count of 0 after that is a gap, `no test passed: every test was skipped or expected to fail` when some were skipped or expected.

--batch <batch>: the suite of every increment of the plan (plan_check.increments) runs; a listed increment with no suite.json is a
gap; a plan that cannot be read is a gap; the same (argv, form, stream) runs once; one argv declared with two different (form, stream)
pairs is a gap at each path that declares it, and that argv does not run. COUNTS sum over the distinct commands. The argument
<batch>/<inc> and --batch together are a usage error.

Output: one line per gap `SUITE  <where>: <message>`, then `COUNTS {"tests": n, "skipped": k, "expected": e}` (`tests` is the count
the form gives), then `suite_check: <n> test(s), <g> gap(s) · PASS|FAIL`. Exit 0: no gap. 1: gaps. 2: usage error.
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
EXACT_RE = re.compile(r"^TESTS ([0-9]+)$", re.M)
STATUS_RE = re.compile(r"(?:OK|FAILED)(?: \(([^)\n]*)\))?")
FORMS = ("unittest", "pytest", "line")
PAIRS = {("unittest", "stdout"), ("unittest", "stderr"), ("pytest", "stdout"), ("line", "stdout"), ("line", "stderr")}
KEYS = {"argv", "form", "stream"}
CONTROL_RE = re.compile("[\\x00-\\x1f\\x7f]")
PLACEHOLDERS = ("{file}", "{path}")
FILE_ARGV_FAULT = '"file_argv" must be a list of non-empty strings with no control character and one placeholder, {file} or {path}, written once'
SKIPPED_RE = re.compile(r"\bskipped=([0-9]+)")
EXPECTED_RE = re.compile(r"\bexpected failures=([0-9]+)")
COLOUR_RE = re.compile(r"\x1b\[[0-9;]*m")
ITEM = r"[0-9]+ [A-Za-z]+(?: [A-Za-z]+)?"
FAILED_WORDS = ("failed", "error", "errors")
ITEM_RE = re.compile(r"([0-9]+) ([A-Za-z]+(?: [A-Za-z]+)?)")
END_RE = re.compile(r" in [0-9]+(?:\.[0-9]+)?s(?![A-Za-z0-9])")
BACK_ITEM = r"[A-Za-z]+(?: [A-Za-z]+)? [0-9]+"
BACK_RE = re.compile(rf"{BACK_ITEM}(?: ,{BACK_ITEM})*(?![A-Za-z0-9])")
SUMMARY_RE = re.compile(rf"^(?:=+ )?({ITEM}(?:, {ITEM})*) in [0-9]+(?:\.[0-9]+)?s(?: \([0-9]+:[0-9]{{2}}:[0-9]{{2}}\))?(?: =+)?$")
NOTHING = "no test passed: every test was skipped or expected to fail"
WRAPPER = ("the declared form is `line`, so the command must print one line `TESTS <n>`, n = the tests that passed; "
           "a command that runs unittest or pytest declares that form instead")


class TwiceError(ValueError):
    """A key written twice in one JSON object."""


def no_twice(pairs):
    """-> the dict of pairs; TwiceError for the first key in written order that is written twice (one count of the keys: linear)."""
    counts = {}
    for k, _ in pairs:
        counts[k] = counts.get(k, 0) + 1
    for k, n in counts.items():
        if n > 1:
            raise TwiceError(k)
    return dict(pairs)


def _args_fault(items):
    """-> True when items is not a list of one or more non-empty strings with no control character."""
    return (not isinstance(items, list) or not items or
            not all(isinstance(x, str) and x and not CONTROL_RE.search(x) for x in items))


def _file_argv_fault(items):
    """-> True when file_argv is out of form: a list of non-empty strings, no control character, one placeholder written once."""
    return _args_fault(items) or sum(x.count(p) for x in items for p in PLACEHOLDERS) != 1


def load_suite(data):
    """-> ((argv, form, stream, file_argv or None) or None, gap message) for the bytes of a suite.json."""
    try:
        parsed = json.loads(data.decode("utf-8"), object_pairs_hook=no_twice)
    except TwiceError as e:
        return None, f'writes the key "{e}" twice'
    except RecursionError:
        return None, "is nested too deep to be read"
    except ValueError:
        return None, "is not UTF-8 JSON"
    if not isinstance(parsed, dict) or set(parsed) not in (KEYS, KEYS | {"file_argv"}):
        return None, 'must be a JSON object with exactly the keys "argv", "form" and "stream", and the key "file_argv" if any'
    argv, form, stream = parsed["argv"], parsed["form"], parsed["stream"]
    if _args_fault(argv):
        return None, '"argv" must be a list of one or more non-empty strings with no control character'
    if not isinstance(form, str) or form not in FORMS:
        return None, '"form" must be one of the strings "unittest", "pytest", "line"'
    if not isinstance(stream, str) or (form, stream) not in PAIRS:
        return None, '"stream" must be "stdout" or "stderr" ("stdout" for the pytest form)'
    file_argv = parsed.get("file_argv")
    if "file_argv" in parsed and _file_argv_fault(file_argv):
        return None, FILE_ARGV_FAULT
    return (argv, form, stream, file_argv), ""


def read_suite(path):
    """-> ((argv, form, stream) or None, gap message); a file_argv out of form is refused here too and never run."""
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as e:
        return None, f"cannot be read: {e.strerror}"
    suite, message = load_suite(data)
    return (suite[:3] if suite else None), message


def number(digits, cap=None):
    """-> int(digits) for at most 18 digits, else cap: int() refuses a string of more than 4300 digits, and no count passes 18."""
    return int(digits) if len(digits) <= 18 else cap


def count_unittest(output):
    """-> (tests, skipped, expected, fault): the last run of the declared stream, minus its skipped and expected failures."""
    runs = list(UNITTEST_RE.finditer(output))
    ran = number(runs[-1].group(1)) if runs else None
    if ran is None:
        return 0, 0, 0, "no line `Ran <n> tests in`"
    after = [x.rstrip() for x in output[runs[-1].end():].splitlines()[1:] if x.strip()]
    found = STATUS_RE.fullmatch(after[0]) if after else None
    if not found:
        return 0, 0, 0, "the line after `Ran <n> tests in` is not unittest's status line (`OK`, `OK (...)` or `FAILED (...)`)"
    if after[0].startswith("FAILED"):
        return 0, 0, 0, "unittest's status line is `FAILED`: a failed run is no pass whatever the exit code"
    note = found.group(1) or ""
    skipped = min(sum(number(m.group(1), ran) for m in SKIPPED_RE.finditer(note)), ran)
    expected = min(sum(number(m.group(1), ran) for m in EXPECTED_RE.finditer(note)), ran - skipped)
    return max(ran - skipped - expected, 0), skipped, expected, ""


def pytest_items(text):
    """-> (items, failed): the items of text as {words joined by one space: summed count}, None when a count has more than 18 digits;
    failed is True when an item whose last word is failed, error or errors has a digit other than 0 (read on the digit string)."""
    items, failed, long = {}, False, False
    for n, words in ITEM_RE.findall(text):
        failed = failed or (words.rsplit(" ", 1)[-1] in FAILED_WORDS and n.strip("0") != "")
        long = long or len(n) > 18
        items[words] = items.get(words, 0) + number(n, 0)
    return (None if long else items), failed


def tail_failed(line):
    """-> True when line holds a summary tail (items joined by `, `, then ` in <s>s`) with a failed item. The ends ` in <s>s` are found
    first and the items matched backward from each on the reversed line, so no character is read more than a bounded number of times."""
    back = line[::-1]
    for end in END_RE.finditer(line):
        found = BACK_RE.match(back, len(line) - end.start())
        if found and pytest_items(line[end.start() - (found.end() - found.pos):end.start()])[1]:
            return True
    return False


def failed_run(line):
    """-> True when line is a failed-run line: normalised (colour codes and every U+FEFF removed, white space at both ends
    trimmed) it is unittest's status line starting with FAILED, or it holds a summary tail with a failed item."""
    line = COLOUR_RE.sub("", line).replace("\ufeff", "").strip()
    if line.startswith("FAILED") and STATUS_RE.fullmatch(line):
        return True
    return tail_failed(line)


def count_pytest(stdout):
    """-> (tests, skipped, expected, fault): the items of pytest's summary line, which must be the last line of stdout."""
    lines = [x.rstrip() for x in COLOUR_RE.sub("", stdout).splitlines() if x.strip()]
    found = SUMMARY_RE.match(lines[-1]) if lines else None
    if not found:
        return 0, 0, 0, "the last line of stdout is not pytest's summary line"
    items, bad = pytest_items(found.group(1))
    if items is None:
        return 0, 0, 0, "the last line of stdout is not pytest's summary line"
    if bad:
        bad = sum(n for words, n in items.items() if words.rsplit(" ", 1)[-1] in FAILED_WORDS)
        return 0, 0, 0, f"pytest's summary line reports {bad} failed or error item(s): a failed run is no pass whatever the exit code"
    return items.get("passed", 0), items.get("skipped", 0), items.get("xfailed", 0), ""


def count_line(output):
    """-> (tests, skipped, expected, fault): the one line exactly `TESTS <n>` of the declared stream."""
    found = EXACT_RE.findall(output)
    if len(found) == 1:
        return number(found[0], 0), 0, 0, ""
    if found:
        return 0, 0, 0, f"`TESTS <n>` is printed {len(found)} times and must be printed once"
    return 0, 0, 0, WRAPPER


COUNTERS = {"unittest": count_unittest, "pytest": count_pytest, "line": count_line}


def run_suite(argv, form, stream, timeout, cwd=None):
    """-> (tests, skipped, expected failures, gap messages); cwd is the working folder (the current folder when None)."""
    try:
        run = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace",
                             stdin=subprocess.DEVNULL, timeout=timeout, cwd=cwd)
    except subprocess.TimeoutExpired:
        return 0, 0, 0, [f"the suite timed out after {timeout} s"]
    except OSError as e:
        return 0, 0, 0, [f"the suite cannot start: {e.strerror}"]
    tests, skipped, expected, fault = COUNTERS[form](run.stderr if stream == "stderr" else run.stdout)
    gaps = []
    if run.returncode:
        gaps.append(f"the suite exited {run.returncode}")
        gaps += ["    " + x for x in (run.stdout + run.stderr).splitlines()[-15:]]
    if fault:
        shown = f"the suite run failed: {fault}" if "a failed run is no pass" in fault else f"the suite output shows no count of tests run in the {form} form: {fault}"
        gaps.append(shown)
    elif tests < 1 and (skipped or expected):
        gaps.append(NOTHING)
    elif tests < 1:
        gaps.append(f"the suite output shows no count of tests run in the {form} form, or the count is 0")
    return tests, skipped, expected, gaps


def folder_suites(folders):
    """-> (the (path, argv, form, stream) of each distinct command in first-seen order, gaps as (where, message))."""
    read, gaps, decls = [], [], {}
    for folder in folders:
        path = os.path.join(folder, "suite.json").replace("\\", "/")
        suite, fault = read_suite(path)
        if suite is None:
            gaps.append((path, fault))
            continue
        read.append((path, *suite))
        decls.setdefault(tuple(suite[0]), {}).setdefault(suite[1:], path)
    seen, runs = set(), []
    for path, argv, form, stream in read:
        pairs = decls[tuple(argv)]
        if len(pairs) > 1:
            other = next(p for k, p in pairs.items() if k != (form, stream))
            gaps.append((path, f"declares a command that {other} declares with another form or stream: one command has one declaration"))
        elif (tuple(argv), form, stream) not in seen:
            seen.add((tuple(argv), form, stream))
            runs.append((path, argv, form, stream))
    return runs, gaps


def batch_folders(batch):
    """-> (the folder of each increment of the plan, gaps as (where, message))."""
    rows, faults = plan_check.increments(batch)
    return [os.path.join(batch, r["name"]) for r in rows], [(batch, f) for f in faults]


def check(folders, timeout):
    """-> (tests, skipped, expected, gaps as (where, message))."""
    runs, gaps = folder_suites(folders)
    total = [0, 0, 0]
    for path, cmd, form, stream in runs:
        *counts, more = run_suite(cmd, form, stream, timeout)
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
