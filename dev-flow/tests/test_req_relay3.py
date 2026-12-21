"""req_lint / req_parse: the rulings P-1 (every id is compared), P-3 (the withdrawn word is read in both readings) and the
n02 half of P-5 of the last fix round. Known-bad inputs are REVIEW-4's, on the toy; each finding is asserted by rule,
place and message, P-1 and P-3 also by the stage line through the runner; each has a known-good twin."""
import unittest

from lintbase import REQ, Lint, rep

import test_stage_checks as S
import toy_full

CTL5 = "- **Negative control:** a mutant that hides every label"
W6 = "- **R-GAUGE-006 — Withdrawn** (merged into R-GAUGE-001)."
H4 = "### R-GAUGE-004 Invalid marks"
READS = "{} reads {} under this requirement and {} does not: put the id inside the requirement or take it out"
TRACE_ONLY = READS.format("the trace check", "{}", "the lint")
LINT_ONLY = READS.format("the lint", "{}", "the trace check")


def after_rule(text, line):
    """`line` placed after a rule, between the block of R-GAUGE-005 (or whatever stands before W6) and W6."""
    return rep(text, W6, f"---\n\n{line}\n\n" + W6)


def hlr(text):
    """R-GAUGE-005 as an HLR- requirement: the id a block of it credits to it is what trace_check reads (LLR- ids included)."""
    return text.replace("R-GAUGE-005", "HLR-5")


def p1_inputs():
    """P-1: an id of a kind the O-2 list did not hold, named after a rule -> {form: (text, id, requirement)}."""
    return {"LLR id under an HLR requirement": (after_rule(hlr(REQ), "Later: LLR-5.1."), "LLR-5.1", "HLR-5"),
            "R id past a rule": (after_rule(REQ, "Related: R-GAUGE-002."), "R-GAUGE-002", "R-GAUGE-005")}


def p1_twins():
    """P-1: the same ids inside the block of their requirement -> {form: text}."""
    return {"LLR id inside": rep(hlr(REQ), CTL5, CTL5 + "\n- **Notes:** later LLR-5.1"),
            "R id inside": rep(REQ, CTL5, CTL5 + "\n- **Notes:** related to R-GAUGE-002")}


class EveryId(Lint):
    def test_p1_an_id_of_any_kind_past_the_end_of_a_block(self):
        """PARSE / P-1 (V-3): trace_check credits an LLR- id (under an HLR-) or an R- id named after a rule to the block above
        it; the lint ended the block at the rule. No id is exempt from the comparison: the lint fails, exit 1."""
        for name, (text, rid, req) in p1_inputs().items():
            with self.subTest(form=name):
                self.bad(text, "PARSE", "req.md", f"{req}: " + TRACE_ONLY.format(rid))

    def test_p1_neighbour_the_id_inside_the_block(self):
        """P-1: the same ids named inside the block of their requirement are read there by both tools: exit 0."""
        for name, text in p1_twins().items():
            with self.subTest(form=name):
                self.ok(text)

    def test_p1_the_lint_only_direction_of_every_id(self):
        """P-1 / P-5 (n02): an id a continuation line of the block names (`**TC-9**`, `**LLR-5.1**`) is read by the lint under
        the requirement and not by trace_check, which ends nothing there but defines a requirement only on a definition shape:
        the finding names the lint as the reader. Twin: the id written in a field is read by both."""
        for rid in ("TC-9", "LLR-5.1", "R-GAUGE-002"):
            with self.subTest(id=rid):
                text = rep(REQ, "a mutant that hides every label", f"a mutant that hides every label\n  **{rid}** covers it")
                self.bad(text, "PARSE", "req.md", "R-GAUGE-005: " + LINT_ONLY.format(rid))
                self.ok(rep(REQ, CTL5, CTL5 + f"\n- **Notes:** covered by {rid}"))


class Stages(S.Toy, unittest.TestCase):
    PRIOR = ("E0", "E1", "E2", "E4")

    def stage(self, stage, *extra):
        return self.stage_run(stage, *extra)

    def e5_args(self):
        return ("--arg", "base=" + self.t["base"], "--arg", "src=" + self.t["src"])

    def rename_to_llr(self):
        """R-GAUGE-005 becomes HLR-5 in the requirements and the cases; its test is renamed so that only `llr_5_1` is found."""
        cases = self.inc + "/02-test-cases-core.md"
        self.edit(cases, lambda t: t.replace("R-GAUGE-005", "HLR-5"))
        # the test file is changed, so E5-tests runs it alone and needs a test unittest counts: the renamed test is a method
        self.edit("tests/test_gauges.py", lambda t: "import unittest\n\n\n" + t.replace(
            "def test_r_gauge_005():\n    pass\n", "class Llr(unittest.TestCase):\n    def test_llr_5_1(self):\n        pass\n"))
        # the old name is a removed test of the tests folder: the rulings carry the line E5-tests asks for
        self.edit(self.inc + "/03-rulings.md", lambda t: t + "\nRemoved: `tests/test_gauges.py::test_r_gauge_005` \u2014 the test is renamed to name the new id.\n")

    def assert_e5_checks_pass(self, out):
        """The requirements were edited after E4 ran, so the record of E4 no longer binds them and the stage fails on `requires E4`
        (DF-2); what the twin shows is that none of E5's own thirteen checks fails."""
        self.assertIn("checks 13 ran \u00b7 13 pass \u00b7 0 fail", out.splitlines()[-1])
        self.assertNotRegex(out, r"(?m)^FAIL E5-")

    def run_e5(self, text):
        self.edit(self.req, lambda t: text)
        toy_full.commit(self.root, "edit after E4")  # committed: E5-tree stays out of what these tests read
        return self.stage("E5", *self.e5_args())

    def test_p1_stage_e5_fails_on_an_id_past_the_block(self):
        """P-1 (V-3): stage E5 printed PASS with an LLR- id after a rule under an HLR- requirement (tests naming only that
        id) and fails on the lint now; the twin, the id inside the block, passes."""
        text, _, _ = p1_inputs()["LLR id under an HLR requirement"]
        self.rename_to_llr()
        code, out, _ = self.run_e5(text)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL E5-req-lint")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        self.setUp()
        self.rename_to_llr()
        code, out, _ = self.run_e5(p1_twins()["LLR id inside"])
        self.assert_e5_checks_pass(out)

    def test_p1_stage_e5_fails_on_another_requirement_id_past_a_rule(self):
        """P-1: the second known-bad (an R- id after a rule) fails stage E5; its twin passes."""
        text, _, _ = p1_inputs()["R id past a rule"]
        code, out, _ = self.run_e5(text)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL E5-req-lint")
        self.setUp()
        code, out, _ = self.run_e5(p1_twins()["R id inside"])
        self.assert_e5_checks_pass(out)


MARKS = {"em dash, bold word": "- **R-GAUGE-006** — **Withdrawn** (merged into R-GAUGE-001).",
         "hyphen, lower case, full stop": "- **R-GAUGE-006** - withdrawn.",
         "mark inside the bold lead, full stop": "- **R-GAUGE-006 — Withdrawn**."}
WORDS = ("Withdrawn*al* of invalid marks", "With*drawn* of invalid marks", "*With*drawn of invalid marks")


def heading_with(word):
    return rep(REQ, H4, f"### R-GAUGE-004 — {word}")


class WithdrawnWord(Lint):
    def test_p3_a_word_that_is_only_withdrawn_in_one_reading_is_no_mark(self):
        """PARSE / P-3: `— Withdrawn*al*` shows "Withdrawnal" on the page, so R-GAUGE-004 is active; trace_check withdraws it, and
        the comparison reports the difference. The summary counts five active requirements and one withdrawn."""
        out = self.bad(heading_with(WORDS[0]), "PARSE", "R-GAUGE-004", "read differently by trace_check.py (withdrawn, by trace_check.py only)")
        self.assertIn("5 active requirements (1 withdrawn)", out.splitlines()[-1])

    def test_p3_neighbours_the_requirement_is_active_and_linted_as_active(self):
        """P-3: `With*drawn*` and `*With*drawn` are no mark for either tool: R-GAUGE-004 is linted as active (and its title is
        only a title), exit 0, five active and one withdrawn."""
        for word in WORDS[1:]:
            with self.subTest(word=word):
                out = self.ok(heading_with(word))
                self.assertIn("5 active requirements (1 withdrawn)", out.splitlines()[-1])

    def test_p3_every_valid_mark_still_withdraws(self):
        """P-3: bold, lower-case and `Withdrawn (merged ...)` marks, and a table row's, withdraw as before: the requirement is
        not linted (a bold lead with no fields would fail as active) and both tools agree. `_Withdrawn_` withdraws for the
        lint alone (trace_check does not read the underscores): the comparison reports it, as it did before this round."""
        for name, line in MARKS.items():
            with self.subTest(mark=name):
                self.assertIn("(1 withdrawn)", self.ok(rep(REQ, W6, line)).splitlines()[-1])
        out = self.ok(rep(REQ, "| R-GAUGE-001 |", "| R-GAUGE-001 — Withdrawn |"))
        self.assertIn("(2 withdrawn)", out.splitlines()[-1])
        text = rep(REQ, W6, "- **R-GAUGE-006** — _Withdrawn_ (merged into R-GAUGE-001).")
        out = self.bad(text, "PARSE", "R-GAUGE-006", "read differently by trace_check.py (withdrawn, by the lint only)")
        self.assertIn("(1 withdrawn)", out.splitlines()[-1])


class WithdrawnStages(S.Toy, unittest.TestCase):
    PRIOR = ("E0",)

    def e1(self, text):
        self.edit(self.req, lambda t: text)
        return self.stage_run("E1")

    def test_p3_stage_e1_fails_on_withdrawnal(self):
        """P-3: stage E1 printed PASS on `— Withdrawn*al*` (the requirement skipped as withdrawn) and fails on the lint now;
        the twin `— With*drawn*` passes."""
        code, out, _ = self.e1(heading_with(WORDS[0]))
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL E1-req-lint")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        self.setUp()
        code, out, _ = self.e1(heading_with(WORDS[1]))
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
