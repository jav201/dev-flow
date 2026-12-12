"""md_lines: the closed line grammar (contract J-1, J-2, J-3). Every refusal has a known-bad input whose finding is asserted
by line number and message, and a known-good neighbour one edit away, so a reader that refuses everything is caught too."""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, os.pardir, "scripts"))
import md_lines as M  # noqa: E402

FIELD = "- **Statement:** The system shall list the widgets."
FENCE = "```"


class Grammar(unittest.TestCase):
    def load(self, text):
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8", newline="") as f:
            f.write(text)
        self.addCleanup(os.remove, f.name)
        return M.load(f.name)

    def refused(self, text, n, msg):
        """The file's line n is kind `bad` and carries one finding that starts with msg."""
        lines, finds = self.load(text)
        self.assertEqual(lines[n - 1].kind, "bad", lines)
        on = [m for k, m in finds if k == n]
        self.assertEqual(len(on), 1, finds)
        self.assertTrue(on[0].startswith(msg), finds)

    def placed(self, text):
        lines, finds = self.load(text)
        self.assertEqual(finds, [], lines)
        self.assertNotIn("bad", [ln.kind for ln in lines])
        return lines

    def pairs(self, cases, msg):
        """cases: (bad text, line number, good neighbour)."""
        for bad, n, good in cases:
            with self.subTest(bad=bad):
                self.refused(bad, n, msg)
                self.placed(good)


class Kinds(Grammar):
    def test_each_kind_and_role(self):
        """J-1, J-2: one kind per line; rows carry head, delim, data; every other line an empty role."""
        text = ("# Widgets\n\n**US-1.** As an operator, I want a list.\n  of widgets\n\n| Id | Requirement |\n|---|---|\n"
                "| R-W-1 | x |\n\n> a note\n\n---\n\n" + FIELD + "\n  continued\n\n```python\nx = 1\n```\n")
        got = [(ln.kind, ln.role) for ln in self.placed(text)]
        want = ["heading", "blank", "text", "cont", "blank", ("row", "head"), ("row", "delim"), ("row", "data"), "blank",
                "quote", "blank", "rule", "blank", "field", "cont", "blank", "fence", "code", "fence"]
        self.assertEqual(got, [w if isinstance(w, tuple) else (w, "") for w in want])

    def test_crlf_is_read_and_a_lone_cr_is_refused(self):
        """J-1: one trailing CR per line is dropped (a CRLF file reads clean); any other CR is a character finding."""
        self.assertEqual([ln.text for ln in self.placed("# A\r\n\r\ntext\r\n")], ["# A", "", "text"])
        lines, finds = self.load("# A\n\ntext\rmore\n")
        self.assertEqual(finds, [(3, "character U+000D (invisible or combining): remove it")])
        self.assertEqual(lines[2].text, "textmore")

    def test_invisible_character_is_named_and_removed(self):
        """J-1 / G-2: a zero-width space is a finding (first per line) and is removed before the line is placed; a no-break
        space is ordinary text."""
        lines, finds = self.load("# A\n\nwid\u200bget\u200d\n")
        self.assertEqual(finds, [(3, "character U+200B (invisible or combining): remove it")])
        self.assertEqual((lines[2].kind, lines[2].text), ("text", "widget"))
        self.placed("# A\n\nwid\u00a0get\n")


class Fences(Grammar):
    def test_fence_form(self):
        """J-2.3: `~~~`, four backticks, an info string with a space, or an indented-looking tail are refused; three backticks and
        a language name open a fence."""
        cases = [(f"~~~\nx\n~~~\n", 1, "```\nx\n```\n"), ("````\nx\n````\n", 1, "```\nx\n```\n"),
                 ("```py thon\nx\n```\n", 1, "```py-thon\nx\n```\n")]
        self.pairs(cases, "fence form: three backticks at column 0, nothing else")

    def test_fence_line_inside_a_fence(self):
        """J-2: inside a fence an indented or longer backtick line is refused (it would close it for one reader and not the other)."""
        cases = [("```\n  ```\n```\n", 2, "```\n  x\n```\n"), ("```\n````\n```\n", 2, "```\n~~~\n```\n")]
        self.pairs(cases, "a fence line inside a fence")

    def test_fence_never_closed(self):
        """J-2: an open fence at the end of the file is a finding on its opening line."""
        self.pairs([("# A\n\n```\nx\n", 3, "# A\n\n```\nx\n```\n")], "fence is never closed")

    def test_tab_and_markup_are_literal_inside_a_fence(self):
        """J-3: the twin of the plain-text rules: code may hold a tab, a tag and a backslash."""
        self.placed("```\n\tif a <b> \\n:\n```\n")


class Blocks(Grammar):
    def test_indented_line_that_continues_nothing(self):
        """J-2.2 (U-2): text indented after a blank line, an indented heading or table at the top: refused; directly under a
        field it continues the field."""
        cases = [(FIELD + "\n\n  unless paused.\n", 3, FIELD + "\n  unless paused.\n"),
                 ("  ## Slice\n", 1, "## Slice\n"), ("# A\n\n  | a |\n", 3, "# A\n\n| a |\n|---|\n")]
        self.pairs(cases, "indented line that continues nothing")

    def test_heading_form(self):
        """J-2.4: `#` without a space, seven `#`, a lone `#`: refused; `## Slice` is a heading."""
        self.pairs([("#Slice\n", 1, "# Slice\n"), ("####### Deep\n", 1, "###### Deep\n"), ("#\n", 1, "# A\n")], "heading form")

    def test_quote_ends_with_a_blank_line(self):
        """J-2.6: a column-0 line under a quote would join it lazily; an indented one is a continuation, a blank ends it."""
        self.pairs([("> a note\nmore\n", 2, "> a note\n\nmore\n")], "a block quote ends with a blank line")
        self.placed("> a note\n  more\n> again\n")

    def test_underline_directly_under_text(self):
        """J-2.7, K-4: `---` (or `- - -`) under text makes a heading by underline (setext): refused; after a blank line it is a
        rule. (`===` is refused wherever it stands: test_md_reader.Rules.)"""
        cases = [("Slice\n-----\n", 2, "Slice\n\n-----\n"), ("Slice\n- - -\n", 2, "Slice\n\n- - -\n")]
        self.pairs(cases, "underline directly under text")

    def test_text_directly_under_a_field(self):
        """J-2.10: a column-0 line under a field joins its paragraph: refused; a new list item or an indent is fine."""
        cases = [(FIELD + "\nunless paused.\n", 2, FIELD + "\n- **Story:** US-1\n"),
                 (FIELD + "\n  more\nunless paused.\n", 3, FIELD + "\n  more\n  unless paused.\n")]
        self.pairs(cases, "text directly under a field: indent it to continue the field")

    def test_bold_lead_without_a_colon_is_text(self):
        """J-2.9 (U-7): `**Label**` with no colon is text, not a field; one colon inside or after the bold is a field."""
        kinds = [ln.kind for ln in self.placed("- **Statement** x\n\n- **Statement:** x\n\n- **Statement**: x\n")]
        self.assertEqual(kinds, ["text", "blank", "field", "blank", "field"])

    def test_line_no_rule_places(self):
        """J-2, last branch: a line that starts with a tab or a no-break space is placed by no rule."""
        cases = [("\tx\n", 1, "x\n"), ("\u00a0x\n", 1, "x\u00a0\n")]
        self.pairs(cases, "a line that starts with a tab or a no-break space")


class Tables(Grammar):
    def test_table_directly_under_text(self):
        """J-2.5, K-7: a head row right under text: refused; after a blank line or a heading it opens a table."""
        cases = [("widgets\n| a |\n|---|\n", 2, "widgets\n\n| a |\n|---|\n"), ("# A\n\nx\n| a |\n|---|\n", 4, "# A\n| a |\n|---|\n")]
        self.pairs(cases, "a table starts after a blank line or a heading")

    def test_table_needs_its_delimiter_row(self):
        """J-2.5: a table without a delimiter row, a one-line table, a delimiter with another cell count or without its closing
        pipe: the head is refused."""
        cases = [("| a | b |\n| 1 | 2 |\n", 1, "| a | b |\n|---|---|\n| 1 | 2 |\n"), ("| a |\n", 1, "| a |\n|---|\n"),
                 ("| a | b |\n|---|\n", 1, "| a | b |\n|:--|--:|\n"), ("| a | b |\n|---|---\n", 1, "| a | b |\n| --- | --- |\n")]
        self.pairs(cases, "a table needs its delimiter row")

    def test_row_with_another_cell_count(self):
        """J-2.5: one cell too many (a renderer hides it) or too few: refused; `\\|` is a pipe inside a cell, not a cell break."""
        head = "| a | b |\n|---|---|\n"
        cases = [(head + "| 1 | 2 | 3 |\n", 3, head + "| 1 | 2 \\| 3 |\n"), (head + "| 1 |\n", 3, head + "| 1 | |\n")]
        self.pairs(cases, "row has")
        self.refused(head + "| 1 | 2 | 3 |\n", 3, "row has 3 cells, header has 2")

    def test_table_ends_with_a_blank_line(self):
        """J-2.5: the line after the last row must be blank: text there would become a row; an indented row is refused too."""
        head = "| a |\n|---|\n| 1 |\n"
        cases = [(head + "more\n", 4, head + "\nmore\n"), (head + "  | 2 |\n", 4, head + "| 2 |\n"),
                 (head + "# B\n", 4, head + "\n# B\n")]
        self.pairs(cases, "a table ends with a blank line")

    def test_rows_start_with_a_pipe(self):
        """J-2.8, K-3: a delimiter row without its leading pipe is a table to a renderer: refused (K-3's message, which replaced
        rule 8's `table rows start with '|'`); with it, it is a table."""
        self.pairs([("a | b\n---|---\n", 2, "| a | b |\n|---|---|\n")], "a line of dashes, colons and pipes reads as a table's delimiter row")


class Content(Grammar):
    def test_block_start_inside_an_item_a_quote_or_a_continuation(self):
        """J-2 content rule: a heading, quote, fence, row, second list marker or underline that starts inside a list item, a
        quote or a continuation is refused; plain text there is fine."""
        bad = ["- # x\n", "> # x\n", "- > x\n", "- ```\n", "- | a |\n", "- - x\n", "1. * x\n", "- ===\n", FIELD + "\n  > x\n",
               "> > x\n", "- ~~~\n"]
        cases = [(b, b.count("\n"), "- x\n") for b in bad]
        self.pairs(cases, "a block starts inside a list item, a quote or a continuation")

    def test_line_that_starts_with_a_bracket(self):
        """J-2 content rule: `[x]: url "title"` is a link reference definition (invisible): refused; a task box is not."""
        cases = [('[x]: http://example.invalid "the system shall erase"\n', 1, "- [x] done\n"), ("- [a]: b\n", 1, "- [ ] open\n"),
                 ("[US-1] widgets\n", 1, "widgets [US-1]\n"), ("- [x]: done\n", 1, "- [X] done\n")]
        self.pairs(cases, "a line that starts with '[' reads as a link definition")

    def test_list_item_with_nothing_after_its_marker(self):
        """J-2 content rule: an empty list item is refused; with text it is a list item."""
        self.pairs([("* \n", 1, "* x\n"), ("1.\n", 1, "1. x\n"), ("- x\n\n+\n", 3, "- x\n\n+ y\n")], "a list item with nothing")


class PlainText(Grammar):
    def test_tab(self):
        """J-3: a tab outside a fence, in any kind (text, field, row): refused."""
        cases = [("a\tb\n", 1, "a b\n"), (FIELD + "\t\n", 1, FIELD + "\n"), ("| a\t|\n|---|\n", 1, "| a |\n|---|\n")]
        self.pairs(cases, "tab: use spaces")

    def test_backtick_runs_and_odd_counts(self):
        """J-3: a code span is one backtick each side on one line (in one cell for a row)."""
        self.pairs([("``x``\n", 1, "`x`\n"), ("# A ``b``\n", 1, "# A `b`\n")], "two or more backticks in a row")
        self.pairs([("`x\n", 1, "`x` y\n")], "an odd number of backticks: close each code span on its line")
        self.pairs([("| `a | b` |\n|---|---|\n", 1, "| `a` | `b` |\n|---|---|\n")], "an odd number of backticks: close each code span in its cell")

    def test_tag_comment_or_autolink(self):
        """J-3 (U-1): `<` before a letter, `/`, `!` or `?` outside a code span; a comparison or a code span is fine."""
        bad = ["wh<wbr>enever\n", "a <!-- c -->\n", "<http://example.invalid>\n", "a </b>\n", "a <?x\n", "| <b> |\n|---|\n"]
        cases = [(b, 1, "a < b and `<b>`\n") for b in bad]
        self.pairs(cases, "'<' before a letter, '/', '!' or '?' reads as a tag")

    def test_character_reference(self):
        """J-3 (U-1): `&#101;`, `&shy;`, `&amp;` outside a code span; a bare `&` or one in a code span is fine."""
        cases = [(b, 1, "a & b and `&amp;`\n") for b in ("unl&#101;ss\n", "wh&shy;ile\n", "a &amp; b\n", "> &#x41;\n")]
        self.pairs(cases, "character reference")

    def test_backslash(self):
        """J-3: a backslash outside a code span (it escapes markup); in a code span it is literal, in a row `\\|` is a pipe."""
        cases = [("a\\b\n", 1, "`a\\b`\n"), ("| a\\b |\n|---|\n", 1, "| a\\|b |\n|---|\n"), ("| a\\\\| b |\n|---|\n", 1, "| `a\\` |\n|---|\n")]
        self.pairs(cases, "backslash outside a code span")

    def test_link_or_image(self):
        """J-3: `](` and `][` make a link or an image; brackets alone are text."""
        cases = [(b, 1, "see [US-1] and (x)\n") for b in ("see [a](b)\n", "see [a][b]\n", "![a](b)\n")]
        self.pairs(cases, "a link or an image")

    def test_strikethrough(self):
        """J-3, M-5: `~~` strikes text through, and so may one tilde (GitHub strikes text between single tildes): any tilde
        outside a code span is refused, `~5` and `| ~a |` too (they passed before M-5); in a code span a tilde is fine."""
        self.pairs([("~~TBD~~\n", 1, "`~5` and `~~`\n"), ("| ~~a~~ |\n|---|\n", 1, "| `~a` |\n|---|\n"),
                    ("~5 and more\n", 1, "`~5` and more\n"), ("| ~a |\n|---|\n", 1, "| `~a` |\n|---|\n")],
                   "a tilde outside a code span: a renderer may strike the text; write the word or use a code span")


class Helpers(unittest.TestCase):
    def test_spans_pair_per_line_and_per_cell(self):
        """spans (K-14): code spans paired as J-3 pairs them; in a row per cell, so a backtick does not pair with one in the
        next cell; a fence or code line has none."""
        self.assertEqual(M.spans(M.Line(1, "text", "a `b` c `d e`")), ["b", "d e"])
        self.assertEqual(M.spans(M.Line(1, "row", "| `a | b` | `c` |", "data")), ["c"])
        self.assertEqual(M.spans(M.Line(1, "row", "| `a` | b | `c\\|d` |", "data")), ["a", "c\\|d"])
        self.assertEqual(M.spans(M.Line(1, "code", "`a`")), [])

    def test_content_drops_spaces_quote_and_one_marker(self):
        """content (K-14): leading spaces, the quote mark and ONE list marker of any kind go; a second block start stays."""
        self.assertEqual(M.content("  1) > x"), "> x")
        self.assertEqual(M.content("> - x"), "x")
        self.assertEqual(M.content("-   x"), "x")
        self.assertEqual(M.content("- - x"), "- x")
        self.assertEqual(M.content("**Story:** US-1"), "**Story:** US-1")

    def test_strange_is_the_closed_alphabet(self):
        """strange (K-12, K-14, M-7): printable ASCII but `~`, and the closed list, are not strange; `~`, a no-break space, a
        Cyrillic letter, a fullwidth parenthesis, and since M-7 the middle dot and `›`, are."""
        listed = "—…•×→←↑↓≥≤≠≈±°§⚠✓✗✔✖▪●"
        self.assertIsNone(M.strange("".join(map(chr, range(0x20, 0x7E))) + listed))
        for c in "~\u00a0\u0435\uff08·›":
            self.assertEqual(M.strange("ab" + c + "~"), c, hex(ord(c)))

    def test_cells(self):
        """cells: trimmed, outer pipes dropped, `\\|` read as a pipe."""
        self.assertEqual(M.cells("| a | b \\| c |  "), ["a", "b | c"])
        self.assertEqual(M.cells("| a | b"), ["a", "b"])

    def test_clean_strips_markup_and_edge_underscores(self):
        """clean (U-12): backticks, `*`, and underscores at a word edge go; an underscore inside a word stays."""
        self.assertEqual(M.clean("_Where_ a **widget** has `render_needle`"), "Where a widget has render_needle")

    def test_placeholder_lists(self):
        """placeholder: the lint's closed list; the record's `Not run` list (J-5) answers `none` and `n/a` as real answers."""
        for v in ("TBD", "_none_", "n/a", "to be decided", "Fill in later"):
            self.assertEqual(M.placeholder(v), "is a placeholder", v)
        self.assertEqual(M.placeholder(" -- "), "is empty")
        self.assertIsNone(M.placeholder("nothing was skipped"))
        for v in ("None", "n/a", "none of the panels"):
            self.assertIsNone(M.placeholder(v, record=True), v)
        for v in ("TBD", "pending", "To be decided after the demo."):
            self.assertEqual(M.placeholder(v, record=True), "is a placeholder", v)


if __name__ == "__main__":
    unittest.main()
