#!/usr/bin/env python3
"""run_checks — run one stage's checks from a skill's checks.json; print one summary line.

Usage:
  python3 run_checks.py --skill <skill-dir> --stage <id> [--workdir DIR]
                        [--arg key=value ...] [--json OUT] [--timeout SECONDS]
  python3 run_checks.py --skill <skill-dir> --list

checks.json: {"skill": "<name>", "stages": {"<id>": {"title": "...",
  "checks": [{"id": "...", "proves": "...", "argv": ["{python}", "{skill}/x.py", "{target}"]}]}}}

Each check runs as an argument list without a shell (a pipe can hide a failure),
with a timeout (a timeout is a failure, never a pass). A stage with no check fails.
A check may print a last line `COUNTS {"stories": 12}`; the summary adds the counts.
Placeholders: {skill} (the skill folder), {python} (this interpreter), "defaults" in
checks.json, then --arg key=value.
A checks.json is code: run only a skill you trust.
Exit: 0 every check passed · 1 a check failed or the stage is empty · 2 usage/config error.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

TAIL = 4000


def fill(arg: str, values: dict) -> str:
    def sub(m):
        if m.group(1) not in values:
            raise KeyError(m.group(1))
        return values[m.group(1)]
    return re.sub(r"\{([a-z_]+)\}", sub, arg)


def counts_of(output: str) -> dict:
    for line in reversed(output.strip().splitlines()):
        if line.startswith("COUNTS "):
            try:
                return {k: v for k, v in json.loads(line[7:]).items() if isinstance(v, int)}
            except ValueError:
                return {}
    return {}


def shape_error(stages: dict) -> str:
    """A malformed checks.json is a usage error, never a pass or a crash."""
    for sid, st in stages.items():
        for c in (st.get("checks", []) if isinstance(st, dict) else [None]):
            argv = c.get("argv") if isinstance(c, dict) else None
            if not isinstance(c, dict) or not isinstance(c.get("id"), str) or not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
                return f"stage {sid}: each check needs an id and a non-empty argv list of strings"
    return ""


def run_one(check: dict, values: dict, workdir: Path, timeout: int) -> dict:
    argv = [fill(a, values) for a in check["argv"]]
    start = time.monotonic()
    try:
        p = subprocess.run(argv, cwd=workdir, capture_output=True, text=True,
                           timeout=timeout, stdin=subprocess.DEVNULL, check=False)
        code, out = p.returncode, (p.stdout + p.stderr)
    except subprocess.TimeoutExpired:
        code, out = None, f"timeout after {timeout} s"
    except OSError as e:
        code, out = None, f"could not start: {e}"
    return {"id": check["id"], "proves": check.get("proves", ""), "argv": argv,
            "exit": code, "passed": code == 0, "seconds": round(time.monotonic() - start, 1),
            "counts": counts_of(out), "tail": out[-TAIL:],
            "info": [ln for ln in out.splitlines() if ln.startswith("INFO ")]}


def summary(skill: str, stage: str, title: str, results: list[dict]) -> str:
    passed = sum(r["passed"] for r in results)
    totals: dict = {}
    for r in results:
        for k, v in r["counts"].items():
            totals[k] = totals.get(k, 0) + v
    counts = "".join(f" · {k} {v}" for k, v in totals.items())
    ok = results and passed == len(results)
    empty = " · no check in stage" if not results else ""
    name = f"{skill} {stage} {title}".strip()
    return (f"{name} · checks {len(results)} ran · {passed} pass · "
            f"{len(results) - passed} fail{counts}{empty} · {'PASS' if ok else 'FAIL'}")


def parse(argv: list[str]) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--skill", required=True)
    ap.add_argument("--stage")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--workdir", default=".")
    ap.add_argument("--arg", action="append", default=[], help="placeholder value, key=value")
    ap.add_argument("--json", help="write the stage record as JSON to this path")
    ap.add_argument("--timeout", type=int, default=600)
    return ap.parse_args(argv)


def main(argv: list[str]) -> int:
    a = parse(argv)
    skill = Path(a.skill).expanduser().resolve()
    try:
        spec = json.loads((skill / "checks.json").read_text(encoding="utf-8"))
        stages = spec["stages"]
        problem = shape_error(stages) if isinstance(stages, dict) else "stages is not an object"
    except (OSError, ValueError, KeyError, AttributeError) as e:
        problem = f"cannot read {skill / 'checks.json'}: {e}"
    if problem:
        print(f"run_checks: {problem}", file=sys.stderr)
        return 2
    if any("=" not in kv for kv in a.arg):
        print("run_checks: --arg takes key=value", file=sys.stderr)
        return 2
    if a.list or not a.stage:
        for sid, st in stages.items():
            print(f"{sid}\t{st.get('title', '')}\t{len(st.get('checks', []))} check(s)")
        if not any(st.get("checks") for st in stages.values()):
            print("run_checks: no stage has a check", file=sys.stderr)
            return 1
        return 0 if a.list else 2
    if a.stage not in stages:
        print(f"run_checks: no stage {a.stage!r}; stages: {', '.join(stages)}", file=sys.stderr)
        return 2
    values = {"skill": str(skill), "python": sys.executable}
    values.update({k: str(v) for k, v in spec.get("defaults", {}).items()})
    values.update(kv.split("=", 1) for kv in a.arg)
    st = stages[a.stage]
    try:
        results = [run_one(c, values, Path(a.workdir), a.timeout) for c in st.get("checks", [])]
    except KeyError as e:
        print(f"run_checks: placeholder {e} has no --arg value", file=sys.stderr)
        return 2
    for r in results:
        print(f"{'PASS' if r['passed'] else 'FAIL'} {r['id']} ({r['seconds']} s) — {r['proves']}")
        shown = "\n".join(r["info"]) if r["passed"] else r["tail"].strip()[-1200:]  # INFO: e.g. the cases a ruling covers
        if shown:
            print("    " + shown.replace("\n", "\n    "))
    line = summary(spec.get("skill", skill.name), a.stage, st.get("title", ""), results)
    if a.json:
        record = {"summary": line, "stage": a.stage, "results": results}
        Path(a.json).write_text(json.dumps(record, indent=1), encoding="utf-8")
    print(line)
    return 0 if line.endswith("PASS") else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
