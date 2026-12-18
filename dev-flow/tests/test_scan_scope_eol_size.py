"""Mixed line ends (R-H060-007) and the size cap (R-H060-008) of scan_check.py, through the command in a throwaway repository.
The big files are built here, are never committed and live in the test's temporary folder."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_scope_base as sb  # noqa: E402
from scan_scope_base import CAP, EOL_TEXT, HOME_TEXT, SIZE_TEXT, dense_text, finding, home, sparse  # noqa: E402


def eol_find(path):
    return finding(path, 0, "EOL", EOL_TEXT)


class LineEnds(sb.ScopeRepo):
    """R-H060-007: both CRLF and bare LF in one file."""

    def test_r007_1_all_crlf_is_no_finding(self):
        """R-H060-007/1: a file whose line ends are all CRLF is no finding."""
        self.write("crlf.md", b"a\r\nb\r\nc\r\n")
        self.expect(self.result())

    def test_r007_2_crlf_lf_is_not_a_bare_lf(self):
        """R-H060-007/2: the LF of a CRLF is no bare LF; a bare CR and an unended last line are none either; a real bare LF is."""
        self.write("a.md", b"one\r\ntwo\r\nthree")
        self.write("b.md", b"a\rb\nc\r")
        self.write("c.md", b"one\r\ntwo\nthree")
        self.expect(self.result(), eol_find("c.md"))

    def test_r007_3_binary_suffix_has_no_eol_judgement(self):
        """R-H060-007/3: a file with a binary suffix and both line ends is judged by HOME and DENY alone."""
        self.write("data.bin", b"a\r\nb\n")
        self.write("logo.png", b"a\r\nb\n")
        self.expect(self.result())

    def test_r007_4_changed_file_without_added_line(self):
        """R-H060-007/4: a changed tracked file with both line ends and only a deleted line is not judged for line ends."""
        self.rebuild({"m.md": b"a\r\nb\nc\nd\r\n"})
        self.write("m.md", b"a\r\nb\nd\r\n")
        self.expect(self.result())

    def test_r007_5_untracked_mixed_file(self):
        """R-H060-007/5: an untracked text file with both line ends is a finding on the whole file."""
        self.write("mixed.md", b"a\r\nb\n")
        self.expect(self.result(), eol_find("mixed.md"))

    def test_r007_6_added_since_base_mixed_file(self):
        """R-H060-007/6: a file added since the base and committed, with both line ends, is a finding."""
        self.write("mixed.md", b"a\nb\r\n")
        self.commit("mixed")
        self.expect(self.result(), eol_find("mixed.md"))

    def test_r007_7_changed_file_with_added_line(self):
        """R-H060-007/7: a tracked file mixed before the batch that gains a line is a finding (declared limit)."""
        self.rebuild({"m.md": b"a\r\nb\nc\n"})
        self.write("m.md", b"a\r\nb\nc\nd\n")
        self.expect(self.result(), eol_find("m.md"))


class SizeCap(sb.ScopeRepo):
    """R-H060-008: a judged file larger than 16777216 bytes is not read."""

    def tail(self):
        return home(tail="/work").encode("utf-8")

    def test_r008_1_above_the_cap_is_not_read(self):
        """R-H060-008/1: 16777217 bytes, a binary suffix or text, a home path at the end: the SIZE line alone, no byte judged."""
        sparse(os.path.join(self.root, "big.bin"), CAP + 1, self.tail())
        dense_text(os.path.join(self.root, "big.txt"), CAP + 1, self.tail())
        self.expect(self.result(), finding("big.bin", 0, "SIZE", SIZE_TEXT), finding("big.txt", 0, "SIZE", SIZE_TEXT))

    def test_r008_2_at_the_cap_is_judged(self):
        """R-H060-008/2: exactly 16777216 bytes is judged, a text file by line and a binary-suffix file whole, and gets no SIZE."""
        sparse(os.path.join(self.root, "at.bin"), CAP, self.tail())
        dense_text(os.path.join(self.root, "at.txt"), CAP, self.tail())
        self.expect(self.result(), finding("at.bin", 0, "HOME", HOME_TEXT), finding("at.txt", 2, "HOME", HOME_TEXT))

    def test_r008_3_one_below_the_cap_is_judged(self):
        """R-H060-008/3: 16777215 bytes is judged and gets no SIZE."""
        dense_text(os.path.join(self.root, "below.txt"), CAP - 1, self.tail())
        self.expect(self.result(), finding("below.txt", 2, "HOME", HOME_TEXT))


if __name__ == "__main__":
    unittest.main()
