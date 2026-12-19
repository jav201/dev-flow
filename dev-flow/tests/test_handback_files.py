"""R-H060-047: a hand-back file or the validation record that cannot be judged is one fault line, and nothing is judged from it."""
import os
import unittest

import kept_check_base as kb
import handback_base as hb
from handback_base import HandbackRepo, PREFIX, RECORD, path_of

GOOD = kb.handback_text("tester", kb.VALID_NOT_RUN)
DIFFERS = "differs from its commit: commit it, then run the stage"


def fault(path, text):
    return f"{PREFIX}{path}: {text}"


class WorkTreeFaults(HandbackRepo):
    """R-H060-047/1, /2, /11: what the work tree holds must be a regular file reached through folders only."""

    def test_a_linked_hand_back_is_not_read(self):
        """R-H060-047/1: handback-tester.md a link to a good hand-back gives the not-a-regular-file line (T-491)."""
        self.ready()
        self.symlink("handback-implementer.md", path_of("tester"))
        code, gaps = self.judge()
        self.assertEqual(code, 1, self.lines)
        self.assertEqual([x for x in gaps if f"{path_of('tester')}: " in x][:1], [fault(path_of("tester"), "is not a regular file")])

    def test_a_committed_record_deleted_from_the_work_tree_is_a_gap(self):
        """R-H060-047/2: the record deleted after its commit gives the is-missing line (T-505)."""
        self.ready()
        os.remove(os.path.join(self.root, RECORD))
        code, gaps = self.judge()
        self.assertEqual((code, gaps), (1, [fault(RECORD, "is missing from the work tree")]), self.lines)

    def test_a_linked_batch_folder_is_not_read_through(self):
        """R-H060-047/11: the batch folder named through a link to the committed folder that holds the hand-backs gives the exact gap, one line (T-606)."""
        self.ready()
        link = f"{kb.BATCH}/link-v2"
        self.symlink(".", link)
        code, self.lines, self.err = self.run_check("handbacks", "--batch", link, "--inc", kb.INC)
        self.assertEqual((code, self.err), (1, ""), self.lines)
        self.assertEqual([x for x in self.lines if x.startswith(PREFIX)], [fault(f"{link}/{kb.INC}", "is not a folder of the work tree")])
        self.assertNotIn('"handbacks": 1', "".join(self.lines), self.lines)


class ReadFaults(HandbackRepo):
    """R-H060-047/3, /4: a hand-back file over the size limit or not UTF-8 is a fault, committed or not."""

    def committed_fault(self, data, text):
        self.ready()
        self.put("tester", data)
        self.snap("tester")
        code, gaps = self.judge()
        self.assertEqual(code, 1, self.lines)
        self.assertIn(fault(path_of("tester"), text), gaps)

    def test_a_file_one_byte_over_the_limit_is_not_read(self):
        """R-H060-047/3: a hand-back of 1048577 bytes gives the size-limit line (T-492)."""
        self.committed_fault(hb.padded("Not run: None.\n"), "exceeds the 1048576-byte size limit")

    def test_a_file_that_is_not_utf8_is_not_decoded_with_replacement(self):
        """R-H060-047/4: a hand-back holding the byte 0xff gives the not-valid-UTF-8 line (T-493)."""
        self.committed_fault(b"Not run: None.\n\xff\n", "is not valid UTF-8")


class CommitFaults(HandbackRepo):
    """R-H060-047/5 to /9: a hand-back file and the record must be committed, regular there and equal to the work tree."""

    def test_a_hand_back_never_added_is_a_gap(self):
        """R-H060-047/5: handback-tester.md written and not added gives the not-committed line (T-488)."""
        self.ready()
        self.put("tester", GOOD)
        code, gaps = self.judge()
        self.assertEqual((code, gaps), (1, [fault(path_of("tester"), "is not committed")]), self.lines)

    def test_a_hand_back_committed_as_a_link_is_a_gap(self):
        """R-H060-047/6: handback-tester.md committed as a link and now a regular file gives the not-regular-in-commit line (T-489)."""
        self.ready()
        self.symlink("handback-implementer.md", path_of("tester"))
        self.snap("link")
        os.remove(os.path.join(self.root, path_of("tester")))
        self.put("tester", GOOD)
        code, gaps = self.judge()
        self.assertEqual(code, 1, self.lines)
        self.assertIn(fault(path_of("tester"), "is not a regular file in the commit"), gaps)

    def test_a_hand_back_edited_after_its_commit_is_a_gap(self):
        """R-H060-047/7: handback-tester.md edited after its commit gives the differs-from-its-commit line (T-490)."""
        self.ready()
        self.put("tester", GOOD)
        self.snap("tester")
        self.put("tester", GOOD + "\nMore.\n")
        code, gaps = self.judge()
        self.assertEqual((code, gaps), (1, [fault(path_of("tester"), DIFFERS)]), self.lines)

    def test_a_record_edited_after_its_commit_is_a_gap(self):
        """R-H060-047/8: the record edited after its commit gives the differs-from-its-commit line (T-502)."""
        self.ready()
        self.put_record("Another item.")
        code, gaps = self.judge()
        self.assertEqual((code, gaps), (1, [fault(RECORD, DIFFERS)]), self.lines)

    def test_a_record_never_added_is_a_gap(self):
        """R-H060-047/9: a record written and not added gives the not-committed line (T-503)."""
        self.ready(commit=False)
        self.git("add", "-A")
        self.git("reset", "-q", "--", RECORD)
        self.git("commit", "-q", "-m", "all but the record")
        code, gaps = self.judge()
        self.assertEqual((code, gaps), (1, [fault(RECORD, "is not committed")]), self.lines)


class RecordFaultJudgesNoCarry(HandbackRepo):
    """R-H060-047/10: a record with a fault is read for no carry, whatever text the work tree holds."""

    def test_no_line_is_carried_into_a_record_that_differs_from_its_commit(self):
        """R-H060-047/10: a record edited to drop the item the hand-back lists gives the record fault and no not-carried line."""
        self.ready()
        self.put_record("Nothing like it.")
        code, gaps = self.judge()
        self.assertEqual(code, 1, self.lines)
        self.assertIn(fault(RECORD, DIFFERS), gaps)
        self.assertEqual([x for x in gaps if hb.NOT_CARRIED in x], [], gaps)


if __name__ == "__main__":
    unittest.main()
