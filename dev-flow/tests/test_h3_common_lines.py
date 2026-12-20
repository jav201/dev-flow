"""R-H060-069: each check of increment h3 prints its gap lines, then its COUNTS line, then its summary, and exits 0 on no gap, 1 on a gap.

Why it matters: the stage runner and the operator read the exit code, the COUNTS keys and the summary to learn what was judged. A check
that exits 0 or prints PASS on a gap, drops a count key, counts the allowed record or a folder or a file it could not judge as the wrong
thing, or prints in the order the folder lists lets a broken tree pass with a green summary, and an order that moves with the machine
makes two runs of one tree differ. Both checks are driven as the stage runner drives them.
"""
import os
import unittest

import h3_common_support as sup

NOT_ON_WINDOWS = unittest.skipIf(sup.WINDOWS, "a symbolic link needs a privilege there")
LIMIT = 1048576
ORDER = ["d/green.txt", "d-green.txt", "B-green.txt", "a-green.txt", ".green-x.txt", "_green.txt", "Z-green.txt",
         "\u00e9-green.txt", "green.txt", "e/green-e5.txt"]


class TreeLines(sup.Common):
    """The tree check: exit codes, the three listings in order, the two counts."""

    def setUp(self):
        super().setUp()
        self.clean()

    def test_a_clean_tree_prints_counts_and_pass_and_exits_0(self):
        """R-H060-069/1 and /2 (T-744): a committed tree has no entry, so the form with no gap is the two lines COUNTS and summary,
        exit 0 and PASS (the next test holds the controls with a gap)."""
        self.assertEqual(self.tree(), (0, [sup.tree_counts(0, 0), sup.tree_summary(0, 0, 0)], ""))

    def test_a_gap_exits_1_and_the_summary_says_fail_and_counts_the_allowed_record_apart(self):
        """R-H060-069/1 to /4 (T-745): an untracked `notes.md` is the one gap; the untracked record is allowed and is not in
        `uncommitted` (mutants: exit 0; PASS; a COUNTS key dropped; the allowed record counted as uncommitted)."""
        self.write("notes.md", "x\n")
        self.write(sup.RECORD, "{}\n")
        self.assertEqual(self.tree(), (1, ["TREE  notes.md: untracked", sup.tree_counts(1, 1), sup.tree_summary(1, 1, 1)], ""))

    def test_the_listings_come_in_order_and_every_line_is_counted(self):
        """R-H060-069/9 (T-853): git status first, then the ignored files below the batch folder, then the flagged entries, though the
        later listings sort before the first; the three lines are all in `uncommitted` (mutant: leaves ignored and flagged out)."""
        self.write(".gitignore", "*.log\n")
        self.commit("rule")
        self.write("zz-notes.md", "x\n")
        self.write(f"{sup.INC_DIR}/run.log", "x\n")
        self.write(f"{sup.SRC}/dial.py", sup.DIAL + "# changed\n")
        self.git("update-index", "--assume-unchanged", f"{sup.SRC}/dial.py")
        want = ["TREE  zz-notes.md: untracked", f"TREE  {sup.INC_DIR}/run.log: ignored", f"TREE  {sup.SRC}/dial.py: hidden"]
        self.assertEqual(self.tree(), (1, want + [sup.tree_counts(3, 0), sup.tree_summary(3, 0, 3)], ""))

    def test_a_fault_line_is_one_gap_in_the_summary(self):
        """R-H060-069/8: a git fault is counted by the summary as one gap with exit 1 (mutant: leaves the fault line out of the count)."""
        with open(os.path.join(self.root, ".git", "index"), "wb") as f:
            f.write(b"not an index")
        self.assertEqual(self.tree(), (1, self.fault_lines(sup.TREE, "TREE  git: git status failed"), ""))


class EvidenceLines(sup.Common):
    """The evidence check: exit codes, the order of the paths, the three counts."""

    def pass_named(self, name, text="Ran 3 tests in 0.010s\n\nOK\n"):
        self.write(f"{sup.INC_DIR}/{name}", text)

    def test_a_passing_run_prints_counts_and_pass_and_exits_0(self):
        """R-H060-069/1 and /2 (T-777): one pass-named file with a passing run among the increment's files."""
        self.pass_named("evidence/green-e4.txt")
        files = self.evidence_files()
        self.assertEqual(self.evidence(), (0, [sup.evidence_counts(files, 1, 0), sup.evidence_summary(files, 1, 0, 0)], ""))

    def test_a_failed_run_exits_1_and_the_summary_says_fail(self):
        """R-H060-069/1 to /3 (T-778): `FAILED (failures=1)` on line 5 of the pass-named file (mutants: exit 0; PASS; a key dropped)."""
        self.pass_named("evidence/green-e4.txt", "Ran 3 tests in 0.010s\n\nOK\n\nFAILED (failures=1)\n")
        files = self.evidence_files()
        want = [sup.failed_line(f"{sup.INC_DIR}/evidence/green-e4.txt", 5), sup.evidence_counts(files, 1, 1), sup.evidence_summary(files, 1, 1, 1)]
        self.assertEqual(self.evidence(), (1, want, ""))

    def test_a_folder_is_not_counted_among_the_files(self):
        """R-H060-069/5: nested folders hold one file each and an empty folder holds none; only the regular files are counted
        (mutant: counts a folder in `evidence_files`)."""
        before = self.evidence_files()
        for rel in ("a/b/c.md", "a/d.md", "e/f/g/h.md"):
            self.write(f"{sup.INC_DIR}/{rel}", "x\n")
        os.makedirs(os.path.join(self.root, sup.INC_DIR, "empty", "inside"))
        self.assertEqual(self.evidence_files(), before + 3)
        self.assertEqual(self.evidence(), (0, [sup.evidence_counts(before + 3, 0, 0), sup.evidence_summary(before + 3, 0, 0, 0)], ""))

    def test_a_file_over_the_size_limit_is_pass_named_and_has_no_failed_run(self):
        """R-H060-069/6 (T-792): a pass-named file of 1048577 bytes is a gap and counts in `pass_named` alone (mutant: in `failed_runs`)."""
        self.pass_named("green.txt", "a" * (LIMIT + 1))
        files = self.evidence_files()
        path = f"{sup.INC_DIR}/green.txt"
        fix = "save the run as UTF-8 text of at most 1048576 bytes, or rename the file or its folder"
        line = f"EVIDENCE  {path}: named as a pass and exceeds the 1048576-byte size limit, so it cannot be shown to hold no failed run: {fix}"
        self.assertEqual(self.evidence(), (1, [line, sup.evidence_counts(files, 1, 0), sup.evidence_summary(files, 1, 0, 1)], ""))

    def test_the_lines_come_in_the_order_of_their_paths_byte_by_byte(self):
        """R-H060-069/7 (T-787): ten failing files written in the reverse of byte order, among them `d-green.txt` and `d/green.txt`
        (`-` sorts before `/`), upper case before lower case, a dot and an underscore, a character above ASCII: the lines follow the
        bytes of the paths (mutant: prints in the order the folder lists its entries)."""
        want = sorted((f"{sup.INC_DIR}/{x}" for x in ORDER), key=os.fsencode)
        self.assertNotEqual(want, sorted(want, key=lambda p: p.split("/")), "the fixture must tell byte order from folder-by-folder order")
        for path in reversed(want):
            self.write(path, sup.FAILED_LINE)
        files = self.evidence_files()
        lines = self.evidence()[1]
        self.assertEqual(lines[:-2], [sup.failed_line(p, 1) for p in want])
        self.assertEqual(lines[-2:], [sup.evidence_counts(files, len(want), len(want)), sup.evidence_summary(files, len(want), len(want), len(want))])

    @NOT_ON_WINDOWS
    def test_a_link_and_a_failed_run_are_ordered_together_and_both_counted_as_gaps(self):
        """R-H060-069/7 and /8 (T-788): a symbolic link `a-link` and `c/green.txt` with a failed run on line 2; the link line comes
        first by path, and the summary counts both lines."""
        os.symlink("01-requirements.md", os.path.join(self.root, sup.INC_DIR, "a-link"))
        self.pass_named("c/green.txt", "OK\nFAILED (failures=1)\n")
        files = self.evidence_files()
        link = f"EVIDENCE  {sup.INC_DIR}/a-link: is a symbolic link: keep only regular files and folders in the increment folder"
        want = [link, sup.failed_line(f"{sup.INC_DIR}/c/green.txt", 2)]
        self.assertEqual(self.evidence(), (1, want + [sup.evidence_counts(files, 1, 1), sup.evidence_summary(files, 1, 1, 2)], ""))

    def test_a_fault_line_is_one_gap_in_the_summary(self):
        """R-H060-069/8 (T-780): an increment the plan does not list is one gap with exit 1 and zero counts."""
        want = self.fault_lines(sup.EVIDENCE, f"EVIDENCE  base: {sup.BATCH}/inc-9: is not a row of the plan")
        self.assertEqual(self.drive(sup.EVIDENCE, "--batch", sup.BATCH, "--inc", "inc-9"), (1, want, ""))


if __name__ == "__main__":
    unittest.main()
