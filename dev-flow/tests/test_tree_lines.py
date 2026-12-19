"""R-H060-059, R-H060-069 and R-H060-073: the two pure steps of the tree check, state_word and tree_lines, on the graph's examples.

These call the pinned signatures of interfaces.md (state_word(xy), tree_lines(entries, ignored, flagged, record)); the
runs through the shipped command line are in test_tree_entries.py, test_tree_hidden.py and test_tree_log.py.
"""
import unittest

import tree_support as ts

REC, LOG = ts.RECORD, ts.LOG


def lines_of(entries, ignored=(), flagged=()):
    """tree_lines on these inputs with the record of the shipped stage entry; -> (lines, counts)."""
    return ts.module().tree_lines(list(entries), list(ignored), list(flagged), REC)


class StateWords(unittest.TestCase):
    def check(self, words, expected):
        for xy in words:
            with self.subTest(xy=xy):
                self.assertEqual(ts.module().state_word(xy), expected)

    def test_untracked(self):
        """R-H060-059 (T-766)."""
        self.check(["??"], "untracked")

    def test_the_seven_conflict_pairs_are_conflict(self):
        """R-H060-059/10 (T-767): a conflict is named before any letter D or A of its pair is read."""
        self.check(["UU", "AA", "DD", "AU", "UA", "UD", "DU"], "conflict")

    def test_a_d_in_either_column_is_deleted_before_an_a(self):
        """R-H060-059/14 (T-768): `AD` is deleted."""
        self.check([" D", "D ", "AD", "MD"], "deleted")

    def test_an_a_in_either_column_is_added(self):
        """R-H060-059/13 (T-769): ` A` (intent to add) and `AM` and `AT` are added."""
        self.check(["A ", " A", "AM", "AT"], "added")

    def test_every_other_status_is_modified(self):
        """R-H060-059 (T-770): a type change and a letter a later git prints are modified."""
        self.check([" M", "M ", "MM", " T", "T ", "X "], "modified")


class TreeLines(unittest.TestCase):
    def test_the_record_is_allowed_and_the_rest_listed(self):
        """R-H060-059/8 (T-771): the record passes, the record of another stage and the step log are lines."""
        entries = [(" M", LOG), ("??", ".dev-flow/v2/stages/E4-inc-1.json"), ("??", REC)]
        self.assertEqual(lines_of(entries), ([f"TREE  {LOG}: modified", "TREE  .dev-flow/v2/stages/E4-inc-1.json: untracked"],
                                             {"uncommitted": 2, "allowed": 1}))

    def test_a_path_listed_twice_is_two_lines(self):
        """R-H060-061 (T-772)."""
        lines, _ = lines_of([("D ", "notes.md"), ("??", "notes.md")])
        self.assertEqual(lines, ["TREE  notes.md: deleted", "TREE  notes.md: untracked"])

    def test_a_path_is_allowed_by_its_whole_value_only(self):
        """R-H060-059/8 (T-773): `old/E5-inc-1.json` and `E5-inc-1.json.bak` are lines, though the base name or the start is the record's."""
        entries = [("??", "old/E5-inc-1.json"), ("??", REC + ".bak")]
        self.assertEqual(lines_of(entries), (["TREE  old/E5-inc-1.json: untracked", f"TREE  {REC}.bak: untracked"],
                                             {"uncommitted": 2, "allowed": 0}))

    def test_a_record_is_allowed_in_any_state(self):
        """R-H060-059 (T-774)."""
        self.assertEqual(lines_of([(" D", REC)]), ([], {"uncommitted": 0, "allowed": 1}))

    def test_the_lines_keep_the_name_as_git_gave_it(self):
        """R-H060-061 (T-775): the mask belongs to the printing, tree_lines keeps the newline."""
        lines, _ = lines_of([("??", "a\nb.txt"), ("UU", "k.txt")])
        self.assertEqual(lines, ["TREE  a\nb.txt: untracked", "TREE  k.txt: conflict"])

    def test_no_entry_no_line(self):
        """R-H060-069 (T-776)."""
        self.assertEqual(lines_of([]), ([], {"uncommitted": 0, "allowed": 0}))

    def test_the_step_log_is_named_by_its_state_word_like_any_entry(self):
        """R-H060-059 (T-852, ruling F-13): no state of the step log is allowed or named `rewritten`."""
        for xy, word in ((" M", "modified"), ("M ", "modified"), (" D", "deleted"), ("??", "untracked"), ("UU", "conflict")):
            with self.subTest(xy=xy):
                self.assertEqual(lines_of([(xy, LOG)]), ([f"TREE  {LOG}: {word}"], {"uncommitted": 1, "allowed": 0}))

    def test_the_status_lines_come_before_the_ignored_and_the_flagged(self):
        """R-H060-073 (T-853): the three listings in their order, each entry counted."""
        lines, counts = lines_of([("??", "notes.md")], ignored=[".dev-flow/v2/inc-1/run.log"], flagged=["src/a.py"])
        self.assertEqual(lines, ["TREE  notes.md: untracked", "TREE  .dev-flow/v2/inc-1/run.log: ignored", "TREE  src/a.py: hidden"])
        self.assertEqual(counts, {"uncommitted": 3, "allowed": 0})

    def test_an_ignored_record_and_log_are_lines(self):
        """R-H060-073/3 (T-854): an ignored path is never allowed."""
        lines, counts = lines_of([], ignored=[REC, LOG])
        self.assertEqual(lines, [f"TREE  {REC}: ignored", f"TREE  {LOG}: ignored"])
        self.assertEqual(counts, {"uncommitted": 2, "allowed": 0})

    def test_a_flagged_path_that_git_status_lists_gives_two_lines(self):
        """R-H060-073 (T-855)."""
        lines, _ = lines_of([("M ", "src/a.py")], flagged=["src/a.py"])
        self.assertEqual(lines, ["TREE  src/a.py: modified", "TREE  src/a.py: hidden"])


if __name__ == "__main__":
    unittest.main()
