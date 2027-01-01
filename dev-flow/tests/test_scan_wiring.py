"""The scan check on the stage line: the entries E4-scan, E5-scan and END-scan of checks.json, each stage of the toy chain running
and passing its scan, failing on it alone when the toy gains one finding, a waiver in the toy's rulings record, and the helper
toy.suite_waiver that the three fixture builders use for the interpreter path they write into suite.json."""
import json
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eval_canon_state  # noqa: E402
import eval_states  # noqa: E402
import toy  # noqa: E402
import toy_full  # noqa: E402
from scan_check_base import BATCH, INC, NAME, ScanRepo, counts, home, toy_suite_waived  # noqa: E402

SKILL = toy_full.SKILL
SUITE = f"{BATCH}/{INC}/suite.json"
RULINGS = f"{BATCH}/{INC}/03-rulings.md"
SCAN_ARGV = ["{python}", "-I", "-B", "{skill}/scripts/scan_check.py", "--batch", "{batch}"]
IDS = {"E4": ["E4-suite", "E4-trace", "E4-cases", "E4-mutants", "E4-red-base", "E4-scan", "E4-comments"],
       "E5": ["E5-suite", "E5-req-lint", "E5-trace", "E5-valid", "E5-cases", "E5-rulings", "E5-comments", "E5-scan",
              "E5-red-base", "E5-guards", "E5-tests", "E5-handbacks", "E5-evidence", "E5-tree"],
       "END": ["END-suite", "END-records", "END-trace", "END-canon", "END-comments", "END-scan", "END-tree"]}
PRIOR = {"E4": ("E0", "E1", "E2"), "E5": ("E0", "E1", "E2", "E4"), "END": ("E0", "E1", "E2", "E3", "E4", "E5")}
WAIVER_FORM = re.compile(r"^Scan: HOME `([^`]+)` \(([1-9][0-9]*)\) \u2014 (.+)\.$")


def checks_of(stage):
    with open(os.path.join(SKILL, "checks.json"), encoding="utf-8") as f:
        return json.load(f)["stages"][stage]["checks"]


def interpreter(shape="posix"):
    """An interpreter path under a home folder, built at run time."""
    return home(shape, NAME, "/.venv/bin/python")


def suite_text(interp):
    return json.dumps({"argv": [interp, "-m", "unittest"], "form": "unittest", "stream": "stderr"}) + "\n"


def waiver_line(path, count):
    return f"Scan: HOME `{path}` ({count}) \u2014 the note names a home path on purpose here."


class Entries(unittest.TestCase):
    def entry(self, stage):
        """The check list of the stage must be the ids of IDS in their order, the scan among them once; -> the scan entry (by id:
        E5 runs five checks after its scan, END one, E4 none)."""
        checks = checks_of(stage)
        self.assertEqual([c["id"] for c in checks], IDS[stage])
        scans = [c for c in checks if c["id"] == f"{stage}-scan"]
        self.assertEqual(len(scans), 1)
        self.assertTrue(scans[0]["proves"].strip())
        return scans[0]

    def test_e4_scan_is_the_last_check_of_e4(self):
        """R-H060-020/1: without E4-scan the stage that builds the work never reads a home path in it."""
        self.assertEqual(self.entry("E4")["argv"], SCAN_ARGV)

    def test_e5_scan_precedes_the_guards_tests_handbacks_evidence_and_tree_checks(self):
        """R-H060-020/2: without E5-scan a record or a fix added after E4 is never read; the guards, tests, hand-back, evidence and tree checks follow it."""
        self.assertEqual(self.entry("E5")["argv"], SCAN_ARGV)
        self.assertEqual([c["id"] for c in checks_of("E5")][-7:], ["E5-scan", "E5-red-base", "E5-guards", "E5-tests", "E5-handbacks", "E5-evidence", "E5-tree"])

    def test_end_scan_precedes_the_tree_check_of_end(self):
        """R-H060-020/3: without END-scan a waiver whose findings changed after E5 still passes."""
        self.assertEqual(self.entry("END")["argv"], SCAN_ARGV)

    def test_every_scan_argv_runs_isolated_without_bytecode(self):
        """R-H060-020/4: a scan without -I reads the interpreter's user folder, and one without -B writes bytecode into the skill."""
        for stage in IDS:
            with self.subTest(stage=stage):
                self.assertEqual(self.entry(stage)["argv"][:3], ["{python}", "-I", "-B"])

    def test_every_scan_argv_takes_the_batch_alone(self):
        """R-H060-020/5: the scan has one scope; an increment argument would make the verdict depend on which stage asks."""
        for stage in IDS:
            with self.subTest(stage=stage):
                self.assertEqual(self.entry(stage)["argv"][3:], ["{skill}/scripts/scan_check.py", "--batch", "{batch}"])
                self.assertTrue(os.path.isfile(os.path.join(SKILL, "scripts", "scan_check.py")))


class Chain(unittest.TestCase):
    def prepared(self, stage):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = os.path.join(tmp.name, "toy")
        os.makedirs(self.root)
        self.t = toy_full.prepared(self.root, PRIOR[stage])
        return self.run_stage

    def run_stage(self, stage):
        return toy_full.stage(self.root, self.t, stage, toy_full.standin())

    def edit_rulings(self, line):
        with open(os.path.join(self.root, RULINGS), "a", encoding="utf-8", newline="\n") as f:
            f.write(f"\n{line}\n")

    def failing(self, out):
        return [x.split()[1] for x in out.splitlines() if x.startswith("FAIL ")]

    def test_each_stage_of_the_chain_runs_its_scan_check(self):
        """R-H060-020/6: the whole toy chain passes with the scan as the last check of E4, E5 and END, and the summary counts it."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = os.path.join(tmp.name, "toy")
        os.makedirs(self.root)
        self.t = toy_full.prepared(self.root, ())
        results = toy_full.run_all(self.root, self.t, toy_full.standin())
        for stage, (code, out, err) in zip(toy_full.STAGES, results):
            if stage not in IDS:
                continue
            with self.subTest(stage=stage):
                self.assertEqual((code, err), (0, ""), out)
                passed = [x.split()[1] for x in out.splitlines() if x.startswith("PASS ") and x.split()[1] != "requires"]
                self.assertEqual(passed, IDS[stage])
                self.assertIn(f"checks {len(IDS[stage])} ran", out.splitlines()[-1])
                self.assertRegex(out.splitlines()[-1], rf"scanned \d+ · patterns 0 · waived {toy_suite_waived()}")

    def test_a_finding_fails_the_stage_on_its_scan_check_alone(self):
        """R-H060-020/7: one home path in an untracked file of the toy fails each stage on its scan check and on no other."""
        for stage in IDS:
            with self.subTest(stage=stage):
                run = self.prepared(stage)
                with open(os.path.join(self.root, "notes.md"), "w", encoding="utf-8", newline="\n") as f:
                    f.write("see " + home() + "\n")
                toy_full.commit(self.root, "notes")  # committed, so the tree check at E5 and END stays out of this scan finding
                code, out, _ = run(stage)
                self.assertEqual(code, 1, out)
                self.assertEqual(self.failing(out), [f"{stage}-scan"], out)
                self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)

    def with_note_and_waiver(self, count):
        run = self.prepared("E4")
        with open(os.path.join(self.root, "notes.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write("see " + home() + "\n")
        self.edit_rulings(waiver_line("notes.md", count))
        return run("E4")

    def test_a_waiver_in_the_rulings_record_lets_the_stage_pass(self):
        """R-H060-020/8: the same finding with its exact waiver in the rulings record of the listed increment passes E4 and is counted."""
        code, out, err = self.with_note_and_waiver(1)
        self.assertEqual((code, err), (0, ""), out)
        self.assertRegex(out.splitlines()[-1], rf"waived {toy_suite_waived() + 1} · py_files 0 · comments 0 · comments_allowed 0 · comments_ruled 0 · after E2 · PASS$")

    def test_a_waiver_with_the_wrong_count_fails_the_stage_on_its_scan_check_alone(self):
        """R-H060-020/9: a waiver that covers 2 findings of a file holding 1 keeps the finding and fails the scan, not the suite."""
        code, out, _ = self.with_note_and_waiver(2)
        self.assertEqual(code, 1, out)
        self.assertEqual(self.failing(out), ["E4-scan"], out)

    def test_a_home_interpreter_in_the_toy_suite_passes_the_scan_with_its_waiver_and_fails_without(self):
        """R-H060-020/19: a toy suite.json that names an interpreter under a home folder is a finding; its waiver line from
        suite_waiver clears the scan (the suite itself cannot run that interpreter, so only the scan is asserted)."""
        text = suite_text(interpreter())
        for waived in (True, False):
            with self.subTest(waived=waived):
                run = self.prepared("E4")
                with open(os.path.join(self.root, SUITE), "w", encoding="utf-8", newline="\n") as f:
                    f.write(text)
                with open(os.path.join(self.root, RULINGS), "w", encoding="utf-8", newline="\n") as f:
                    f.write(toy_full.RULINGS)  # the toy's own suite waiver goes: only this subtest's waiver, if any, stays
                if waived:
                    self.edit_rulings(toy.suite_waiver(SUITE, text))
                out = run("E4")[1]
                self.assertRegex(out, r"(?m)^PASS E4-scan " if waived else r"(?m)^FAIL E4-scan ")


class GlobalIgnoreIsolation(ScanRepo):
    """The fixture's child processes read no git file of the operator's home folder: a global ignore file there would hide the
    files the scope tests write and judge."""

    def setUp(self):
        real_home = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(real_home.cleanup)
        os.makedirs(os.path.join(real_home.name, ".config", "git"))
        with open(os.path.join(real_home.name, ".config", "git", "ignore"), "w", encoding="utf-8", newline="\n") as f:
            f.write("*.md\n")
        env = {k: v for k, v in os.environ.items() if k != "XDG_CONFIG_HOME"}
        env["HOME"] = real_home.name
        patch = mock.patch.dict(os.environ, env, clear=True)
        patch.start()
        self.addCleanup(patch.stop)
        super().setUp()  # its first commit adds README.md and fails with nothing to commit when the ignore file reached git

    def test_a_markdown_file_is_still_judged_with_a_global_ignore_file_in_the_real_home(self):
        self.write("note.md", "see " + home() + "\n")
        code, out, _ = self.scan()
        self.assertEqual(code, 1, out)
        self.assertTrue(any(x.startswith("SCAN  note.md:1: HOME") for x in out), out)


class SuiteWaiver(ScanRepo):
    def test_suite_waiver_names_a_home_interpreter(self):
        """R-H060-020/10: the line the builders append has the waiver form, the suite path in a code span, the count and a reason."""
        line = toy.suite_waiver(SUITE, suite_text(interpreter()))
        found = WAIVER_FORM.match(line)
        self.assertTrue(found, line)
        self.assertEqual((found.group(1), found.group(2)), (SUITE, "1"))
        self.assertGreaterEqual(len([w for w in found.group(3).split() if any(c.isalpha() for c in w)]), 3)

    def test_suite_waiver_is_empty_without_a_home_path(self):
        """R-H060-020/11: a system interpreter and a placeholder home name are no finding, so no waiver line is written."""
        for interp in ("/usr/bin/python3.11", home("posix", "user", "/.venv/bin/python"), "python3"):
            with self.subTest(interp=interp):
                self.assertEqual(toy.suite_waiver(SUITE, suite_text(interp)), "")

    def test_suite_waiver_counts_the_doubled_backslash_shape(self):
        """R-H060-020/12: a Windows per-user interpreter, as JSON writes it with doubled backslashes, is one finding."""
        text = suite_text("C:" + "\\" + "Users" + "\\" + NAME + "\\" + "py.exe")
        self.assertIn("\\\\Users", text)
        self.assertRegex(toy.suite_waiver(SUITE, text), r"\(1\) \u2014 ")

    def test_suite_waiver_counts_line_by_line(self):
        """R-H060-020/13: two shapes on two lines are 2 findings, two on one line are 1, as the scan counts one finding per rule and line."""
        two_lines = interpreter() + "\n" + interpreter("mac") + "\n"
        one_line = interpreter() + " " + interpreter("mac") + "\n"
        self.assertRegex(toy.suite_waiver(SUITE, two_lines), r"\(2\) \u2014 ")
        self.assertRegex(toy.suite_waiver(SUITE, one_line), r"\(1\) \u2014 ")

    def test_suite_waiver_agrees_with_the_scan(self):
        """R-H060-020/14: the count the helper writes is the count the scan finds, so the waiver is neither short nor over."""
        for text, found in ((suite_text(interpreter()), 1), (interpreter() + "\n" + interpreter("mac") + "\n", 2)):
            with self.subTest(findings=found):
                self.write(SUITE, text)
                self.rulings(toy.suite_waiver(SUITE, text))
                code, out, _ = self.scan()
                self.assertEqual((code, counts(out)["waived"], counts(out)["gaps"]), (0, found, 0), out)


class Builders(unittest.TestCase):
    def folder(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(toy.rmtree_force, tmp)
        os.makedirs(os.path.join(tmp, "state"))
        return os.path.join(tmp, "state")

    def committed(self, root, rel):
        return toy._git(root, "show", f"HEAD:{rel}")

    def test_the_toy_builder_waives_a_home_interpreter_in_the_same_commit(self):
        """R-H060-020/15: toy_full.build with a home interpreter commits suite.json and its waiver line in one commit."""
        root = self.folder()
        with mock.patch.object(sys, "executable", interpreter()):
            toy_full.build(root)
        line = toy.suite_waiver(SUITE, self.committed(root, SUITE) + "\n")
        self.assertTrue(WAIVER_FORM.match(line), line)
        self.assertIn(line, self.committed(root, RULINGS))
        self.assertTrue(self.committed(root, RULINGS).startswith(toy_full.RULINGS.rstrip("\n")))
        files = toy._git(root, "show", "--name-only", "--format=", "HEAD").split("\n")
        self.assertIn(SUITE, files)
        self.assertIn(RULINGS, files)

    def test_the_toy_builder_writes_no_waiver_for_a_plain_interpreter(self):
        """R-H060-020/16: with an interpreter that is no home path the toy's rulings record stays as it was."""
        root = self.folder()
        with mock.patch.object(sys, "executable", "/usr/bin/python3.11"):
            toy_full.build(root)
        self.assertEqual(self.committed(root, RULINGS) + "\n", toy_full.RULINGS)

    def test_the_eval_states_suite_command_waives_a_home_interpreter(self):
        """R-H060-020/17: eval_states.suite_json appends the waiver to the rulings record of increment 2 and nothing else."""
        root = self.folder()
        rel = eval_states.INC + "03-rulings.md"
        for interp, waived in ((interpreter(), True), ("/usr/bin/python3.11", False)):
            with self.subTest(waived=waived):
                toy._write(root, rel, eval_states.T.RULINGS2)
                with mock.patch.object(sys, "executable", interp):
                    eval_states.suite_json(root)
                with open(os.path.join(root, rel), encoding="utf-8", newline="") as f:
                    text = f.read()
                self.assertTrue(text.startswith(eval_states.T.RULINGS2))
                tail = text[len(eval_states.T.RULINGS2):]
                self.assertEqual(bool(tail), waived)
                if waived:
                    self.assertTrue(WAIVER_FORM.match(tail.strip()), tail)

    def test_the_canon_state_builder_waives_a_home_interpreter_before_e4(self):
        """R-H060-020/18: the canon state runs E4 before it writes its rulings record, so the waiver lands in the E4 commit."""
        root = self.folder()
        rel = f"{eval_canon_state.BATCH}/{eval_canon_state.INC}/03-rulings.md"
        with mock.patch.object(sys, "executable", interpreter()), mock.patch.object(eval_canon_state, "_run_stage"):
            eval_canon_state.build(root)
        e4 = toy._git(root, "log", "--format=%H", "-1", "--grep=^E4 build$")
        for where in (e4, "HEAD"):
            with self.subTest(commit=where[:8]):
                self.assertRegex(toy._git(root, "show", f"{where}:{rel}"), r"(?m)^Scan: HOME `[^`]+/suite\.json` \(1\) \u2014 ")


if __name__ == "__main__":
    unittest.main()
