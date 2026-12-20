"""R-H060-050: each Not run item of a hand-back file, other than None., occurs in the Not run section of the committed record; the gap
names the line, never its text."""
import unittest

import kept_check_base as kb
import handback_base as hb
from handback_base import HandbackRepo, PREFIX, RECORD, path_of

ITEM = kb.VALID_NOT_RUN
LOST = "the radar sweep was skipped."


class Carry(HandbackRepo):
    """Hand-backs and a record committed together; judge() answers with the gap lines."""

    def commit_state(self, record_text, **hand_backs):
        """Commit the record text and the hand-backs (role -> Not run item, or None for `Not run: None.`)."""
        self.write(RECORD, record_text)
        for role, item in hand_backs.items():
            self.put(role, kb.handback_text(role, *([item] if item else [])))
        self.snap("state")

    def not_carried(self, role, item):
        """The gap of the Not run line of the hand-back of role, its line number found in the text that was written."""
        number = self.line_of(kb.handback_text(role, item), f"Not run: {item}")
        return f"{PREFIX}{path_of(role)}:{number}: {hb.NOT_CARRIED}"


class ItemsMustBeCarried(Carry):
    """R-H060-050/1, /2, /3, /6: an item the record does not carry is a gap on the right file and line, with no text of it printed."""

    def test_an_item_the_record_does_not_carry_is_a_gap(self):
        """R-H060-050/1: a Not run line missing from the record gives the not-carried gap (T-517)."""
        self.commit_state(kb.valid_text(ITEM), tester=LOST)
        self.assertEqual(self.judge(), (1, [self.not_carried("tester", LOST)]), self.lines)

    def test_every_hand_back_is_judged_not_the_first_alone(self):
        """R-H060-050/2: two hand-backs, the first carried and the second not, give the gap of the second only."""
        self.commit_state(kb.valid_text(ITEM), implementer=ITEM, tester=LOST)
        self.assertEqual(self.judge(), (1, [self.not_carried("tester", LOST)]), self.lines)

    def test_the_text_is_looked_for_in_the_not_run_section_only(self):
        """R-H060-050/3: an item written in the Runs section of the record and not in its Not run section is not carried."""
        record = kb.valid_text("Another item.").replace("Gauge suite green", LOST + " Gauge suite green")
        self.commit_state(record, tester=LOST)
        self.assertEqual(self.judge(), (1, [self.not_carried("tester", LOST)]), self.lines)

    def test_the_text_of_the_line_is_never_printed(self):
        """R-H060-050/6: the not-carried gap holds neither a word of the item in the output nor in the standard error."""
        self.commit_state(kb.valid_text(ITEM), tester=LOST)
        self.judge()
        self.assertNotIn("radar", "\n".join(self.lines) + self.err)


class ComparisonIsExactApartFromWhiteSpace(Carry):
    """R-H060-050/4, /5, /7, /8: white space is collapsed, None. carries nothing, letter case counts, refused characters are removed."""

    def test_white_space_is_collapsed_on_both_sides(self):
        """R-H060-050/4: a hand-back item with runs of spaces and a tab, and a record that wraps the item over two lines, carry."""
        item = "The   hardware\tpanel was   not exercised."
        record = kb.valid_text("The hardware panel\nwas not exercised.")
        self.commit_state(record, tester=item)
        self.assertEqual(self.judge(), (0, []), self.lines)

    def test_none_is_not_asked_to_be_carried(self):
        """R-H060-050/5: `Not run: None.` passes against a record whose Not run section does not hold that text (T-508)."""
        self.commit_state(kb.valid_text("Nothing was left."), tester=None)
        self.assertEqual(self.judge(), (0, []), self.lines)

    def test_letter_case_is_kept(self):
        """R-H060-050/7: `MacOS only.` is not carried by a record that holds `macOS only.` (T-518)."""
        self.commit_state(kb.valid_text("Item macOS only."), tester="MacOS only.")
        self.assertEqual(self.judge(), (1, [self.not_carried("tester", "MacOS only.")]), self.lines)

    def test_a_refused_character_in_the_record_is_removed_before_the_match(self):
        """R-H060-050/8: a record line with U+00AD inside `hardware` carries the hand-back text written without it (T-639)."""
        record = kb.valid_text("the hard" + "\u00ad" + "ware panel.")
        self.commit_state(record, tester="the hardware panel.")
        self.assertEqual(self.judge(), (0, []), self.lines)


if __name__ == "__main__":
    unittest.main()
