"""DF-2 tester controls for what a stage record binds and for inputs outside the declared form. Each case has a known-bad input and a
twin that passes: the suite file and the tests folder are bound at E4 (an edit refuses E5), a batch name with a space or a quote works,
a link as `src` is refused, and at the batch end a file marked export-ignore or one git ignores fails the record that bound it."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

import toy
import toy_full
from test_stage_chain import CORE, INC, Base

OTHER = r"(?m)^FAIL requires E4 — .*ran on other inputs: run the stage again"
END = os.path.join(toy_full.SKILL, "scripts", "end_check.py")
DONE = ("E0", "E1", "E2", "E3", "E4", "E5")


class BoundAtE4(Base):
    def refused(self):
        code, out, _ = self.run_stage("E5")
        self.assertEqual(code, 1, out)
        self.assertRegex(out, OTHER)

    def test_an_edited_suite_file_refuses_e5(self):
        """suite.json is an input of E4: a harmless edit of its argv after E4 refuses E5 on `requires E4`; twin: with no edit E5 passes."""
        self.make(CORE)
        self.edit(INC + "suite.json", lambda text: text.replace('"tests"]', '"tests", "-v"]'))
        self.refused()
        self.make(CORE)
        self.assertEqual(self.run_stage("E5")[0], 0)

    def test_an_edited_test_file_refuses_e5(self):
        """The tests folder is an input of E4: one appended comment in a test file after E4 refuses E5; twin: an edit of the README does not."""
        self.make(CORE)
        self.edit("tests/test_dial.py", lambda text: text + "# edited after E4\n")
        toy_full.commit(self.root, "edit a test")  # committed: the refusal must come from the inputs sealed at E4, not from E5-tree
        self.refused()
        self.make(CORE)
        self.write("README.md", "A note on the gauge kit.\n")
        toy_full.commit(self.root, "add a readme")
        self.assertEqual(self.run_stage("E5")[0], 0)


class OddButPlainNames(Base):
    def test_a_batch_name_with_a_space_or_a_quote_runs_the_early_stages(self):
        """`batch` is any plain relative path: a folder named `my batch` and one named `b'q` pass E0, E1 and E2; twin: `-b` is refused
        (the check scripts read it as an option, so E0 fails with a usage text, never a pass)."""
        for name in ("my batch", "b'q"):
            with self.subTest(batch=name):
                self.make()
                shutil.copytree(os.path.join(self.root, ".dev-flow"), os.path.join(self.root, name))
                toy_full.commit(self.root, "copy the batch")
                t = dict(self.t, batch=name)
                for stage in ("E0", "E1", "E2"):
                    code, out, err = toy_full.stage(self.root, t, stage, self.cw)
                    self.assertEqual(code, 0, out + err)
        self.make()
        shutil.copytree(os.path.join(self.root, ".dev-flow"), os.path.join(self.root, "-b"))
        code, out, _ = toy_full.stage(self.root, dict(self.t, batch="-b"), "E0", self.cw)
        self.assertEqual(code, 1, out)
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)

    def test_a_link_as_src_is_refused_and_a_dash_name_is_a_missing_input(self):
        """`src=lnk` where lnk links to the real folder stops at `goes through a symbolic link`; `src=-x` stops at `is missing`, with
        nothing written for either; twin: `src=gaugekit` runs."""
        self.make(("E0", "E1", "E2"))
        os.symlink("gaugekit", os.path.join(self.root, "lnk"))
        for value, text in (("lnk", "goes through a symbolic link"), ("-x", "is missing")):
            with self.subTest(src=value):
                code, out, _ = toy_full.stage(self.root, dict(self.t, src=value), "E4", self.cw)
                self.assertEqual(code, 1, out)
                self.assertIn(f"input {{src}} {text}", out)
                with open(self.record("E4-inc-1.json"), encoding="utf-8") as f:
                    self.assertNotIn('"result": "PASS"', f.read())
        self.assertEqual(self.run_stage("E4")[0], 0)


class DashNamedFolderReachesTheLint(Base):
    def test_the_requirements_lint_of_e1_and_e5_reads_a_path_that_starts_with_a_dash(self):
        """The declared argv of each requirements lint, filled in with the batch `-b`, still reads the file (exit 0) because the path
        follows `--`; a lint that took the path for an option would exit 2. Twin: the same argv on a missing file exits 2 with `cannot read`."""
        self.make()
        folder = os.path.join(self.root, "-b", "inc-1")
        os.makedirs(folder)
        shutil.copy(os.path.join(self.root, INC, "01-requirements.md"), folder)
        with open(os.path.join(toy_full.SKILL, "checks.json"), encoding="utf-8") as f:
            stages = json.load(f)["stages"]
        for stage, name in (("E1", "E1-req-lint"), ("E5", "E5-req-lint")):
            argv = next(c["argv"] for c in stages[stage]["checks"] if c["id"] == name)
            for batch, want in (("-b", 0), ("-gone", 2)):
                with self.subTest(check=name, batch=batch):
                    fill = {"{python}": sys.executable, "{skill}": toy_full.SKILL, "{batch}": batch, "{inc}": "inc-1"}
                    line = [re.sub(r"\{\w+\}", lambda m: fill[m.group(0)], a) for a in argv]
                    p = subprocess.run([line[0], "-B", *line[1:]], cwd=self.root, capture_output=True, text=True, encoding="utf-8", env=toy.isolated_env())
                    self.assertEqual(p.returncode, want, p.stdout + p.stderr)


class FilesGitDoesNotArchive(Base):
    def end(self):
        argv = [sys.executable, "-I", END, "--codewire", self.cw, "--canon", "REQUIREMENTS.md", "--src", "gaugekit", "--tests", "tests",
                ".dev-flow"]
        p = subprocess.run(argv, cwd=self.root, capture_output=True, text=True, encoding="utf-8", env=toy.isolated_env())
        return p.returncode, p.stdout

    def test_export_ignore_on_a_bound_file_fails_the_record_at_the_end(self):
        """`.gitattributes` marks gaugekit/dial.py export-ignore in E5's own commit: the archive lacks the file, so E5 is `ran on other
        inputs` (4 records pass); twin: the same file without the mark passes with 5."""
        self.make(DONE)
        self.assertEqual(self.end()[0], 0)
        self.write(".gitattributes", "gaugekit/dial.py export-ignore\n")
        toy._git(self.root, "add", "-A")
        toy._git(self.root, "commit", "-q", "--amend", "--no-edit")
        code, out = self.end()
        self.assertEqual(code, 1, out)
        self.assertIn("inc-1: stage E5 ran on other inputs: run the stage again", out)
        self.assertIn("4 record(s), 1 gap(s)", out)

    def test_an_edit_of_the_validation_or_the_evidence_made_with_the_record_fails_it(self):
        """04-validation.md and evidence/ are inputs of E5: an edit of either committed together with E5's record (amend) makes the
        batch end report E5 `ran on other inputs`; twin: the same amend with only the README edited passes."""
        for rel, expect in ((".dev-flow/inc-1/04-validation.md", 1), (".dev-flow/inc-1/evidence/mutants.txt", 1), ("README.md", 0)):
            with self.subTest(edited=rel):
                self.make(DONE)
                path = os.path.join(self.root, rel)
                with open(path, "a", encoding="utf-8", newline="\n") as f:
                    f.write("\n")
                toy._git(self.root, "add", "-A")
                toy._git(self.root, "commit", "-q", "--amend", "--no-edit")
                code, out = self.end()
                self.assertEqual(code, expect, out)
                if expect:
                    self.assertIn("inc-1: stage E5 ran on other inputs: run the stage again", out)

    def test_a_file_git_ignores_inside_src_fails_the_records_that_hashed_it(self):
        """A source file listed in .gitignore exists when E4 and E5 run, so their records bind it, but no commit holds it: the batch end
        reports E4 and E5 `ran on other inputs`; twin: a tracked edit of a source file passes."""
        for ignored in (True, False):
            self.make(("E0", "E1", "E2"))
            self.write(".gitignore", "__pycache__/\n*.pyc\n" + ("gaugekit/gen_table.py\n" if ignored else ""))
            if ignored:
                self.write("gaugekit/gen_table.py", "TABLE = (1, 2)\n")
            else:
                self.edit("gaugekit/dial.py", lambda text: text + "TRACKED_EDIT = True\n")
            for stage in ("E3", "E4", "E5"):
                self.assertEqual(toy_full.stage_commit(self.root, self.t, stage, self.cw)[0], 0)
            code, out = self.end()
            if not ignored:
                self.assertEqual((code, "5 record(s), 0 gap(s)" in out), (0, True), out)
                continue
            self.assertEqual(code, 1, out)
            for stage in ("E4", "E5"):
                self.assertIn(f"inc-1: stage {stage} ran on other inputs: run the stage again", out)


if __name__ == "__main__":
    unittest.main()
