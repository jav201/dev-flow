"""Tests for Increment 1: native Cargo test form, Cargo failure detection in evidence_check, and compile-safe mutants."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.normpath(os.path.join(HERE, os.pardir))
SCRIPTS = os.path.join(SKILL, "scripts")
sys.path.insert(0, HERE)
sys.path.insert(0, SCRIPTS)

import cargo_suite  # noqa: E402
import evidence_check  # noqa: E402
import kept_rules  # noqa: E402
import mutant_check  # noqa: E402
import suite_check  # noqa: E402
import toy  # noqa: E402


MULTI_TARGET_OK = (
    "running 2 tests\n"
    "test a::one ... ok\n"
    "test a::two ... ok\n\n"
    "test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s\n\n"
    "running 3 tests\n"
    "test it_works ... ok\n"
    "test it_skips ... ignored\n"
    "test it_also_works ... ok\n\n"
    "test result: ok. 2 passed; 0 failed; 1 ignored; 0 measured; 0 filtered out; finished in 0.02s\n"
)

CARGO_FAIL_OUTPUT = (
    "running 2 tests\n"
    "test classify_above ... ok\n"
    "test classify_at_limit ... FAILED\n\n"
    "test result: FAILED. 1 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s\n"
)

CARGO_COMPILE_ERR = (
    "   Compiling gauges v0.1.0 (/tmp/gauges)\n"
    "error[E0308]: mismatched types\n"
    " --> src/alarms.rs:4:12\n"
    "error: could not compile `gauges` (lib test) due to 1 previous error\n"
)


class CargoSuiteTest(unittest.TestCase):
    def test_count_cargo_sums_multiple_targets_and_ignored(self):
        self.assertEqual(cargo_suite.count_cargo(MULTI_TARGET_OK), (4, 1, 0, ""))

    def test_count_cargo_rejects_failed_even_if_another_target_passed(self):
        out = MULTI_TARGET_OK + "\n" + CARGO_FAIL_OUTPUT
        tests, skipped, expected, fault = cargo_suite.count_cargo(out)
        self.assertEqual((tests, skipped, expected), (0, 0, 0))
        self.assertIn("a failed run is no pass", fault)

    def test_count_cargo_rejects_compile_error(self):
        tests, _, _, fault = cargo_suite.count_cargo(CARGO_COMPILE_ERR)
        self.assertEqual(tests, 0)
        self.assertIn("a failed run is no pass", fault)

    def test_count_cargo_rejects_empty_or_no_summary(self):
        tests, _, _, fault = cargo_suite.count_cargo("Finished test profile\n")
        self.assertEqual(tests, 0)
        self.assertIn("test result: ok.", fault)

    def test_suite_check_runs_cargo_form_and_rejects_all_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            inc = os.path.join(tmp, "inc-1")
            os.makedirs(inc)
            ok_cmd = [sys.executable, "-c", f"import sys; sys.stdout.write({MULTI_TARGET_OK!r})"]
            with open(os.path.join(inc, "suite.json"), "w", encoding="utf-8") as f:
                json.dump({"argv": ok_cmd, "form": "cargo", "stream": "stdout",
                           "file_argv": ["cargo", "test", "--test", "{stem}"]}, f)
            tests, skipped, expected, gaps = suite_check.check([inc], 30)
            self.assertEqual((tests, skipped, expected, gaps), (4, 1, 0, []))

            ign = "test result: ok. 0 passed; 0 failed; 2 ignored; 0 measured; 0 filtered out; finished in 0.00s\n"
            ign_cmd = [sys.executable, "-c", f"import sys; sys.stdout.write({ign!r})"]
            with open(os.path.join(inc, "suite.json"), "w", encoding="utf-8") as f:
                json.dump({"argv": ign_cmd, "form": "cargo", "stream": "stdout"}, f)
            tests, skipped, _, gaps = suite_check.check([inc], 30)
            self.assertEqual((tests, skipped), (0, 2))
            self.assertTrue(any("every test was skipped" in m for _, m in gaps), gaps)

    def test_guards_accept_cargo_form(self):
        data = json.dumps({"guards": [{"name": "clippy-tests", "argv": ["cargo", "test"],
                                       "form": "cargo", "stream": "stdout"}]}).encode("utf-8")
        guards, reason = kept_rules.parse_guards(data)
        self.assertEqual(reason, "")
        self.assertEqual(len(guards), 1)

    def test_evidence_check_catches_cargo_failure_and_compile_error_in_green_file(self):
        self.assertTrue(suite_check.failed_run("test classify_at_limit ... FAILED"))
        self.assertTrue(suite_check.failed_run("test result: FAILED. 1 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out"))
        self.assertTrue(suite_check.failed_run("error[E0308]: mismatched types"))
        self.assertTrue(suite_check.failed_run("error: could not compile `gauges` (lib test)"))
        self.assertFalse(suite_check.failed_run("error: user-facing app message inside passing test"))
        self.assertEqual(evidence_check.first_failed(CARGO_FAIL_OUTPUT), 3)
        self.assertEqual(evidence_check.first_failed(CARGO_COMPILE_ERR), 2)
        self.assertIsNone(evidence_check.first_failed(MULTI_TARGET_OK))


class CompileSafeMutantTest(unittest.TestCase):
    def test_mutant_check_rejects_compile_error_even_if_ruled(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = toy.build(tmp)
            inc = os.path.dirname(os.path.join(tmp, t["req"]))
            ev = os.path.join(inc, "evidence")
            os.makedirs(ev, exist_ok=True)
            lines = ["mutant-run: 5 mutant(s)"]
            for i in toy.IDS[:-1]:
                lines += [f"{i}: KILLED", "    FAILED (failures=1)", ""]
            lines += [f"{toy.IDS[-1]}: COMPILE-ERROR", "    error[E0308]: mismatched types", ""]
            with open(os.path.join(ev, "mutants.txt"), "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            gaps, n, killed, ruled = mutant_check.check(inc)
            self.assertEqual((n, killed, ruled), (5, 4, 0))
            self.assertTrue(any("COMPILE-ERROR" in g for g in gaps), gaps)

    def test_mutant_runner_template_scores_compile_error_and_ignores_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = os.path.join(tmp, "src")
            os.makedirs(pkg)
            with open(os.path.join(pkg, "lib.rs"), "w", encoding="utf-8") as f:
                f.write("pub fn ok() -> i32 { 1 }\n")
            # Put a fake target/ sentinel that must NOT be copied into scratch
            tgt = os.path.join(tmp, "target")
            os.makedirs(tgt)
            with open(os.path.join(tgt, "huge.bin"), "w", encoding="utf-8") as f:
                f.write("should not be copied")

            runner = os.path.join(tmp, "run_mut.py")
            with open(os.path.join(SCRIPTS, "mutant_runner_template.py"), encoding="utf-8") as f:
                tpl = f.read()
            # Compile check fails when mutated text holds "BROKEN"; test passes when unmutated and target/ is absent
            comp_py = (
                "import os, sys; "
                "assert not os.path.exists('target'), 'target copied'; "
                "s = open('src/lib.rs').read(); "
                "sys.exit(101 if 'BROKEN' in s else 0)"
            )
            test_py = (
                "import sys; s = open('src/lib.rs').read(); "
                "sys.exit(0 if '1' in s else 1)"
            )
            tpl = tpl.replace('PACKAGE = "<package>"', 'PACKAGE = "src"')
            tpl = tpl.replace(
                'TEST_ARGV = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]',
                f'TEST_ARGV = [sys.executable, "-c", {test_py!r}]'
            )
            tpl = tpl.replace(
                'COMPILE_ARGV = []  # e.g. ["cargo", "test", "--no-run"] for compiled Rust crates',
                f'COMPILE_ARGV = [sys.executable, "-c", {comp_py!r}]'
            )
            tpl = tpl.replace(
                '("R-<ID>-001", "<module>.py", "<text to replace>", "<replacement>"),',
                '("R-RS-001", "lib.rs", "{ 1 }", "{ BROKEN }"), ("R-RS-002", "lib.rs", "1", "2"),'
            )
            with open(runner, "w", encoding="utf-8") as f:
                f.write(tpl)
            out_txt = os.path.join(tmp, "mutants.txt")
            p = subprocess.run([sys.executable, "-I", "-B", runner, out_txt], cwd=tmp,
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            with open(out_txt, encoding="utf-8") as f:
                text = f.read()
            self.assertIn("R-RS-001: COMPILE-ERROR", text)
            self.assertIn("R-RS-002: KILLED", text)

    @unittest.skipUnless(shutil.which("cargo"), "cargo not installed")
    def test_real_cargo_crate_with_suite_check_and_compile_error_mutant(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "src"))
            with open(os.path.join(tmp, "Cargo.toml"), "w", encoding="utf-8") as f:
                f.write('[package]\nname = "mini_g"\nversion = "0.1.0"\nedition = "2021"\n')
            with open(os.path.join(tmp, "src", "lib.rs"), "w", encoding="utf-8") as f:
                f.write(
                    "pub fn classify(r: f64, lim: f64) -> &'static str {\n"
                    "    if r >= lim { \"HIGH\" } else { \"OK\" }\n"
                    "}\n"
                    "#[cfg(test)]\nmod tests {\n    use super::*;\n"
                    "    #[test] fn t_limit() { assert_eq!(classify(50.0, 50.0), \"HIGH\"); }\n"
                    "}\n"
                )
            inc = os.path.join(tmp, ".dev-flow", "inc-1")
            os.makedirs(inc)
            with open(os.path.join(inc, "suite.json"), "w", encoding="utf-8") as f:
                json.dump({"argv": ["cargo", "test"], "form": "cargo", "stream": "stdout"}, f)
            old = os.getcwd()
            try:
                os.chdir(tmp)
                tests, skipped, expected, gaps = suite_check.check([inc], 120)
            finally:
                os.chdir(old)
            self.assertEqual((tests, skipped, expected, gaps), (1, 0, 0, []))


if __name__ == "__main__":
    unittest.main()
