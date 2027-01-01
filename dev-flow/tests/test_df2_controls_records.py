"""DF-2 tester controls for the records read in their own commit (record_tree, end_check). Each case has a known-bad input and a twin that
passes. They answer mutants the builders' tests left alive: an extraction that fails must be a gap (not a pass), an archive member that
leaves the folder must be refused, a commit that does not hold the source folder must still judge a record that never declared it, and
the temporary folder's name never shows in a reason."""
import contextlib
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import toy
import toy_full

sys.path.insert(0, os.path.join(toy_full.SKILL, "scripts"))
import record_tree  # noqa: E402

END = os.path.join(toy_full.SKILL, "scripts", "end_check.py")
BATCH = ".dev-flow"
DONE = ("E0", "E1", "E2", "E3", "E4", "E5")


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8")


class EndFixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name

    def end(self):
        argv = [sys.executable, "-I", END, "--codewire", toy_full.standin(), "--canon", "REQUIREMENTS.md", "--src", "gaugekit",
                "--tests", "tests", BATCH]
        p = subprocess.run(argv, cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.stderr, "")
        return p.returncode, p.stdout


class ExtractionFailuresAreGaps(EndFixture):
    def test_a_commit_that_cannot_be_archived_is_a_gap_not_a_pass(self):
        """A source blob the record's commit needs is gone from the object store: `git archive` fails, so every record read there is
        `the commit <sha> cannot be extracted` (exit 1, no record counted); twin: the intact repository passes with 5 records."""
        toy_full.prepared(self.root, DONE)
        self.assertEqual(self.end()[0], 0)
        blob = git(self.root, "rev-parse", "HEAD:gaugekit/dial.py").stdout.strip()
        path = os.path.join(self.root, ".git", "objects", blob[:2], blob[2:])
        os.chmod(path, 0o644)
        os.remove(path)
        code, out = self.end()
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^END  \.dev-flow/stages: inc-1: stage E1 the commit [0-9a-f]{8} cannot be extracted$")
        self.assertIn("0 record(s)", out)

    def test_a_link_that_leaves_the_folder_is_refused_at_extraction(self):
        """A symbolic link to an absolute path committed with E5's record in `gaugekit/`: the archive member would leave the temporary
        folder, so E5 is `the commit <sha> cannot be extracted` and the other four records pass; twin: the intact repository passes."""
        toy_full.prepared(self.root, DONE)
        os.symlink("/", os.path.join(self.root, "gaugekit", "lnk"))
        toy._git(self.root, "add", "-A")
        toy._git(self.root, "commit", "-q", "--amend", "--no-edit")
        code, out = self.end()
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^END  \.dev-flow/stages: inc-1: stage E5 the commit [0-9a-f]{8} cannot be extracted$")
        self.assertIn("4 record(s), 1 gap(s)", out)


class CommitWithoutTheSourceFolder(EndFixture):
    def test_an_early_record_made_before_the_source_folder_existed_still_passes(self):
        """E0 and E1 are committed in a history whose commit holds neither `gaugekit/` nor `tests/` (the stages do not declare them);
        the build comes back in a later commit and E2 to E5 follow: END reads E1 in its own commit and passes with 5 records. Twin:
        the same history with the folders kept is test_a7 of test_df2_end_commit."""
        t = toy_full.build(self.root)
        whole = git(self.root, "rev-parse", "HEAD").stdout.strip()
        toy._git(self.root, "rm", "-rq", "gaugekit", "tests")
        toy._git(self.root, "commit", "-q", "-m", "plan before the build")
        for stage in ("E0", "E1", "E2", "E3"):
            self.assertEqual(toy_full.stage_commit(self.root, t, stage, toy_full.standin())[0], 0)
        toy._git(self.root, "checkout", "-q", whole, "--", "gaugekit", "tests")
        toy_full.commit(self.root, "the build")
        for stage in DONE[4:]:
            code, out, _ = toy_full.stage_commit(self.root, t, stage, toy_full.standin())
            self.assertEqual(code, 0, out)
        code, out = self.end()
        self.assertEqual((code, "5 record(s), 0 gap(s) · PASS" in out), (0, True), out)


class ReasonNeverNamesTheTemporaryFolder(EndFixture):
    def test_the_temp_folder_is_cut_from_a_reason(self):
        """A reason that names the extracted folder reaches the gap line without it (the fault is made to hold the folder's path);
        twin: a reason that names no folder is returned as it is."""
        toy_full.prepared(self.root, DONE)
        values = {"batch": BATCH, "inc": "inc-1", "src": "gaugekit", "tests": "tests"}

        def holds_the_tree(skill, stage, unit, records, vals, tree):
            return f"cannot read {tree}{os.sep}gaugekit/dial.py"

        try:
            with contextlib.chdir(self.root):
                with mock.patch.object(record_tree.stage_record, "stage_fault", holds_the_tree):
                    shown = record_tree.fault_at(toy_full.SKILL, "E4", "inc-1", values)
                self.assertEqual(shown, "cannot read gaugekit/dial.py")
                with mock.patch.object(record_tree.stage_record, "stage_fault", lambda *a: "is odd"):
                    self.assertEqual(record_tree.fault_at(toy_full.SKILL, "E4", "inc-1", values), "is odd")
        finally:
            record_tree.close()


class FailedReviewRecordLeftUncommitted(EndFixture):
    def commit_but_the_e3_record(self, message):
        toy._git(self.root, "add", "-A")
        toy._git(self.root, "reset", "-q", f"{BATCH}/stages/E3-inc-1.json")
        toy._git(self.root, "commit", "-q", "--allow-empty", "-m", message)

    def test_t1_a_failing_e3_record_in_the_working_tree_must_not_pass_the_batch_end(self):
        """E3 runs and FAILS, its record stays out of every commit (the skill keeps work whose line has not passed out of
        commits), E4 and E5 pass and are committed. The batch end must not pass while a failing E3 record sits in the working
        tree: a record that is a file of the work folder and of no commit is a gap."""
        t = toy_full.prepared(self.root, ("E0", "E1", "E2"))
        with open(os.path.join(self.root, BATCH, "inc-1", "03-rulings.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(
                "# Rulings, increment 1\n\n"
                "E5 builder: gemini-flash\n"
                "Conductor: claude-opus-5-5\n"
                "E5 reviewer: code (claude-opus-5-5)\n\n"
                "E5: no findings.\n"
            )
        self.assertEqual(toy_full.stage(self.root, t, "E3", toy_full.standin())[0], 1)
        self.assertEqual(toy_full.stage(self.root, t, "E4", toy_full.standin())[0], 0)
        self.commit_but_the_e3_record("the rulings and the E4 record")  # the E3 record is then the only entry E5-tree lists
        code, out, _ = toy_full.stage(self.root, t, "E5", toy_full.standin())
        self.assertEqual(code, 1, out)  # the tree check refuses E5 one stage before the batch end would
        self.assertRegex(out, r"(?m)^FAIL E5-tree ")
        self.assertIn(f"TREE  {BATCH}/stages/E3-inc-1.json: untracked", out)
        self.commit_but_the_e3_record("validation, the failing E3 record left out")
        code, out = self.end()
        self.assertEqual(code, 1, out)
        self.assertIn("stage E3 is in no commit", out)


if __name__ == "__main__":
    unittest.main()
