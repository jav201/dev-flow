"""valid_check.py on the closed line grammar (J-5, U-4, U-6): the four ways review round 3 made a record's visible Verdict or Runs section
differ from what the check read, each committed into the toy so that only the record's content is at fault, run through valid_check.py and
through the runner's E5 stage; the placeholder list of `Not run`; line endings. Every known-bad record has a known-good twin."""
import sys
import unittest

import test_stage_checks as S
from test_stage_valid import REC, ValidBase, body

VERDICT = "## Verdict\n\nPASS"
SECTION_LINE = "FAIL"


class Committed(ValidBase):
    """A record edit that is committed, so the stage's other checks (EVID reads the index, SLICE the diff) see a clean toy."""

    def commit_record(self, fn):
        self.rec(fn)
        self.sh(list(S.toy.GIT) + ["commit", "-q", "-am", "record"])

    def stage(self):
        return self.sh([sys.executable, "-X", "utf8", "-I", S.RUNNER, "--skill", S.SKILL, "--stage", "E5", "--workdir", self.root,
                        "--arg", "req=" + self.req, "--arg", "base=" + self.t["base"], "--arg", "src=" + self.t["src"]])

    def assert_refused(self, fn, message):
        """exit 1 with the line gap in valid_check.py, and the E5 stage fails on E5-valid."""
        self.commit_record(fn)
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", REC + ":", message)
        code, out, _ = self.stage()
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL E5-valid")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)


class U4(Committed, unittest.TestCase):
    def test_twin_a_clean_committed_record_passes_the_stage(self):
        """U-4 twin: the same commit path with a harmless edit leaves the stage PASS, so the four failures below are the record's content."""
        self.commit_record(body("Verdict", "PASS (reviewed)"))
        self.assertEqual(self.valid()[0], 0)
        code, out, _ = self.stage()
        self.assertEqual(code, 0, out)
        self.assertTrue(out.splitlines()[-1].endswith("· PASS"), out)

    def test_four_backtick_fence_hiding_a_fake_verdict(self):
        """U-4 case 1: a 4-backtick fence holding a 3-backtick line and a fake `## Verdict` / `PASS`, the real `## Verdict` / `FAIL`
        after it: the check closed the fence at the 3-backtick line and passed. The 4-backtick line is refused (fence form), and so is
        the 4-backtick line met inside the 3-backtick fence the reader no longer shares."""
        fake = "````\n```\n## Verdict\n\nPASS\n````\n\n## Verdict\n\nFAIL"
        self.assert_refused(lambda t: t.replace(VERDICT, fake), "fence form")
        code, out, _ = self.valid()
        self.gap(out, "VALID", REC + ":3:", "fence form")

    def test_unclosed_comment_before_runs(self):
        """U-4 case 2: an unclosed `<!--` before `## Runs` (the reader sees no Runs section; the check needed `-->` to strip): the
        opener is a refused line, so the record fails whatever the text after it holds."""
        self.assert_refused(lambda t: t.replace("## Runs", "<!-- Runs follow\n\n## Runs"), "reads as a tag, a comment or a link")

    def test_indented_heading_after_a_first_verdict(self):
        """U-4 case 3a: a heading indented 1 to 3 spaces with FAIL after a first `## Verdict` / PASS (the check did not see it, so
        `appears twice` never fired): an indented line that continues nothing is refused."""
        for indent in (" ", "  ", "   "):
            with self.subTest(indent=len(indent)):
                self.setUp()
                self.assert_refused(lambda t: t + f"\n{indent}## Verdict\n\nFAIL\n", "indented line that continues nothing")

    def test_heading_by_underline_after_a_first_verdict(self):
        """U-4 case 3b: a heading by underline (`Verdict` over `-------`) with FAIL after a first `## Verdict` / PASS: the underline
        directly under text is refused, with the line number of the underline."""
        self.assert_refused(lambda t: t + "\nVerdict\n-------\n\nFAIL\n", "underline directly under text")
        code, out, _ = self.valid()
        self.gap(out, "VALID", f"{REC}:24:", "underline directly under text")

    def test_runs_heading_behind_a_line_separator(self):
        """U-4 case 4: a `## Runs` line behind form feed, U+001C, U+0085, U+2028 or U+2029 (`str.splitlines` splits there, the reader's
        page does not): the character is refused with its code point, on its line."""
        for char in ("\x0c", "\x1c", "\x85", " ", " "):
            with self.subTest(char=hex(ord(char))):
                self.setUp()
                self.assert_refused(lambda t: t.replace("\n## Runs", f"\nx{char}## Runs"), f"character U+{ord(char):04X}")


class NotRun(ValidBase, unittest.TestCase):
    def test_placeholder_starts_are_refused(self):
        """U-6 / J-5: `To be decided after the demo.` passed because only tbd, todo and pending were listed; the list is the lint's own
        (tbd, todo, pending, to be, fill in), so each of these is a placeholder."""
        for text in ("To be decided after the demo.", "to be confirmed", "Fill in later", "fill  in", "TBD", "- pending review"):
            with self.subTest(text=text):
                self.setUp()
                self.bad(body("Not run", text), "Not run", "starts with a placeholder")

    def test_real_answers_pass(self):
        """U-6 / J-5, twins: `None.` and `N/A` are answers; a word that only begins like a placeholder (`Tobacco`, `Pendingly`,
        `Today`) is not one."""
        for text in ("None.", "N/A", "Tobacco gauges were not exercised.", "Todays run omitted the panel.", "Pendingly, the panel was skipped.", "The panel; to be fair, none."):
            with self.subTest(text=text):
                self.setUp()
                self.good(body("Not run", text))


class Endings(ValidBase, unittest.TestCase):
    def test_crlf_record_passes(self):
        """J-1 twin: a record saved with CRLF line endings is read (one trailing CR per line is dropped); the check does not fail on
        the file's platform."""
        self.good(lambda t: t.replace("\n", "\r\n"))

    def test_lone_carriage_return_is_refused(self):
        """J-1: any other `\\r` is a refused character (it would split a line for some readers and not for others)."""
        self.refused(lambda t: t.replace("PASS\n", "PA\rSS\n", 1), "character U+000D", line=5)


if __name__ == "__main__":
    unittest.main()
