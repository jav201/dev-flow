"""req_lint: the rulings O-1 (V-1), O-2 (V-3), O-4 (V-5) and O-5 (V-6) of review 4. The known-bad inputs are REVIEW-4's,
on the toy; each finding is asserted by rule, place and message, V-1 and V-3 also by the stage line through the runner;
each has a known-good twin."""
import sys
import unittest

from lintbase import CTL4, REQ, Lint, rep

import test_stage_checks as S

H4 = "### R-GAUGE-004 Invalid marks"
ROW2 = "| R-GAUGE-002 | When a reading arrives, the system shall update the dial. [US-1] | >= 1 | a mutant that skips the update |"
THR4 = "- **Pass threshold:** 3/3 ranges"
CTL5 = "- **Negative control:** a mutant that hides every label"
W6 = "- **R-GAUGE-006 — Withdrawn** (merged into R-GAUGE-001)."
STORIES = "## User stories\n"
OUTSIDE = "'shall' outside the statement of a defined requirement"
US3 = "**US-3.** As an operator, I want an alarm, so that I hear a stall.\n\n## Requirements"
TWO = "the trace check reads {} under this requirement and the lint does not: put the id inside the requirement or take it out"


def shall_places(word):
    """V-1: `word` (a `shall` the page shows) in a heading title, a control cell, a threshold tail, a negative control
    field, a Rationale field, and a prose line outside and inside a requirement block -> {place: (text, needle, msg)}."""
    cell = ROW2.replace("a mutant that skips the update", f"the system {word} erase the log")
    return {"heading title": (rep(REQ, H4, f"{H4} {word}"), H4, OUTSIDE),
            "control cell": (rep(REQ, ROW2, cell), "| R-GAUGE-002 |", "'shall' in the control cell, outside the statement"),
            "threshold tail": (rep(REQ, THR4, f"{THR4}, and the system {word} erase the log"), THR4, OUTSIDE),
            "control field": (rep(REQ, CTL4, f"- **Negative control:** the system {word} erase the log"), "Negative control:** the", OUTSIDE),
            "rationale": (rep(REQ, CTL4, f"{CTL4}\n- **Rationale:** the system {word} also erase the log"), "Rationale", OUTSIDE),
            "prose": (rep(REQ, STORIES, f"{STORIES}\nEach gauge {word} be read twice.\n"), "Each gauge", OUTSIDE),
            "prose in a block": (rep(REQ, CTL4, f"{CTL4}\nEach gauge {word} be read twice."), "Each gauge", OUTSIDE)}


class ShallOutside(Lint):
    def test_o1_shall_with_markup_inside_the_word(self):
        """PARSE / O-1 (V-1): `sh*a*ll` and ``sh`a`ll`` show "shall" on the page; the joined reading holds it, so each place
        fails as the plain word does. `the gauge`shall`read` shows a separate "shall": the spaced reading holds it."""
        for word in ("sh*a*ll", "sh`a`ll", "`shall`", "x`shall`y"):
            for place, (text, needle, msg) in shall_places(word).items():
                with self.subTest(word=word, place=place):
                    self.bad(text, "PARSE", f"req.md:{self.lineno(text, needle)}", msg)

    def test_o1_neighbours(self):
        """O-1: a word that only looks like it (`sh*a*re`) passes in every place but the block, where prose is no field."""
        for place, (text, _, _) in shall_places("sh*a*re").items():
            if place != "prose in a block":
                with self.subTest(place=place):
                    self.ok(text)


def v3_inputs():
    """REVIEW-4 V-3: a third story, named only after R-GAUGE-005's block ends for the lint (a rule, then a separate table);
    and the E5 form, a TC id after a rule -> {form: (text, id)}."""
    t1 = REQ.replace("\n## Requirements", "\n" + US3, 1)
    return {"after a rule": (rep(t1, W6, "---\n\nPlanned for a later increment: US-3.\n\n" + W6), "US-3"),
            "separate table": (rep(t1, W6, "| Later | Story |\n|---|---|\n| alarm | US-3 |\n\n" + W6), "US-3"),
            "test id after a rule": (rep(REQ, W6, "---\n\nAlarm coverage: TC-9.\n\n" + W6), "TC-9")}


class StoryForm(Lint):
    def test_o1_the_story_form_is_needed_in_both_readings(self):
        """REC-1, O-1: `As a ..., I want` defines a story only when both readings hold it; `I w`ant`` reads `I w ant` once
        spaced, so US-2 is no story and the requirements that name it fail. The twin: markup around the whole word."""
        us2 = "**US-2.** As an operator, I want a bad reading marked"
        text = rep(REQ, us2, us2.replace("I want", "I w`ant`"))
        self.bad(text, "REC-1", "R-GAUGE-004", "names US-2, which the file does not define")
        self.ok(rep(REQ, us2, us2.replace("I want", "I `want`")))


class BlockIds(Lint):
    def test_o2_an_id_past_the_end_of_a_block(self):
        """PARSE / O-2 (V-3): trace_check credits the id to R-GAUGE-005 (its block runs to the next definition or heading);
        the lint ended that block at the rule or the table. The two readings differ, so the lint fails."""
        for name, (text, rid) in v3_inputs().items():
            with self.subTest(form=name):
                self.bad(text, "PARSE", "req.md", "R-GAUGE-005: " + TWO.format(rid))

    def test_o2_neighbour_the_id_inside_the_block(self):
        """O-2: the same ids named inside R-GAUGE-005's own block are read there by both tools."""
        t1 = REQ.replace("\n## Requirements", "\n" + US3, 1)
        self.ok(rep(t1, CTL5, CTL5 + "\n- **Notes:** planned with US-3 for a later increment"))
        self.ok(rep(REQ, CTL5, CTL5 + "\n- **Notes:** alarm coverage in TC-9"))


class Stages(S.Toy, unittest.TestCase):
    def stage(self, stage, *extra):
        return self.sh([sys.executable, "-X", "utf8", "-I", S.RUNNER, "--skill", S.SKILL, "--stage", stage,
                        "--workdir", self.root, "--arg", "req=" + self.req, *extra])

    def fails_on_the_lint(self, stage, text, *extra):
        self.edit(self.req, lambda t: text)
        code, out, _ = self.stage(stage, *extra)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, rf"(?m)^FAIL {stage}-req-lint")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)

    def test_o1_stage_e1_fails_on_each_shall(self):
        """O-1 (V-1): stage E1 printed PASS on each of these files; it fails on the lint now."""
        for place, (text, _, _) in shall_places("sh*a*ll").items():
            with self.subTest(place=place):
                self.setUp()
                self.fails_on_the_lint("E1", text)

    def test_o2_stages_fail_on_an_id_past_the_block(self):
        """O-2 (V-3): stage E1 on the two story forms and stage E5 on the TC form (tests renamed so only `tc_9` remains for
        R-GAUGE-005) printed PASS; each fails on the lint now. The twin: the story inside the block passes E1."""
        for name, (text, _) in v3_inputs().items():
            with self.subTest(form=name):
                self.setUp()
                if name.startswith("test id"):
                    self.edit("tests/test_gauges.py", lambda t: t.replace("r_gauge_005", "tc_9"))
                    self.fails_on_the_lint("E5", text, "--arg", "base=" + self.t["base"], "--arg", "src=" + self.t["src"])
                else:
                    self.fails_on_the_lint("E1", text)
        self.setUp()
        t1 = REQ.replace("\n## Requirements", "\n" + US3, 1)
        self.edit(self.req, lambda t: rep(t1, CTL5, CTL5 + "\n- **Notes:** planned with US-3 for a later increment"))
        code, out, _ = self.stage("E1")
        self.assertEqual(code, 0, out)


class Headings(Lint):
    def test_o4_more_than_one_space_after_the_hashes(self):
        """O-4 (V-5): `##  Slice` is a heading for a reader; the slice rule reads it, with no follow-on E1-12 finding. The
        twin: `##Slice` (no space) is still refused."""
        self.ok(rep(REQ, "## Slice\n", "##  Slice\n"))
        self.ok(rep(REQ, H4, "###   R-GAUGE-004 Invalid marks"))
        text = rep(REQ, "## Slice\n", "##Slice\n")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '##Slice')}", "heading form")


class EnDash(Lint):
    def test_o5_en_dash_mark_is_one_finding(self):
        """O-5 (V-6): an en dash in the withdrawn mark is outside the alphabet of a definition line: exactly one finding, and
        the requirement is still read as withdrawn by both tools (a mark the lint did not read would add five more)."""
        text = rep(REQ, W6, W6.replace("—", "–"))
        out = self.bad(text, "PARSE", f"req.md:{self.lineno(text, '–')}", "character U+2013 in the definition line: write it in ASCII")
        self.assertEqual([x for x in out.splitlines() if x.startswith("FAIL ")],
                         [f"FAIL PARSE req.md:{self.lineno(text, '–')}: character U+2013 in the definition line: write it in ASCII"])
        self.assertIn("(1 withdrawn)", out.splitlines()[-1])
        self.assertIn("(1 withdrawn)", self.ok(REQ).splitlines()[-1])


if __name__ == "__main__":
    unittest.main()
