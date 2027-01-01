"""cargo_suite.py: Cargo test output counter and failure detector for suite_check, guards_check and evidence_check.

Standard library only (no CLI). Parses multi-target `cargo test` summaries (`test result: ok|FAILED. <P> passed; <F> failed;
<I> ignored; <M> measured; <X> filtered out`), rejecting any FAILED summary, individual `test <name> ... FAILED` line, or
rustc/Cargo compile error line whatever the exit code.
"""
import re

COLOUR_RE = re.compile(r"\x1b\[[0-9;]*m")
RESULT_RE = re.compile(
    r"^test result: (ok|FAILED)\. ([0-9]+) passed; ([0-9]+) failed; "
    r"([0-9]+) ignored; ([0-9]+) measured; ([0-9]+) filtered out\b"
)
CASE_FAIL_RE = re.compile(r"^test \S+ \.\.\. FAILED$")
COMPILE_ERR_RE = re.compile(r"^error\[E[0-9]{4}\]: |^error: (?:could not compile|test failed|aborting due to)\b")
FAILED_MSG = "cargo's test output reports a failed run or compile error: a failed run is no pass whatever the exit code"
MISSING_MSG = "no line `test result: ok. <n> passed; ...`"


def _num(digits):
    """-> int(digits) when at most 18 digits, else None."""
    return int(digits) if len(digits) <= 18 else None


def cargo_failed_run(clean_line):
    """-> True when a stripped, ANSI/BOM-free line is a Cargo test failure or compile error."""
    line = COLOUR_RE.sub("", clean_line).replace("\ufeff", "").strip()
    if COMPILE_ERR_RE.match(line) or CASE_FAIL_RE.match(line):
        return True
    m = RESULT_RE.match(line)
    return bool(m and (m.group(1) == "FAILED" or m.group(3).strip("0") != ""))


def count_cargo(output):
    """-> (tests, skipped, expected, fault) across all `test result:` targets in a Cargo test stream."""
    passed, skipped, found, bad = 0, 0, 0, False
    for raw in COLOUR_RE.sub("", output).splitlines():
        line = raw.replace("\ufeff", "").strip()
        if COMPILE_ERR_RE.match(line) or CASE_FAIL_RE.match(line):
            bad = True
            continue
        m = RESULT_RE.match(line)
        if not m:
            continue
        found += 1
        p_val, f_str, i_val = _num(m.group(2)), m.group(3), _num(m.group(4))
        if m.group(1) == "FAILED" or f_str.strip("0") != "":
            bad = True
            continue
        if p_val is None or i_val is None:
            return 0, 0, 0, MISSING_MSG
        passed += p_val
        skipped += i_val
    if bad:
        return 0, 0, 0, FAILED_MSG
    if not found:
        return 0, 0, 0, MISSING_MSG
    return passed, skipped, 0, ""
