"""valid_check.py (E5-3, F-R2, F21): each condition of the validation record's closed grammar has a known-bad record that must
produce a VALID line naming the section and exit 1, and known-good variants that must still pass. The record is the toy's
04-validation.md plus ONE asserted edit."""
import json
import os
import re
import sys
import unittest

import test_stage_checks as S

NAMES = ("Verdict", "Runs", "Mutant score", "Review verdicts", "Not run")
REC = "04-validation.md"
VALID = os.path.join(S.SKILL, "scripts", "valid_check.py")


def drop(name):
    """Remove the section `name` (heading and body)."""
    return lambda t: re.sub(r"## " + name + r"\n.*?(?=\n## |\Z)", "", t, flags=re.S).replace("\n\n\n", "\n\n")


def empty(name):
    return lambda t: re.sub(r"(## " + name + r"\n)\n.*?(?=\n## |\Z)", r"\1", t, flags=re.S)


def body(name, new):
    """Replace the first line of the body of section `name` by `new`."""
    return lambda t: re.sub(r"(## " + name + r"\n\n)[^\n]*", lambda m: m.group(1) + new, t, count=1)


class ValidBase(S.Toy):
    def valid(self, *args):
        return self.sh([sys.executable, "-I", VALID, self.req, *args])

    def rec(self, fn):
        self.edit(os.path.join(self.inc, REC), fn)
        self.commit_only(self.inc + "/" + REC)

    def counts(self, out):
        line = out.splitlines()[-2]
        self.assertTrue(line.startswith("COUNTS "), out)
        return json.loads(line[7:])

    def bad(self, fn, section, fault):
        self.rec(fn)
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", "section " + section, fault)
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        return out

    def refused(self, fn, message, line=None):
        """The edit makes a line the closed line grammar refuses: exit 1 and a `VALID  <record>:<n>: <message>` gap (J-5). -> the line numbers."""
        self.rec(fn)
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        found = re.findall(r"(?m)^VALID  " + re.escape(f"{self.inc}/{REC}") + r":(\d+): (.*)$", out)
        hits = [int(n) for n, msg in found if message in msg]
        self.assertTrue(hits, f"no line gap holding {message!r} in:\n{out}")
        if line is not None:
            self.assertIn(line, hits, out)
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        return hits

    def good(self, fn):
        self.rec(fn)
        code, out, _ = self.valid()
        self.assertEqual(code, 0, out)
        self.assertNotRegex(out, r"(?m)^VALID")
        self.assertEqual(self.counts(out)["sections"], 5)
        return out


class Valid(ValidBase, unittest.TestCase):
    def test_toy_passes_with_counts(self):
        """E5-3 / F-R2: the toy record exits 0; COUNTS holds exactly sections 5 and evidence 1 and the summary says so."""
        code, out, _ = self.valid()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.counts(out), {"sections": 5, "evidence": 1})
        self.assertEqual(out.splitlines()[-1], "valid_check: 5 of 5 sections, 1 evidence path(s), 0 gap(s) · PASS")

    def test_record_missing(self):
        """E5-3 / F-R2: no 04-validation.md is a VALID gap (exit 1, sections 0), not a skipped check."""
        os.remove(os.path.join(self.root, self.inc, REC))
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", REC, "is missing")
        self.assertEqual(self.counts(out)["sections"], 0)

    def test_each_section_missing(self):
        """E5-3 / F-R2: each of the five sections is required; a record that lacks one passed before this check."""
        for name in NAMES:
            with self.subTest(section=name):
                self.setUp()
                self.bad(drop(name), name, "is missing")

    def test_each_section_empty(self):
        """E5-3 / F-R2: a heading with no body line is not a section."""
        for name in NAMES:
            with self.subTest(section=name):
                self.setUp()
                self.bad(empty(name), name, "has no body")

    def test_section_twice(self):
        """E5-3 / F-R2: a duplicated section hides which body counts; the duplicate may hold the passing text."""
        self.bad(lambda t: t + "\n## Verdict\n\nPASS\n", "Verdict", "appears twice")
        self.setUp()
        self.bad(lambda t: t + "\n## Not run\n\nNone.\n", "Not run", "appears twice")

    def test_verdict_closed_grammar(self):
        """E5-3 / F-R2: the Verdict must START with PASS; prose, lower case, PASSED and a placeholder sentence that merely
        contains the word PASS are not a verdict; a FAIL first word is its own fault."""
        for text in ("looks fine", "pass", "PASSED", "Not yet run; expected PASS."):
            with self.subTest(verdict=text):
                self.setUp()
                self.bad(body("Verdict", text), "Verdict", "does not start with PASS or FAIL")
        self.setUp()
        self.bad(body("Verdict", "FAIL, two cases red."), "Verdict", "holds FAIL")

    def test_runs_without_evidence(self):
        """E5-3 / REC-3: a Runs section that cites no evidence path (a path written without backticks is not cited)."""
        self.bad(lambda t: t.replace("`evidence/green.txt`", "the green transcript"), "Runs", "cites no evidence path")
        self.setUp()
        self.bad(lambda t: t.replace("`evidence/green.txt`", "evidence/green.txt"), "Runs", "cites no evidence path")

    def test_path_inside_a_comment_is_refused(self):
        """E5-3 / J-3 (was: a comment hides the path): `<!-- `evidence/green.txt` -->` is a line the grammar refuses, with its line number;
        nothing is stripped, so the record fails on the refusal and not on a hidden path. The twin (plain backticks) is the toy and passes."""
        lines = self.refused(lambda t: t.replace("`evidence/green.txt`", "<!-- `evidence/green.txt` -->"),
                             "reads as a tag, a comment or a link", line=9)
        self.assertEqual(lines, [9])

    def test_mutant_ratio_conditions(self):
        """E5-3 / E4-2: no ratio, N > M, 0/M, 0/0 and a ratio that is not the first thing on the line are each refused."""
        for text in ("all killed", "6/5 killed", "0/5 killed", "0/0 killed", "planned 5/5 killed"):
            with self.subTest(body=text):
                self.setUp()
                self.bad(body("Mutant score", text), "Mutant score", "N/M")

    def test_review_verdicts_closed_grammar(self):
        """E5-3 / F-R2: Review verdicts must start with PASS; BLOCKED and FAIL are open verdicts; TBD is no verdict."""
        for text in ("BLOCKED on the dial finding.", "FAIL, one open finding."):
            with self.subTest(text=text):
                self.setUp()
                self.bad(body("Review verdicts", text), "Review verdicts", "holds an open verdict")
        self.setUp()
        self.bad(body("Review verdicts", "TBD"), "Review verdicts", "does not start with PASS, BLOCKED or FAIL")

    def test_not_run_placeholders(self):
        """E5-3 / F-R2: TBD, todo, pending, and a line of symbols are placeholders; `None.` is a real answer."""
        for text in ("TBD", "todo: list them", "(pending)", "(--)", "1. TBD", "- TBD"):
            with self.subTest(text=text):
                self.setUp()
                self.bad(body("Not run", text), "Not run", "placeholder")

    def test_not_run_line_of_dashes_is_not_a_plain_line(self):
        """E5-3 / L-1 (was: `---` is a placeholder): a line of only dashes is a rule, not a plain line, so it is refused as such; its twin,
        `(--)`, is a text line of symbols and stays a placeholder (test above)."""
        self.bad(body("Not run", "---"), "Not run", "does not start with a plain line")

    def test_title_with_more_than_the_name_is_refused(self):
        """E5-3 / L-2 (was known-good: `## Runs executed`, `## Not run here`): a title that starts with a section name must be exactly
        that name; the repair is to put the rest on the line below. The twin is `other title` in the good variants."""
        for old, new in (("## Runs", "## Runs executed"), ("## Not run", "## Not run here")):
            with self.subTest(title=new):
                self.setUp()
                self.refused(lambda t: t.replace(old, new), "holds more than its name")

    def test_other_headings_are_refused(self):
        """E5-3 / N-1 (was known-good: `## Notes`, `## Rerun log`): a record holds its title and the five sections; any other heading,
        a second one before the first section included, is the gap `a heading that is neither the record's title nor one of its five
        sections`, with its line number. The twin is the `bold line for a note` variant below."""
        other = "a heading that is neither the record's title nor one of its five sections"
        for label, fn in (("sub-heading", lambda t: t + "\n## Notes\n\nA FAIL once, then fixed.\n"),
                          ("another title", lambda t: t + "\n## Rerun log\n\nA second heading.\n"),
                          ("second title", lambda t: t.replace("# Validation, increment 1\n", "# Validation, increment 1\n\n# Again\n")),
                          ("level three", lambda t: t.replace("## Runs", "### Detail\n\nx\n\n## Runs"))):
            with self.subTest(case=label):
                self.setUp()
                self.refused(fn, other)

    def test_good_variants_pass(self):
        """E5-3: numbered headings, other casing, an extra heading that holds the word FAIL, a bold bullet verdict and `None.`
        are allowed; a stricter check would block real records."""
        variants = {"numbered": lambda t: t.replace("## Verdict", "## 1. Verdict").replace("## Runs", "## 2) Runs"),
                    "casing": lambda t: t.replace("## Not run", "## NOT RUN"),
                    "bold line for a note": lambda t: t + "\n**Notes**\n\nA FAIL once, then fixed.\n",
                    "closing hashes": lambda t: t.replace("## Verdict", "## Verdict ##"),
                    "numbered titles": lambda t: t.replace("## Not run", "## 5) Not run").replace("## Mutant score", "## 3. Mutant score"),
                    "title heading, blank lines under it": lambda t: t.replace("# Validation, increment 1\n", "# Validation, increment 1\n\n\n"),
                    "no title heading": lambda t: t.replace("# Validation, increment 1\n\n", ""),
                    "plain list marker": body("Verdict", "- PASS"),
                    "ordered list marker": body("Verdict", "1. PASS"),
                    "bold": body("Verdict", "**PASS**"),
                    "underscore emphasis": body("Verdict", "_PASS_"),
                    "double underscore": body("Verdict", "__PASS__"),
                    "bold bullet verdict": body("Verdict", "- **PASS** — all green"),
                    "none": body("Not run", "None.")}
        for label, fn in variants.items():
            with self.subTest(variant=label):
                self.setUp()
                self.good(fn)


if __name__ == "__main__":
    unittest.main()
