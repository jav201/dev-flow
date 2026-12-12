"""req_parse via req_lint: the PARSE rule (nothing the lint cannot place is skipped) and the two shapes. Each known-bad file
is the toy plus one asserted edit; the net against trace_check is checked where the two tools can disagree."""
import os
import re
import sys
import unittest

from lintbase import CTL1, REQ, SCRIPTS, THR4, Lint, many, rep

sys.path.insert(0, SCRIPTS)
import md_lines  # noqa: E402
import req_parse  # noqa: E402
import trace_check  # noqa: E402

HEAD = "| Id | Requirement | Pass threshold | Negative control |"
ROW1 = f"| R-GAUGE-001 | The system shall render the needle at the reading angle. [US-1] | >= 1 | {CTL1} |"
ROW2 = "| >= 1 | a mutant that skips the update |"
BLOCKS = """# Blocks

**US-1.** As an operator, I want a mark.

### R-BLK-001 Mark

- **Story:** US-1
- **Statement:** The system shall mark the gauge.
- **Pass threshold:** 2/2
- **Negative control:** a mutant that never marks

### R-BLK-002 Hold

- **Story:** US-1
- **Statement:** While paused, the system shall hold the reading.
- **Pass threshold:** 1/1
- **Negative control:** a mutant that clears it

## Slice

| Function | File | Requirements |
|---|---|---|
| mark | blk/mark.py | R-BLK-001, R-BLK-002 |
"""


class Shapes(Lint):
    def test_only_table(self):
        """PARSE / none: a file of table requirements alone passes."""
        self.ok(many(3))

    def test_only_blocks(self):
        """PARSE / none: a file of block requirements alone passes."""
        self.assertEqual(self.counts(self.ok(BLOCKS))["req"], 2)

    def test_story_field_in_header_is_not_an_orphan(self):
        """PARSE / none: a `Story` line before any definition is allowed."""
        self.ok(rep(REQ, "# Requirements, gauge kit, increment 1\n", "# Requirements, gauge kit, increment 1\n\n- **Story:** US-1\n"))


class Table(Lint):
    def test_unknown_column(self):
        """PARSE / none: a header cell outside the vocabulary is reported, once per table."""
        text = rep(REQ, HEAD, HEAD + " Owner |")
        text = rep(text, "|---|---|---|---|", "|---|---|---|---|---|")
        for r in ("R-GAUGE-001", "R-GAUGE-002", "R-GAUGE-003"):
            text = re.sub(r"(?m)^(\| " + r + r" .*\|)$", r"\1 x |", text)
        n = self.lineno(text, HEAD)
        self.bad(text, "PARSE", f"req.md:{n}", "unknown table column", "Owner")

    def test_first_column_not_id(self):
        """PARSE / none: a requirement table whose first column is not `id`."""
        text = rep(REQ, HEAD, "| Requirement | Id | Pass threshold | Negative control |")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '| Requirement | Id')}", "must be 'id'")

    def test_repeated_column(self):
        """PARSE / none: a column named twice."""
        text = rep(REQ, "| Negative control |", "| Threshold |")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '| Threshold |')}", "repeats a column")

    def test_cells_too_few_and_too_many(self):
        """PARSE / none: a row whose cell count differs from the header's, either way."""
        for new, msg in (("| >= 1 |", "3 cells, header has 4"), (ROW2[:-1] + "| extra |", "5 cells, header has 4")):
            with self.subTest(row=new):
                text = rep(REQ, ROW2, new)
                self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'R-GAUGE-002')}", msg)

    def test_bold_id_row(self):
        """PARSE / none: a row whose id is bold is not a definition; it must be reported, not skipped."""
        text = rep(REQ, "\n### R-GAUGE-004", "| **R-GAUGE-009** | The system shall show a unit. [US-1] | >= 1 | a mutant that drops it |\n\n### R-GAUGE-004")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'R-GAUGE-009')}", "does not start with a requirement")

    def test_header_signal_makes_a_requirement_table(self):
        """PARSE / none: each header word that marks a requirement table does so alone, even when no row starts with an id."""
        for col in ("Requirement", "Statement", "Pass threshold", "Threshold", "Negative control"):
            with self.subTest(header=col):
                text = rep(REQ, "\n### R-GAUGE-004", f"\n| Id | {col} |\n|---|---|\n| **R-GAUGE-009** | text |\n\n### R-GAUGE-004")
                self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'R-GAUGE-009')}", "does not start with a requirement")

    def test_headerless_table_is_caught_by_the_net(self):
        """PARSE / J-2.5: with no header and no delimiter row the first requirement row is refused by the grammar (a table needs
        its delimiter row), the table is not read, and the net against trace_check reports the id it defines."""
        text = rep(REQ, HEAD + "\n|---|---|---|---|\n", "")
        text = rep(text, ROW1, ROW1.replace("shall", "must"))
        n = self.lineno(text, "R-GAUGE-001 |")
        self.bad(text, "PARSE", f"req.md:{n}", "a table needs its delimiter row")
        self.bad(text, "PARSE", f"req.md:{n}", "R-GAUGE-001 is defined on a line the lint did not read")


class Blocks(Lint):
    def test_unknown_label(self):
        """PARSE / none: a labelled field outside the vocabulary in a block."""
        text = rep(REQ, THR4, THR4 + "\n- **Owner:** ops")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '**Owner:**')}", "unknown field label 'Owner'")

    def test_repeated_field(self):
        """PARSE / none: a checked field given twice in one block."""
        self.bad(rep(REQ, THR4, THR4 + "\n- **Pass threshold:** 2/3"), "PARSE", "R-GAUGE-004", "repeated")

    def test_orphan_statement(self):
        """PARSE / none: a Statement field before any definition."""
        text = rep(REQ, "\n## User stories", "\n- **Statement:** The system shall exist.\n\n## User stories")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, '**Statement:** The system shall exist')}", "outside a requirement")

    def test_orphan_threshold_under_story(self):
        """PARSE / none: a Pass threshold line under a user story belongs to no requirement."""
        text = rep(REQ, "**US-1.** As an operator, I want the dial to follow the reading, so that I see the pipeline state.",
                   "**US-1.** As an operator, I want the dial to follow the reading, so that I see the pipeline state.\n- **Pass threshold:** 3/3")
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'US-1.** As')+1}", "outside a requirement")

    def test_duplicate_id(self):
        """PARSE / none: one id defined twice."""
        text = rep(REQ, "\n### R-GAUGE-004", ROW1.replace("001", "002") + "\n\n### R-GAUGE-004")
        self.bad(text, "PARSE", "R-GAUGE-002", "defined twice")


class ShallOutside(Lint):
    def test_shall_in_prose_story_cell_and_heading(self):
        """PARSE / none: `shall` anywhere but a statement: prose, a story, a threshold cell, a block heading."""
        cases = {"prose": rep(REQ, "## User stories\n", "## User stories\n\nThe operator says it shall work.\n"),
                 "story": rep(REQ, "I want the dial", "I want the dial that shall follow"),
                 "heading": rep(REQ, "### R-GAUGE-004 Invalid marks", "### R-GAUGE-004 Invalid marks, it shall")}
        for label, text in cases.items():
            with self.subTest(place=label):
                needle = {"prose": "The operator says", "story": "that shall follow", "heading": "it shall"}[label]
                self.bad(text, "PARSE", f"req.md:{self.lineno(text, needle)}", "'shall' outside the statement")

    def test_shall_in_threshold_cell(self):
        """PARSE / none: `shall` inside a table row's threshold cell."""
        text = rep(REQ, ROW1, ROW1.replace(">= 1 |", ">= 1 shall |"))
        self.bad(text, "PARSE", f"req.md:{self.lineno(text, 'R-GAUGE-001')}", "'shall' in the threshold cell")


class Nothing(Lint):
    def test_no_requirement(self):
        """PARSE / none: a file defining no requirement fails on the file."""
        self.bad("# Empty\n\n**US-1.** As an operator, I want a mark.\n", "PARSE", "req.md:1", "defines no requirement")

    def test_unknown_id_grammar(self):
        """PARSE / none: ids the tools do not read (REQ-001) must not pass; the file reports no requirement and the orphan fields."""
        text = ("# Other grammar\n\n**US-1.** As an operator, I want a mark.\n\n## REQ-001 Mark\n\n- **Statement:** The system must mark it.\n"
                "- **Pass threshold:** 3/3\n- **Negative control:** a mutant that never marks\n")
        out = self.bad(text, "PARSE", "req.md:1", "defines no requirement")
        self.assertTrue(self.finds(out, "PARSE", f"req.md:{self.lineno(text, '**Statement:**')}", "outside a requirement"))


class Agreement(Lint):
    def ids(self, text):
        path = os.path.join(self.dir, "req.md")
        self.run_lint(text)
        mine = set(req_parse.load(path, *md_lines.load(path)).byid)
        theirs = {i for i in trace_check.parse([path])[0] if i.startswith(trace_check.REQ)}
        return mine, theirs

    def test_same_requirements_as_trace_check(self):
        """PARSE net: on the toy and on bad variants the grammar accepts, both tools register the same requirement ids."""
        owner = rep(rep(REQ, HEAD, HEAD + " Owner |"), "|---|---|---|---|", "|---|---|---|---|---|")
        for r in ("R-GAUGE-001", "R-GAUGE-002", "R-GAUGE-003"):
            owner = re.sub(r"(?m)^(\| " + r + r" .*\|)$", r"\1 x |", owner)
        variants = {"toy": REQ, "unknown column": owner,
                    "duplicate": rep(REQ, "\n### R-GAUGE-004", ROW1 + "\n\n### R-GAUGE-004"), "blocks": BLOCKS}
        for label, text in variants.items():
            with self.subTest(variant=label):
                mine, theirs = self.ids(text)
                self.assertEqual(mine, theirs)
                self.assertTrue(mine)

    def test_a_refused_table_or_row_is_reported_not_agreed(self):
        """PARSE / J-2.5, G-1: a header widened without its delimiter row, or a row with a cell too few, is refused, so the lint
        does not read the ids there; before the grammar both tools read them. Each id trace_check defines on a refused line is a
        PARSE finding, never a silent loss."""
        cases = {"widened header": (rep(REQ, HEAD, HEAD + " Owner |"), HEAD, "a table needs its delimiter row", 3),
                 "short row": (rep(REQ, ROW2, "| >= 1 |"), "R-GAUGE-002", "row has 3 cells, header has 4", 1)}
        for name, (text, needle, msg, lost) in cases.items():
            with self.subTest(case=name):
                mine, theirs = self.ids(text)
                self.assertEqual(len(theirs - mine), lost, theirs - mine)
                out = self.bad(text, "PARSE", f"req.md:{self.lineno(text, needle)}", msg)
                for rid in sorted(theirs - mine):
                    self.assertTrue(self.finds(out, "PARSE", rid, "requirement defined, by trace_check.py only"), out)

    def test_active_count_matches_trace_check(self):
        """E1 stage: `req` in COUNTS equals the active requirement count the trace check prints for the same file."""
        import subprocess
        self.run_lint(REQ)
        p = subprocess.run([sys.executable, "-I", os.path.join(SCRIPTS, "trace_check.py"), "--req", "req.md", "--stage", "E1"],
                           cwd=self.dir, capture_output=True, text=True, encoding="utf-8")
        n = int(re.search(r"(\d+) active requirements", p.stdout).group(1))
        self.assertEqual(self.counts(self.run_lint(REQ)[1])["req"], n)


if __name__ == "__main__":
    unittest.main()
