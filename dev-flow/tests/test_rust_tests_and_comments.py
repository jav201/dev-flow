"""Tests for Rust lexer, kept-tests/importers ({stem}), inline #[cfg(test)] removals, R-09 Skipped, and Rust comments_check."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

TESTS = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(TESTS), "scripts")
sys.path.insert(0, TESTS)
sys.path.insert(0, SCRIPTS)
import rust_rules  # noqa: E402
import toy  # noqa: E402

PLAN = """\
# Batch plan, Rust gauge kit

| Increment | Stories | Scope | Order | Shared interfaces |
|---|---|---|---|---|
| inc-1 | US-1 | Normalize dial angle in Rust | 1 | none |

## Read-back

The kit normalizes dial angles in Rust and tests them via Cargo.

## Assumptions

| Assumption | Probe | Observed output | Verdict | Ruling |
|---|---|---|---|---|
| Cargo is installed on host | `Cargo.toml:1` | Package name is `gauge-rs` | TRUE | n/a |
| Crate exposes wrap function | `src/lib.rs:2` | Line 2 defines `wrap` | TRUE | n/a |
| Integration test compiles | `tests/dial_test.rs:1` | Line 1 imports `gauge_rs::wrap` | TRUE | n/a |
"""

REQ = """\
# Requirements, Rust gauge kit, increment 1

## User stories

**US-1.** As an operator, I want the dial angle wrapped, so that it stays in range.

## Requirements

| Id | Requirement | Pass threshold | Negative control |
|---|---|---|---|
| R-RS-001 | The system shall wrap angles modulo 360. [US-1] | >= 1 | mutant returning raw angle |

## Slice

| Function | File | Requirements |
|---|---|---|
| wrap | src/lib.rs | R-RS-001 |
"""

CARGO_TOML = '[package]\nname = "gauge-rs"\nversion = "0.1.0"\nedition = "2021"\n'
LIB_BASE = """\
/// Wraps an angle into 0..360.
pub fn wrap(a: i32) -> i32 {
    a % 360
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_inline_wrap_r_rs_001() {
        assert_eq!(wrap(360), 0);
    }
}
"""
INTEG_TEST = """\
use gauge_rs::wrap;

#[test]
fn test_integration_r_rs_001() {
    assert_eq!(wrap(720), 0);
}
"""


def _write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _git(root, *args):
    subprocess.run(toy.GIT + args, cwd=root, env=toy.isolated_env(), capture_output=True, text=True,
                   encoding="utf-8", check=True)


def _run_script(root, script, *args):
    env = toy.isolated_env(
        RUSTUP_HOME=os.environ.get("RUSTUP_HOME", os.path.expanduser("~/.rustup")),
        CARGO_HOME=os.environ.get("CARGO_HOME", os.path.expanduser("~/.cargo")),
    )
    return subprocess.run(
        [sys.executable, "-I", "-B", os.path.join(SCRIPTS, script), *args],
        cwd=root, env=env, capture_output=True, text=True, encoding="utf-8",
    )


def _make_rust_repo(root):
    _git(root, "init", "-q")
    _write(root, "Cargo.toml", CARGO_TOML)
    _write(root, "src/lib.rs", LIB_BASE)
    _write(root, "tests/dial_test.rs", INTEG_TEST)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "initial crate")
    _write(root, ".dev-flow/00-increments.md", PLAN)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "E0 plan")
    suite = {
        "argv": ["cargo", "test", "--", "--nocapture"],
        "file_argv": ["cargo", "test", "--test", "{stem}"],
        "form": "cargo",
        "stream": "stdout",
    }
    _write(root, ".dev-flow/inc-1/01-requirements.md", REQ)
    _write(root, ".dev-flow/inc-1/suite.json", json.dumps(suite) + "\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "E1 requirements")


class RustLexerAndCommentsTest(unittest.TestCase):
    def test_lexer_raw_strings_nested_blocks_byte_chars_and_docs(self):
        src = (
            "//! crate doc\n"
            "/// fn doc\n"
            "pub fn f<'a>(s: &'a str) -> u8 {\n"
            '    let a = r#"// not a comment /* neither */"#;\n'
            "    let b = b'\"';\n"
            "    /* outer /* nested */ still comment */\n"
            "    // R-RS-001\n"
            "    let _ = (a, b);\n"
            "    0\n"
            "}\n"
        )
        findings, total, allowed, fault = rust_rules.rust_file_findings("src/lib.rs", src.encode("utf-8"), None)
        self.assertEqual(fault, "")
        self.assertEqual(total, 2)  # nested block comment (disallowed) + // R-RS-001 (allowed); doc comments excluded
        self.assertEqual(allowed, 1)
        self.assertEqual(findings, [("src/lib.rs", 6, "DISALLOWED")])

    def test_comments_check_rust_doc_disallowed_and_allow_ruling(self):
        root = tempfile.mkdtemp(prefix="df-rs-cmt-")
        self.addCleanup(toy.rmtree_force, root)
        _make_rust_repo(root)
        # Add clean doc comment + req tag -> PASS
        _write(root, "src/lib.rs", LIB_BASE + "\n/// Extra doc.\n// R-RS-001\npub fn id(x: i32) -> i32 { x }\n")
        res = _run_script(root, "comments_check.py", "--batch", ".dev-flow", "--src", "src")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        # Add disallowed // comment -> FAIL
        _write(root, "src/lib.rs", LIB_BASE + "\n// TODO remove hack\npub fn id(x: i32) -> i32 { x }\n")
        res = _run_script(root, "comments_check.py", "--batch", ".dev-flow", "--src", "src")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("disallowed comment", res.stdout)

        # Replace with #[allow(dead_code)] -> FAIL without ruling, PASS with Comment: ALLOW ruling
        _write(root, "src/lib.rs", LIB_BASE + "\n#[allow(dead_code)]\npub fn id(x: i32) -> i32 { x }\n")
        res = _run_script(root, "comments_check.py", "--batch", ".dev-flow", "--src", "src")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("unruled tool pragma (ALLOW)", res.stdout)

        _write(root, ".dev-flow/inc-1/03-rulings.md",
               "# Rulings\n\nComment: ALLOW `src/lib.rs` (1) \u2014 helper retained for next increment compatibility.\n")
        res = _run_script(root, "comments_check.py", "--batch", ".dev-flow", "--src", "src")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn('"comments_ruled": 1', res.stdout)


@unittest.skipUnless(shutil.which("cargo"), "cargo not installed")
class RustTestsCheckTest(unittest.TestCase):
    def test_cargo_importer_kept_inline_and_skipped_ruling(self):
        root = tempfile.mkdtemp(prefix="df-rs-tests-")
        self.addCleanup(toy.rmtree_force, root)
        _make_rust_repo(root)
        # Modify src/lib.rs keeping inline test -> runs tests/dial_test.rs via {stem} and PASSES
        _write(root, "src/lib.rs", LIB_BASE.replace("a % 360", "a.rem_euclid(360)"))
        res = _run_script(root, "tests_check.py", "--batch", ".dev-flow", "--inc", "inc-1", "--src", "src", "--tests", "tests")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn('"importers": 1', res.stdout)
        self.assertIn('"importer_tests": 1', res.stdout)

        # Delete inline #[test] from src/lib.rs -> FAIL until Removed: ruling added
        _write(root, "src/lib.rs", "pub fn wrap(a: i32) -> i32 { a.rem_euclid(360) }\n")
        res = _run_script(root, "tests_check.py", "--batch", ".dev-flow", "--inc", "inc-1", "--src", "src", "--tests", "tests")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("src/lib.rs::tests::test_inline_wrap_r_rs_001", res.stdout)

        _write(root, ".dev-flow/inc-1/03-rulings.md",
               "# Rulings\n\nRemoved: `src/lib.rs::tests::test_inline_wrap_r_rs_001` \u2014 moved into integration suite dial_test.\n")
        res = _run_script(root, "tests_check.py", "--batch", ".dev-flow", "--inc", "inc-1", "--src", "src", "--tests", "tests")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        # R-09 Skipped ruling: all-ignored integration test fails without ruling, passes with Skipped:, fails if stale
        _write(root, "tests/hw_only.rs", 'use gauge_rs::wrap;\n#[test]\n#[ignore]\nfn test_hw() { assert_eq!(wrap(0), 0); }\n')
        res = _run_script(root, "tests_check.py", "--batch", ".dev-flow", "--inc", "inc-1", "--src", "src", "--tests", "tests")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("no test passed: every test was skipped", res.stdout)

        _write(
            root, ".dev-flow/inc-1/03-rulings.md",
            "# Rulings\n\n"
            "Removed: `src/lib.rs::tests::test_inline_wrap_r_rs_001` \u2014 moved into integration suite dial_test.\n"
            "Skipped: `tests/hw_only.rs` \u2014 requires physical gauge bench absent on CI host.\n",
        )
        res = _run_script(root, "tests_check.py", "--batch", ".dev-flow", "--inc", "inc-1", "--src", "src", "--tests", "tests")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        # Stale Skipped ruling (test now runs) -> FAIL
        _write(root, "tests/hw_only.rs", 'use gauge_rs::wrap;\n#[test]\nfn test_hw() { assert_eq!(wrap(0), 0); }\n')
        res = _run_script(root, "tests_check.py", "--batch", ".dev-flow", "--inc", "inc-1", "--src", "src", "--tests", "tests")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("names no host-skipped importer test file", res.stdout)


class IsolatedEnvCeilingTest(unittest.TestCase):
    def test_isolated_env_sets_git_ceiling_directories_by_default(self):
        env = toy.isolated_env()
        self.assertIn("GIT_CEILING_DIRECTORIES", env)
        self.assertIn(os.path.realpath(tempfile.gettempdir()), env["GIT_CEILING_DIRECTORIES"])
        custom = toy.isolated_env(GIT_CEILING_DIRECTORIES="/custom/ceil")
        self.assertEqual(custom["GIT_CEILING_DIRECTORIES"], "/custom/ceil")


if __name__ == "__main__":
    unittest.main()
