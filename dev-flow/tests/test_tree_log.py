"""The step log is an ordinary entry (ruling F-13 and F-22 of class S; R-H060-075 is withdrawn): grown, edited, staged or deleted, it
is a line named by its state word, never allowed and never `rewritten`; only the stage's own record (`--record`) is allowed.

HEAD's copy of the log and the work-tree file are real bytes in a TreeRepo; the assertions read the printed lines and counts.
"""
import os
import unittest

import scan_check_base as base
import tree_support as ts
from tree_support import line

BIG = (b"x" * 1023 + b"\n") * 2048  # 2097152 bytes at HEAD, the size the old growth comparison read in full


class StepLog(ts.TreeRepo):
    def head(self, data):
        """Commit data as HEAD's step log."""
        self.write(ts.LOG, data)
        self.commit("log")

    def listed(self, state):
        """Run the check; assert the one line for the log in this state and the counts that go with it."""
        lines = self.only(line(ts.LOG, state))
        self.assertEqual(base.counts(lines), {"uncommitted": 1, "allowed": 0})

    def test_a_log_that_only_grew_is_modified(self):
        """Ruling F-13 (T-840): lines appended, with and without a line end at the end of HEAD's copy, are a gap named `modified`."""
        self.head(b"a\nb")
        self.write(ts.LOG, b"a\nb\nc\n")
        self.listed("modified")
        self.head(b"a\n")
        self.write(ts.LOG, b"a\nb\nc\nd\n")
        self.listed("modified")

    def test_a_log_that_grew_is_committed_with_the_fix_and_then_passes(self):
        """Ruling F-13: the way out of the line is the commit, so the grown log in a commit is no entry and the check passes."""
        self.grow()
        self.listed("modified")
        self.commit("the fix with the log line")
        self.only(code=0)

    def test_a_line_removed_edited_or_inserted_is_modified_not_rewritten(self):
        """Ruling F-13 (T-841, T-828): the shapes the old comparison named `rewritten` carry the plain state word now."""
        self.head(b"a\nb\n")
        for data in (b"b\n", b"a\nB\n", b"a\nX\nc\n", b"a\nx\nb\n", b"a\n"):
            with self.subTest(data=data):
                self.write(ts.LOG, data)
                self.listed("modified")

    def test_a_big_log_that_grew_is_modified(self):
        """Ruling F-13 (T-844): 2097152 bytes at HEAD and one line more: the same `modified`, no read of the content."""
        self.head(BIG)
        self.write(ts.LOG, BIG + b"more\n")
        self.listed("modified")

    def test_a_log_with_no_copy_at_head_is_untracked_then_added(self):
        """Ruling F-13 (T-842): with no log at HEAD the new file is `untracked`, and `added` once staged."""
        self.git("rm", "-q", ts.LOG)
        self.git("commit", "-q", "-m", "no log")
        self.write(ts.LOG, b"a\n")
        self.listed("untracked")
        self.git("add", ts.LOG)
        self.listed("added")

    def test_a_deleted_log_is_deleted(self):
        """Ruling F-13: the log removed from the work tree is `deleted`."""
        os.remove(os.path.join(self.root, ts.LOG))
        self.listed("deleted")

    def test_a_rewrite_staged_in_the_index_is_listed(self):
        """Ruling F-13 (G-1): the log rewritten and staged (`M `) is a line, whatever the work tree holds against the index."""
        self.write(ts.LOG, b"rewritten\n")
        self.git("add", ts.LOG)
        self.listed("modified")

    def test_a_log_rewritten_by_line_end_conversion_has_a_way_out(self):
        """Ruling F-13 (O-1): `eol=crlf` turns a log that only grew into a different byte string; it is listed `modified` and the
        commit that holds it is the way out, where the old comparison called it `rewritten` for ever."""
        self.write(".gitattributes", "*.log text eol=crlf\n")
        self.commit("attributes")
        self.grow()
        self.listed("modified")
        self.commit("log")
        self.only(code=0)

    def test_the_record_stays_the_one_allowed_entry_beside_the_log(self):
        """Ruling F-13: the record is allowed in any state, the log beside it is still a line."""
        self.grow()
        self.write(ts.RECORD, "{}\n")
        lines = self.only(line(ts.LOG, "modified"))
        self.assertEqual(base.counts(lines), {"uncommitted": 1, "allowed": 1})

    @ts.POSIX
    def test_a_log_replaced_by_a_link_is_listed_and_never_followed(self):
        """Ruling F-13 (T-843): a link in place of the log is `modified` (a type change), whatever the copy behind it holds."""
        self.write("copy.log", b"a\nb\n")
        self.commit("copy")
        os.remove(os.path.join(self.root, ts.LOG))
        os.symlink(os.path.join(self.root, "copy.log"), os.path.join(self.root, ts.LOG))
        self.listed("modified")

    @ts.POSIX
    def test_a_fifo_in_place_of_the_log_is_listed_and_never_blocks(self):
        """Ruling F-13 (T-843): the check opens no log, so a FIFO at its path ends the run with a verdict at once."""
        os.remove(os.path.join(self.root, ts.LOG))
        os.mkfifo(os.path.join(self.root, ts.LOG))
        _, lines, err = self.run_tree(*ts.ARGV, timeout=20)
        self.assertEqual((self.last.returncode, err), (1, ""))
        self.assertEqual(ts.gaps(lines), [line(ts.LOG, "modified")])


if __name__ == "__main__":
    unittest.main()
