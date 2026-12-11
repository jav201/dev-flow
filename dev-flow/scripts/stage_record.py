"""stage_record — the stage record that run_checks.py writes, and how it is read back.

Not a command: run_checks.py imports it. A record is the proof that one stage ran, on one unit,
against one checks.json and one set of scripts. It is written by the runner after EVERY run of the
stage, PASS or FAIL: the record first, then the log line, then `--json` (write_outputs).

File: `<records>/<stage>.json`, or `<records>/<stage>-<unit>.json` when the stage has a unit.
UTF-8, json.dumps(record, indent=1) plus a newline. Exactly these keys (RECORD_KEYS), nothing else:
  form           1
  skill          checks.json "skill" (or the skill folder's name)
  stage          the stage id
  unit           the filled unit, "" when the stage has none
  title          the stage title, "" when none
  result         "PASS" or "FAIL" (as the summary line ends)
  summary        the summary line
  commit         `git rev-parse HEAD` in the work folder: 40 hex characters, or "" when that fails
  time           UTC, YYYY-MM-DDTHH:MM:SSZ
  checks_sha256  skill_hash(skill_dir): sha256 over checks.json, then every regular file under
                 scripts/ (recursive; left out: folders whose name starts with `.` or is `__pycache__`, files whose
                 name starts with `.` or ends with `~` or `.pyc`), each by its
                 POSIX relative path in order: path, NUL, bytes with CRLF turned into LF, NUL
  requires       the stage's requires list ([] when none)
  results        one object per check, in order: {"id": str, "exit": int or null, "passed": bool,
                 "counts": {str: int}}
  seal           sha256 hex of json.dumps(<the record without "seal">, sort_keys=True,
                 separators=(",", ":"))
No argv, output tail or argument value is stored: the record is committed, a path there would leak.
The seal refuses a typed or edited record; it does not stop someone who computes it on purpose.

summary(...) builds the summary line the record keeps (the format is in run_checks.py).

stage_fault(skill_dir, stage, unit, records_dir) returns "" when the record is a sealed PASS record of
that stage and unit for the checks.json of skill_dir as it is now; otherwise ONE reason, in words.
Deny by default; the reasons come in this order and the function never raises on a bad file:
  1 the file is missing or cannot be read
  2 it is not UTF-8 JSON
  3 it is not an object with exactly the record keys
  4 a key has another type than above (bool is not an int; every results item has exactly its keys)
  5 checks.json, its stage or a script cannot be read
  6 form is not 1
  7 skill, stage or unit differ from the asked ones
  8 checks_sha256 differs from skill_hash now (other checks or scripts)
  9 the seal does not match the content
  10 result is not PASS
  11 the ids in results are not exactly the stage's check ids, in order
  12 a result has passed false or exit not 0
"""
import collections
import datetime
import hashlib
import json
import re
import subprocess
from pathlib import Path

UNIT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
RECORD_KEYS = (
    "form", "skill", "stage", "unit", "title", "result", "summary", "commit",
    "time", "checks_sha256", "requires", "results", "seal",
)
RESULT_KEYS = {"id", "exit", "passed", "counts"}


def record_path(records_dir, stage: str, unit: str) -> Path:
    name = f"{stage}-{unit}.json" if unit else f"{stage}.json"
    return Path(records_dir) / name


def hashed(rel: Path) -> bool:
    """rel is relative to scripts/: False for a dot or __pycache__ folder, a dot, `~` or `.pyc` file."""
    if any(d.startswith(".") or d == "__pycache__" for d in rel.parts[:-1]):
        return False
    name = rel.name
    return not (name.startswith(".") or name.endswith(("~", ".pyc")))


def skill_hash(skill_dir) -> str:
    """sha256 of checks.json and the files under scripts/ (recursive), by path and bytes (CRLF as LF).

    Left out under scripts/: every folder whose name starts with `.` or is `__pycache__`, and every file whose
    name starts with `.` or ends with `~` or `.pyc` (editor swap and backup files, tool caches, bytecode).
    Everything else counts, so a new or edited script changes the hash. OSError when a file is unreadable.
    """
    root = Path(skill_dir)
    scripts = root / "scripts"
    files = sorted(
        (p for p in scripts.rglob("*") if p.is_file() and hashed(p.relative_to(scripts))),
        key=lambda p: p.relative_to(root).as_posix(),
    ) if scripts.is_dir() else []
    h = hashlib.sha256()
    for p in [root / "checks.json"] + files:
        h.update(p.relative_to(root).as_posix().encode("utf-8") + b"\0")
        h.update(p.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return h.hexdigest()


def seal_of(rec: dict) -> str:
    body = {k: v for k, v in rec.items() if k != "seal"}
    text = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def head_commit(workdir: Path) -> str:
    try:
        p = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=workdir, capture_output=True, text=True,
            timeout=30, stdin=subprocess.DEVNULL, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    out = p.stdout.strip()
    return out if p.returncode == 0 and re.fullmatch(r"[0-9a-f]{40}", out) else ""


def summary(skill: str, stage: str, title: str, results: list[dict],
            unit: str = "", reqs: list | None = None) -> str:
    passed = sum(r["passed"] for r in results)
    totals: collections.Counter = collections.Counter()
    for r in results:
        totals.update(r["counts"])
    counts = "".join(f" · {k} {v}" for k, v in totals.items())
    missing = [r for r, ok in reqs or [] if not ok]
    ok = results and passed == len(results) and not missing
    empty = "" if results else " · no check in stage"
    after = ""
    if missing:
        after = " · " + ", ".join(f"{r} has no PASS record" for r in missing)
    elif reqs:
        after = " · after " + ", ".join(r for r, _ in reqs)
    name = " ".join(p for p in (skill, stage, unit, title) if p)
    return (f"{name} · checks {len(results)} ran · {passed} pass · "
            f"{len(results) - passed} fail{counts}{empty}{after} · {'PASS' if ok else 'FAIL'}")


def build_record(meta: dict, results: list[dict], digest: str, workdir: Path) -> dict:
    """meta: skill, stage, unit, title, summary, requires. results: the runner's check results."""
    now = datetime.datetime.now(datetime.timezone.utc)
    rec = {
        "form": 1,
        "skill": meta["skill"],
        "stage": meta["stage"],
        "unit": meta["unit"],
        "title": meta["title"],
        "result": "PASS" if meta["summary"].endswith("PASS") else "FAIL",
        "summary": meta["summary"],
        "commit": head_commit(workdir),
        "time": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "checks_sha256": digest,
        "requires": meta["requires"],
        "results": [{k: r[k] for k in ("id", "exit", "passed", "counts")} for r in results],
    }
    rec["seal"] = seal_of(rec)
    return rec


def write_outputs(plan: dict, rec: dict, json_out: str = "", run: dict | None = None) -> str:
    """Write the record, the log line, then the --json run; return a problem text, or "" when all are on disk."""
    tail = "".join(f" · {k} {v}" for k, v in plan["log_vals"])
    jobs = ((plan["record_path"], "w", json.dumps(rec, indent=1) + "\n"),
            (plan["log_path"], "a", f"{rec['time']} · {rec['summary']}{tail}\n"),
            (Path(json_out) if json_out else None, "w", json.dumps(run, indent=1)))
    for path, mode, text in jobs:
        if not path:
            continue
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open(mode, encoding="utf-8") as f:
                f.write(text)
        except OSError as e:
            return f"cannot write {path}: {e.strerror or e}"
    return ""


def is_strs(v) -> bool:
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def result_ok(r) -> bool:
    if not isinstance(r, dict) or set(r) != RESULT_KEYS:
        return False
    if not isinstance(r["id"], str) or not isinstance(r["passed"], bool):
        return False
    if type(r["exit"]) not in (int, type(None)):
        return False
    counts = r["counts"]
    if not isinstance(counts, dict):
        return False
    return all(isinstance(k, str) and type(v) is int for k, v in counts.items())


def kind_ok(key: str, value) -> bool:
    if key == "form":
        return type(value) is int
    if key == "requires":
        return is_strs(value)
    if key == "results":
        return isinstance(value, list) and all(result_ok(r) for r in value)
    return isinstance(value, str)


def read_record(path: Path):
    """The record object, or a fault text (reasons 1 to 4)."""
    try:
        rec = json.loads(path.read_bytes().decode("utf-8"))
    except OSError:
        return "is missing or cannot be read: run the stage"
    except (ValueError, RecursionError):
        return "is not UTF-8 JSON"
    if not isinstance(rec, dict) or set(rec) != set(RECORD_KEYS):
        return "is not an object with exactly the record keys"
    for key in RECORD_KEYS:
        if not kind_ok(key, rec[key]):
            return f"has a value of the wrong type for {key!r}"
    return rec


def identity_fault(rec: dict, name: str, stage: str, unit: str) -> str:
    if rec["form"] != 1:
        return f"has form {rec['form']}, not 1"
    for key, want in (("skill", name), ("stage", stage), ("unit", unit)):
        if rec[key] != want:
            return f"is a record of {key} {rec[key]!r}, not {want!r}"
    return ""


def content_fault(rec: dict, digest: str, ids: list) -> str:
    if rec["checks_sha256"] != digest:
        return "was made with other checks or scripts: run the stage again"
    if rec["seal"] != seal_of(rec):
        return "its seal does not match its content: a record is written by the runner, never by hand"
    if rec["result"] != "PASS":
        return f"has result {rec['result']!r}, not PASS"
    if [r["id"] for r in rec["results"]] != ids:
        return "does not list exactly the checks of the stage, in order"
    bad = [r["id"] for r in rec["results"] if not r["passed"] or r["exit"] != 0]
    if bad:
        return f"has a check that did not pass: {', '.join(bad)}"
    return ""


def stage_fault(skill_dir, stage: str, unit: str, records_dir) -> str:
    rec = read_record(record_path(records_dir, stage, unit))
    if isinstance(rec, str):
        return rec
    try:
        raw = (Path(skill_dir) / "checks.json").read_bytes()
        digest = skill_hash(skill_dir)
        spec = json.loads(raw.decode("utf-8"))
        ids = [c["id"] for c in spec["stages"][stage]["checks"]]
    except (OSError, ValueError, KeyError, TypeError):
        return "cannot be checked: checks.json, its stage or a script cannot be read"
    name = spec.get("skill")
    if not isinstance(name, str):
        name = Path(skill_dir).resolve().name
    return identity_fault(rec, name, stage, unit) or content_fault(rec, digest, ids)
