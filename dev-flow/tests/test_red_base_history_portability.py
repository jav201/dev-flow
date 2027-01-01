"""Tests for Increment 5: mechanical RED on base (Python + Rust Cargo), R-15 git history leak scan, F-6 portability, and role hand-backs."""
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
import toy  # noqa: E402
import toy_full  # noqa: E402


def _write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _git(root, *args):
    subprocess.run(toy.GIT + args, cwd=root, env=toy.isolated_env(), capture_output=True, text=True,
                   encoding="utf-8", check=True)


def _run(root, script, *args, rust=False):
    extra = {}
    if rust:
        extra["RUSTUP_HOME"] = os.environ.get("RUSTUP_HOME", os.path.expanduser("~/.rustup"))
        extra["CARGO_HOME"] = os.environ.get("CARGO_HOME", os.path.expanduser("~/.cargo"))
    return subprocess.run(
        [sys.executable, "-I", "-B", os.path.join(SCRIPTS, script), *args],
        cwd=root, env=toy.isolated_env(**extra), capture_output=True, text=True, encoding="utf-8",
    )


class RedBasePythonAndRustTest(unittest.TestCase):
    def test_python_red_on_base_passes_when_test_fails_base_and_fails_when_tautological(self):
        root = tempfile.mkdtemp(prefix="df-red-py-")
        self.addCleanup(toy.rmtree_force, root)
        toy_full.build(root)
        # toy_full modifies render_needle (angle -> angle % 360) and test_dial asserts render_needle(450) == 90 -> RED on base!
        res = _run(root, "red_base_check.py", "--batch", ".dev-flow", "--inc", "inc-1", "--src", "gaugekit", "--tests", "tests")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("COUNTS {}", res.stdout)

        # Replace test_dial with a tautological test that passes GREEN even on base -> FAIL
        _write(root, "tests/test_dial.py",
               "import unittest\nfrom gaugekit.dial import render_needle\n"
               "class T(unittest.TestCase):\n    def test_taut(self): self.assertEqual(render_needle(90), 90)\n")
        res = _run(root, "red_base_check.py", "--batch", ".dev-flow", "--inc", "inc-1", "--src", "gaugekit", "--tests", "tests")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("tests pass GREEN on increment base", res.stdout)

        # New behaviour ruling waives it -> PASS
        _write(root, ".dev-flow/inc-1/03-rulings.md",
               toy_full.RULINGS + "\nNew behaviour: `gaugekit/dial.py::render_needle` \u2014 wrapping behavior verified in integration.\n")
        res = _run(root, "red_base_check.py", "--batch", ".dev-flow", "--inc", "inc-1", "--src", "gaugekit", "--tests", "tests")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_python_import_error_only_is_refused_f11(self):
        root = tempfile.mkdtemp(prefix="df-red-f11-")
        self.addCleanup(toy.rmtree_force, root)
        toy_full.build(root)
        _write(root, "tests/test_dial.py", "from gaugekit.dial import brand_new_helper\n")
        res = _run(root, "red_base_check.py", "--batch", ".dev-flow", "--inc", "inc-1", "--src", "gaugekit", "--tests", "tests")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("F11", res.stdout)

    @unittest.skipUnless(shutil.which("cargo"), "cargo not installed")
    def test_rust_cargo_red_on_base_compile_error_and_real_red(self):
        root = tempfile.mkdtemp(prefix="df-red-rs-")
        self.addCleanup(toy.rmtree_force, root)
        _git(root, "init", "-q")
        _write(root, "Cargo.toml", '[package]\nname = "clamp-rs"\nversion = "0.1.0"\nedition = "2021"\n')
        _write(root, "src/lib.rs", "pub fn clamp(x: i32) -> i32 { x }\n")
        _write(root, "tests/clamp_test.rs", "use clamp_rs::clamp;\n#[test]\nfn test_ok() { assert_eq!(clamp(5), 5); }\n")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "base crate")
        _write(root, ".dev-flow/00-increments.md", toy_full.PLAN)
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "E0 plan")
        _write(root, ".dev-flow/inc-1/01-requirements.md", toy.REQ)
        _write(root, ".dev-flow/inc-1/suite.json", json.dumps({
            "argv": ["cargo", "test", "--", "--nocapture"],
            "file_argv": ["cargo", "test", "--test", "{stem}"],
            "form": "cargo", "stream": "stdout",
        }) + "\n")
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "E1")
        # Change clamp implementation, keep tautological test -> GREEN on base -> FAIL
        _write(root, "src/lib.rs", "pub fn clamp(x: i32) -> i32 { x.clamp(0, 10) }\n")
        res = _run(root, "red_base_check.py", "--batch", ".dev-flow", "--inc", "inc-1", "--src", "src", "--tests", "tests", rust=True)
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertIn("tests pass GREEN on increment base", res.stdout)

        # Test calling new nonexistent fn on base -> fails cargo test --no-run -> compile error refused
        _write(root, "tests/clamp_test.rs", "use clamp_rs::nonexistent;\n#[test]\nfn test_bad() { nonexistent(); }\n")
        res = _run(root, "red_base_check.py", "--batch", ".dev-flow", "--inc", "inc-1", "--src", "src", "--tests", "tests", rust=True)
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertIn("fail to compile against increment base", res.stdout)

        # Real behavioural RED test asserting clamp(20) == 10 -> compiles on base, fails RED at runtime -> PASS!
        _write(root, "tests/clamp_test.rs", "use clamp_rs::clamp;\n#[test]\nfn test_hi() { assert_eq!(clamp(20), 10); }\n")
        res = _run(root, "red_base_check.py", "--batch", ".dev-flow", "--inc", "inc-1", "--src", "src", "--tests", "tests", rust=True)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)


class HistoryScanAndHandbackPortabilityTest(unittest.TestCase):
    def test_scan_catches_deleted_secret_in_batch_git_history_r15_and_masks_u2028(self):
        root = tempfile.mkdtemp(prefix="df-hist-")
        self.addCleanup(toy.rmtree_force, root)
        toy_full.build(root)
        deny = os.path.join(root, ".git", "info", "dev-flow-deny")
        _write(root, ".git/info/dev-flow-deny", "TOPSECRET_TOKEN_XYZ\n")
        # Commit secret then delete it before HEAD
        _write(root, "leak.txt", "key = TOPSECRET_TOKEN_XYZ\n")
        toy_full.commit(root, "accidental leak")
        os.remove(os.path.join(root, "leak.txt"))
        toy_full.commit(root, "delete leak without rewrite")
        res = _run(root, "scan_check.py", "--batch", ".dev-flow")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("in batch git history", res.stdout)
        self.assertNotIn("TOPSECRET_TOKEN_XYZ", res.stdout)

    def test_handback_role_checks_false_green_and_portability_f6(self):
        root = tempfile.mkdtemp(prefix="df-hb-inc5-")
        self.addCleanup(toy.rmtree_force, root)
        toy_full.build(root)
        # 1) False GREEN alongside unittest FAILED summary -> FAIL
        _write(root, ".dev-flow/inc-1/handback-implementer.md",
               "# Hand-back, implementer\n\nGREEN.\nFAILED (failures=1)\n\nNot run: The hardware panel was not exercised.\n")
        toy_full.commit(root, "false green")
        res = _run(root, "handback_check.py", "--batch", ".dev-flow", "--inc", "inc-1")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("claims GREEN alongside a failing test summary line", res.stdout)

        # 2) Restore implementer, add tester without trace_check and reviewer without full/partial -> FAIL both
        _write(root, ".dev-flow/inc-1/handback-implementer.md", toy_full.HANDBACK)
        _write(root, ".dev-flow/inc-1/handback-tester.md", "# Hand-back, tester\n\nAll done.\n\nNot run: None.\n")
        _write(root, ".dev-flow/inc-1/handback-reviewer.md", "# Hand-back, reviewer\n\nLooks okay.\n\nNot run: None.\n")
        toy_full.commit(root, "bad role handbacks")
        res = _run(root, "handback_check.py", "--batch", ".dev-flow", "--inc", "inc-1")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("trace_check:", res.stdout)
        self.assertIn("full` or `partial", res.stdout)

        # 3) Fix tester + reviewer, add unguarded POSIX os.geteuid() in gaugekit/dial.py -> F-6 FAIL -> Portability waiver PASS
        _write(root, ".dev-flow/inc-1/handback-tester.md",
               "# Hand-back, tester\n\ntrace_check: 2 US, 5 active, 0 gap(s)\n\nNot run: None.\n")
        _write(root, ".dev-flow/inc-1/handback-reviewer.md",
               "# Hand-back, reviewer\n\nCoverage: full.\n\nNot run: None.\n")
        _write(root, "gaugekit/dial.py", "import os\ndef render_needle(angle):\n    return (angle + os.geteuid()) % 360\n")
        toy_full.commit(root, "posix leak")
        res = _run(root, "handback_check.py", "--batch", ".dev-flow", "--inc", "inc-1")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("unguarded POSIX-only call 'os.geteuid'", res.stdout)

        _write(root, ".dev-flow/inc-1/03-rulings.md",
               toy_full.RULINGS + "\nPortability: `gaugekit/dial.py` \u2014 Linux embedded gauge target only.\n")
        toy_full.commit(root, "portability waiver")
        res = _run(root, "handback_check.py", "--batch", ".dev-flow", "--inc", "inc-1")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)


if __name__ == "__main__":
    unittest.main()
