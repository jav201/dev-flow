"""E5 fix round, R-H060-046, -047, -049, -052, -058: a hand-back of HEAD missing from the work tree, the attempt rule (white space, task
box, double marker, titles and identifiers), the Not run part, and the carry of attempt and part items of older versions."""
import os
import time
import unittest

import kept_check_base as kb
import handback_base as hb
from handback_base import HandbackRepo, PREFIX, RECORD, path_of
from handback_e5_base import FORM, ITEM, LOST, NONE, PART, Judge, gap

MISSING = "is missing from the work tree"


class MissingFromTheWorkTree(HandbackRepo):
    """R-H060-046/10, R-H060-047/12, /13: a hand-back of HEAD that the work tree lost is a gap, and the no-file line is printed all the same."""

    def test_the_only_hand_back_deleted_gives_the_missing_and_the_no_file_gap(self):
        """R-H060-046/10: the only committed hand-back deleted from the work tree gives its missing line and the no-hand-back line."""
        self.ready()
        os.remove(os.path.join(self.root, path_of("implementer")))
        code, gaps = self.judge()
        self.assertEqual((code, gaps), (1, [f"{PREFIX}{path_of('implementer')}: {MISSING}", hb.NO_FILE]), self.lines)

    def test_another_hand_back_in_the_work_tree_clears_the_no_file_line(self):
        """R-H060-047/12: one hand-back deleted and another present gives the missing line of the first only (a hand-back of HEAD that passes is a mutant)."""
        self.ready()
        self.put("tester", kb.handback_text("tester"))
        self.snap("tester")
        os.remove(os.path.join(self.root, path_of("implementer")))
        self.assertEqual(self.judge(), (1, [f"{PREFIX}{path_of('implementer')}: {MISSING}"]), self.lines)

    def test_a_deleted_hand_back_is_still_carried_as_a_version(self):
        """R-H060-047/13: the HEAD version of a deleted hand-back is read for the carry, so its lost item is a gap (rule 3)."""
        self.ready()
        self.put("tester", kb.handback_text("tester", LOST))
        c3 = self.snap("tester")
        os.remove(os.path.join(self.root, path_of("tester")))
        code, gaps = self.judge()
        number = self.line_of(kb.handback_text("tester", LOST), f"Not run: {LOST}")
        self.assertEqual(code, 1, self.lines)
        self.assertEqual(gaps, [f"{PREFIX}{path_of('tester')}: {MISSING}", f"{PREFIX}{path_of('tester')} at {c3}:{number}: {hb.NOT_CARRIED}"],
                         self.lines)


class Attempts(Judge):
    """R-H060-049/11 to /18: what is an attempt and what is not, the markers and white space of a line read as a reader sees them."""

    ATTEMPTS = ("**Not run:** x", "- Not run: x", "\tNot run: x", "\u00a0Not run: x", "-\tNot run: x", ">\tNot run: x", "- [ ] Not run: x",
                "- [x] Not run: x", "Not run by the reviewer: x", "> > Not run: x", "- - Not run: x", "Notrun: x", "not run: x", "Not run:x", "Not-run: x",
                "Not run (needs a panel): x", "Not run \u2014 x", "Not run \u2013 x", "Not run - x", "N*ot* run: x", "1) Not run: x")
    NOT_ATTEMPTS = ("not_run_gaps (label `.dev-flow/v2/inc-1/handback-tester.md`, record text)", "- `not_run` counts non-empty items.",
                    "Not running the panel was a choice.", "Not run because the panel was absent.", "not_run_gaps (label, record): the carry")
    TITLES = ("5. NOT RUN", "5. Not run", "## Not run", "**Not run:**", "Not run:", "> Not run", "5) not-run", "- NOT_RUN:")

    def test_every_attempt_is_a_form_gap_at_its_line(self):
        """R-H060-049/11 (tab), /12 (U+00A0), /13 (task box), /14 (double marker): each spelling is an attempt, with no carry gap beside it."""
        for text in self.ATTEMPTS:
            with self.subTest(text=text):
                self.assertEqual(self.judged(NONE, text), (1, [gap("tester", 4, FORM)]), self.lines)

    def test_no_identifier_and_no_prose_is_an_attempt(self):
        """R-H060-049/16: an identifier that starts a line and a sentence with no colon after the words are no attempt."""
        for text in self.NOT_ATTEMPTS:
            with self.subTest(text=text):
                self.assertEqual(self.judged(NONE, text), (0, []), self.lines)

    def test_a_qualifier_before_the_colon_is_an_attempt(self):
        """R-H060-049/17: `Not run by the reviewer: nothing.` is an attempt (a qualifier with no `.` and no `:` before the colon)."""
        self.assertEqual(self.judged(NONE, "Not run by the reviewer: nothing."), (1, [gap("tester", 4, FORM)]), self.lines)

    def test_a_long_line_is_read_in_linear_time(self):
        """R-H060-049/17, /16: lines of about 1 MiB are read at once, each with its exact verdict and in under 5 seconds."""
        cases = (("Not run " + "a" * 1_040_000, (0, [])), ("Not run" + " b" * 500_000 + ": x", (1, [gap("tester", 4, FORM)])),
                 ("- " * 500_000 + "x", (0, [])), ("Not run " + "-" * 1_040_000, (1, [gap("tester", 4, FORM)])))
        for text, want in cases:
            with self.subTest(size=len(text)):
                started = time.monotonic()
                self.assertEqual(self.judged(NONE, text), want, self.lines[-2:])
                self.assertLess(time.monotonic() - started, 5.0)

    def test_a_title_is_no_attempt(self):
        """R-H060-049/15: a Not run title, `Not run:` alone included, is read as a title: no form gap (its part is empty)."""
        for text in self.TITLES:
            with self.subTest(text=text):
                self.assertEqual(self.judged(NONE, text), (0, []), self.lines)

    def test_a_title_is_no_not_run_line_for_the_presence_rule(self):
        """R-H060-049/18: a hand-back with a title and no Not run line still holds no line Not run."""
        self.assertEqual(self.judged("## Not run"), (1, [f"{PREFIX}{path_of('tester')}: {hb.HOLDS_NONE}"]), self.lines)


class NotRunPart(Judge):
    """R-H060-058: every non-blank line under a Not run title is a Not run line until a boundary."""

    def test_a_list_under_a_heading_is_a_gap_at_each_item(self):
        """R-H060-058/1: `## Not run` + list items + `Not run: None.` elsewhere gives a part gap at each item line."""
        code, gaps = self.judged("## Not run", "- the panel.", "- the radar.", "", "Not run: None.")
        self.assertEqual((code, gaps), (1, [gap("tester", 4, PART), gap("tester", 5, PART)]), self.lines)

    def test_a_numbered_title_is_a_title(self):
        """R-H060-058/2: `5. NOT RUN` opens a part, its items are gaps."""
        self.assertEqual(self.judged("5. NOT RUN", "- the panel.", NONE), (1, [gap("tester", 4, PART)]), self.lines)

    def test_the_part_does_not_end_at_a_blank_line(self):
        """R-H060-058/3: a blank line and then prose still belong to the part."""
        self.assertEqual(self.judged(NONE, "## Not run", "", "", "Prose."), (1, [gap("tester", 7, PART)]), self.lines)

    def test_a_heading_ends_the_part(self):
        """R-H060-058/4: a heading line ends the part, whatever its level or its indent."""
        for head in ("## Risks", "# Risks", "  ### Risks", "\t## Risks"):
            with self.subTest(head=head):
                self.assertEqual(self.judged(NONE, "## Not run", head, "- prose."), (0, []), self.lines)

    def test_a_whole_bold_line_ends_the_part(self):
        """R-H060-058/5: `**Risks**` and `**Deviations:**` end the part."""
        for bold in ("**Risks**", "**Deviations:**", "**Risks**:"):
            with self.subTest(bold=bold):
                self.assertEqual(self.judged(NONE, "5. NOT RUN", bold, "- prose."), (0, []), self.lines)

    def test_a_bold_line_with_more_text_does_not_end_the_part(self):
        """R-H060-058/9: `**Risks** none` is no whole bold span: it stays in the part."""
        self.assertEqual(self.judged(NONE, "## Not run", "**Risks** none"), (1, [gap("tester", 5, PART)]), self.lines)

    def test_a_higher_number_at_column_zero_ends_a_numbered_part(self):
        """R-H060-058/6: under `5. NOT RUN`, `6. Risks` and `7) Next` end it; `4. x` and an indented `6. x` do not."""
        for nxt in ("6. Risks", "7) Next", "10. Last"):
            with self.subTest(nxt=nxt):
                self.assertEqual(self.judged(NONE, "5. NOT RUN", nxt, "- prose."), (0, []), self.lines)
        self.assertEqual(self.judged(NONE, "5. NOT RUN", "4. x", "  6. y"), (1, [gap("tester", 5, PART), gap("tester", 6, PART)]), self.lines)

    def test_a_number_ends_nothing_under_a_heading_title(self):
        """R-H060-058/10: a title that starts with no number is ended by a heading or a bold line only."""
        self.assertEqual(self.judged(NONE, "## Not run", "9. x"), (1, [gap("tester", 5, PART)]), self.lines)

    def test_another_title_ends_and_opens_a_part(self):
        """R-H060-058/11: a second Not run title ends the first part and opens its own."""
        self.assertEqual(self.judged(NONE, "5. NOT RUN", "**Not run:**", "6. x", "- x"),
                         (1, [gap("tester", 6, PART), gap("tester", 7, PART)]), self.lines)

    def test_a_bold_title_above_not_run_lines_is_no_attempt(self):
        """R-H060-058/8: `**Not run:**` alone, written as a title above Not run lines, gives no attempt gap."""
        self.assertEqual(self.judged("**Not run:**", f"Not run: {ITEM}"), (0, []), self.lines)

    def test_an_attempt_under_a_part_is_a_form_gap_only(self):
        """R-H060-058/12: an attempt line under a part gives its form gap and no part gap."""
        self.assertEqual(self.judged(NONE, "## Not run", "- Not run: x"), (1, [gap("tester", 5, FORM)]), self.lines)

    def test_strict_lines_under_a_part_are_not_part_gaps(self):
        """R-H060-058/13: Not run lines under a part are carried as before."""
        self.assertEqual(self.judged("## Not run", f"Not run: {ITEM}", NONE), (0, []), self.lines)


class OlderVersions(Judge):
    """R-H060-052/9 to /12, R-H060-058/7: attempt and part items of a version are carried, with no form or part gap."""

    def rewrite(self, **olds):
        """Commit the old texts of the roles, then `Not run: None.` for each; -> the commit of the old ones."""
        self.ready()
        for role, old in olds.items():
            self.put(role, old)
        c3 = self.snap("c3")
        for role in olds:
            self.put(role, kb.handback_text(role))
        self.snap("c4")
        return c3

    def lost(self, commit, n, role="tester"):
        return f"{PREFIX}{path_of(role)} at {commit}:{n}: {hb.NOT_CARRIED}"

    def test_an_attempt_item_that_is_lost_is_a_gap_at_its_line(self):
        """R-H060-052/9: a version `**Not run:** x`, `- Not run: x`, `Not run \u2014 x` or a quoted bold field, rewritten to None., gives the carry gap."""
        forms = {"a": "**Not run:** {}", "b": "- Not run: {}", "c": "Not run \u2014 {}", "d": "> - **Not run**: {}"}
        c3 = self.rewrite(**{role: self.lines_of(form.format(LOST)) for role, form in forms.items()})
        self.assertEqual(self.judge(), (1, [self.lost(c3, 3, role) for role in forms]), self.lines)

    def test_the_part_items_of_a_version_are_carried(self):
        """R-H060-052/10: a version with `5. NOT RUN` and list items gives a carry gap per lost item, no part gap."""
        c3 = self.rewrite(tester=self.lines_of("5. NOT RUN", f"- {LOST}", f"- {ITEM}", "6. Next", "- not part."))
        self.assertEqual(self.judge(), (1, [self.lost(c3, 4)]), self.lines)

    def test_a_carried_attempt_item_is_no_gap_and_markup_is_ignored(self):
        """R-H060-052/11: an item written with backticks and stars is carried by a record that holds it without them."""
        self.rewrite(tester=self.lines_of("- **Not run:** The `hardware` panel was *not* exercised."))
        self.assertEqual(self.judge(), (0, []), self.lines)

    def test_a_record_with_markup_carries_the_plain_item(self):
        """R-H060-052/11: a record that holds the item with backticks and stars carries the item written without them."""
        self.ready()
        self.write(RECORD, kb.valid_text(f"{ITEM} The `radar` sweep was *skipped*."))
        self.put("tester", self.lines_of("- Not run: The radar sweep was skipped."))
        self.snap("c3")
        self.put("tester", kb.handback_text("tester"))
        self.snap("c4")
        self.assertEqual(self.judge(), (0, []), self.lines)

    def test_a_parenthesis_is_part_of_the_item(self):
        """R-H060-052/12 (positive): `Not run (needs a panel): x` carries `(needs a panel): x`, so the record must hold that text."""
        self.ready()
        self.write(RECORD, kb.valid_text(f"{ITEM} (needs a panel): the hardware path."))
        self.put("tester", self.lines_of("Not run (needs a panel): the hardware path."))
        self.snap("c3")
        self.put("tester", kb.handback_text("tester"))
        self.snap("c4")
        self.assertEqual(self.judge(), (0, []), self.lines)

    def test_a_dropped_parenthesis_does_not_carry(self):
        """R-H060-052/12: a record that holds the item without its parenthesis does not carry `Not run (needs a panel): x`."""
        self.ready()
        self.write(RECORD, kb.valid_text(f"{ITEM} needs a panel): the hardware path."))
        self.put("tester", self.lines_of("Not run (needs a panel): the hardware path."))
        c3 = self.snap("c3")
        self.put("tester", kb.handback_text("tester"))
        self.snap("c4")
        self.assertEqual(self.judge(), (1, [self.lost(c3, 3)]), self.lines)

    def test_a_qualifier_item_keeps_its_qualifier(self):
        """R-H060-052/14: a version `Not run by the reviewer: x` carries `by the reviewer: x` (the qualifier is kept), lost when the record lacks it."""
        c3 = self.rewrite(tester=self.lines_of(f"Not run by the reviewer: {LOST}"))
        self.assertEqual(self.judge(), (1, [self.lost(c3, 3)]), self.lines)
        self.write(RECORD, kb.valid_text(f"{ITEM} {LOST}"))
        self.snap("record carries the rest only")
        self.assertEqual(self.judge(), (1, [self.lost(c3, 3)]), self.lines)
        self.write(RECORD, kb.valid_text(f"{ITEM} by the reviewer: {LOST}"))
        self.snap("record carries it")
        self.assertEqual(self.judge(), (0, []), self.lines)

    def test_a_version_holds_no_form_and_no_part_gap(self):
        """R-H060-058/7: an older version with titles and no strict line gives the carry gap of its lost line only."""
        c3 = self.rewrite(tester=self.lines_of("## Not run", f"- {ITEM}", "Not run:", "prose."))
        self.assertEqual(self.judge(), (1, [self.lost(c3, 6)]), self.lines)


if __name__ == "__main__":
    unittest.main()
