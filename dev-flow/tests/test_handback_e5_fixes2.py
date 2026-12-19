"""E5 re-review fixes RC-1 to RC-6, R-H060-052/13, /14 and R-H060-058/14 to /17: an attempt never ends a part, a number at column 0 needs
a space after its dot, the item cut of a version keeps what the reader wrote, an attempt with nothing after its separator opens a part,
a bold sentence ends nothing, and `not_run_gaps` keeps its pinned text argument."""
import os
import sys
import unittest

import kept_check_base as kb
from handback_base import PREFIX, RECORD, path_of
import handback_base as hb
from handback_e5_base import FORM, ITEM, LOST, NONE, PART, Judge, gap


class PartsAreNotClosedByTheirOwnLines(Judge):
    """R-H060-058/14, /15, /17 (RC-1, RC-2, RC-4)."""

    def test_an_attempt_inside_a_part_does_not_end_it(self):
        """R-H060-058/14: a bold attempt under `## Not run` gives its form gap and the item below it still gives the part gap."""
        got = self.judged(NONE, "## Not run", "**Not run: The hardware panel was not exercised.**", f"- {LOST}")
        self.assertEqual(got, (1, [gap("tester", 5, FORM), gap("tester", 6, PART)]), self.lines)

    def test_a_decimal_at_column_zero_does_not_end_a_numbered_part(self):
        """R-H060-058/15: `6.5GHz ...` and `7)x` under `5. NOT RUN` are items, not a higher number."""
        got = self.judged(NONE, "5. NOT RUN", "6.5GHz radio calibration was skipped.", "7)x flag check")
        self.assertEqual(got, (1, [gap("tester", 5, PART), gap("tester", 6, PART)]), self.lines)

    def test_a_bold_sentence_ends_nothing(self):
        """R-H060-058/17: `**The radar sweep was skipped.**`, `**:**` and `**Risks**:::` stay in the part."""
        for bold in ("**The radar sweep was skipped.**", "**:**", "**Risks**:::", "**Is it skipped?**", "**Risks:**:", "**Risks::**",
                     "**Risks:::**", "**The radar sweep was skipped.::**", "**The radar sweep was skipped. :**"):
            with self.subTest(bold=bold):
                got = self.judged(NONE, "## Not run", bold, "- the sonar sweep was skipped.")
                self.assertEqual(got, (1, [gap("tester", 5, PART), gap("tester", 6, PART)]), self.lines)

    def test_a_bold_label_still_ends_it(self):
        """R-H060-058/17, /18: a bold label with no final stop, with one colon inside or outside, ends the part."""
        for bold in ("**Risks**", "**Deviations:**", "**Risks**:", "**Risks:**", "**Risks :**"):
            with self.subTest(bold=bold):
                self.assertEqual(self.judged(NONE, "## Not run", bold, "- prose."), (0, []), self.lines)

    NOT_LABELS = ("**Risks:: **", "**Risks:::\t**", "**Risks::\u00a0**", "**Risks: **:", "**Risks : :**",
                  "**The radar sweep was skipped.: **", "**The radar sweep was skipped. : **")
    LABELS = ("**Risks: **", "**Risks :**", "**Risks:**", "**Risks**:", "**Risks**")

    def test_a_colon_left_after_trimming_ends_nothing(self):
        """R-H060-058/20: end spaces are trimmed before the one colon goes and a colon left at the end refuses the label (work tree)."""
        for bold in self.NOT_LABELS:
            with self.subTest(bold=bold):
                got = self.judged(NONE, "## Not run", bold, "- the sonar sweep was skipped.")
                self.assertEqual(got, (1, [gap("tester", 5, PART), gap("tester", 6, PART)]), self.lines)
        for bold in self.LABELS:
            with self.subTest(bold=bold):
                self.assertEqual(self.judged(NONE, "## Not run", bold, "- prose."), (0, []), self.lines)

    def test_a_colon_left_after_trimming_ends_nothing_in_an_older_version(self):
        """R-H060-058/20: the item under `**Risks:: **` in an older version and the bold line itself are part lines, both carried."""
        self.ready()
        ready = self.git("rev-parse", "HEAD").strip()
        for bold in self.NOT_LABELS:
            with self.subTest(bold=bold):
                self.git("reset", "-q", "--hard", ready)
                self.put("tester", self.lines_of("## Not run", bold, f"- {LOST}"))
                c3 = self.snap("c3")
                self.put("tester", kb.handback_text("tester"))
                self.snap("c4")
                self.assertEqual(self.judge(), (1, [f"{PREFIX}{path_of('tester')} at {c3}:{n}: {hb.NOT_CARRIED}" for n in (4, 5)]),
                                 self.lines)

    def test_bold_label_function_applies_the_definition(self):
        """R-H060-058/20: `bold_label` itself, on the pinned lines."""
        sys.path.insert(0, kb.SCRIPTS)
        import handback_lines as hl
        for bold in self.NOT_LABELS:
            with self.subTest(bold=bold):
                self.assertFalse(hl.bold_label(bold))
        for bold in self.LABELS:
            with self.subTest(bold=bold):
                self.assertTrue(hl.bold_label(bold))


class EmptyStrictLine(Judge):
    """R-H060-058/19 (RD-3): `Not run: ` with nothing after it opens an unnumbered part; `Not run: None.` opens none."""

    def test_an_empty_line_opens_a_part_in_the_work_tree(self):
        """R-H060-058/19: `Not run: ` above list items gives the empty-line gap and a part gap per item."""
        got = self.judged("Not run: ", "- sub-check A", "- sub-check B")
        self.assertEqual(got, (1, [gap("tester", 3, "the line Not run is empty"), gap("tester", 4, PART), gap("tester", 5, PART)]), self.lines)

    def test_an_empty_line_opens_a_part_in_an_older_version(self):
        """R-H060-058/19: the items under an empty `Not run: ` of an older version are carried."""
        self.ready()
        self.put("tester", self.lines_of("Not run: ", f"- {LOST}"))
        c3 = self.snap("c3")
        self.put("tester", kb.handback_text("tester"))
        self.snap("c4")
        self.assertEqual(self.judge(), (1, [f"{PREFIX}{path_of('tester')} at {c3}:4: {hb.NOT_CARRIED}"]), self.lines)

    def test_none_opens_no_part(self):
        """R-H060-058/19: prose under `Not run: None.` is no part line."""
        self.assertEqual(self.judged(NONE, "- prose."), (0, []), self.lines)


class AttemptsThatOpenAPart(Judge):
    """R-H060-058/16 (RC-3): an attempt whose rest is empty or None. opens a part, as a title does."""

    def test_nothing_after_the_colon_opens_a_part(self):
        """R-H060-058/16: `Not run the radar sweep:` then list items gives the form gap and a part gap per item."""
        got = self.judged(NONE, "Not run the radar sweep:", "- sub-check A", "- sub-check B")
        self.assertEqual(got, (1, [gap("tester", 4, FORM), gap("tester", 5, PART), gap("tester", 6, PART)]), self.lines)

    def test_none_after_a_dash_opens_a_part(self):
        """R-H060-058/16: `## Not run \u2014 None.` then an item gives the form gap and the part gap."""
        got = self.judged(NONE, "## Not run \u2014 None.", f"- {LOST}")
        self.assertEqual(got, (1, [gap("tester", 4, FORM), gap("tester", 5, PART)]), self.lines)

    def test_a_numbered_attempt_is_ended_by_a_higher_number(self):
        """R-H060-058/16: the part of `5. Not run -` ends at `6. Next`."""
        self.assertEqual(self.judged(NONE, "5. Not run -", "6. Next", "- prose."), (1, [gap("tester", 4, FORM)]), self.lines)


class VersionItemCut(Judge):
    """R-H060-052/13, /14 (RC-2, RC-3): the item an older version carries is what the reader wrote."""

    def rewrite(self, record, **texts):
        """Commit the texts of the roles with the record text, then `Not run: None.` for each; -> the commit of the old ones."""
        self.ready()
        self.write(RECORD, kb.valid_text(record))
        for role, text in texts.items():
            self.put(role, text)
        c3 = self.snap("c3")
        for role in texts:
            self.put(role, kb.handback_text(role))
        self.snap("c4")
        return c3

    def lost(self, commit, n, role="tester"):
        return f"{PREFIX}{path_of(role)} at {commit}:{n}: {hb.NOT_CARRIED}"

    def test_a_version_number_keeps_its_digits(self):
        """R-H060-052/13: the part items `- 1.0.2`, `- 2.5GHz ...`, `- -v flag check`, `- 127.0.0.1 ...` are carried whole, not cut."""
        items = {"a": "1.0.2", "b": "2.5GHz radio test was skipped.", "c": "-v flag check", "d": "127.0.0.1 loopback check"}
        record = f"{ITEM} (v2) 5GHz radio test was skipped. v flag check 1 loopback check"
        c3 = self.rewrite(record, **{role: self.lines_of("5. NOT RUN", f"- {item}") for role, item in items.items()})
        self.assertEqual(self.judge(), (1, [self.lost(c3, 4, role) for role in items]), self.lines)

    def test_an_empty_rest_carries_nothing_but_its_list_is_read(self):
        """R-H060-052/14: `Not run the radar sweep:` carries nothing and the lost list item below it is a gap."""
        c3 = self.rewrite(ITEM, tester=self.lines_of("Not run the radar sweep:", f"- {LOST}"))
        self.assertEqual(self.judge(), (1, [self.lost(c3, 4)]), self.lines)

    def test_a_qualifier_with_text_after_the_colon_carries_the_qualifier_too(self):
        """R-H060-052/14: `Not run the radar sweep: not exercised.` is not carried by a record that holds `not exercised.` alone."""
        c3 = self.rewrite(f"{ITEM} not exercised.", tester=self.lines_of("Not run the radar sweep: not exercised."))
        self.assertEqual(self.judge(), (1, [self.lost(c3, 3)]), self.lines)


class PinnedSignature(unittest.TestCase):
    """RC-6: `not_run_gaps(label, lines, text, record, form)` takes the record text as a string or None."""

    def test_a_text_argument_is_a_string(self):
        sys.path.insert(0, kb.SCRIPTS)
        import handback_check as check
        self.assertEqual(check.not_run_gaps("a/h.md", [f"Not run: {ITEM}"], ITEM, "a/r.md", True), (1, []))
        self.assertEqual(check.not_run_gaps("a/h.md", ["Not run: x"], "", "a/r.md", False),
                         (0, [f"{PREFIX}a/h.md:1: {hb.NOT_CARRIED.replace(RECORD, 'a/r.md')}"]))
        self.assertEqual(check.not_run_gaps("a/h.md", ["Not run: x"], None, "a/r.md", False), (0, []))


if __name__ == "__main__":
    unittest.main()
