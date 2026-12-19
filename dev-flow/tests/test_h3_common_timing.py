"""R-H060-070: each check of increment h3 prints its verdict within 5 s on the largest inputs the requirement names.

Why it matters: a check that tests each entry against the entries before it, counts line numbers from the start of the file for every
line, walks folders by recursion, re-checks every folder above each file or tries the item list from every position of a line passes
a small fixture and hangs, or ends with a traceback, on a real batch. The bound is the requirement's own 5 s, taken as the wall time of
the whole child run (start of Python included), with no margin added: the fixtures take well under 1 s on the machine that wrote them
(see the case file), and a mutant is minutes or tens of seconds. A child with no verdict in 60 s is killed and the test fails. The
evidence fixtures at depth 1500 need paths of about 3100 bytes, which Windows refuses, so they are skipped there with that reason.
"""
import os
import unittest

import h3_common_support as sup

BOUND = 5.0
LIMIT = 1048576
# The fixtures of 20000 files are made 60000 on POSIX: a quadratic mutant takes 3 s at 20000 on the writing machine, far over 5 s at 60000.
# On Windows they stay at the requirement's 20000: file creation there is several times slower, and three times the files would make the
# setup, not the check, the slowest step of the suite; the quadratic mutants stay killed on the Linux battery (ruling F-20).
SCALE = 1 if sup.WINDOWS else 3
COUNT = 20000 * SCALE
NEEDS_LONG_PATHS = unittest.skipIf(sup.WINDOWS, "a path of 3100 bytes is beyond the limit of Windows")


class TreeBounds(sup.Common):
    """The tree check on 20000 untracked files and on 20000 ignored files below the batch folder."""

    def setUp(self):
        super().setUp()
        self.clean()

    def test_many_untracked_files_get_a_verdict_in_time(self):
        """R-H060-070/1 (T-764): untracked files, three times the 20000 of the requirement (a verdict in time for 60000 is one for 20000),
        give one line each and the counts (mutant: tests each entry against the lines printed before it)."""
        self.bulk("bulk", COUNT)
        code, lines, err = self.tree()
        self.assertEqual((code, err, len(lines)), (1, "", COUNT + 2))
        self.assertEqual(lines[-2:], [sup.tree_counts(COUNT, 0), sup.tree_summary(COUNT, 0, COUNT)])
        self.assertLess(self.elapsed, BOUND)

    def test_many_ignored_files_below_the_batch_folder_get_a_verdict_in_time(self):
        """R-H060-070/1 (T-834): three times 20000 files under a committed `cache/` rule in the batch folder give one `ignored` line each."""
        self.write(".gitignore", "cache/\n")
        self.commit("rule")
        self.bulk(f"{sup.INC_DIR}/cache", COUNT)
        code, lines, err = self.tree()
        self.assertEqual((code, err, len(lines)), (1, "", COUNT + 2))
        self.assertEqual(lines[0], f"TREE  {sup.INC_DIR}/cache/f00000.txt: ignored")
        self.assertEqual(lines[-2:], [sup.tree_counts(COUNT, 0), sup.tree_summary(COUNT, 0, COUNT)])
        self.assertLess(self.elapsed, BOUND)


class EvidenceBounds(sup.Common):
    """The evidence check on many files, deep folders and one-megabyte pass-named files."""

    def judged_clean(self, files, named):
        """The run found no gap: exit 0, no traceback, COUNTS and the summary of this many files and pass-named files (the file count
        is given, not walked: a walk of 1500 levels recurses); and it was in time."""
        code, lines, err = self.evidence()
        self.assertEqual((code, err), (0, ""), lines[:5])
        self.assertEqual(lines, [sup.evidence_counts(files, named, 0), sup.evidence_summary(files, named, 0, 0)])
        self.assertLess(self.elapsed, BOUND)

    def test_many_files_get_a_verdict_in_time(self):
        """R-H060-070/1 (T-800): three times 20000 files in one folder of the increment, none pass-named."""
        before = self.evidence_files()
        self.bulk(f"{sup.INC_DIR}/many", COUNT)
        self.judged_clean(before + COUNT, 0)

    @NEEDS_LONG_PATHS
    def test_folders_nested_1500_levels_deep_end_with_a_verdict_not_a_traceback(self):
        """R-H060-070/3 (T-798): `f.txt` at the bottom of 1500 nested folders (mutant: walks by recursion, so it ends with a traceback)."""
        before = self.evidence_files()
        here = self.deep(f"{sup.INC_DIR}/deep", 1500)
        with open(os.path.join(here, "f.txt"), "wb") as f:
            f.write(b"x\n")
        self.judged_clean(before + 1, 0)

    @NEEDS_LONG_PATHS
    def test_100_pass_named_files_at_depth_1500_get_a_verdict_in_time(self):
        """R-H060-070/4 (T-858): 100 files `green-<n>.txt` holding `OK` at the bottom of 1500 nested folders, each opened once
        (mutant: checks every folder above each file again, about 9 s)."""
        before = self.evidence_files()
        here = self.deep(f"{sup.INC_DIR}/deep", 1500)
        for n in range(1, 101):
            with open(os.path.join(here, f"green-{n}.txt"), "wb") as f:
                f.write(b"OK\n")
        self.judged_clean(before + 100, 100)

    def pass_named_of(self, data):
        """Write one pass-named file of these bytes, which must be the size limit, and judge the increment."""
        self.assertEqual(len(data), LIMIT)
        before = self.evidence_files()
        with open(os.path.join(self.root, sup.INC_DIR, "green.txt"), "wb") as f:
            f.write(data)
        self.judged_clean(before + 1, 1)

    def test_a_pass_named_file_of_one_line_gets_a_verdict_in_time(self):
        """R-H060-070/5 (T-815): 1048576 bytes `=` and no line end."""
        self.pass_named_of(b"=" * LIMIT)

    def test_a_pass_named_file_of_one_line_of_items_with_no_time_gets_a_verdict_in_time(self):
        """R-H060-070/5 (T-865): one line of `1 passed, ` repeated to 1048576 bytes, no time after the items (mutant: tries the item
        list from every position of the line, quadratic)."""
        self.pass_named_of((b"1 passed, " * (LIMIT // 10 + 1))[:LIMIT])

    def test_a_pass_named_file_of_nothing_but_line_ends_gets_a_verdict_in_time(self):
        """R-H060-070/2: 1048576 LF bytes (mutant: counts the LF bytes before each line from the start of the file)."""
        self.pass_named_of(b"\n" * LIMIT)

    def test_a_failed_run_on_the_last_of_a_million_lines_gets_its_number_in_time(self):
        """R-H060-070/2: 1048576 bytes of LF then a failed-run line at the end: the number is one plus the LF bytes before it."""
        tail = b"FAILED (failures=1)"
        data = b"\n" * (LIMIT - len(tail)) + tail
        with open(os.path.join(self.root, sup.INC_DIR, "green.txt"), "wb") as f:
            f.write(data)
        files = self.evidence_files()
        code, lines, err = self.evidence()
        self.assertEqual((code, err), (1, ""), lines[:3])
        self.assertEqual(lines[0], sup.failed_line(f"{sup.INC_DIR}/green.txt", data.count(b"\n") + 1))
        self.assertEqual(lines[-2:], [sup.evidence_counts(files, 1, 1), sup.evidence_summary(files, 1, 1, 1)])
        self.assertLess(self.elapsed, BOUND)


if __name__ == "__main__":
    unittest.main()
