"""R-H060-048: a character the record reader refuses, other than the CR of a CRLF end, is one fault line at its line number and the
file is not judged; a tab, a no-break space and CRLF line ends are not faults."""
import unittest

import kept_check_base as kb
from handback_base import HandbackRepo, PREFIX, path_of

ITEM = kb.VALID_NOT_RUN


def lines_with(line_no, text):
    """A hand-back of five lines whose line line_no (1-based, 1 to 4) is text, the rest plain, the fifth a carried Not run line."""
    rows = ["# Hand-back, tester", "Two tests pass.", "Nothing else to say.", "Still plain.", f"Not run: {ITEM}"]
    rows[line_no - 1] = text
    return "\n".join(rows) + "\n"


class RefusedCharacters(HandbackRepo):
    """R-H060-048/1, /2, /3, /6 to /10: each character the reader refuses is named at its line, and the file is not counted."""

    def flagged(self, line_no, char):
        """Commit a hand-back with char inside line line_no; the one line names it as U+<hex>, and the file is not judged."""
        self.ready()
        self.put("tester", lines_with(line_no, "word" + char + "word" if line_no != 1 else char + "start"))
        self.snap("tester")
        code, gaps = self.judge()
        want = f"{PREFIX}{path_of('tester')}:{line_no}: character U+{ord(char):04X} (invisible or combining): remove it"
        self.assertEqual((code, gaps), (1, [want]), self.lines)
        self.assertIn('"handbacks": 1', "".join(x for x in self.lines if x.startswith("COUNTS")))

    def test_a_bare_cr_inside_a_line(self):
        """R-H060-048/1: a CR between two words of line 2 gives U+000D at line 2 (T-495)."""
        self.flagged(2, "\r")

    def test_a_bidirectional_override(self):
        """R-H060-048/2: U+202E in line 1 gives U+202E at line 1 (T-496)."""
        self.flagged(1, "\u202e")

    def test_the_escape_character(self):
        """R-H060-048/3: U+001B in line 3 gives U+001B at line 3 (T-494)."""
        self.flagged(3, "\x1b")

    def test_a_zero_width_space(self):
        """R-H060-048/6: U+200B in line 2 gives U+200B at line 2 (T-609)."""
        self.flagged(2, "\u200b")

    def test_a_soft_hyphen(self):
        """R-H060-048/7: U+00AD in line 2 gives U+00AD at line 2 (T-610)."""
        self.flagged(2, "\u00ad")

    def test_a_line_separator(self):
        """R-H060-048/8: U+2028 in line 3 gives U+2028 at line 3 (T-612)."""
        self.flagged(3, "\u2028")

    def test_a_byte_order_mark_at_the_start_of_a_line(self):
        """R-H060-048/9: U+FEFF at the start of line 1 gives U+FEFF at line 1 (T-613)."""
        self.flagged(1, "\ufeff")

    def test_a_combining_accent(self):
        """R-H060-048/10: U+0301 in line 2 gives U+0301 at line 2 (T-611)."""
        self.flagged(2, "\u0301")


class AllowedCharacters(HandbackRepo):
    """R-H060-048/4, /5: a tab and the CR of a CRLF end are no fault, and a no-break space is none."""

    def passes(self, text):
        self.ready()
        self.put("tester", text)
        self.snap("tester")
        self.assertEqual(self.judge()[0:2], (0, []), self.lines)

    def test_a_tab_inside_a_line_is_not_flagged(self):
        """R-H060-048/4: a tab and a no-break space inside lines give no gap and exit 0 (T-497, T-614)."""
        self.passes(lines_with(2, "a\ttab and a\u00a0no-break space"))

    def test_crlf_line_ends_are_not_flagged(self):
        """R-H060-048/5: every line ending in CR LF gives no gap and the Not run line is carried (T-497)."""
        self.passes(lines_with(2, "plain").replace("\n", "\r\n"))


if __name__ == "__main__":
    unittest.main()
