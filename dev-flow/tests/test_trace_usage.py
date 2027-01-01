"""trace_check usage and failure handling (F-R5, F-R14, F-T1) and the shape of checks.json. Each known-bad call is the toy's good call
plus ONE asserted edit; subprocess keeps stderr real."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

import test_stage_checks as S


class TestsFolder(S.Toy, unittest.TestCase):
    PRIOR = ("E0", "E1", "E2", "E4")

    def test_tests_folder_that_holds_requirements_or_source_is_refused(self):
        """TEST / F-R5, G-9: `--tests .`, the folder of the requirement file and the source root each make TEST read requirements or
        source as if they were tests (every id is named there); exit 2, no PASS and no COUNTS. A folder under a dot component
        (`.dev-flow`, `.dev-flow/inc-1`) is refused first by the dot-component rule (G-9), the others by `must hold tests only`."""
        for folder, message in ((".", "must hold tests only"), (".dev-flow", "starting with '.'"), (self.inc, "starting with '.'"),
                                (self.t["src"], "must hold tests only")):
            with self.subTest(tests=folder):
                code, out, err = self.e5("--tests", folder, "--counts")
                self.assertEqual(code, 2, out + err)
                self.assertIn(message, err)
                self.assertNotIn("COUNTS", out)

    def test_visible_folder_that_holds_the_requirement_file_is_refused(self):
        """TEST / F-R5: with the requirement file in a visible folder (no dot rule involved), `--tests` naming that folder or its parent is
        refused as holding the requirement file; the toy's real tests folder still passes."""
        self.sh(["git", "mv", ".dev-flow", "plan"])
        req = "plan/inc-1/01-requirements.md"
        for folder in ("plan", "plan/inc-1"):
            with self.subTest(tests=folder):
                code, out, err = self.sh([sys.executable, "-I", S.TRACE, "--req", req, "--stage", "E5", "--base", self.t["base"], "--src",
                                          self.t["src"], "--tests", folder])
                self.assertEqual(code, 2, out + err)
                self.assertIn("holds the requirement file", err)
        self.assertEqual(self.sh([sys.executable, "-I", S.TRACE, "--req", req, "--stage", "E5", "--base", self.t["base"], "--src", self.t["src"]])[0], 0)

    def test_real_tests_folder_is_accepted(self):
        """TEST / F-R5: the twin: the toy's own tests folder passes the stage."""
        self.assertEqual(self.e5("--tests", "tests")[0], 0)

    def test_reviewer_case_end_to_end(self):
        """TEST / F-R5 (F21): tests/ deleted and committed, every requirement id named in a comment of a source file, E5 run with
        `--arg tests=.`: it passed because TEST read the source; now the runner refuses `.` as a tests path (exit 2) and prints no PASS."""
        self.sh(list(S.toy.GIT) + ["rm", "-rq", "tests"])
        self.edit("gaugekit/dial.py", lambda t: t + "# " + " ".join(sorted(re.findall(r"R-GAUGE-00\d", self.read(self.req)))) + "\n")
        self.sh(list(S.toy.GIT) + ["commit", "-qam", "drop the tests"])
        code, out, err = self.stage_run("E5", "--arg", "tests=.")
        self.assertEqual(code, 2, out + err)
        self.assertNotIn("PASS", out)

    def read(self, rel):
        with open(os.path.join(self.root, rel), encoding="utf-8") as f:
            return f.read()

    def test_e1_refuses_a_tests_option(self):
        """E1 / F-R14: E1 reads no tests folder; `--tests tests` is an ignored option and is refused (exit 2); without it E1 passes."""
        code, out, err = self.trace("--stage", "E1", "--tests", "tests")
        self.assertEqual(code, 2, out + err)
        self.assertEqual(self.trace("--stage", "E1")[0], 0)

    def test_absent_tests_means_tests_outside_e1(self):
        """F-R14: with no --tests the folder is `tests`: moving it away makes the legacy mode report it, not crash."""
        os.rename(os.path.join(self.root, "tests"), os.path.join(self.root, "elsewhere"))
        code, out, _ = self.trace()
        self.assertEqual(code, 2, out)
        self.assertIn("no tests folder tests", out)
        self.assertEqual(self.trace("--tests", "elsewhere")[0], 0)


class Failures(S.Toy, unittest.TestCase):
    def one_line(self, code, out, err):
        """exit 2, a single `trace_check:` line on stderr, no traceback, no COUNTS."""
        self.assertEqual(code, 2, out + err)
        lines = [x for x in err.splitlines() if x.strip()]
        self.assertEqual(len(lines), 1, err)
        self.assertTrue(lines[0].startswith("trace_check: "), err)
        self.assertNotIn("Traceback", err)
        self.assertNotIn("COUNTS", out)

    def test_unknown_base(self):
        """F-T1: an unknown --base raised a traceback and exit 1 in the stage and legacy modes; now one line, exit 2."""
        self.one_line(*self.trace("--stage", "E5", "--base", "deadbeef", "--src", self.t["src"], "--counts"))
        self.one_line(*self.trace("--base", "deadbeef", "--src", self.t["src"], "--counts"))

    def test_missing_requirement_file(self):
        """F-T1: a --req file that does not exist: one line, exit 2, in the stage and the legacy mode."""
        for args in (("--stage", "E1"), ()):
            with self.subTest(args=args):
                self.one_line(*self.sh([sys.executable, "-I", S.TRACE, "--req", "nope.md", *args, "--counts"]))

    def test_empty_pattern(self):
        """U-9 / F-T1: `--req ""` (or an empty pattern among others, or an empty --ids pattern) raised ValueError from os.path.relpath
        (a traceback, exit 1); now one line, exit 2, in the stage and the legacy mode."""
        for args in (["--req", ""], ["--req", "", self.req], ["--req", self.req, "", "--stage", "E1"], ["--req", "", "--stage", "E1"],
                     ["--req", self.req, "--ids", ""], ["--req", self.req, "--ids", "R-*", ""]):
            with self.subTest(args=args):
                self.one_line(*self.sh([sys.executable, "-I", S.TRACE, *args, "--counts"]))

    def test_nonempty_patterns_are_unchanged(self):
        """U-9 twin: a real --req and a real --ids pattern still run (exit 0, no stderr)."""
        code, out, err = self.trace("--ids", "R-GAUGE-00*")
        self.assertEqual((code, err), (0, ""), out)

    def test_unreadable_cases_file_at_the_repository_root_keeps_its_dot_slash(self):
        """L-6 (T2 cases 29, 30, 43): the message for an unreadable `02-test-cases*.md` beside a requirements file at the repository root
        names the file as the glob returned it (`./02-test-cases-dir.md`); reading it through Path lost the `./`. One line, exit 2."""
        for name in ("01-requirements.md", "04-validation.md"):
            shutil.copy(os.path.join(self.root, self.inc, name), os.path.join(self.root, name))
        os.makedirs(os.path.join(self.root, "02-test-cases-dir.md"))
        code, out, err = self.sh([sys.executable, "-I", S.TRACE, "--req", "01-requirements.md"])
        self.assertEqual(code, 2, out + err)
        self.assertTrue(err.startswith("trace_check: cannot read ./02-test-cases-dir.md: "), err)
        self.assertEqual(len(err.splitlines()), 1)

    def test_good_base_has_no_stderr(self):
        """F-T1: the twin: the good base prints nothing on stderr."""
        code, out, err = self.e5()
        self.assertEqual((code, err), (0, ""), out)


class RunnerAfterE1(S.Toy, unittest.TestCase):
    """The runner, with the requirements file edited after E1 (F-T3, F-T4). Each edit is ONE asserted change to the toy."""
    PRIOR = ("E0", "E1", "E2", "E4")
    ROW = "| mark_invalid | gaugekit/marks.py | R-GAUGE-004, R-GAUGE-005 |"

    def run_stage(self, stage, *extra):
        return self.stage_run(stage, *extra)

    def e5(self, *extra):
        return self.run_stage("E5", "--arg", "base=" + self.t["base"], "--arg", "src=" + self.t["src"], *extra)

    def test_e5_runs_its_checks_in_order_without_a_tests_arg(self):
        """E5 / F-T4, R-TAN-004: the untouched toy prints PASS for the suite, the lint, the trace, the record, the cases, the rulings, the scan, the guards, the importer tests, the hand-backs, the evidence and the committed tree, in that order, and the defaults of
        checks.json supply `tests` (no --arg tests); the summary is the exact line the contract gives."""
        code, out, err = self.e5()
        self.assertEqual(code, 0, out + err)
        self.assertEqual([x.split()[1] for x in out.splitlines() if x.startswith("PASS ") and x.split()[1] != "requires"],
                         ["E5-suite", "E5-req-lint", "E5-trace", "E5-valid", "E5-cases", "E5-rulings", "E5-comments", "E5-scan",
                          "E5-red-base", "E5-guards", "E5-tests", "E5-handbacks", "E5-evidence", "E5-tree"])
        self.assertRegex(out.splitlines()[-1], r"^dev-flow E5 inc-1 Validate · checks 14 ran · 14 pass · 0 fail · tests 2 · skipped 0 · expected 0 · us 2 · req 5 · ears 5 · slice 3 · "
                                               r"warnings 0 · links 5 · gaps 0 · sections 5 · evidence \d+ · cases 5 · findings 0 · major 0 · ruled 0 · py_files 0 · comments 0 · comments_allowed 0 · comments_ruled 0 · scanned \d+ · patterns 0 · waived " + str(S.toy_suite_waived()) + " · guards 0 · guard_tests 0 · guards_removed 0 · changed 2 · importers 1 · importer_tests 2 · tests_removed 0 · unparsed 0 · handbacks 1 · not_run 1 · evidence_files \\d+ · pass_named 1 · failed_runs 0 · uncommitted 0 · allowed 0 · after E4 · PASS$")

    def test_e5_fails_when_the_requirements_break_the_lint_after_e1(self):
        """E5 / F-T4, F-R3: a slice row added after E1 that starts with a defined id and says `- withdrawn` makes the tools disagree
        on the active set; without E5-req-lint nothing in E5 read it, with it the stage is non-zero and names the check."""
        self.edit(self.req, lambda t: t.replace(self.ROW, self.ROW + "\n| R-GAUGE-003 - withdrawn | gaugekit/pipeline.py | R-GAUGE-003 |"))
        code, out, _ = self.e5()
        self.assertNotEqual(code, 0, out)
        self.assertRegex(out, r"(?m)^FAIL E5-req-lint")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)

    def test_req_value_that_looks_like_an_option_is_not_a_pass(self):
        """U-10: a path value that looks like an option (`--arg batch=--help`; the `req` argument is gone, the path is built from the
        batch) made req_lint print its usage and exit 0 (`PASS E1-req-lint`); the path is a file name that does not exist: since DF-2 the
        stage stops on the missing input before any check, and it is not a pass."""
        code, out, _ = self.stage_run("E1", "--arg", "batch=--help")
        self.assertNotEqual(code, 0, out)
        self.assertNotRegex(out, r"(?m)^PASS E1-req-lint")
        self.assertIn("checks 0 ran \u00b7 0 pass \u00b7 0 fail \u00b7 input {batch}/00-increments.md is missing", out)
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)

    def test_e1_fails_on_a_hidden_character_in_a_story_id(self):
        """E1 / F-T3: a zero-width space inside `US-2` made req_lint read the story and trace_check not (it read the raw file);
        the lint now reports the character, so the stage fails and shows its PARSE line (E1-trace alone still passes)."""
        self.edit(self.req, lambda t: t.replace("**US-2.**", "**US\u200b-2.**"))
        code, out, _ = self.run_stage("E1")
        self.assertNotEqual(code, 0, out)
        self.assertRegex(out, r"(?m)^FAIL E1-req-lint")
        self.assertIn("U+200B", out)
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)


class ChecksJson(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(S.SKILL, "checks.json"), encoding="utf-8") as f:
            self.cfg = json.load(f)

    def test_scripts_named_in_argv_exist(self):
        """F5 / F-R2: an argv naming a script that is not in the folder is a check that never ran; E5-valid names valid_check.py."""
        named = [a for s in self.cfg["stages"].values() for c in s["checks"] for a in c["argv"] if a.startswith("{skill}/scripts/")]
        self.assertIn("{skill}/scripts/valid_check.py", named)
        for a in named:
            with self.subTest(script=a):
                self.assertTrue(os.path.isfile(os.path.join(S.SKILL, a[len("{skill}/"):])))

    def test_e5_holds_five_checks_in_order(self):
        """F-R2, F-T4, R-3, R-TAN-004: E5 is the suite again, the lint again, the trace, the record, the case files, the rulings, the scan, the guards, the importer tests, the hand-backs, the evidence and the committed tree, in that order; without the
        suite a fix made after E4 that turns it red still passes; without the lint a requirement edited or withdrawn after E1 is never read again; without the
        record check a record with no sections passes; without rulings open E5 findings pass; without the scan a home path added after E4 passes."""
        self.assertEqual([c["id"] for c in self.cfg["stages"]["E5"]["checks"]],
                         ["E5-suite", "E5-req-lint", "E5-trace", "E5-valid", "E5-cases", "E5-rulings", "E5-comments", "E5-scan",
                          "E5-red-base", "E5-guards", "E5-tests", "E5-handbacks", "E5-evidence", "E5-tree"])

    def test_e5_lint_runs_the_e1_lint_argv(self):
        """F-T4: E5-req-lint is the E1 lint's own argv; a no-op in its place would print PASS and read nothing."""
        e1 = {c["id"]: c["argv"] for c in self.cfg["stages"]["E1"]["checks"]}["E1-req-lint"]
        e5 = {c["id"]: c["argv"] for c in self.cfg["stages"]["E5"]["checks"]}["E5-req-lint"]
        self.assertEqual(e5, e1)
        self.assertIn("{skill}/scripts/req_lint.py", e5)

    def test_lint_checks_put_double_dash_before_the_requirements_path(self):
        """U-10: `--` stands directly before the requirements path in the argv of E1-req-lint and E5-req-lint, so a value that starts
        with `-` is read as a file name, never as an option (the check would print usage and PASS)."""
        for stage, cid in (("E1", "E1-req-lint"), ("E5", "E5-req-lint")):
            argv = {c["id"]: c["argv"] for c in self.cfg["stages"][stage]["checks"]}[cid]
            with self.subTest(check=cid):
                self.assertEqual(argv[argv.index("{batch}/{inc}/01-requirements.md") - 1], "--")
                self.assertEqual(argv.count("--"), 1)

    def test_proves_name_the_closed_grammar_and_the_git_listing(self):
        """U-5, J-6: E5-trace says its evidence paths are listed in git and that E5-valid checks the commit (it reads the index, and a
        wildcard or a folder matches there); E5-valid and both lint checks say a line outside the closed line grammar is a failure."""
        by_id = {c["id"]: c["proves"] for s in self.cfg["stages"].values() for c in s["checks"]}
        self.assertIn("listed in git", by_id["E5-trace"])
        self.assertIn("E5-valid checks the commit", by_id["E5-trace"])
        self.assertNotIn("paths committed", by_id["E5-trace"])
        for cid in ("E5-valid", "E1-req-lint", "E5-req-lint"):
            with self.subTest(check=cid):
                self.assertIn("a line outside the closed line grammar is a failure", by_id[cid])

    def test_proves_does_not_overclaim(self):
        """F-R2: the `proves` text of E1-req-lint claims what the lint does: E0-3 is a notice, not a size gate."""
        for stage in self.cfg["stages"].values():
            for check in stage["checks"]:
                with self.subTest(check=check["id"]):
                    self.assertNotIn("stays within the size limit", check["proves"])

    def test_lint_proves_names_every_rule_it_holds(self):
        """G-13: the `proves` text of E1-req-lint and E5-req-lint names each rule id the lint holds (REC-1, E1-1, E1-2, E1-3, E1-6, E1-9,
        E1-12, E0-3) as a whole id (`E1-1` is not met by `E1-12`); a rule the text forgot is a rule nobody is told is checked."""
        for stage, cid in (("E1", "E1-req-lint"), ("E5", "E5-req-lint")):
            proves = {c["id"]: c["proves"] for c in self.cfg["stages"][stage]["checks"]}[cid]
            for rule in ("REC-1", "E1-1", "E1-2", "E1-3", "E1-6", "E1-9", "E1-12", "E0-3"):
                with self.subTest(check=cid, rule=rule):
                    self.assertRegex(proves, r"(?<![\w-])" + re.escape(rule) + r"(?![\w-])")

    def test_proves_claims_no_limit(self):
        """G-13: no `proves` text claims what a script cannot judge: `one EARS sentence` (a condition worded outside the list, or two
        responses joined by `and`, passes) or `stays within the size limit` (E0-3 is an INFO notice)."""
        for stage in self.cfg["stages"].values():
            for check in stage["checks"]:
                for claim in ("one EARS sentence", "stays within the size limit"):
                    with self.subTest(check=check["id"], claim=claim):
                        self.assertNotIn(claim, check["proves"])

    def test_trace_proves_says_names_not_meanings(self):
        """G-13: E5-trace says what TEST and CASE do: `names are matched, not meanings`; without it a file that only names an id reads as
        a test that checks the requirement."""
        proves = {c["id"]: c["proves"] for c in self.cfg["stages"]["E5"]["checks"]}["E5-trace"]
        self.assertIn("names are matched, not meanings", proves)


if __name__ == "__main__":
    unittest.main()
