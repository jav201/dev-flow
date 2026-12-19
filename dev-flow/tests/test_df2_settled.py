"""A record is settled or it is a gap: the batch end judges each record only when it is a file of HEAD and equal to it, and an
extraction that fails never raises and never leaves its folder. Each case has a known-bad input and its passing twin."""
import contextlib
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

import toy
import toy_full

sys.path.insert(0, os.path.join(toy_full.SKILL, "scripts"))
import end_check  # noqa: E402
import record_tree  # noqa: E402

END = os.path.join(toy_full.SKILL, "scripts", "end_check.py")
BATCH = ".dev-flow"
DONE = ("E0", "E1", "E2", "E3", "E4", "E5")
DIFFERS = "differs from its commit: commit the stage's record with its work"
E5_RECORD = f"{BATCH}/stages/E5-inc-1.json"
FAILING_TEST = "\n\nclass Broken(unittest.TestCase):\n    def test_broken(self):\n        self.assertEqual(1, 2)\n"


class Fixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name

    def end(self):
        argv = [sys.executable, "-I", END, "--codewire", toy_full.standin(), "--canon", "REQUIREMENTS.md", "--src", "gaugekit",
                "--tests", "tests", BATCH]
        p = subprocess.run(argv, cwd=self.root, capture_output=True, text=True, encoding="utf-8", env=toy.isolated_env())
        self.assertEqual(p.stderr, "")
        return p.returncode, p.stdout

    def commit_but_the_e3_record(self):
        toy._git(self.root, "add", "-A")
        toy._git(self.root, "reset", "-q", f"{BATCH}/stages/E3-inc-1.json")
        toy._git(self.root, "commit", "-q", "--allow-empty", "-m", "the failing E3 record left out")

    def run_e5_to_fail(self, t):
        path = os.path.join(self.root, "tests", "test_dial.py")
        with open(path, "a", encoding="utf-8", newline="\n") as f:
            f.write(FAILING_TEST)
        self.assertEqual(toy_full.stage(self.root, t, "E5", toy_full.standin())[0], 1)


class RecordsMustBeSettled(Fixture):
    def test_a_failing_e3_record_left_uncommitted_is_a_gap(self):
        """E3 fails and its record stays out of every commit while E4 and E5 pass: the batch end is FAIL with a gap naming E3 (the
        record is in no commit); twin: no E3 record anywhere passes with 4 records."""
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
        self.commit_but_the_e3_record()  # the rulings and the E4 record: the E3 record is then the only entry E5-tree lists
        code, out, _ = toy_full.stage(self.root, t, "E5", toy_full.standin())
        self.assertEqual(code, 1, out)  # the tree check refuses E5 one stage before the batch end would
        self.assertRegex(out, r"(?m)^FAIL E5-tree ")
        self.assertIn(f"TREE  {BATCH}/stages/E3-inc-1.json: untracked", out)
        self.commit_but_the_e3_record()
        code, out = self.end()
        self.assertEqual(code, 1, out)
        self.assertIn(f"END  {BATCH}/stages: inc-1: stage E3 is in no commit", out)

    def test_no_e3_record_anywhere_still_passes(self):
        t = toy_full.prepared(self.root, ("E0", "E1", "E2"))
        for stage in ("E4", "E5"):
            self.assertEqual(toy_full.stage_commit(self.root, t, stage, toy_full.standin())[0], 0)
        code, out = self.end()
        self.assertEqual(code, 0, out)
        self.assertIn("4 record(s), 0 gap(s) · PASS", out)

    def test_e5_run_again_to_fail_and_left_uncommitted_is_a_gap(self):
        """E5 passed and was committed; it runs again, FAILS, and the record is left out of the commit: gap `differs from its commit`;
        twin: the FAIL record committed reads `has result 'FAIL', not PASS`."""
        t = toy_full.prepared(self.root, DONE)
        self.run_e5_to_fail(t)
        code, out = self.end()
        self.assertEqual(code, 1, out)
        self.assertIn(f"END  {BATCH}/stages: inc-1: stage E5 {DIFFERS}", out)
        toy_full.commit(self.root, "the failing E5 record")
        code, out = self.end()
        self.assertEqual(code, 1, out)
        self.assertIn(f"END  {BATCH}/stages: inc-1: stage E5 has result 'FAIL', not PASS", out)

    def test_a_committed_record_deleted_from_the_work_folder_is_a_gap(self):
        """The record of E5 is removed from the work folder and the removal is not committed: gap `differs from its commit`; twin:
        nothing touched passes with 5 records."""
        toy_full.prepared(self.root, DONE)
        code, out = self.end()
        self.assertEqual((code, "5 record(s), 0 gap(s) · PASS" in out), (0, True), out)
        os.remove(os.path.join(self.root, E5_RECORD))
        code, out = self.end()
        self.assertEqual(code, 1, out)
        self.assertIn(f"END  {BATCH}/stages: inc-1: stage E5 {DIFFERS}", out)


class ExtractionThatFails(Fixture):
    values = {"batch": BATCH, "inc": "inc-1", "src": "gaugekit", "tests": "tests"}

    def one_commit(self):
        toy_full.prepared(self.root, DONE)
        toy._git(self.root, "reset", "-q", "--soft", "HEAD~6")
        toy_full.commit(self.root, "the six records together")

    def test_an_error_of_any_kind_is_the_same_reason_for_every_record(self):
        """`extractall` raises a TypeError: each of the five records of one commit reads `the commit <sha> cannot be extracted`, no
        folder is left, the batch end's record gaps are five and nothing raises; twin: unpatched, the same five pass."""
        self.one_commit()
        made = []
        real = tempfile.mkdtemp

        def spy(*a, **k):
            made.append(real(*a, **k))
            return made[-1]

        with contextlib.chdir(self.root):
            try:
                with mock.patch.object(tarfile.TarFile, "extractall", side_effect=TypeError("odd")), \
                        mock.patch.object(record_tree.tempfile, "mkdtemp", spy):
                    shown = {record_tree.fault_at(toy_full.SKILL, s, "inc-1", self.values) for s in DONE[1:]}
                    gaps, passed = end_check.record_gaps(BATCH, ["inc-1"], "gaugekit", "tests")
                self.assertEqual(len(shown), 1)
                self.assertRegex(shown.pop(), r"^the commit [0-9a-f]{8} cannot be extracted$")
                self.assertEqual((len(gaps), passed), (5, 0))
                self.assertTrue(made and not any(os.path.exists(m) for m in made))
                self.assertEqual(record_tree._TREES, {})
                gaps, passed = end_check.record_gaps(BATCH, ["inc-1"], "gaugekit", "tests")
                self.assertEqual((gaps, passed), ([], 5))
            finally:
                record_tree.close()


if __name__ == "__main__":
    unittest.main()
