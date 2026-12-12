"""req_lint: the rulings M-1 to M-7 (tester T1, second pass: how a checked value is read once its line is placed). Each
known-bad file is the toy plus ONE asserted edit, its finding asserted by rule, place and message; each has a known-good
neighbour."""
import unittest

from lintbase import CTL4, REQ, ST4, THR4, Lint, rep

STORY4 = "- **Story:** US-2\n- **Statement:** If"
H4 = "### R-GAUGE-004 Invalid marks"
SLICE_ROW = "| hold_reading | gaugekit/pipeline.py | R-GAUGE-003 |"
STORIES = "## User stories\n"
LEADS = "leads the line in a form that defines nothing"


def stmt(tail):
    """R-GAUGE-004's statement with `tail` in place of its final full stop."""
    return rep(REQ, ST4, ST4[:-1] + tail)


class TwoReadings(Lint):
    def test_m1_markup_glued_to_a_word_is_a_word_break(self):
        """E1-1 / E1-2 / E1-9, M-1: a code span or bold glued to the word before it, after it or both is its own word on the
        page; the spaced reading sees the second `shall`, the second condition, the placeholder."""
        cases = [(stmt(" and the system`shall`erase the log."), "E1-1", "statement holds 2 'shall', needs exactly 1"),
                 (stmt(" and the system`shall` erase the log."), "E1-1", "statement holds 2 'shall', needs exactly 1"),
                 (stmt(" and the system `shall`erase the log."), "E1-1", "statement holds 2 'shall', needs exactly 1"),
                 (stmt(" the gauge`while`the pipeline runs."), "E1-2", "a second condition ('while')"),
                 (stmt(" the gauge`while` the pipeline runs."), "E1-2", "a second condition ('while')"),
                 (stmt(" the gauge **unless**paused."), "E1-2", "a second condition ('unless')"),
                 (stmt(" the gauge`unless` paused."), "E1-2", "a second condition ('unless')"),
                 (rep(REQ, CTL4, "- **Negative control:** `TBD`by the bench crew"), "E1-9", "negative control is a placeholder"),
                 (rep(REQ, CTL4, "- **Negative control:** **tbd**later by the bench crew"), "E1-9", "negative control is a placeholder")]
        for text, rule, msg in cases:
            with self.subTest(text=text.split("\n")[29]):
                self.bad(text, rule, "R-GAUGE-004", msg)

    def test_m1_a_glued_second_shall_is_no_ears_requirement(self):
        """M-1 (COUNTS): `ears` counts a requirement only when neither reading has an E1-1 or E1-2 finding."""
        self.assertEqual(self.counts(self.ok(REQ))["ears"], 5)
        self.assertEqual(self.counts(self.bad(stmt(" and the system`shall`erase the log."), "E1-1", "R-GAUGE-004"))["ears"], 4)

    def test_m1_markup_inside_a_word_joins_it(self):
        """E1-1 / E1-2 / E1-6, M-1: markup inside a word joins it for the joined reading: `un`less`` is the condition word,
        `refresh`() a call form; a word cut by markup (`sh`all``, `the sys**tem**`) is no `shall` after "the system" in the
        spaced reading, and a rule that needs it needs it in both."""
        cases = [(stmt(" the gauge un`less` paused."), "E1-2", "a second condition ('unless')"),
                 (stmt(" by calling `refresh`() on the dial."), "E1-6", "statement names a call form: refresh("),
                 (rep(REQ, "then the system shall mark", "then the system sh`all` mark"), "E1-1",
                  "statement holds 0 'shall', needs exactly 1"),
                 (rep(REQ, "then the system shall mark", "then the system`shall`mark"), "E1-1",
                  "statement holds 0 'shall', needs exactly 1"),
                 (rep(REQ, "then the system shall mark", "then the sys**tem** shall mark"), "E1-1",
                  "'shall' is not directly preceded by 'the system'")]
        for text, rule, msg in cases:
            with self.subTest(msg=msg):
                self.bad(text, rule, "R-GAUGE-004", msg)

    def test_m1_an_id_split_by_a_backtick_names_no_story(self):
        """REC-1, M-1: `US-`2`` in a story field reads `US- 2` once spaced: a story needed in both readings is not named."""
        for story in ("US-`2`", "US`-2`"):
            with self.subTest(story=story):
                self.bad(rep(REQ, STORY4, STORY4.replace("US-2", story)), "REC-1", "R-GAUGE-004", "names no US- id")

    def test_m1_slice_cells_are_read_twice(self):
        """E1-12, M-1: a slice cell is a checked value: a placeholder glued to a word is seen by the spaced reading, and an id
        cut by a backtick (`R-GAUGE`-003) names nothing there. The neighbour: an id in a code span of its own."""
        for old, cell, msg in (("R-GAUGE-003", "`R-GAUGE`-003", "slice row names no requirement the file defines"),
                               ("gaugekit/pipeline.py", "`TBD`later", "slice row's cell 2 is empty or a placeholder")):
            with self.subTest(cell=cell):
                text = rep(REQ, SLICE_ROW, SLICE_ROW.replace(old, cell))
                self.bad(text, "E1-12", f"req.md:{self.lineno(text, 'hold_reading')}", msg)
        self.ok(rep(REQ, SLICE_ROW, SLICE_ROW.replace("R-GAUGE-003", "`R-GAUGE-003`")))

    def test_m1_markup_at_word_edges_passes(self):
        """M-1, the neighbours: markup that stands at the edges of whole words reads the same both ways, so the requirement
        still passes."""
        for old, new in ((ST4, ST4.replace("mark the gauge invalid", "mark the `gauge` invalid")),
                         (ST4, ST4.replace("then the system shall", "then **the system shall**")),
                         (ST4, ST4.replace("If a reading", "_If_ a reading")),
                         (STORY4, STORY4.replace("US-2", "`US-2`")),
                         (CTL4, "- **Negative control:** a `mutant` that accepts **any** range"),
                         (THR4, "- **Pass threshold:** **3/3** ranges"),
                         (ST4, ST4[:-1] + " by calling `refresh` on the dial.")):
            with self.subTest(new=new):
                self.ok(rep(REQ, old, new))


class VisibleLead(Lint):
    def test_m2_an_id_the_reader_sees_leading_a_line_defines(self):
        """PARSE / M-2: an id leading a quote line, a data row behind markup, or a text line behind a bracket is seen as the
        line's id by the reader; none defines for either tool, so each is refused on its line."""
        for new in ("> R-GAUGE-002 is read first.", "(R-GAUGE-002) is read first.", "| *US-9* | spare dial |"):
            with self.subTest(new=new):
                extra = "\n|---|---|" if new.startswith("|") else ""
                head = "| Id | Note |\n|---|---|\n" if extra else ""
                text = rep(REQ, STORIES, STORIES + "\n" + head + new + "\n")
                rid = "US-9" if extra else "R-GAUGE-002"
                self.bad(text, "PARSE", f"req.md:{self.lineno(text, new)}", f"{rid} {LEADS}")

    def test_m2_a_heading_that_names_an_id_defines_it(self):
        """PARSE / M-2: a heading that names an id anywhere in its title must define it."""
        text = rep(REQ, "## Slice\n", "## Slice for R-GAUGE-003\n")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '## Slice for')}",
                 "R-GAUGE-003 is named in a heading that defines nothing: write '### R-GAUGE-003' or take it out")

    def test_m2_neighbours(self):
        """M-2: plain prose that starts with an id, a quote without an id and the toy's own definitions pass."""
        self.ok(REQ)
        self.ok(rep(REQ, STORIES, STORIES + "\nR-GAUGE-002 is read first.\n\n> the dial is read first.\n"))


class Lists(Lint):
    def test_m3_an_item_under_a_paragraph_starts_a_new_list(self):
        """PARSE / M-3: an indented list item under a line without a list marker is a new list for the reader; with a bullet
        on the line above it is a nested item."""
        text = rep(REQ, STORIES, STORIES + "\nThe stories:\n - US-1 comes first\n")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, ' - US-1 comes')}",
                 "a list item under a paragraph starts a new list: give the line above a bullet or remove the marker")
        self.ok(rep(REQ, STORIES, STORIES + "\n- The stories:\n  - US-1 comes first\n"))

    def test_m4_a_labelled_line_under_a_field(self):
        """PARSE / M-4: a nested item that carries its own bold label is a note, not more of the field above; a nested item
        without a label continues the field."""
        text = rep(REQ, CTL4, CTL4 + "\n  - **Notes:** checked on the bench")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '**Notes:**')}",
                 "a labelled line indented under a field: a field starts at column 0")
        self.ok(rep(REQ, CTL4, CTL4 + "\n  - checked on the bench"))


class Tilde(Lint):
    def test_m5_any_tilde_outside_a_code_span(self):
        """PARSE / M-5: one tilde may strike text on the page; it is refused wherever it stands outside a code span."""
        text = rep(REQ, STORIES, STORIES + "\nThe dial reads ~5 units.\n")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '~5')}",
                 "a tilde outside a code span: a renderer may strike the text; write the word or use a code span")
        self.ok(rep(REQ, STORIES, STORIES + "\nThe dial reads `~5` units.\n"))


class Named(Lint):
    def test_m6_an_id_glued_to_a_word_names_nothing(self):
        """REC-1 / E1-12, M-6: an id directly preceded or followed by a letter, a digit, `_` or `-` names nothing: in a story
        field, a story bracket and a slice cell."""
        row1 = "| R-GAUGE-001 | The system shall render the needle at the reading angle. [US-1] |"
        cases = [(rep(REQ, STORY4, STORY4.replace("US-2", "US-2_draft")), "REC-1", "R-GAUGE-004", "names no US- id"),
                 (rep(REQ, row1, row1.replace("[US-1]", "[US-1_draft]")), "REC-1", "R-GAUGE-001", "names no US- id"),
                 (rep(REQ, SLICE_ROW, SLICE_ROW.replace("| R-GAUGE-003 |", "| old-R-GAUGE-003 |")), "E1-12", None,
                  "slice row names no requirement the file defines")]
        for text, rule, where, msg in cases:
            with self.subTest(msg=msg, where=where):
                self.bad(text, rule, where or f"req.md:{self.lineno(text, 'hold_reading')}", msg)

    def test_m6_a_threshold_in_ascii_digits(self):
        """E1-9, M-6: a threshold's numbers are ASCII digits, never directly followed by a digit of another script."""
        for thr in ("- **Pass threshold:** >= 2٥", "- **Pass threshold:** ٣/3 ranges", "- **Pass threshold:** 3/3٣"):
            with self.subTest(thr=ascii(thr)):
                self.bad(rep(REQ, THR4, thr), "E1-9", "R-GAUGE-004", "pass threshold is neither N/M")

    def test_m6_neighbours(self):
        """M-6: an id followed by a full stop, a comma or a bracket names it; a threshold with text after its number passes."""
        for old, new in ((STORY4, STORY4.replace("US-2", "US-2.")), (STORY4, STORY4.replace("US-2", "US-2, see R-GAUGE-001")),
                         (SLICE_ROW, SLICE_ROW.replace("| R-GAUGE-003 |", "| (R-GAUGE-003) |")),
                         (THR4, "- **Pass threshold:** >= 2 runs → green")):
            with self.subTest(new=new):
                self.ok(rep(REQ, old, new))


class Alphabet(Lint):
    def test_m7_the_closed_alphabet_on_more_of_the_file(self):
        """PARSE / M-7: the closed alphabet holds for the story field, every definition line, every heading, the first cell of
        every table row and a lead token that starts with `*` or `_`; the middle dot and `›` left it."""
        glossary = "## Glossary\n\n| Term | Meaning |\n|---|---|\n| dial› | the gauge face |\n"
        cases = [(rep(REQ, STORY4, STORY4.replace("US-2", "US-2 ·")), "R-GAUGE-004", "U+00B7 in the story"),
                 (rep(REQ, CTL4, CTL4 + " ›"), "R-GAUGE-004", "U+203A in the negative control"),
                 (rep(REQ, H4, H4 + " ›"), H4, "U+203A in the definition line"),
                 (rep(REQ, "## Slice\n", "## Slice ·\n"), "## Slice", "U+00B7 in the heading"),
                 (rep(REQ, STORIES, STORIES + "\n" + glossary), "dial›", "U+203A in the first cell of the row"),
                 (rep(REQ, STORIES, STORIES + "\n*Note›* the dial is read first.\n"), "*Note", "U+203A in the lead of the line")]
        for text, where, msg in cases:
            with self.subTest(msg=msg):
                at = where if where.startswith("R-") else f"req.md:{self.lineno(text, where)}"
                self.bad(text, "PARSE", at, f"character {msg}: write it in ASCII")

    def test_m7_neighbours(self):
        """M-7: a listed symbol passes in the same places; a symbol in a plain prose line or after a threshold's number is free."""
        glossary = "## Glossary\n\n| Term | Meaning |\n|---|---|\n| dial → face | the gauge face |\n"
        for old, new in ((STORY4, STORY4.replace("US-2", "US-2 →")), (H4, H4 + " →"), ("## Slice\n", "## Slice §1\n"),
                         (STORIES, STORIES + "\n" + glossary), (STORIES, STORIES + "\n*Note→* the dial is read first.\n"),
                         (STORIES, STORIES + "\nThe dial·face is read first.\n"), (THR4, THR4 + " · ½ each")):
            with self.subTest(new=new):
                self.ok(rep(REQ, old, new))


if __name__ == "__main__":
    unittest.main()
