"""Test support: the invented gauge-kit toy grown into a whole batch of one increment, and a way to run the stage chain on it.

  python3 toy_full.py <folder>     builds the full toy there, runs E0 to END and prints each stage's output

build(root) is toy.build(root) plus one commit holding everything every stage needs to pass. stage(...) runs one stage through the
shipped runner; stage_commit(...) also commits its record; run_all(...) runs E0, E1, E2, E3, E4, E5, END in order, one commit each. With the environment variable CODEWIRE set, the command
line uses that Code-Wire checkout instead of the stand-in lint.
"""
import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import standin_codewire  # noqa: E402
import toy  # noqa: E402

SKILL = os.path.normpath(os.path.join(HERE, os.pardir))
RUNNER = os.path.join(SKILL, "scripts", "run_checks.py")
BATCH, INC, MODEL = ".dev-flow", "inc-1", "toy-model"
STAGES = ("E0", "E1", "E2", "E3", "E4", "E5", "END")
PLAN_TAIL = """\

## Read-back

This plan sets out the gauge kit increments and verifies its premises.

## Assumptions

| Assumption | Probe | Observed output | Verdict | Ruling |
|---|---|---|---|---|
| Gauge package exposes dial helper | `gaugekit/dial.py:1` | Line 1 defines `render_needle` | TRUE | n/a |
| Pipeline keeps the last reading | `gaugekit/pipeline.py:1` | Line 1 defines `hold_reading` | TRUE | n/a |
| Marks module flags bad values | `gaugekit/marks.py:1` | Line 1 defines `mark_invalid` | TRUE | n/a |
"""
PLAN = """\
# Increment plan

| Increment | Stories | Scope | Order | Shared interfaces |
|---|---|---|---|---|
| inc-1 | US-1, US-2 | The dial follows the reading and marks a bad one | 1 | none |
""" + PLAN_TAIL
RULINGS = (
    "# Rulings, increment 1\n\n"
    "E3 builder: gemini-flash\n"
    "E5 builder: gemini-flash\n"
    "Conductor: claude-opus-5-5\n"
    "E3 reviewer: design (claude-opus-5-5)\n"
    "E5 reviewer: code (claude-opus-5-5)\n\n"
    "E3: no findings.\n\n"
    "E5: no findings.\n"
)
DIAL_TEST = """\
import unittest

from gaugekit.dial import render_needle


class DialTest(unittest.TestCase):
    def test_needle_follows_the_angle(self):
        self.assertEqual(render_needle(90), 90)

    def test_needle_wraps_at_a_full_turn(self):
        self.assertEqual(render_needle(450), 90)
"""
HANDBACK = "# Hand-back, implementer, increment 1\n\nGREEN. The dial follows the reading.\n\nNot run: The hardware panel was not exercised.\n"
GUARDS_REL = ".dev-flow/guards.json"
GUARDS = '{"guards": []}\n'
MUTANTS = "mutant-run: 5 mutant(s)\n" + "".join(f"{i}: KILLED\n    FAILED (failures=1)\n\n" for i in toy.IDS)
CANON = "# Requirements canon, gauge kit\n\n" + "".join(f"- {i}\n" for i in toy.IDS)
NODES = (("render_needle", "gaugekit/dial.py"), ("hold_reading", "gaugekit/pipeline.py"), ("mark_invalid", "gaugekit/marks.py"))
EXTRACT = {"marks": [], "graph_nodes": [{"module": m, "name": n} for n, m in NODES], "calls": [], "findings": [], "parse_failures": []}


def build(root):
    """Build the toy and add, in one commit, the files of a whole batch. Returns toy.build's dict plus batch and inc."""
    t = toy.build(root)
    inc = f"{BATCH}/{INC}/"
    unittest = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]  # no -I: the tests import gaugekit from the top level
    suite = {"argv": unittest, "form": "unittest", "stream": "stderr", "file_argv": unittest + ["-p", "{file}"]}
    suite_text = json.dumps(suite) + "\n"
    waiver = toy.suite_waiver(inc + "suite.json", suite_text)
    rulings = RULINGS + (f"\n{waiver}\n" if waiver else "")
    files = ((f"{BATCH}/00-increments.md", PLAN), (inc + "graph.md", standin_codewire.GRAPH),
             (inc + "03-rulings.md", rulings), (inc + "suite.json", suite_text), (inc + "handback-implementer.md", HANDBACK),
             (GUARDS_REL, GUARDS),
             ("tests/test_dial.py", DIAL_TEST), (inc + "evidence/mutants.txt", MUTANTS),
             ("REQUIREMENTS.md", CANON), (".gitignore", "__pycache__/\n*.pyc\n"), (f"{BATCH}/05-corrections.md", "No failures.\n"),
             (f"{BATCH}/extract/extract.json", json.dumps(EXTRACT) + "\n"))
    for rel, text in files:
        toy._write(root, rel, text)
    toy._git(root, "add", "-A")
    toy._git(root, "commit", "-q", "-m", "whole batch")
    return dict(t, batch=BATCH, inc=INC)


def stage(root, t, stage_id, codewire, *extra):
    """Run one stage through the runner in root; returns (exit code, stdout, stderr)."""
    argv = [sys.executable, "-X", "utf8", "-I", RUNNER, "--skill", SKILL, "--stage", stage_id, "--workdir", root,
            "--arg", "batch=" + t["batch"]]
    if stage_id not in ("E0", "END"):
        argv += ["--arg", "inc=" + t["inc"]]
    argv += ["--arg", "model=" + MODEL]
    if stage_id in ("E4", "E5", "END"):
        argv += ["--arg", "base=" + t["base"], "--arg", "src=" + t["src"]]
    if stage_id in ("E2", "END") and codewire:
        argv += ["--arg", "codewire=" + codewire]
    p = subprocess.run(argv + list(extra), cwd=root, env=toy.isolated_env(), capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout, p.stderr


def commit(root, message):
    """Commit everything in root (a record and the log line with the work they judge, as the skill asks)."""
    toy._git(root, "add", "-A")
    toy._git(root, "commit", "-q", "--allow-empty", "-m", message)


def stage_commit(root, t, stage_id, codewire, *extra):
    """stage(...), then commit its record and log line; returns what stage returns."""
    out = stage(root, t, stage_id, codewire, *extra)
    commit(root, "record " + stage_id)
    return out


def run_all(root, t, codewire):
    """Run E0, E1, E2, E3, E4, E5, END in order, committing each record; returns the list of (exit code, stdout, stderr)."""
    return [stage_commit(root, t, s, codewire) for s in STAGES]


_CACHE = {}


def _cached(key, make):
    if key not in _CACHE:
        tmp = tempfile.mkdtemp(prefix="toy-full-")
        atexit.register(shutil.rmtree, tmp, True)
        _CACHE[key] = make(tmp)
    return _CACHE[key]


def standin():
    """A stand-in Code-Wire checkout that lives until the process ends."""
    return _cached("standin", standin_codewire.install)


def prepared(root, prior):
    """Copy a full toy whose stages `prior` (a tuple of stage ids) already ran and passed into root; returns build's dict.

    The template is built once per process, so a test that needs a chain behind it pays a folder copy, not seven runs."""
    def make(tmp):
        folder = os.path.join(tmp, "toy")
        os.makedirs(folder)
        t = build(folder)
        for s in prior:
            code, out, err = stage_commit(folder, t, s, standin())
            assert code == 0, f"{s} did not pass on the full toy:\n{out}{err}"
        return folder, t
    folder, t = _cached(("prepared",) + tuple(prior), make)
    shutil.copytree(folder, root, dirs_exist_ok=True)
    return dict(t)


def main(folder):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    os.makedirs(folder, exist_ok=True)
    t = build(folder)
    codewire = os.environ.get("CODEWIRE")
    with tempfile.TemporaryDirectory() as tmp:
        codewire = codewire or standin_codewire.install(tmp)
        for s, (code, out, err) in zip(STAGES, run_all(folder, t, codewire)):
            print(f"=== {s} exit {code}")
            print(out + err, end="")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: toy_full.py <folder>")
    sys.exit(main(sys.argv[1]))
