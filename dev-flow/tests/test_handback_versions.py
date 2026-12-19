"""R-H060-052: the Not run lines of every committed version of a hand-back file after the increment base are judged for the carry,
whatever the work tree and the HEAD commit hold now."""
import os
import unittest

import kept_check_base as kb
import handback_base as hb
from handback_base import HandbackRepo, PREFIX, RECORD, path_of

LOST = "the radar sweep was skipped."
OTHER = "the lidar sweep was skipped."
NONE_TEXT = kb.handback_text("tester")


class Versions(HandbackRepo):
    """ready() gives a committed good hand-back and record; the tester's hand-back then goes through the commits a test lists."""

    def setUp(self):
        super().setUp()
        self.ready()

    def version_gap(self, commit, role="tester", text=None, item=LOST):
        """The version gap of the Not run line `item` of the version `text` (the radar hand-back by default) at commit."""
        number = self.line_of(text or kb.handback_text(role, item), f"Not run: {item}")
        return f"{PREFIX}{path_of(role)} at {commit}:{number}: {hb.NOT_CARRIED}"

    def fault_gap(self, commit, text, role="tester"):
        return f"{PREFIX}{path_of(role)} at {commit}: {text}"


class ReplacedOrDeleted(Versions):
    """R-H060-052/1 to /3, /7: a version that a later commit replaced or deleted is judged, and one the record carries is not a gap."""

    def test_a_line_replaced_by_none_in_a_later_commit_is_still_judged(self):
        """R-H060-052/1: c3 holds a lost item and c4 holds Not run: None., the work tree equal to c4: the gap names c3 line (T-615)."""
        self.put("tester", kb.handback_text("tester", LOST))
        c3 = self.snap("c3")
        self.put("tester", NONE_TEXT)
        self.snap("c4")
        self.assertEqual(self.judge(), (1, [self.version_gap(c3)]), self.lines)

    def test_a_hand_back_deleted_after_the_base_is_still_judged(self):
        """R-H060-052/2: c3 adds a hand-back with a lost item and c4 deletes it: the gap names c3 (T-616)."""
        self.put("tester", kb.handback_text("tester", LOST))
        c3 = self.snap("c3")
        os.remove(os.path.join(self.root, path_of("tester")))
        self.snap("c4")
        self.assertEqual(self.judge(), (1, [self.version_gap(c3)]), self.lines)

    def test_a_version_between_the_first_and_the_last_commit_is_judged(self):
        """R-H060-052/3: c3 and c4 each hold another lost item and c5 holds None.: a gap for c3 and one for c4 (T-618)."""
        self.put("tester", kb.handback_text("tester", LOST))
        c3 = self.snap("c3")
        self.put("tester", kb.handback_text("tester", OTHER))
        c4 = self.snap("c4")
        self.put("tester", NONE_TEXT)
        self.snap("c5")
        code, gaps = self.judge()
        self.assertEqual((code, gaps), (1, [self.version_gap(c3), self.version_gap(c4, item=OTHER)]), self.lines)

    def test_a_version_the_record_carries_is_no_gap(self):
        """R-H060-052/7: c3 holds the item the record carries and c4 holds None.: no gap, exit 0 (T-638)."""
        self.put("tester", kb.handback_text("tester", kb.VALID_NOT_RUN))
        self.snap("c3")
        self.put("tester", NONE_TEXT)
        self.snap("c4")
        self.assertEqual(self.judge(), (0, []), self.lines)


class VersionFaults(Versions):
    """R-H060-052/4, /5: a version over the size limit or not UTF-8 is a fault of that version and is not read as text."""

    def test_a_version_one_byte_over_the_limit_is_a_gap(self):
        """R-H060-052/4: a version of 1048577 bytes at c3, replaced at c4, gives the size-limit gap at c3 (T-619)."""
        self.put("tester", hb.padded("Not run: None.\n"))
        c3 = self.snap("c3")
        self.put("tester", NONE_TEXT)
        self.snap("c4")
        code, gaps = self.judge()
        self.assertEqual((code, gaps), (1, [self.fault_gap(c3, "exceeds the 1048576-byte size limit")]), self.lines)

    def test_a_version_that_is_not_utf8_is_a_gap_not_decoded_with_replacement(self):
        """R-H060-052/5: a version holding the byte 0xff at c3, replaced at c4, gives the not-valid-UTF-8 gap at c3 (T-620)."""
        self.put("tester", b"Not run: None.\n\xff\n")
        c3 = self.snap("c3")
        self.put("tester", NONE_TEXT)
        self.snap("c4")
        code, gaps = self.judge()
        self.assertEqual((code, gaps), (1, [self.fault_gap(c3, "is not valid UTF-8")]), self.lines)


class WhichHandBacks(Versions):
    """R-H060-052/6, /8: only hand-back files directly in this increment folder count, and every parent of a merge is followed."""

    def test_a_version_of_another_increment_folder_is_not_judged(self):
        """R-H060-052/6: a lost item added and deleted in inc-2 after the base gives no gap in inc-1 (T-622)."""
        other = f"{kb.BATCH}/inc-2/handback-tester.md"
        self.write(other, kb.handback_text("tester", LOST))
        self.snap("c3")
        os.remove(os.path.join(self.root, other))
        self.snap("c4")
        self.assertEqual(self.judge(), (0, []), self.lines)

    def test_a_version_on_a_merged_side_branch_is_judged(self):
        """R-H060-052/8: c3 adds and c4 deletes a hand-back on a side branch merged with the first parent's own tree: c3 is judged (T-625)."""
        main = self.git("rev-parse", "--abbrev-ref", "HEAD").strip()
        self.git("checkout", "-q", "-b", "side")
        self.put("x", kb.handback_text("x", LOST))
        c3 = self.snap("c3")
        os.remove(os.path.join(self.root, path_of("x")))
        self.snap("c4")
        self.git("checkout", "-q", main)
        self.git("merge", "-q", "--no-ff", "-s", "ours", "-m", "merge side", "side")
        code, gaps = self.judge()
        self.assertEqual((code, gaps), (1, [self.version_gap(c3, role="x")]), self.lines)


if __name__ == "__main__":
    unittest.main()
