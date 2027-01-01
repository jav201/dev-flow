"""Tests for trace_check Rust inline #[cfg(test)] discovery and 1 MiB hostile record_fault guard (Gap #12b)."""
import os
import subprocess
import sys
import tempfile
import unittest

TESTS = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(TESTS), "scripts")
sys.path.insert(0, TESTS)
import toy  # noqa: E402

REQ = """\
# Requirements, inline Rust crate, increment 1

## User stories

**US-1.** As an operator, I want the clamp helper bounded, so that values stay safe.

## Requirements

| Id | Requirement | Pass threshold | Negative control |
|---|---|---|---|
| R-CLAMP-001 | The system shall clamp inputs into 0..100. [US-1] | >= 1 | mutant returning unclamped input |

## Slice

| Function | File | Requirements |
|---|---|---|
| clamp | src/lib.rs | R-CLAMP-001 |
"""
CASES = "# Cases\n\n| Case | Example | Test | Full or partial |\n|---|---|---|---|\n| R-CLAMP-001/1 | Clamps 150 | test_r_clamp_001 | full |\n"


def _write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _git(root, *args):
    return subprocess.run(toy.GIT + args, cwd=root, env=toy.isolated_env(), capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout.strip()


def _run_trace(root, *args):
    return subprocess.run(
        [sys.executable, "-I", "-B", os.path.join(SCRIPTS, "trace_check.py"), *args],
        cwd=root, env=toy.isolated_env(), capture_output=True, text=True, encoding="utf-8",
    )


class TraceRustInlineAndGuardTest(unittest.TestCase):
    def test_inline_cfg_test_satisfies_trace_without_tests_dir(self):
        root = tempfile.mkdtemp(prefix="df-trace-rs-")
        self.addCleanup(toy.rmtree_force, root)
        _git(root, "init", "-q")
        _write(root, "src/lib.rs", "pub fn clamp(x: i32) -> i32 { x }\n")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "base")
        base = _git(root, "rev-parse", "HEAD")

        _write(root, ".dev-flow/inc-1/01-requirements.md", REQ)
        _write(root, ".dev-flow/inc-1/02-test-cases.md", CASES)
        # Only production code mentions R-CLAMP-001 (not inside #[cfg(test)]) -> FAIL
        _write(root, "src/lib.rs", "// R-CLAMP-001\npub fn clamp(x: i32) -> i32 { x.clamp(0, 100) }\n")
        res = _run_trace(root, "--req", ".dev-flow/inc-1/01-requirements.md", "--base", base, "--src", "src", "--stage", "E4")
        self.assertEqual(res.returncode, 2, res.stdout + res.stderr)  # no tests/ and no #[cfg(test)]

        # Add #[cfg(test)] without citing R-CLAMP-001 -> TEST gap (exit 1)
        _write(root, "src/lib.rs", "// R-CLAMP-001\npub fn clamp(x: i32) -> i32 { x.clamp(0, 100) }\n#[cfg(test)]\nmod t { #[test] fn ok() {} }\n")
        res = _run_trace(root, "--req", ".dev-flow/inc-1/01-requirements.md", "--base", base, "--src", "src", "--stage", "E4")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("TEST   R-CLAMP-001", res.stdout)

        # Cite R-CLAMP-001 inside #[cfg(test)] -> PASS (exit 0) even with no tests/ folder
        _write(root, "src/lib.rs", "pub fn clamp(x: i32) -> i32 { x.clamp(0, 100) }\n#[cfg(test)]\nmod t { #[test] fn test_r_clamp_001() {} }\n")
        res = _run_trace(root, "--req", ".dev-flow/inc-1/01-requirements.md", "--base", base, "--src", "src", "--stage", "E4")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_oversized_requirement_fails_closed_via_record_fault(self):
        root = tempfile.mkdtemp(prefix="df-trace-big-")
        self.addCleanup(toy.rmtree_force, root)
        _write(root, "req.md", REQ + "\n" + ("x" * (1024 * 1024 + 64)))
        res = _run_trace(root, "--req", "req.md", "--stage", "E1")
        self.assertEqual(res.returncode, 2)
        self.assertIn("exceeds the 1048576-byte size limit", res.stderr)


if __name__ == "__main__":
    unittest.main()
