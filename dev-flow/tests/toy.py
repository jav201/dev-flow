"""Builds an invented toy project (gauges and pipelines) in a folder, as a git repository, for the stage-check tests.

  python3 toy.py <folder>     builds the toy there and prints the returned dict as JSON
"""
import json
import os
import shutil
import atexit
import stat
import subprocess
import sys
import tempfile

REQ = """\
# Requirements, gauge kit, increment 1

## User stories

**US-1.** As an operator, I want the dial to follow the reading, so that I see the pipeline state.

**US-2.** As an operator, I want a bad reading marked, so that I do not trust it.

## Requirements

| Id | Requirement | Pass threshold | Negative control |
|---|---|---|---|
| R-GAUGE-001 | The system shall render the needle at the reading angle. [US-1] | >= 1 | a mutant that fixes the angle at zero |
| R-GAUGE-002 | When a reading arrives, the system shall update the dial. [US-1] | >= 1 | a mutant that skips the update |
| R-GAUGE-003 | While the pipeline is paused, the system shall hold the last reading. [US-1] | >= 1 | a mutant that clears the dial |

### R-GAUGE-004 Invalid marks

- **Story:** US-2
- **Statement:** If a reading is out of range, then the system shall mark the gauge invalid.
- **Pass threshold:** 3/3 ranges
- **Negative control:** a mutant that accepts any range

### R-GAUGE-005 Labels

- **Story:** US-2
- **Statement:** Where a widget has a label, the system shall show the label.
- **Pass threshold:** >= 2
- **Negative control:** a mutant that hides every label

- **R-GAUGE-006 — Withdrawn** (merged into R-GAUGE-001).

## Slice

| Function | File | Requirements |
|---|---|---|
| render_needle | gaugekit/dial.py | R-GAUGE-001, R-GAUGE-002 |
| hold_reading | gaugekit/pipeline.py | R-GAUGE-003 |
| mark_invalid | gaugekit/marks.py | R-GAUGE-004, R-GAUGE-005 |
"""
IDS = [f"R-GAUGE-00{n}" for n in range(1, 6)]
CASES = "# Cases\n\n| Case | Example | Test | Full or partial |\n|---|---|---|---|\n" + "".join(
    f"| {i}/1 | Verify {i} | test_{i.lower().replace('-', '_')} | full |\n" for i in IDS)
VALID = """\
# Validation, increment 1

## Verdict

PASS

## Runs

Gauge suite green, transcript in `evidence/green.txt`.

## Mutant score

5/5 killed.

## Review verdicts

PASS, no open finding.

## Not run

The hardware panel was not exercised.
"""
TESTS = "".join(f"def test_{i.lower().replace('-', '_')}():\n    pass\n\n" for i in IDS)
GIT = ("git", "-c", "user.name=dev", "-c", "user.email=dev@example.invalid")


def _write(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


_ISOLATED = []


def isolated_env(**extra):
    """The environment of every git and runner child a toy test starts: none of the operator's git setup reaches it.

    Every inherited key that starts with GIT_ is dropped (GIT_CONFIG_PARAMETERS, GIT_CONFIG_COUNT, GIT_DIR and the like override
    or bypass the configuration files, so a list of three names would leak the next one). One file, holding only
    core.symlinks = true, stands for the global and the system configuration: without it Git for Windows defaults to false and
    rewrites a real link as a plain file holding the link text, which every fixture that makes a link assumes it does not. HOME
    and XDG_CONFIG_HOME are a temporary folder that lives until the process ends.
    extra (for instance GIT_CEILING_DIRECTORIES) is added last."""
    if not _ISOLATED:
        tmp = os.path.realpath(tempfile.mkdtemp(prefix="toy-env-"))
        atexit.register(shutil.rmtree, tmp, True)
        with open(os.path.join(tmp, "gitconfig"), "w", encoding="utf-8", newline="\n") as f:
            f.write("[core]\n\tsymlinks = true\n")
        _ISOLATED.append(tmp)
    tmp = _ISOLATED[0]
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    ceil = os.pathsep.join(dict.fromkeys((tempfile.gettempdir(), os.path.realpath(tempfile.gettempdir()))))
    env.update(GIT_CONFIG_GLOBAL=os.path.join(tmp, "gitconfig"), GIT_CONFIG_SYSTEM=os.path.join(tmp, "gitconfig"),
               GIT_CONFIG_NOSYSTEM="1", GIT_CEILING_DIRECTORIES=ceil, HOME=tmp, XDG_CONFIG_HOME=tmp)
    env.update(extra)
    return env


def _git(root, *args):
    return subprocess.run(GIT + args, cwd=root, env=isolated_env(), capture_output=True, text=True, encoding="utf-8",
                          check=True).stdout.strip()


def suite_waiver(rel, text):
    """The waiver line for a toy suite.json at the repository-relative path rel holding text: it names the HOME findings of the
    interpreter path the builder wrote there, counted line by line as the scan counts them; "" when the path makes none."""
    scripts = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from scan_rules import line_findings
    found = sum(1 for raw in text.encode("utf-8").split(b"\n") for rule, _ in line_findings(raw) if rule == "HOME")
    if not found:
        return ""
    return f"Scan: HOME `{rel}` ({found}) \u2014 the toy suite names the interpreter that runs the tests."


def rmtree_force(path):
    """Remove a folder whose files are read-only (git objects on Windows): make each writable first, then rmtree."""
    for here, dirs, files in os.walk(path):
        for name in dirs + files:
            os.chmod(os.path.join(here, name), stat.S_IWRITE | stat.S_IREAD | stat.S_IEXEC)
    shutil.rmtree(path)


def build(root):
    """Write the toy into root and return what a caller needs: req path, base commit (typed-base tests), inc_base (the commit before
    the requirements are added: what stage_trace derives), src and tests folder names."""
    inc = ".dev-flow/inc-1/"
    _git(root, "init", "-q")
    for rel, text in (("tests/test_gauges.py", TESTS), ("gaugekit/__init__.py", ""),
                      ("gaugekit/dial.py", "def render_needle(angle):\n    return angle\n"),
                      ("gaugekit/pipeline.py", "def hold_reading(last):\n    return last\n"),
                      ("gaugekit/marks.py", "def mark_invalid(value):\n    return value < 0\n")):
        _write(root, rel, text)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "source")
    inc_base = _git(root, "rev-parse", "HEAD")
    for rel, text in ((inc + "01-requirements.md", REQ), (inc + "02-test-cases-core.md", CASES),
                      (inc + "04-validation.md", VALID), (inc + "evidence/green.txt", "5 passed\n")):
        _write(root, rel, text)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base")
    base = _git(root, "rev-parse", "HEAD")
    _write(root, "gaugekit/dial.py", "def render_needle(angle):\n    return angle % 360\n")
    _git(root, "commit", "-q", "-am", "change dial")
    return {"req": inc + "01-requirements.md", "base": base, "inc_base": inc_base, "src": "gaugekit", "tests": "tests"}


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) != 2:
        sys.exit("usage: toy.py <folder>")
    os.makedirs(sys.argv[1], exist_ok=True)
    print(json.dumps(build(sys.argv[1])))
