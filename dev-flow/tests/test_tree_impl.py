"""Implementer's own unit test of tree_check.py: one test per node of the graph (the testers' modules are the real tests)."""
import os
import subprocess
import sys
import unittest
from unittest import mock

import scan_check_base as base

sys.path.insert(0, os.path.join(base.SKILL, "scripts"))
import tree_check  # noqa: E402

LOG = f"{base.BATCH}/steps.log"
RECORD = f"{base.BATCH}/stages/E5-{base.INC}.json"
ARGV = ["--batch", base.BATCH, "--record", RECORD]


class TreeImpl(base.ScanRepo):
    def setUp(self):
        super().setUp()
        self.write(LOG, "a\n")
        self.commit("log")
        patch = mock.patch.dict(os.environ, self.env, clear=True)
        patch.start()
        self.addCleanup(patch.stop)

    def run_tree(self, *argv, cwd=None):
        run = subprocess.run([sys.executable, "-I", "-B", os.path.join(base.SKILL, "scripts", "tree_check.py"), *argv],
                             cwd=cwd or self.root, env=self.env, capture_output=True, text=True, encoding="utf-8")
        return run.returncode, run.stdout.split("\n")[:-1], run.stderr

    def test_main_passes_on_a_committed_tree_and_fails_on_an_untracked_file_and_a_grown_log(self):
        code, out, _ = self.run_tree(*ARGV)
        self.assertEqual((code, out[-2]), (0, 'COUNTS {"uncommitted": 0, "allowed": 0}'))
        self.write("notes.md", "x\n")
        self.write(LOG, "a\nb\n")
        self.write(RECORD, "{}\n")
        code, out, _ = self.run_tree(*ARGV)
        self.assertEqual((code, out[:2]), (1, [f"TREE  {LOG}: modified", "TREE  notes.md: untracked"]))
        self.assertEqual(out[-1], "tree_check: 2 path(s) not committed, 1 allowed, 2 gap(s) · FAIL")

    def test_main_refuses_a_subfolder_and_a_bad_path(self):
        os.makedirs(os.path.join(self.root, "src"))
        code, out, _ = self.run_tree(*ARGV, cwd=os.path.join(self.root, "src"))
        self.assertEqual((code, out[0]), (1, "TREE  git: run the stage from the repository top level"))
        code, out, err = self.run_tree("--batch", "../v2", *ARGV[2:])
        self.assertEqual((code, out), (2, []))
        self.assertTrue(err.startswith("usage: tree_check.py --batch <batch>"))

    def test_listed_gives_status_entries_in_git_order(self):
        self.write("new/a.txt", "1")
        self.write("README.md", "changed\n")
        self.assertEqual(tree_check.listed(self.root), [(" M", "README.md"), ("??", "new/a.txt")])

    def test_ignored_lists_files_below_the_batch_folder_only(self):
        self.write(".gitignore", "*.log\n")
        self.commit("ignore")
        for rel in (f"{base.BATCH}/{base.INC}/run.log", f"{base.BATCH}-old/x.log", "build/out.log"):
            self.write(rel, "x")
        self.assertEqual(tree_check.ignored(self.root, base.BATCH), [f"{base.BATCH}/{base.INC}/run.log"])

    def test_flagged_lists_assume_unchanged_and_skip_worktree_entries(self):
        self.git("update-index", "--assume-unchanged", "README.md")
        self.assertEqual(tree_check.flagged(self.root), ["README.md"])
        self.git("update-index", "--no-assume-unchanged", "README.md")
        self.git("update-index", "--skip-worktree", "README.md")
        self.assertEqual(tree_check.flagged(self.root), ["README.md"])
        os.remove(os.path.join(self.root, "README.md"))
        self.assertEqual(tree_check.flagged(self.root), [])

    def test_state_word_counts_a_letter_in_either_column(self):
        words = {"??": "untracked", "UU": "conflict", "AU": "conflict", " D": "deleted", "AD": "deleted", " A": "added",
                 "AM": "added", " M": "modified", "T ": "modified"}
        self.assertEqual({xy: tree_check.state_word(xy) for xy in words}, words)

    def test_tree_lines_orders_entries_then_ignored_then_hidden(self):
        entries = [(" M", LOG), ("??", RECORD), ("??", "n.md")]
        lines, counts = tree_check.tree_lines(entries, ["i.log"], ["h.py"], RECORD)
        self.assertEqual(lines, [f"TREE  {LOG}: modified", "TREE  n.md: untracked", "TREE  i.log: ignored", "TREE  h.py: hidden"])
        self.assertEqual(counts, {"uncommitted": 4, "allowed": 1})
        self.assertEqual(tree_check.tree_lines(entries[1:2], [], [], RECORD), ([], {"uncommitted": 0, "allowed": 1}))


if __name__ == "__main__":
    unittest.main()
