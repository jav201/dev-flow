#!/usr/bin/env python3
"""run_checks — run one stage's checks from a skill's checks.json; print one summary line.

Usage:
  python3 run_checks.py --skill <skill-dir> --stage <id> [--workdir DIR]
                        [--arg key=value ...] [--json OUT] [--timeout SECONDS]
  python3 run_checks.py --skill <skill-dir> --list

checks.json: {"skill": "<name>", "stages": {"<id>": {"title": "...",
  "checks": [{"id": "...", "proves": "...", "argv": ["{python}", "{skill}/x.py", "{target}"]}]}}}
Optional keys (without them: no record, no log, no chain):
  top level  "records": "<template>" the folder of the stage records; "log": "<template>" a file that
             gets one line per run; "log_args": ["<key>"] argument keys whose values end that line
  per stage  "unit": "<template>" what the stage runs on (filled: [A-Za-z0-9][A-Za-z0-9._-]*);
             "requires": ["<id>"] stages whose PASS record this stage needs (needs "records")
Shape errors (exit 2, nothing runs): records, log or unit not a string; log_args or requires not a list
of strings; log_args naming skill or python; a requires entry that is no stage id; requires without
records; defaults defining skill or python; with records, a stage id outside the unit grammar.

Each check runs as an argument list without a shell, with a timeout (a timeout is a failure, never a
pass). A stage with no check fails. A check may print a last line `COUNTS {"n": 12}`.
Placeholders (argv, records, log, unit): {skill}, {python}, "defaults", then --arg key=value; a key with
no value is exit 2 and nothing runs. --arg skill/python are reserved; an --arg with a control character
is refused (a newline would forge a log line): exit 2.
Summary: <skill> <stage>[ <unit>][ <title>] · checks N ran · P pass · F fail[ · counts]
  [ · no check in stage][ · after R1, R2 | · R1 has no PASS record] · PASS|FAIL
Before the checks each required stage R is read with stage_record.stage_fault: `PASS requires R — ...`
or `FAIL requires R — <path> <fault>` (not counted in `checks N ran`); a failure fails the stage.
Record `<records>/<stage>[-<unit>].json` after every run (a FAIL overwrites a PASS), paths relative to
--workdir; its form: stage_record.py. Log line, appended: `<time> · <summary>[ · <key> <value> ...]`.
--json OUT writes the run, after the record and the log line; a path that cannot be written is exit 2
(`cannot write <path>`), the record and the log line already on disk. A log_args value may not be blank
(empty or only whitespace) or hold `·`: exit 2. A checks.json is code: run only a skill you trust.
Exit: 0 every check passed · 1 a check failed or the stage is empty · 2 usage or shape error, or a
record or log that cannot be written.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stage_record  # noqa: E402
from stage_record import stage_fault  # noqa: E402,F401  (public: other scripts call run_checks.stage_fault)

UNIT = stage_record.UNIT
is_strs = stage_record.is_strs
RESERVED = ("skill", "python")


def fill(arg: str, values: dict) -> str:
    return re.sub(r"\{([a-z_]+)\}", lambda m: values[m.group(1)], arg)


def counts_of(output: str) -> dict:
    lines = [ln for ln in output.strip().splitlines() if ln.startswith("COUNTS ")]
    if not lines:
        return {}
    try:
        return {k: v for k, v in json.loads(lines[-1][7:]).items() if isinstance(v, int)}
    except ValueError:
        return {}


def shape_error(stages: dict) -> str:
    """A malformed checks.json is a usage error, never a pass or a crash."""
    for sid, st in stages.items():
        for c in (st.get("checks", []) if isinstance(st, dict) else [None]):
            argv = c.get("argv") if isinstance(c, dict) else None
            if not isinstance(c, dict) or not isinstance(c.get("id"), str):
                return f"stage {sid}: each check needs an id and a non-empty argv list of strings"
            if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
                return f"stage {sid}: each check needs an id and a non-empty argv list of strings"
    return ""


def top_error(spec: dict) -> str:
    for key in ("records", "log"):
        if key in spec and not isinstance(spec[key], str):
            return f"{key} must be a string"
    if "log_args" in spec:
        if not is_strs(spec["log_args"]):
            return "log_args must be a list of strings"
        if any(k in RESERVED for k in spec["log_args"]):
            return "log_args may not name skill or python (a path would land in the log)"
    defaults = spec.get("defaults", {})
    if not isinstance(defaults, dict):
        return "defaults must be an object"
    if any(k in defaults for k in RESERVED):
        return "defaults may not define skill or python (reserved)"
    return ""


def stage_error(sid: str, st: dict, stages: dict, has_records: bool) -> str:
    if "unit" in st and not isinstance(st["unit"], str):
        return f"stage {sid}: unit must be a string"
    if has_records and not UNIT.fullmatch(sid):
        return f"stage {sid}: with records, a stage id matches [A-Za-z0-9][A-Za-z0-9._-]*"
    req = st.get("requires", [])
    if not is_strs(req):
        return f"stage {sid}: requires must be a list of strings"
    if req and not has_records:
        return f"stage {sid}: requires needs records in checks.json"
    for r in req:
        if r not in stages:
            return f"stage {sid}: requires {r!r}, which is not a stage"
    return ""


def spec_error(spec: dict, stages: dict) -> str:
    problem = top_error(spec)
    for sid, st in stages.items():
        problem = problem or stage_error(sid, st, stages, "records" in spec)
    return problem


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
            "counts": counts_of(out), "tail": out[-4000:],
            "info": [ln for ln in out.splitlines() if ln.startswith("INFO ")]}


def parse(argv: list[str]) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--skill", required=True)
    ap.add_argument("--stage")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--workdir", default=".")
    ap.add_argument("--arg", action="append", default=[], help="placeholder value, key=value")
    ap.add_argument("--json", help="write the run as JSON to this path")
    ap.add_argument("--timeout", type=int, default=600)
    return ap.parse_args(argv)


def load_spec(skill: Path) -> tuple:
    try:
        digest = stage_record.skill_hash(skill)
        spec = json.loads((skill / "checks.json").read_bytes().decode("utf-8"))
        stages = spec["stages"]
        if isinstance(stages, dict):
            problem = shape_error(stages) or spec_error(spec, stages)
        else:
            problem = "stages is not an object"
    except (OSError, ValueError, KeyError, AttributeError, TypeError) as e:
        digest, spec, stages, problem = "", {}, {}, f"cannot read {skill / 'checks.json'}: {e}"
    return digest, spec, stages, problem


def arg_error(args: list[str]) -> str:
    for kv in args:
        key = kv.split("=", 1)[0]
        if "=" not in kv:
            return "--arg takes key=value"
        if key in RESERVED:
            return f"--arg {key} is reserved"
        if any(ord(c) < 32 or ord(c) == 127 for c in kv):
            return "--arg may not hold a control character"
    return ""


def unit_of(st: dict, values: dict) -> str:
    if "unit" not in st:
        return ""
    unit = fill(st["unit"], values)
    if not UNIT.fullmatch(unit):
        raise ValueError(f"unit {unit!r} does not match [A-Za-z0-9][A-Za-z0-9._-]*")
    return unit


def make_plan(spec: dict, stages: dict, stage: str, values: dict, workdir: Path) -> dict:
    """Fill every template before anything runs: a gap here is a usage error."""
    plan = {"unit": unit_of(stages[stage], values), "record_path": None, "log_path": None,
            "log_vals": [], "needs": []}
    for c in stages[stage].get("checks", []):
        for a in c["argv"]:
            fill(a, values)
    if "records" in spec:
        rdir = workdir / fill(spec["records"], values)
        plan["record_path"] = stage_record.record_path(rdir, stage, plan["unit"])
        for r in stages[stage].get("requires", []):
            plan["needs"].append((r, rdir, unit_of(stages[r], values)))
    if "log" in spec:
        plan["log_path"] = workdir / fill(spec["log"], values)
        plan["log_vals"] = [(k, values[k]) for k in spec.get("log_args", [])]
        for k, v in plan["log_vals"]:
            if not v.strip() or "·" in v:
                raise ValueError(f"log arg {k!r} may not be blank or hold the character ·")
    return plan


def check_requires(skill: Path, plan: dict) -> list:
    out = []
    for r, rdir, runit in plan["needs"]:
        fault = stage_fault(skill, r, runit, rdir)
        if fault:
            print(f"FAIL requires {r} — {stage_record.record_path(rdir, r, runit)} {fault}")
        else:
            print(f"PASS requires {r} — stage {r} left a PASS record")
        out.append((r, not fault))
    return out


def list_stages(stages: dict, listing: bool) -> int:
    for sid, st in stages.items():
        print(f"{sid}\t{st.get('title', '')}\t{len(st.get('checks', []))} check(s)")
    if any(st.get("checks") for st in stages.values()):
        return 0 if listing else 2
    print("run_checks: no stage has a check", file=sys.stderr)
    return 1


def show(r: dict) -> None:
    print(f"{'PASS' if r['passed'] else 'FAIL'} {r['id']} ({r['seconds']} s) — {r['proves']}")
    shown = "\n".join(r["info"]) if r["passed"] else r["tail"].strip()[-1200:]
    if shown:
        print("    " + shown.replace("\n", "\n    "))


def run_stage(a, skill: Path, loaded: tuple, values: dict, plan: dict) -> int:
    digest, spec, st = loaded
    workdir = Path(a.workdir)
    reqs = check_requires(skill, plan)
    results = [run_one(c, values, workdir, a.timeout) for c in st.get("checks", [])]
    for r in results:
        show(r)
    name = spec["skill"] if isinstance(spec.get("skill"), str) else skill.name
    line = stage_record.summary(name, a.stage, st.get("title", ""), results, plan["unit"], reqs)
    print(line)
    meta = {"skill": name, "stage": a.stage, "unit": plan["unit"], "title": st.get("title", ""),
            "summary": line, "requires": st.get("requires", [])}
    rec = stage_record.build_record(meta, results, digest, workdir)
    run = {"summary": line, "stage": a.stage, "results": results}
    problem = stage_record.write_outputs(plan, rec, a.json or "", run)
    if problem:
        print(f"run_checks: {problem}", file=sys.stderr)
        return 2
    return 0 if line.endswith("PASS") else 1


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = parse(sys.argv[1:] if argv is None else argv)
    skill = Path(a.skill).expanduser().resolve()
    digest, spec, stages, problem = load_spec(skill)
    problem = problem or arg_error(a.arg)
    if not problem and (a.list or not a.stage):
        return list_stages(stages, a.list)
    if not problem and a.stage not in stages:
        problem = f"no stage {a.stage!r}; stages: {', '.join(stages)}"
    values = {"skill": str(skill), "python": sys.executable}
    values.update({k: str(v) for k, v in spec.get("defaults", {}).items()})
    values.update(kv.split("=", 1) for kv in a.arg if "=" in kv)
    plan = {}
    try:
        if not problem:
            plan = make_plan(spec, stages, a.stage, values, Path(a.workdir))
    except KeyError as e:
        problem = f"placeholder {e} has no --arg value"
    except ValueError as e:
        problem = str(e)
    if problem:
        print(f"run_checks: {problem}", file=sys.stderr)
        return 2
    return run_stage(a, skill, (digest, spec, stages[a.stage]), values, plan)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
