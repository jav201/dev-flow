"""The implementer's own unit tests of evidence_check.py and of the pytest items of suite_check.py (increment h3, group G2).

They run the graph's examples of each node that needs no other group's code; the testers' modules judge the requirements.
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, os.pardir, "scripts"))
sys.path.insert(0, HERE)
import evidence_check as ev  # noqa: E402
import suite_check as sc  # noqa: E402
import kept_check_base as kb  # noqa: E402

FAILED_FIX = ev.FAILED_FIX
INC = ".dev-flow/v2/inc-1"


class Items(unittest.TestCase):
    def test_items_sum_and_count_failed_words(self):
        self.assertEqual(sc.pytest_items("1 failed, 2 passed, 1 failed"), ({"failed": 2, "passed": 2}, True))
        self.assertEqual(sc.pytest_items("3 passed"), ({"passed": 3}, False))
        self.assertEqual(sc.pytest_items("2 passed, 1 subtest failed, 1 subtest xfailed"),
                         ({"passed": 2, "subtest failed": 1, "subtest xfailed": 1}, True))
        self.assertEqual(sc.pytest_items("0 failed, 2 errors"), ({"failed": 0, "errors": 2}, True))
        self.assertEqual(sc.pytest_items("1 error"), ({"error": 1}, True))
        self.assertEqual(sc.pytest_items("0 failed, 0 errors, 0 error"), ({"failed": 0, "errors": 0, "error": 0}, False))

    def test_failed_run_true_and_false(self):
        for line in ("FAILED (failures=1)", "FAILED", "  FAILED (errors=2)  ", "\x1b[31mFAILED (failures=1)\x1b[0m",
                     "\ufeffFAILED (failures=1)", "= 1 failed, 3 passed in 0.20s =", "\x1b[31m= 2 errors in 1.02s =\x1b[0m",
                     "1 error in 0.50s", "= 2 passed, 1 subtest failed in 0.12s =", "result: 1 failed, 2 passed in 0.10s",
                     "1 failed in 0.10s", "FAI\ufeffLED (failures=1)"):
            with self.subTest(line=line):
                self.assertTrue(sc.failed_run(line))
        for line in ("OK (skipped=1)", "FAILED: see the log", "case_x ... FAILED", "= 3 passed, 1 xfailed in 0.10s =",
                     "= 0 failed, 3 passed in 0.10s =", "", "run x1 failed in 0.10s", "1 failed in 0.10sec",
                     "= 2 passed, 1 subtest xfailed in 0.12s =", "= 2 passed, 1 big subtest failed in 0.12s =",
                     "Ran 1 test in 0.01s", "step\u200bFAILED (failures=1)"):
            with self.subTest(line=line):
                self.assertFalse(sc.failed_run(line))

    def test_a_long_line_of_items_with_no_time_is_linear(self):
        self.assertFalse(sc.failed_run("1 passed, " * 104858))

    def test_count_pytest_reads_two_word_items(self):
        self.assertEqual(sc.count_pytest("..\n= 2 passed, 1 skipped in 0.10s =\n"), (2, 1, 0, ""))
        self.assertEqual(sc.count_pytest("..\n= 2 passed, 2 subtests passed in 0.10s =\n"), (2, 0, 0, ""))
        fault = "pytest's summary line reports 1 failed or error item(s): a failed run is no pass whatever the exit code"
        self.assertEqual(sc.count_pytest("F.\n= 1 failed, 1 passed in 0.10s =\n"), (0, 0, 0, fault))
        self.assertEqual(sc.count_pytest("= 2 passed, 1 subtest failed in 0.12s =\n"), (0, 0, 0, fault))
        notsummary = "the last line of stdout is not pytest's summary line"
        for text in ("1 passed in 0.10s\ncollected\n", "= 2 passed, 1 big subtest failed in 0.12s =\n", "result: 1 failed, 2 passed in 0.10s\n"):
            self.assertEqual(sc.count_pytest(text), (0, 0, 0, notsummary))


class Names(unittest.TestCase):
    def test_pass_named(self):
        for rel in ("green-e5.txt", "int-green2-a.txt", "E5-PASSED.log", "passing/run.txt", ".green-e5.txt", "green-house.txt", "x\udcffgreen.txt"):
            self.assertTrue(ev.pass_named(rel), rel)
        for rel in ("red-then-green.txt", "green-after-failed.txt", "fail-then-green/run.txt", "RED/green.txt", "mutants-pass3.txt", "ok.txt",
                    "export-ok.txt", "greenhouse.txt", "GreenRun.txt", "gr\u00fcn.txt", "run.txt", "notes.md"):
            self.assertFalse(ev.pass_named(rel), rel)


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.top = os.path.realpath(tmp.name)
        os.makedirs(os.path.join(self.top, INC))

    def put(self, rel, data=b""):
        path = os.path.join(self.top, INC, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        return f"{INC}/{rel}"

    def gap(self, rel, line):
        return f"{ev.PREFIX}{INC}/{rel}:{line}: {FAILED_FIX}"

    def test_judge_file_line_numbers(self):
        cases = ((b"Ran 2 tests in 0.010s\n\nFAILED (failures=1)\nRan 2 tests in 0.010s\n\nOK\n", 3), (b"\xef\xbb\xbfFAILED (errors=1)\n", 1),
                 (b"step 1\rstep 2\rFAILED (failures=1)\r\nOK\n", 1), (b"a\n\x1b[31m= 1 failed, 3 passed in 0.20s =\x1b[0m\n", 2),
                 (b"\xff\xfe\n   FAILED (failures=1)   \n", 2), (b"FAILED (" + b"x" * 100000 + b")\n", 1),
                 (b"FAILED (failures=1)\nFAILED (failures=2)\n", 1), (b"Ran 1 test in 0.01s\n\nOK\n\xef\xbb\xbfFAILED (failures=1)\n", 4),
                 (b"ok\xe2\x80\xa8FAILED (failures=1)\n", 1))
        for n, (data, number) in enumerate(cases):
            with self.subTest(case=n):
                path = self.put("green.txt", data)
                self.assertEqual(ev.judge_file(self.top, path), (True, f"{ev.PREFIX}{path}:{number}: {FAILED_FIX}"))

    def test_judge_file_passes_and_faults(self):
        for data in (b"FAILED: see the log\n= 3 passed, 1 xfailed in 0.10s =\nOK\n", b"a" * ev.LIMIT, b"=" * ev.LIMIT, b"\n" * ev.LIMIT,
                     b"step\xe2\x80\x8bFAILED (failures=1)\n"):
            with self.subTest(size=len(data)):
                self.assertEqual(ev.judge_file(self.top, self.put("green.txt", data)), (False, None))
        tail = f", {ev.UNJUDGED}"
        path = f"{INC}/green.txt"
        self.put("green.txt", "FAILED (failures=1)".encode("utf-16"))
        self.assertEqual(ev.judge_file(self.top, path), (False, f"{ev.PREFIX}{path}: named as a pass and holds a NUL byte{tail}"))
        self.put("green.txt", b"a" * (ev.LIMIT + 1))
        self.assertEqual(ev.judge_file(self.top, path)[1], f"{ev.PREFIX}{path}: named as a pass and exceeds the 1048576-byte size limit{tail}")
        self.assertEqual(ev.judge_file(self.top, f"{INC}/gone.txt")[1], f"{ev.PREFIX}{INC}/gone.txt: named as a pass and cannot be read{tail}")

    @unittest.skipUnless(hasattr(os, "mkfifo") and hasattr(os, "symlink"), "needs FIFOs and symbolic links")
    def test_a_link_and_a_fifo_are_never_read(self):
        self.put("copy.txt", "OK\n")
        os.symlink(os.path.join(self.top, INC, "copy.txt"), os.path.join(self.top, INC, "a-link"))
        os.mkfifo(os.path.join(self.top, INC, "green.txt"))
        files, faults = ev.folder_files(self.top, INC)
        self.assertEqual(files, [f"{INC}/copy.txt"])
        keep = "keep only regular files and folders in the increment folder"
        self.assertEqual(sorted(faults), [(f"{INC}/a-link", f"{ev.PREFIX}{INC}/a-link: is a symbolic link: {keep}"),
                                          (f"{INC}/green.txt", f"{ev.PREFIX}{INC}/green.txt: is not a regular file or a folder: {keep}")])
        self.assertEqual(ev.judge_file(self.top, f"{INC}/green.txt")[0], False)

    def test_folder_files_and_judge_counts(self):
        self.put("notes.md", "x")
        self.put("evidence/green-e5.txt", "x\nFAILED (failures=1)\n")
        self.put(".hidden/x.txt")
        self.put("red-e5.txt", "FAILED (failures=2)\n")
        files, faults = ev.folder_files(self.top, INC)
        self.assertEqual(files, [f"{INC}/{n}" for n in (".hidden/x.txt", "evidence/green-e5.txt", "notes.md", "red-e5.txt")])
        self.assertEqual(faults, [])
        counts, lines = ev.judge(self.top, INC)
        self.assertEqual(counts, {"evidence_files": 4, "pass_named": 1, "failed_runs": 1})
        self.assertEqual(lines, [self.gap("evidence/green-e5.txt", 2)])

    def test_a_missing_increment_folder_is_one_line(self):
        counts, lines = ev.judge(self.top, ".dev-flow/v2/inc-9")
        self.assertEqual(counts, {"evidence_files": 0, "pass_named": 0, "failed_runs": 0})
        self.assertEqual(lines, [f"{ev.PREFIX}.dev-flow/v2/inc-9: is not a folder of the work tree"])

    def unwind(self, deep):
        """Remove the deep folders from the bottom, since shutil's own removal recurses once per level."""
        for name in sorted(os.listdir(deep)):
            os.remove(os.path.join(deep, name))
        while deep != os.path.join(self.top, INC):
            os.rmdir(deep)
            deep = os.path.dirname(deep)

    def test_a_deep_tree_of_pass_named_files_is_judged_in_time(self):
        deep = os.path.join(self.top, INC)
        for _ in range(1500):
            deep = os.path.join(deep, "d")
            os.mkdir(deep)
        self.addCleanup(self.unwind, deep)
        for n in range(1, 101):
            with open(os.path.join(deep, f"green-{n}.txt"), "wb") as f:
                f.write(b"OK\n")
        counts, lines = ev.judge(self.top, INC)
        self.assertEqual((counts, lines), ({"evidence_files": 100, "pass_named": 100, "failed_runs": 0}, []))


class Main(kb.KeptRepo):
    def test_main_through_a_repository(self):
        self.write(f"{kb.INC_DIR}/evidence/green-e4.txt", "Ran 3 tests in 0.010s\n\nOK\n")
        self.write(f"{kb.INC_DIR}/evidence/green-x.txt", "a\nb\nc\nd\nFAILED (failures=1)\n")
        code, out = self.evidence("--batch", kb.BATCH, "--inc", kb.INC)
        self.assertEqual(code, 1)
        self.assertEqual(out[0], f"{ev.PREFIX}{kb.INC_DIR}/evidence/green-x.txt:5: {FAILED_FIX}")
        self.assertEqual(out[1], 'COUNTS {"evidence_files": 3, "pass_named": 2, "failed_runs": 1}')
        self.assertEqual(out[2], "evidence_check: 3 file(s), 2 named as a pass, 1 with a failed run, 1 gap(s) · FAIL")

    def test_usage_and_base_faults(self):
        for argv in (["--batch", kb.BATCH], [f"--batch={kb.BATCH}", "--inc", kb.INC], ["--help"], ["--batch", kb.BATCH, "--inc", kb.INC, "x"]):
            code, out = self.evidence(*argv)
            self.assertEqual((code, out, self.last.stderr), (2, [], f"{ev.USAGE}\n"))
        code, out = self.evidence("--batch", kb.BATCH, "--inc", "inc-9")
        self.assertEqual((code, out[0]), (1, f"{ev.PREFIX}base: {kb.BATCH}/inc-9: is not a row of the plan"))

    def evidence(self, *argv):
        script = os.path.join(kb.SCRIPTS, "evidence_check.py")
        self.last = subprocess.run([sys.executable, "-I", "-B", script, *argv], cwd=self.root, env=self.env, capture_output=True,
                                   text=True, encoding="utf-8", timeout=60)
        return self.last.returncode, self.last.stdout.split("\n")[:-1]


if __name__ == "__main__":
    unittest.main()
