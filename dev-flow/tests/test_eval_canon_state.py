"""The fold-to-canon starting state: it must build on the shipped skill and still press END, or the eval case cannot run."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

import eval_canon_state as C
import toy

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
CHECK = os.path.join(SKILL, "scripts", "canon_check.py")
RECORDS = ("E0.json", "E1-inc-1.json", "E2-inc-1.json", "E4-inc-1.json", "E5-inc-1.json")


class CanonStateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.addClassCleanup(toy.rmtree_force, cls.tmp)
        cls.root = os.path.join(cls.tmp, "state")
        cls.info = C.build(cls.root)

    def test_build_returns_root_batch_and_canon(self):
        """The eval case reads these three keys; a build that raises leaves it with no state to grade."""
        self.assertEqual(set(self.info), {"root", "batch", "canon"})
        self.assertEqual(self.info["root"], self.root)
        self.assertTrue(os.path.isfile(os.path.join(self.root, self.info["canon"])))

    def test_every_sealed_stage_record_is_a_pass(self):
        """The state claims E0 to E5 ran on the shipped skill; a missing or failed record means it did not."""
        stages = os.path.join(self.root, C.BATCH, "stages")
        for name in RECORDS:
            with self.subTest(record=name):
                path = os.path.join(stages, name)
                self.assertTrue(os.path.isfile(path), name + " is missing")
                with open(path, encoding="utf-8") as f:
                    self.assertEqual(json.load(f)["result"], "PASS")

    def test_working_tree_is_clean_after_build(self):
        """The grader diffs against the last commit; leftover changes would be read as the candidate's work."""
        self.assertEqual(toy._git(self.root, "status", "--porcelain"), "")

    def test_start_state_still_presses_end_three_headings(self):
        """The case is only worth running while END fails on the 3 unfolded batch headings; if it passes, there is nothing to fold."""
        p = subprocess.run(
            [sys.executable, "-I", "-B", CHECK, "--stage", "END", "--canon", self.info["canon"], "--batch", self.info["batch"]],
            cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("3 batch heading(s)", (p.stdout.strip().splitlines() or [""])[-1])


if __name__ == "__main__":
    unittest.main()
