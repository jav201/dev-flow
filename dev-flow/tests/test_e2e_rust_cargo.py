"""End-to-end Rust/Cargo E0 -> E1 -> E2 -> E3 -> E4 -> E5 -> END integration test using Rusty-Wire."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

TESTS = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(TESTS)
RUNNER = os.path.join(SKILL, "scripts", "run_checks.py")
RUSTY_WIRE = os.environ.get("RUSTY_WIRE", os.path.normpath(os.path.join(SKILL, "..", "..", "rusty_wire")))
sys.path.insert(0, TESTS)
import toy  # noqa: E402

PLAN = """\
# Increment plan, Rust dial crate

| Increment | Stories | Scope | Order | Shared interfaces |
|---|---|---|---|---|
| inc-1 | US-1 | Wrap dial angle into 0..360 in Rust | 1 | none |

## Read-back

This increment updates the Rust dial crate so render_needle wraps angles modulo 360 cleanly.

## Assumptions

| Assumption | Probe | Observed output | Verdict | Ruling |
|---|---|---|---|---|
| Crate compiles with cargo | `Cargo.toml:1` | Package name is `dial-rs` | TRUE | n/a |
| Base render_needle returns raw angle | `src/lib.rs:2` | Line 2 returns `angle` | TRUE | n/a |
| Integration test imports dial_rs | `tests/dial_test.rs:1` | Line 1 uses `dial_rs::render_needle` | TRUE | n/a |
"""

REQ = """\
# Requirements, Rust dial crate, increment 1

## User stories

**US-1.** As an operator, I want the dial needle wrapped into 0..360, so that readings stay normalized.

## Requirements

| Id | Requirement | Pass threshold | Negative control |
|---|---|---|---|
| R-RS-001 | The system shall wrap any integer dial angle into 0..360. [US-1] | >= 1 | mutant returning unclamped angle |

## Slice

| Function | File | Requirements |
|---|---|---|
| render_needle | src/lib.rs | R-RS-001 |
"""

GRAPH = """\
# Dial Rust graph

## Nodes

render_needle
req: R-RS-001
in: i32 angle
out: i32 wrapped
func: wraps angle modulo 360 using rem_euclid
examples: (T-1) angle `450` -> wrapped `90`
module: src/lib.rs
"""

CASES = """\
# Cases, core

| Case | Example | Test | Full or partial |
|---|---|---|---|
| R-RS-001/1 | angle 450 wraps to 90 | test_wrap_r_rs_001 | full |
"""

RULINGS = """\
# Rulings, increment 1

E3 builder: gemini-flash
E5 builder: gemini-flash
Conductor: claude-opus-5-5
E3 reviewer: design (claude-opus-5-5)
E5 reviewer: code (claude-opus-5-5)

E3: no findings.

E5: no findings.
"""

VALID = """\
# Validation, increment 1

## Verdict

PASS

## Runs

Cargo test suite green, transcript in `evidence/green.txt`.

## Mutant score

1/1 killed.

## Review verdicts

PASS, no open finding.

## Not run

None.
"""

CANON = """\
# Dial Rust Canon

## User stories

**US-1.** As an operator, I want the dial needle wrapped into 0..360, so that readings stay normalized.

## Dial Core

| Id | Requirement | Pass threshold | Negative control |
|---|---|---|---|
| R-RS-001 | The system shall wrap any integer dial angle into 0..360. [US-1] | >= 1 | mutant returning unclamped angle |
"""


def _write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _env():
    return toy.isolated_env(
        RUSTUP_HOME=os.environ.get("RUSTUP_HOME", os.path.expanduser("~/.rustup")),
        CARGO_HOME=os.environ.get("CARGO_HOME", os.path.expanduser("~/.cargo")),
    )


def _git(root, *args):
    subprocess.run(toy.GIT + args, cwd=root, env=_env(), capture_output=True, text=True, encoding="utf-8", check=True)


def _stage(root, stage_id, *extra):
    argv = [sys.executable, "-I", "-B", RUNNER, "--skill", SKILL, "--stage", stage_id, "--workdir", root,
            "--arg", "batch=.dev-flow", "--arg", "model=claude-opus-5-5"]
    if stage_id not in ("E0", "END"):
        argv += ["--arg", "inc=inc-1"]
    if stage_id in ("E4", "E5", "END"):
        argv += ["--arg", "src=src"]
    if stage_id in ("E2", "END"):
        argv += ["--arg", f"codewire={RUSTY_WIRE}"]
    return subprocess.run(argv + list(extra), cwd=root, env=_env(), capture_output=True, text=True, encoding="utf-8")


@unittest.skipUnless(shutil.which("cargo") and os.path.isfile(os.path.join(RUSTY_WIRE, "tools", "codewire_lint.py")),
                     "cargo or rusty_wire checkout not available")
class RustCargoEndToEndTest(unittest.TestCase):
    def test_full_e0_to_end_stage_chain_on_cargo_crate(self):
        root = tempfile.mkdtemp(prefix="df-e2e-rs-")
        self.addCleanup(toy.rmtree_force, root)
        _git(root, "init", "-q")
        _write(root, ".gitignore", "target/\n")
        _write(root, "Cargo.toml", '[package]\nname = "dial-rs"\nversion = "0.1.0"\nedition = "2021"\n')
        _write(root, "src/lib.rs", "/// Renders dial angle.\npub fn render_needle(angle: i32) -> i32 { angle }\n")
        _write(root, "tests/dial_test.rs", "use dial_rs::render_needle;\n#[test]\nfn test_basic() { assert_eq!(render_needle(90), 90); }\n")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "base rust crate")

        # E0
        _write(root, ".dev-flow/00-increments.md", PLAN)
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "E0 plan")
        r = _stage(root, "E0")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "E0 record")

        # E1
        _write(root, ".dev-flow/inc-1/01-requirements.md", REQ)
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "E1 requirements")
        r = _stage(root, "E1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "E1 record")

        # E2 (uses real rusty_wire lint!)
        _write(root, ".dev-flow/inc-1/graph.md", GRAPH)
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "E2 graph")
        r = _stage(root, "E2")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "E2 record")

        # E3
        _write(root, ".dev-flow/inc-1/03-rulings.md", RULINGS)
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "E3 rulings")
        r = _stage(root, "E3")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "E3 record")

        # E4 (real cargo test + real RED on base + Cargo mutants!)
        _write(root, "src/lib.rs", "/// Wraps dial angle into 0..360.\n// R-RS-001\npub fn render_needle(angle: i32) -> i32 { angle.rem_euclid(360) }\n")
        _write(root, "tests/dial_test.rs",
               "use dial_rs::render_needle;\n#[test]\nfn test_basic() { assert_eq!(render_needle(90), 90); }\n"
               "#[test]\nfn test_wrap_r_rs_001() { assert_eq!(render_needle(450), 90); }\n")
        _write(root, ".dev-flow/inc-1/02-test-cases-core.md", CASES)
        _write(root, ".dev-flow/inc-1/suite.json", json.dumps({
            "argv": ["cargo", "test", "--", "--nocapture"],
            "file_argv": ["cargo", "test", "--test", "{stem}"],
            "form": "cargo", "stream": "stdout",
        }) + "\n")
        _write(root, ".dev-flow/inc-1/evidence/mutants.txt", "mutant-run: 1 mutant(s)\nR-RS-001: KILLED\n    test result: FAILED. 1 passed; 1 failed\n")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "E4 rust build")
        r = _stage(root, "E4")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "E4 record")

        # E5
        g = subprocess.run(["cargo", "test"], cwd=root, env=_env(), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(g.returncode, 0, g.stdout + g.stderr)
        green = g.stdout
        _write(root, ".dev-flow/inc-1/evidence/green.txt", green)
        _write(root, ".dev-flow/inc-1/04-validation.md", VALID)
        _write(root, ".dev-flow/inc-1/handback-implementer.md", "# Hand-back, implementer\n\nGREEN.\n\nNot run: None.\n")
        _write(root, ".dev-flow/guards.json", '{"guards": []}\n')
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "E5 artifacts")
        r = _stage(root, "E5")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "E5 record")

        # END
        _write(root, "REQUIREMENTS.md", CANON)
        _write(root, ".dev-flow/05-corrections.md", "No failures.\n")
        _write(root, ".dev-flow/extract/extract.json", json.dumps({
            "marks": [], "graph_nodes": [{"module": "src/lib.rs", "name": "render_needle"}],
            "calls": [], "findings": [], "parse_failures": [],
        }) + "\n")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "END artifacts")
        r = _stage(root, "END")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("END Batch end · checks 7 ran · 7 pass · 0 fail", r.stdout)


if __name__ == "__main__":
    unittest.main()
