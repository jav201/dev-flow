"""R-H060-046: the hand-back check finds hand-back files in the increment folder, names the entries that look like one and are not,
and reports an increment folder it cannot list, never an error."""
import os
import shutil
import unittest

import kept_check_base as kb
import handback_base as hb
from handback_base import HandbackRepo, PREFIX, path_of

OK = kb.handback_text("tester")


def not_a_name(path):
    return f"{PREFIX}{path}: is not a hand-back name: write handback-<role>.md"


class FilesPresent(HandbackRepo):
    """R-H060-046/1, /4: a hand-back file of this increment must exist, and none of another increment folder counts."""

    def test_no_hand_back_file_is_a_gap(self):
        """R-H060-046/1: a committed record and no hand-back file give the one no-hand-back line and exit 1."""
        self.bare()
        self.assertEqual(self.judge(), (1, [hb.NO_FILE]), self.lines)

    def test_a_hand_back_of_another_increment_folder_does_not_count(self):
        """R-H060-046/4: a committed hand-back in inc-2 leaves inc-1 with the no-hand-back line."""
        self.bare()
        self.write(f"{kb.BATCH}/inc-2/handback-tester.md", OK)
        self.snap("other increment")
        self.assertEqual(self.judge(), (1, [hb.NO_FILE]), self.lines)


class NamesOut(HandbackRepo):
    """R-H060-046/2, /3, /5, /6, /7: an entry that reads as a hand-back file name and is none is a gap; a lookalike word is not."""

    def beside(self, name, *, with_good):
        self.bare()
        if with_good:
            self.put("implementer", kb.handback_text("implementer", kb.VALID_NOT_RUN))
        self.write(f"{kb.INC_DIR}/{name}", OK)
        self.snap("entry")
        return f"{kb.INC_DIR}/{name}"

    def test_a_capitalised_role_is_named(self):
        """R-H060-046/2: handback-Integrator.md beside a good hand-back gives its one not-a-name line (T-483)."""
        path = self.beside("handback-Integrator.md", with_good=True)
        self.assertEqual(self.judge(), (1, [not_a_name(path)]), self.lines)

    def test_a_file_with_no_role_is_named_and_leaves_no_hand_back(self):
        """R-H060-046/3: handback.md alone gives its not-a-name line and the no-hand-back line (T-484)."""
        path = self.beside("handback.md", with_good=False)
        code, gaps = self.judge()
        self.assertEqual((code, sorted(gaps)), (1, sorted([not_a_name(path), hb.NO_FILE])), self.lines)

    def test_handbook_is_not_flagged(self):
        """R-H060-046/5: handbook.md alone gives the no-hand-back line only (T-485)."""
        self.beside("handbook.md", with_good=False)
        self.assertEqual(self.judge(), (1, [hb.NO_FILE]), self.lines)

    def test_a_hyphenated_spelling_is_named(self):
        """R-H060-046/6: hand-back-tester.md beside a committed handback-tester.md gives its not-a-name line (T-607)."""
        self.bare()
        self.put("tester", kb.handback_text("tester", kb.VALID_NOT_RUN))
        path = f"{kb.INC_DIR}/hand-back-tester.md"
        self.write(path, OK)
        self.snap("both")
        self.assertEqual(self.judge(), (1, [not_a_name(path)]), self.lines)

    def test_an_underscored_capitalised_spelling_is_named(self):
        """R-H060-046/7: Hand_Back.md alone gives its not-a-name line and the no-hand-back line (T-608)."""
        path = self.beside("Hand_Back.md", with_good=False)
        code, gaps = self.judge()
        self.assertEqual((code, sorted(gaps)), (1, sorted([not_a_name(path), hb.NO_FILE])), self.lines)


class FolderUnlistable(HandbackRepo):
    """R-H060-046/8, /9: an increment folder that is missing or a link is one gap and is never listed."""

    def test_a_missing_increment_folder_is_a_gap_not_an_error(self):
        """R-H060-046/8: no increment folder in the work tree gives the is-not-a-folder line, exit 1, an empty standard error (T-604)."""
        shutil.rmtree(os.path.join(self.root, kb.INC_DIR))
        code, gaps = self.judge()
        self.assertEqual(code, 1, self.lines)
        self.assertIn(f"{PREFIX}{kb.INC_DIR}: is not a folder of the work tree", gaps)
        self.assertEqual(self.err, "", self.err)

    def test_a_linked_increment_folder_is_not_listed(self):
        """R-H060-046/9: the increment folder a link to a folder that holds a hand-back gives the is-not-a-folder line (T-605)."""
        self.write("elsewhere/handback-tester.md", OK)
        self.snap("elsewhere")
        shutil.rmtree(os.path.join(self.root, kb.INC_DIR))
        self.symlink(os.path.join(self.root, "elsewhere"), kb.INC_DIR)
        code, gaps = self.judge()
        self.assertEqual(code, 1, self.lines)
        self.assertIn(f"{PREFIX}{kb.INC_DIR}: is not a folder of the work tree", gaps)
        self.assertFalse([x for x in self.lines if path_of("tester") in x], self.lines)


if __name__ == "__main__":
    unittest.main()
