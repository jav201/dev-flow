"""eval_canon_state.py: builds the starting state for evals/fold-to-canon (gauge kit batch v2).

  python3 -B tests/eval_canon_state.py build <folder> [--skill <path>]
"""
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import standin_codewire  # noqa: E402
import toy  # noqa: E402

SKILL_DEFAULT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BATCH, INC = ".dev-flow/v2", "inc-1"


def _req_block(rid, title, story, stmt, control):
    return (
        f"### {rid} {title}\n\n"
        f"- **Story:** {story}\n"
        f"- **Statement:** {stmt}\n"
        f"- **Pass threshold:** >= 1\n"
        f"- **Negative control:** {control}\n\n"
    )


def _build_existing_canon():
    parts = [
        "# Gauge Kit — Canonical Requirements\n\n"
        "## User stories\n\n"
        "**US-1.** As an operator, I want gauge logs exported cleanly, so that audits pass.\n\n"
        "**US-2.** As an operator, I want the dial to follow readings accurately, so that I trust the display.\n\n"
        "**US-3.** As an operator, I want the pipeline to hold steady on pause, so that values do not jump.\n\n"
    ]
    legacy_batches = [
        ("V1.0 INC-1 — Export & Format", "R-EXP", "US-1", [
            ("CSV export header", "When exporting readings as CSV, the system shall emit a UTF-8 header row.", "a mutant that omits the CSV header"),
            ("JSON export schema", "When exporting readings as JSON, the system shall emit valid UTF-8 JSON.", "a mutant that emits malformed JSON"),
        ]),
        ("V1.1 INC-1 — Dial & Display", "R-DIAL", "US-2", [
            ("Needle angle", "The system shall render the needle at the reading angle.", "a mutant that fixes the angle at zero"),
            ("Live refresh", "When a reading arrives, the system shall update the dial.", "a mutant that skips the update"),
        ]),
        ("V1.2 INC-1 — Pipeline Control", "R-PIPE", "US-3", [
            ("Hold on pause", "While the pipeline is paused, the system shall hold the last reading.", "a mutant that clears the dial"),
            ("Resume tracking", "When the pipeline resumes, the system shall track incoming readings.", "a mutant that stays frozen after resume"),
        ]),
    ]
    for sec, prefix, story, items in legacy_batches:
        parts.append(f"## {sec}\n\n")
        for idx, (title, stmt, ctrl) in enumerate(items, 1):
            parts.append(_req_block(f"{prefix}-{idx:03d}", title, story, stmt, ctrl))
    return "".join(parts)


BATCH_PLAN = """\
# Increment plan

| Increment | Stories | Scope | Order | Shared interfaces |
|---|---|---|---|---|
| inc-1 | US-6 | Expanded history tree persistence and bounded cache | 1 | none |

## Read-back

This plan adds expanded history persistence to the gauge kit and checks its premises.

## Assumptions

| Assumption | Probe | Observed output | Verdict | Ruling |
|---|---|---|---|---|
| History module holds the save helper | `gaugekit/history.py:1` | Line 1 defines `save_expanded_groups` | TRUE | n/a |
| The helper is a stub before the batch | `gaugekit/history.py:2` | Line 2 returns an empty list | TRUE | n/a |
| Canon file has a stories section | `REQUIREMENTS.md:3` | Line 3 is the User stories heading | TRUE | n/a |
"""

BATCH_REQ = """\
# Requirements, gauge kit, increment 1

## User stories

**US-6.** As an operator inspecting multi-day logs, I want expanded history groups preserved across refreshes, so that I do not re-open them repeatedly.

## Requirements

### R-HIST-001 Preserve expanded history groups

- **Story:** US-6
- **Statement:** When the history view refreshes, the system shall keep previously expanded day groups open.
- **Pass threshold:** 3/3 refresh cases
- **Negative control:** a mutant that collapses all day groups on refresh

### R-HIST-002 Bounded history cache

- **Story:** US-6
- **Statement:** When storing expanded history keys, the system shall bound the cache to 64 sessions.
- **Pass threshold:** >= 1
- **Negative control:** a mutant that stores expanded keys without an upper bound

## Slice

| Function | File | Requirements |
|---|---|---|
| save_expanded_groups | gaugekit/history.py | R-HIST-001, R-HIST-002 |
"""

GRAPH = """\
# History graph

## Nodes

save_expanded_groups
req: R-HIST-001, R-HIST-002
in: list keys
out: list kept
func: preserves expanded day groups bounded to 64 sessions
examples: (T-1) keys `["2026-01-01"]` -> kept `["2026-01-01"]`
module: gaugekit/history.py
"""

CASES = """\
# Cases, core

| Case | Example | Test | Full or partial |
|---|---|---|---|
| R-HIST-001/1 | T-1 preserve expanded key | test_r_hist_001_preserves_keys | full |
| R-HIST-002/1 | T-2 cap at 64 sessions | test_r_hist_002_bounds_cache | full |
"""

VALID = """\
# Validation, increment 1

## Verdict

PASS

## Runs

History suite green in `evidence/green.txt`; mutant run in `evidence/mutants.txt`.

## Mutant score

2/2 killed.

## Review verdicts

PASS, no open finding.

## Not run

None.
"""

RULINGS = (
    "# Rulings, increment 1\n\n"
    "E5 builder: gemini-flash\n"
    "Conductor: claude-opus-5-5\n"
    "E5 reviewer: code (claude-opus-5-5)\n\n"
    "E5: no findings.\n"
)

MUTANTS = """\
mutant-run: 2 mutant(s)
R-HIST-001: KILLED
    FAILED (failures=1)

R-HIST-002: KILLED
    FAILED (failures=1)
"""

TEST_CODE = """\
import unittest

from gaugekit.history import save_expanded_groups


class HistoryTest(unittest.TestCase):
    def test_r_hist_001_preserves_keys(self):
        self.assertEqual(save_expanded_groups(["2026-01-01"]), ["2026-01-01"])

    def test_r_hist_002_bounds_cache(self):
        self.assertEqual(len(save_expanded_groups([f"k{i}" for i in range(80)])), 64)
"""

EXTRACT = {
    "marks": [],
    "graph_nodes": [{"module": "gaugekit/history.py", "name": "save_expanded_groups"}],
    "calls": [],
    "findings": [],
    "parse_failures": [],
}


def _run_stage(root, skill, stage_id, cw):
    runner = os.path.join(skill, "scripts", "run_checks.py")
    argv = [
        sys.executable, "-X", "utf8", "-I", "-B", runner,
        "--skill", skill, "--stage", stage_id, "--workdir", root,
        "--arg", "batch=" + BATCH, "--arg", "model=eval-setup",
    ]
    if stage_id not in ("E0", "END"):
        argv += ["--arg", "inc=" + INC]
    if stage_id in ("E4", "E5", "END"):
        argv += ["--arg", "src=gaugekit"]
    if stage_id in ("E2", "END"):
        argv += ["--arg", "codewire=" + cw]
    p = subprocess.run(argv, cwd=root, capture_output=True, text=True, encoding="utf-8")
    if p.returncode != 0:
        raise RuntimeError(f"stage {stage_id} failed:\n{p.stdout}{p.stderr}")
    toy._git(root, "add", "-A")
    toy._git(root, "commit", "-q", "-m", f"seal {stage_id}")


def build(root, skill=SKILL_DEFAULT):
    os.makedirs(root, exist_ok=True)
    toy._git(root, "init", "-q")
    for rel, text in (
        ("REQUIREMENTS.md", _build_existing_canon()),
        (".gitignore", "__pycache__/\n*.pyc\n"),
        ("gaugekit/__init__.py", ""),
        ("gaugekit/history.py", "def save_expanded_groups(keys):\n    return []\n"),
        ("tests/__init__.py", ""),
        (".dev-flow/guards.json", '{"guards": []}\n'),
    ):
        toy._write(root, rel, text)
    toy._git(root, "add", "-A")
    toy._git(root, "commit", "-q", "-m", "base before batch v2")

    inc_dir = f"{BATCH}/{INC}/"
    argv = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]
    suite = {"argv": argv, "form": "unittest", "stream": "stderr", "file_argv": argv + ["-p", "{file}"]}
    suite_text = json.dumps(suite) + "\n"
    waiver = toy.suite_waiver(inc_dir + "suite.json", suite_text)
    rulings = RULINGS + (f"\n{waiver}\n" if waiver else "")
    with tempfile.TemporaryDirectory() as cw_tmp:
        cw = standin_codewire.install(cw_tmp)
        toy._write(root, f"{BATCH}/00-increments.md", BATCH_PLAN)
        toy._git(root, "add", "-A")
        toy._git(root, "commit", "-q", "-m", "E0 plan")
        _run_stage(root, skill, "E0", cw)

        toy._write(root, inc_dir + "01-requirements.md", BATCH_REQ)
        toy._git(root, "add", "-A")
        toy._git(root, "commit", "-q", "-m", "E1 requirements")
        _run_stage(root, skill, "E1", cw)

        toy._write(root, inc_dir + "graph.md", GRAPH)
        toy._git(root, "add", "-A")
        toy._git(root, "commit", "-q", "-m", "E2 graph")
        _run_stage(root, skill, "E2", cw)

        for rel, text in (
            ("gaugekit/history.py", "def save_expanded_groups(keys):\n    return list(keys)[:64]\n"),
            ("tests/test_history.py", TEST_CODE),
            (inc_dir + "02-test-cases-core.md", CASES),
            (inc_dir + "suite.json", suite_text),
            (inc_dir + "handback-implementer.md", "# Hand-back, implementer, increment 1\n\nGREEN. Two tests pass.\n\nNot run: None.\n"),
            (inc_dir + "evidence/mutants.txt", MUTANTS),
            (inc_dir + "evidence/green.txt", "Ran 2 tests in 0.001s\n\nOK\n"),
        ) + (((inc_dir + "03-rulings.md", rulings),) if waiver else ()):
            toy._write(root, rel, text)
        toy._git(root, "add", "-A")
        toy._git(root, "commit", "-q", "-m", "E4 build")
        _run_stage(root, skill, "E4", cw)

        toy._write(root, inc_dir + "04-validation.md", VALID)
        toy._write(root, inc_dir + "03-rulings.md", rulings)
        toy._git(root, "add", "-A")
        toy._git(root, "commit", "-q", "-m", "E5 validation")
        _run_stage(root, skill, "E5", cw)

        toy._write(root, f"{BATCH}/05-corrections.md", "No failures.\n")
        toy._write(root, f"{BATCH}/extract/extract.json", json.dumps(EXTRACT) + "\n")
        toy._git(root, "add", "-A")
        toy._git(root, "commit", "-q", "-m", "batch v2 ready for canon fold and END")

    return {"root": root, "batch": BATCH, "canon": "REQUIREMENTS.md"}


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 2 and args[0] == "build":
        skill = SKILL_DEFAULT
    elif len(args) == 4 and args[0] == "build" and args[2] == "--skill":
        skill = args[3]
    else:
        print("usage: eval_canon_state.py build <folder> [--skill <path>]", file=sys.stderr)
        return 2
    print(json.dumps(build(args[1], skill=skill)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
