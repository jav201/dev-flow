"""trace_check --stage and the runner copy (I2, phase 1). Every test breaks one thing in an invented toy project and
expects that check, by name and subject, with the exit code; each break has a known-good twin (the unbroken toy) that
must pass, so a check that skips what it cannot place and prints PASS would be caught (REC-1, E5-3, F21; P2; F5)."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SKILL = os.path.normpath(os.path.join(HERE, os.pardir))
TRACE = os.path.join(SKILL, "scripts", "trace_check.py")
RUNNER = os.path.join(SKILL, "scripts", "run_checks.py")
import toy  # noqa: E402
import toy_full  # noqa: E402
from scan_check_base import toy_suite_waived  # noqa: E402


class Toy:
    """Mixin: a fresh toy project per test, and helpers to break it and run trace_check on it."""

    PRIOR = None  # a tuple of stage ids: the toy is then the full toy with those stages already run and passed

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.t = self.build_toy(self.root)
        self.req = self.t["req"]
        self.inc = os.path.dirname(self.req)

    def sh(self, argv):
        p = subprocess.run(argv, cwd=self.root, capture_output=True, text=True, encoding="utf-8", env=toy.isolated_env())
        return p.returncode, p.stdout, p.stderr

    def build_toy(self, root):
        return toy.build(root) if self.PRIOR is None else toy_full.prepared(root, self.PRIOR)

    def stage_run(self, stage, *extra):
        """One stage through the shipped runner, on the full toy (PRIOR set)."""
        return toy_full.stage(self.root, self.t, stage, toy_full.standin(), *extra)

    def trace(self, *args, req=True):
        return self.sh([sys.executable, "-I", TRACE] + (["--req", self.req] if req else []) + list(args))

    def e5(self, *extra):
        return self.trace("--stage", "E5", "--base", self.t["base"], "--src", self.t["src"], *extra)

    def edit(self, rel, fn):
        path = os.path.join(self.root, rel)
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        new = fn(text)
        self.assertNotEqual(new, text, f"the edit changed nothing in {rel}")
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(new)

    def commit_only(self, rel):
        """Commit the edited file `rel` alone (the record is read from the commit); other staged work stays staged."""
        self.sh(list(toy.GIT) + ["commit", "-q", "-m", "edit " + rel, "--", rel])

    def gap(self, out, check, *needles):
        lines = [x for x in out.splitlines() if x.startswith(check + " ") and all(n in x for n in needles)]
        self.assertTrue(lines, f"no {check} line holding {needles} in:\n{out}")


class E1Stage(Toy, unittest.TestCase):
    def test_e1_passes_and_names_only_us(self):
        """E1 / REC-1 (F21): the toy passes and the summary says only US ran."""
        code, out, _ = self.trace("--stage", "E1")
        self.assertEqual(code, 0, out)
        self.assertIn("checks run: US,", out)
        self.assertNotRegex(out, r"checks run:[^\n]*(CASE|TEST|SLICE|EVID|VALID)")

    def test_e1_does_not_need_cases_or_tests(self):
        """E1 / E1-12: at E1 a requirement with no case and no test is not a gap; a stage that read them would block E1."""
        os.remove(os.path.join(self.root, self.inc, "02-test-cases-core.md"))
        shutil.rmtree(os.path.join(self.root, "tests"))
        code, out, _ = self.trace("--stage", "E1")
        self.assertEqual(code, 0, out)

    def test_e1_without_any_story_fails(self):
        """REC-1 / F21: a file with no story definition passed US silently; under --stage it is a gap."""
        self.edit(self.req, lambda t: re.sub(r"(?m)^\*\*US-\d\.\*\*.*\n", "", t))
        code, out, _ = self.trace("--stage", "E1")
        self.assertEqual(code, 1, out)
        self.gap(out, "US", "no user story is defined")

    def test_no_story_without_stage_is_legacy(self):
        """REC-1: without --stage the output is unchanged (no 'no user story' line), so the 15 legacy tests keep their meaning."""
        self.edit(self.req, lambda t: re.sub(r"(?m)^\*\*US-\d\.\*\*.*\n", "", t))
        code, out, _ = self.trace()
        self.assertEqual(code, 0, out)
        self.assertNotIn("no user story", out)

    def test_e1_story_no_requirement_names(self):
        """REC-1 / F21: a story that no active requirement names is a US gap, exit 1."""
        self.edit(self.req, lambda t: t.replace("## Requirements", "**US-3.** As an operator, I want a hum.\n\n## Requirements"))
        code, out, _ = self.trace("--stage", "E1")
        self.assertEqual(code, 1, out)
        self.gap(out, "US", "US-3", "named by no active requirement")


class E5Stage(Toy, unittest.TestCase):
    def test_e5_passes_and_names_five_checks(self):
        """E5-3 / F-R2: the toy passes; the summary names the five trace checks and no VALID (valid_check.py owns the record)."""
        code, out, _ = self.e5()
        self.assertEqual(code, 0, out)
        self.assertIn("checks run: US, CASE, TEST, SLICE, EVID,", out)
        self.assertNotIn("VALID", out)

    def test_e5_requirement_without_case(self):
        """E5 CASE: a requirement with no case row is reported by name."""
        self.edit(os.path.join(self.inc, "02-test-cases-core.md"), lambda t: t.replace("| R-GAUGE-003/1 | Verify R-GAUGE-003 | test_r_gauge_003 | full |\n", ""))
        code, out, _ = self.e5()
        self.assertEqual(code, 1, out)
        self.gap(out, "CASE", "R-GAUGE-003")

    def test_e5_requirement_without_test(self):
        """E5 TEST: a requirement no test names is reported by name."""
        self.edit("tests/test_gauges.py", lambda t: t.replace("r_gauge_002", "other"))
        code, out, _ = self.e5()
        self.assertEqual(code, 1, out)
        self.gap(out, "TEST", "R-GAUGE-002")

    def test_e5_changed_file_not_named(self):
        """E5 SLICE: a changed source file the requirements do not name is reported by path."""
        self.edit(self.req, lambda t: t.replace("gaugekit/dial.py", "gaugekit/gone.py"))
        code, out, _ = self.e5()
        self.assertEqual(code, 1, out)
        self.gap(out, "SLICE", "gaugekit/dial.py", "no requirement file names it")

    def test_e5_src_without_change_fails(self):
        """E5 SLICE (F5): a --src path with no change inspected nothing; it fails instead of passing."""
        code, out, _ = self.trace("--stage", "E5", "--base", self.t["base"], "--src", "gaugekit/pipeline.py")
        self.assertEqual(code, 1, out)
        self.gap(out, "SLICE", "no file under gaugekit/pipeline.py changed since")

    def test_e5_evidence_not_committed(self):
        """E5 EVID (REC-3): a cited evidence file that is not tracked by git is reported."""
        self.sh(list(toy.GIT) + ["rm", "-q", "--cached", self.inc + "/evidence/green.txt"])
        code, out, _ = self.e5()
        self.assertEqual(code, 1, out)
        self.gap(out, "EVID", "evidence/green.txt", "not committed")

    def test_no_requirement_exits_2_in_stage_mode(self):
        """A file with no requirement exits 2 in every mode, stage included (the runner counts any non-zero as failed)."""
        self.edit(self.req, lambda t: t.replace("R-GAUGE", "X-GAUGE"))
        for args in (("--stage", "E1"), ()):
            with self.subTest(args=args):
                self.assertEqual(self.trace(*args)[0], 2)


class Usage(Toy, unittest.TestCase):
    def test_usage_errors_exit_2(self):
        """Every option the stage would ignore is refused (exit 2), never ignored; unknown stage too."""
        base, src = self.t["base"], self.t["src"]
        bad = [("--stage", "E5"), ("--stage", "E1", "--ids", "R-*"), ("--stage", "E1", "--canon", "X"),
               ("--stage", "E1", "--base", base, "--src", src), ("--stage", "E1", "--fixes", "X"), ("--stage", "E9")]
        for args in bad:
            with self.subTest(args=args):
                code, out, _ = self.trace(*args, "--counts")
                self.assertEqual(code, 2)
                self.assertNotIn("COUNTS", out)

    def test_e5_without_base_but_src_exits_2(self):
        """E5 needs both --base and --src: one alone is refused."""
        self.assertEqual(self.trace("--stage", "E5", "--src", self.t["src"])[0], 2)


class Counts(Toy, unittest.TestCase):
    def last(self, out):
        line = out.splitlines()[-1]
        self.assertTrue(line.startswith("COUNTS "), out)
        return json.loads(line[len("COUNTS "):])

    def test_counts_e1_pass(self):
        """--counts: E1 pass is 1 link, 0 gaps, with exactly those two keys."""
        code, out, _ = self.trace("--stage", "E1", "--counts")
        self.assertEqual((code, self.last(out)), (0, {"links": 1, "gaps": 0}))

    def test_counts_e5_two_gaps(self):
        """--counts: E5 with a CASE gap and a TEST gap is 5 links, 2 gaps (a constant 0 would hide a failing gate)."""
        self.edit(os.path.join(self.inc, "02-test-cases-core.md"), lambda t: t.replace("| R-GAUGE-003/1 | Verify R-GAUGE-003 | test_r_gauge_003 | full |\n", ""))
        self.edit("tests/test_gauges.py", lambda t: t.replace("r_gauge_002", "other"))
        code, out, _ = self.e5("--counts")
        self.assertEqual((code, self.last(out)), (1, {"links": 5, "gaps": 2}))

    def test_no_counts_line_without_flag(self):
        """--counts is opt-in: no COUNTS line otherwise."""
        self.assertNotIn("COUNTS", self.trace("--stage", "E1")[1])


class Runner(Toy, unittest.TestCase):
    PRIOR = ("E0", "E1", "E2", "E4")

    def runner(self, *args):
        return self.sh([sys.executable, "-X", "utf8", "-I", RUNNER, "--skill", SKILL, *args])

    def stage(self, stage, *extra):
        return self.stage_run(stage, *extra)

    def test_runner_copy_matches_record(self):
        """P2: the three runner modules equal the sha256 recorded in checks.json (CRLF normalised); a copy changed by one byte differs."""
        with open(os.path.join(SKILL, "checks.json"), encoding="utf-8") as f:
            want = json.load(f)["runner"]["sha256"]
        self.assertEqual(sorted(want), ["scripts/run_checks.py", "scripts/stage_record.py", "scripts/stage_spec.py"])
        for rel, digest in want.items():
            with self.subTest(file=rel):
                with open(os.path.join(SKILL, *rel.split("/")), "rb") as f:
                    got = hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()
                self.assertRegex(digest, r"^[0-9a-f]{64}$")
                self.assertEqual(got, digest)

    def test_runner_copy_changed_by_one_byte_differs(self):
        """P2: the pin is evidence only if one appended byte in any of the three copies breaks its recorded hash."""
        with open(os.path.join(SKILL, "checks.json"), encoding="utf-8") as f:
            want = json.load(f)["runner"]["sha256"]
        for rel, digest in want.items():
            with self.subTest(file=rel):
                with open(os.path.join(SKILL, *rel.split("/")), "rb") as f:
                    data = f.read()
                self.assertEqual(hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest(), digest)
                self.assertNotEqual(hashlib.sha256((data + b"#").replace(b"\r\n", b"\n")).hexdigest(), digest)

    def test_list_names_stages(self):
        """F5: the stages exist and are wired: E1 has 4 checks, E5 has 12 (the suite again, the lint again, trace, valid, cases, rulings, the scan, guards, tests, handbacks, evidence and the committed tree), END has 6 (the last is the committed tree)."""
        code, out, _ = self.runner("--list")
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"(?m)^E1\t.*\t4 check\(s\)$")
        self.assertRegex(out, r"(?m)^E5\t.*\t13 check\(s\)$")
        self.assertRegex(out, r"(?m)^END\t.*\t7 check\(s\)$")

    def test_argv_scripts_exist(self):
        """F5: a checks.json argv naming a script that is not in the folder would be a check that never ran."""
        with open(os.path.join(SKILL, "checks.json"), encoding="utf-8") as f:
            stages = json.load(f)["stages"]
        named = [a for s in stages.values() for c in s["checks"] for a in c["argv"] if a.startswith("{skill}/scripts/")]
        self.assertTrue(named)
        for a in named:
            with self.subTest(script=a):
                self.assertTrue(os.path.isfile(os.path.join(SKILL, a[len("{skill}/"):])))

    def test_e5_through_runner_passes(self):
        """F5 / E5-3, F-R2, F-T4, R-TAN-004: the shipped surface runs the thirteen E5 checks and reports PASS with the combined counts including rulings."""
        code, out, _ = self.stage("E5")
        self.assertEqual(code, 0, out)
        self.assertRegex(out.splitlines()[-1], r"^dev-flow E5 inc-1 Validate · checks 13 ran · 13 pass · 0 fail · tests 2 · skipped 0 · expected 0 · us 2 · req 5 · ears 5 · slice 3 · warnings 0 · links 5 · gaps 0 · sections 5 · evidence \d+ · cases 5 · findings 0 · major 0 · ruled 0 · py_files 0 · comments 0 · comments_allowed 0 · comments_ruled 0 · scanned \d+ · patterns 0 · waived " + str(toy_suite_waived()) + " · guards 0 · guard_tests 0 · guards_removed 0 · changed 2 · importers 1 · importer_tests 2 · tests_removed 0 · unparsed 0 · handbacks 1 · not_run 1 · evidence_files \\d+ · pass_named 1 · failed_runs 0 · uncommitted 0 · allowed 0 · after E4 · PASS$")

    def test_e5_through_runner_fails_without_not_run(self):
        """E5-3 / F21: a record without its Not run section turns the runner's last line to FAIL and shows the VALID line."""
        self.edit(os.path.join(self.inc, "04-validation.md"), lambda t: t.split("## Not run")[0])
        code, out, _ = self.stage("E5")
        self.assertEqual(code, 1, out)
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        self.gap(out.replace("    ", ""), "VALID", "section Not run is missing")

    def test_missing_arg_exits_2(self):
        """A placeholder with no value is never a pass: no src given, the runner refuses. (base is no argument since DF-1.)"""
        code, out, err = self.runner("--stage", "E5", "--workdir", self.root, "--arg", "batch=" + self.t["batch"], "--arg", "inc=" + self.t["inc"],
                                     "--arg", "model=toy-model")
        self.assertEqual(code, 2, out + err)
        self.assertNotIn("PASS", out)


if __name__ == "__main__":
    unittest.main()
