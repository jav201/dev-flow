"""R-H060-059: the tree check prints one `TREE  <path>: <state>` line for each entry of git status that is not allowed.

Each test builds a real git state in a TreeRepo and runs tree_check.py from the top level; the assertions read the printed lines
only (the shipped surface), never the git commands the check ran.
"""
import os
import unittest

import scan_check_base as base
import tree_support as ts
from tree_support import line, untracked


class Listing(ts.TreeRepo):
    def test_a_committed_tree_has_no_entry(self):
        """R-H060-059 (T-744): the work tree equals HEAD: no line, PASS, nothing allowed."""
        code, lines, err = self.tree()
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(base.counts(lines), {"uncommitted": 0, "allowed": 0})
        self.assertEqual(lines[-1], ts.summary(0, 0, 0))

    def test_an_untracked_file_is_listed_and_the_record_is_allowed(self):
        """R-H060-059/1 (T-745): an untracked `notes.md` is a line, the untracked record is allowed."""
        self.write("notes.md", "x\n")
        self.write(ts.RECORD, "{}\n")
        code, lines, err = self.tree()
        self.assertEqual((code, err), (1, ""))
        self.assertEqual(ts.gaps(lines), [untracked("notes.md")])
        self.assertEqual(base.counts(lines), {"uncommitted": 1, "allowed": 1})
        self.assertEqual(lines[-1], ts.summary(1, 1, 1))

    def test_the_files_of_an_untracked_folder_are_listed_one_by_one(self):
        """R-H060-059/2: `new/a.txt` and `new/b.txt` give two lines, never the one line `new/`."""
        self.write("new/a.txt", "a\n")
        self.write("new/b.txt", "b\n")
        self.only(untracked("new/a.txt"), untracked("new/b.txt"))

    def test_a_staged_rename_is_two_entries(self):
        """R-H060-059/3 (T-758): a staged rename is the old path deleted and the new path added, never the new path alone."""
        self.write("src/x.py", "x = 1\n")
        self.commit("x")
        self.git("mv", "src/x.py", "src/y.py")
        self.only(line("src/x.py", "deleted"), line("src/y.py", "added"))

    def test_a_file_changed_in_the_work_tree_alone_is_listed(self):
        """R-H060-059/4: ` M` is a line named modified."""
        self.write("README.md", "changed\n")
        self.only(line("README.md", "modified"))

    def test_a_change_staged_in_the_index_and_not_committed_is_listed(self):
        """R-H060-059/5: `M ` and `A ` are lines: staging is not committing."""
        self.write("README.md", "changed\n")
        self.write("fresh.py", "x = 2\n")
        self.git("add", "README.md", "fresh.py")
        self.only(line("README.md", "modified"), line("fresh.py", "added"))

    def test_a_deleted_tracked_file_is_listed(self):
        """R-H060-059/6: a tracked file removed from the work tree is a line named deleted."""
        os.remove(os.path.join(self.root, "src", "app.py"))
        self.only(line("src/app.py", "deleted"))

    def test_a_file_git_ignores_outside_the_batch_folder_is_no_entry(self):
        """R-H060-059/7: an ignored build cache is no line: git status does not list it and the check adds none."""
        self.write(".gitignore", "*.log\n")
        self.commit("ignore")
        self.write("build/out.log", "x\n")
        self.only(code=0)

    def test_only_the_record_path_itself_is_allowed(self):
        """R-H060-059/8: the record is allowed, a sibling record of another stage in the same folder is a line."""
        self.write(ts.RECORD, "{}\n")
        self.write(f"{ts.V2}/stages/E4-inc-1.json", "{}\n")
        self.only(untracked(f"{ts.V2}/stages/E4-inc-1.json"))

    def test_a_step_log_is_an_ordinary_entry_in_each_state(self):
        """R-H060-059 (T-828, ruling F-13): the step log is no allowed entry: grown is `modified`, edited in place `modified`,
        deleted `deleted`, a new one untracked, and the record stays the one allowed path."""
        self.grow()
        self.only(line(ts.LOG, "modified"))
        self.write(ts.LOG, "B\n")
        self.only(line(ts.LOG, "modified"))
        os.remove(os.path.join(self.root, ts.LOG))
        self.only(line(ts.LOG, "deleted"))
        self.git("rm", "-q", "--cached", ts.LOG)
        self.git("commit", "-q", "-m", "no log")
        self.write(ts.LOG, "a\n")
        self.write(ts.RECORD, "{}\n")
        lines = self.only(untracked(ts.LOG))
        self.assertEqual(base.counts(lines), {"uncommitted": 1, "allowed": 1})

    def test_a_log_staged_in_the_index_is_listed_too(self):
        """R-H060-059 (ruling F-13, G-1): a rewrite of the step log staged in the index is no pass: `M ` is `modified`."""
        self.write(ts.LOG, "rewritten\n")
        self.git("add", ts.LOG)
        self.only(line(ts.LOG, "modified"))

    def test_the_record_is_allowed_in_any_state(self):
        """R-H060-059 (T-774): a committed record deleted from the work tree is allowed (the runner writes it after the checks)."""
        self.write(ts.RECORD, "{}\n")
        self.commit("record")
        os.remove(os.path.join(self.root, ts.RECORD))
        code, lines, _ = self.tree()
        self.assertEqual((code, ts.gaps(lines)), (0, []))
        self.assertEqual(base.counts(lines), {"uncommitted": 0, "allowed": 1})

    def test_a_conflict_is_named_conflict(self):
        """R-H060-059/10: a merge that leaves `UU` names the file conflict, not modified."""
        self.git("checkout", "-q", "-b", "side")
        self.write("README.md", "side\n")
        self.commit("side")
        self.git("checkout", "-q", "-")
        self.write("README.md", "main\n")
        self.commit("main")
        self.sub_git(self.root, "merge", "side", check=False)
        self.only(line("README.md", "conflict"))

    def test_a_file_added_and_then_changed_is_named_added(self):
        """R-H060-059/11: `AM` is added, not modified."""
        self.write("n.py", "x = 1\n")
        self.git("add", "n.py")
        self.write("n.py", "x = 2\n")
        self.only(line("n.py", "added"))

    def test_a_submodule_at_another_commit_is_an_entry(self):
        """R-H060-059/12 (T-763 first half): a submodule whose checked-out commit differs from the committed one is a line."""
        folder = self.submodule()
        self.new_commit_in(folder)
        self.only(line("mod", "modified"))

    def test_an_intent_to_add_file_is_named_added(self):
        """R-H060-059/13 (T-759): `git add -N` lists ` A`: the state is added, not modified."""
        self.write("n.txt", "n\n")
        self.git("add", "-N", "n.txt")
        self.only(line("n.txt", "added"))

    def test_a_file_added_and_then_deleted_is_named_deleted(self):
        """R-H060-059/14: `AD` is deleted, not added."""
        self.write("n.txt", "n\n")
        self.git("add", "n.txt")
        os.remove(os.path.join(self.root, "n.txt"))
        self.only(line("n.txt", "deleted"))

    def test_a_line_ends_at_its_state_word(self):
        """R-H060-059/15: the whole line of an untracked file is `TREE  notes.md: untracked`, no way out after the word."""
        self.write("notes.md", "x\n")
        _, lines, _ = self.tree()
        self.assertEqual(lines[0], "TREE  notes.md: untracked")
        self.assertEqual(len([x for x in lines if x.startswith("TREE  ")]), 1)


class Order(ts.TreeRepo):
    def test_entries_come_in_the_order_git_lists_them(self):
        """R-H060-059 (T-759): modified, intent-to-add, deleted and added-then-changed, in the order of their paths."""
        self.write("old.txt", "o\n")
        self.commit("old")
        self.write("README.md", "changed\n")
        self.write("n.txt", "n\n")
        self.git("add", "-N", "n.txt")
        os.remove(os.path.join(self.root, "old.txt"))
        self.write("src/z.py", "z = 1\n")
        self.git("add", "src/z.py")
        self.write("src/z.py", "z = 2\n")
        code, lines, _ = self.tree()
        self.assertEqual(code, 1)
        self.assertEqual(ts.gaps(lines), [line("README.md", "modified"), line("n.txt", "added"), line("old.txt", "deleted"),
                                          line("src/z.py", "added")])
        self.assertEqual(base.counts(lines), {"uncommitted": 4, "allowed": 0})

    def test_a_path_git_lists_twice_is_two_lines(self):
        """R-H060-059 (T-772): `D ` and `??` of one path give two lines."""
        self.write("notes.md", "x\n")
        self.commit("notes")
        self.git("rm", "-q", "--cached", "notes.md")
        self.only(line("notes.md", "deleted"), untracked("notes.md"))


if __name__ == "__main__":
    unittest.main()
