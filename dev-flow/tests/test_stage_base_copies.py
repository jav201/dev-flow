"""stage_trace.py (DF-1, finding 3), copies and absolute batch paths. An honest new requirements file stays an add; a copy is a gap."""
import os
import tempfile
import unittest

import toy
from test_stage_base import BATCH, Repo, cli, commit, own_text, plan_text


class CopiesAndPaths(Repo):
    def test_a_new_requirements_file_unlike_every_other_one_is_still_an_add(self):
        """--find-copies-harder must not turn an honest new file into a copy: inc-2's requirements share nothing with inc-1's."""
        self.full()
        text = own_text("inc-2")
        toy._write(self.root, f"{BATCH}/00-increments.md", plan_text("inc-1", "inc-2"))
        toy._write(self.root, f"{BATCH}/inc-2/01-requirements.md", text)
        add = commit(self.root, "inc-2: work of E1")
        base, first, _ = self.base_of("inc-2")
        self.assertEqual((base, first), (toy._git(self.root, "rev-parse", add + "^1"), add))

    def test_a_file_that_differs_from_another_increments_by_one_line_is_an_add(self):
        """The honest templated case: a copy is refused on byte identity only, never on similarity."""
        self.full()
        toy._write(self.root, f"{BATCH}/00-increments.md", plan_text("inc-1", "inc-2"))
        toy._write(self.root, f"{BATCH}/inc-2/01-requirements.md", toy.REQ + "\nOne line that only increment 2 has.\n")
        add = commit(self.root, "inc-2: work of E1")
        self.assertEqual(self.base_of("inc-2")[:2], (toy._git(self.root, "rev-parse", add + "^1"), add))

    def test_a_copy_whose_own_text_is_changed_in_the_copying_commit_is_an_add(self):
        """With the source edited in the same commit, the copy is a gap only while the copied file itself is unchanged."""
        self.full()
        toy._write(self.root, f"{BATCH}/00-increments.md", plan_text("inc-1", "inc-2"))
        toy._write(self.root, f"{BATCH}/inc-2/01-requirements.md", toy.REQ + "\nChanged in the copy.\n")
        toy._write(self.root, f"{BATCH}/inc-1/01-requirements.md", toy.REQ + "\nEdited source.\n")
        add = commit(self.root, "copy, change the copy, edit the source")
        self.assertEqual(self.base_of("inc-2")[1], add)

    def test_a_copy_of_an_untouched_folder_is_a_gap(self):
        """A byte-identical copy of a file that is not edited in the same commit is a copy, not an add."""
        self.full()
        toy._write(self.root, f"{BATCH}/00-increments.md", plan_text("inc-1", "inc-2"))
        toy._write(self.root, f"{BATCH}/inc-2/01-requirements.md", toy.REQ)
        commit(self.root, "inc-2 copied from inc-1")
        self.assertIn("moved or copied", self.gap_of("--batch", BATCH, "--inc", "inc-2", "--", "--stage", "E4"))

    def test_an_absolute_batch_inside_the_repository_is_placed(self):
        """The batch is resolved against the top level: the same increment as the relative spelling, the same base."""
        self.full()
        code, out, err = cli(self.root, "--batch", os.path.realpath(os.path.join(self.root, BATCH)), "--inc", "inc-1", "--", "--stage", "E4")
        self.assertIn(f"{self.t['inc_base']} (parent of {self.t['base']}", out.splitlines()[0], out + err)

    def test_an_absolute_batch_outside_the_repository_is_a_gap(self):
        """A path outside the repository is named as such, exit 1, never a base."""
        self.full()
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        self.assertIn("outside the repository", self.gap_of("--batch", other.name, "--inc", "inc-1", "--", "--stage", "E4"))


if __name__ == "__main__":
    unittest.main()
