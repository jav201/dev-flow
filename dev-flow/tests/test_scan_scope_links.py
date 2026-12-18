"""Symbolic links (R-H060-017) of scan_check.py: a link is judged by its link text as line 1 and never followed. POSIX only."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_scope_base as sb  # noqa: E402
from scan_scope_base import HOME_TEXT, finding, home  # noqa: E402

DENY_WORD = "orchid-gate"


@unittest.skipUnless(os.name == "posix", "POSIX only: symbolic links need no privilege here")
class LinkText(sb.ScopeRepo):
    """R-H060-017: the link text is the judged text."""

    def outside(self, name, text):
        """A file or folder beside the repository (never inside it) whose content holds a home path; -> its name."""
        path = os.path.join(self.tmp, name)
        if name.endswith(".d"):
            os.makedirs(path)
            path = os.path.join(path, "inner.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return name

    def test_r017_1_link_target_is_not_followed(self):
        """R-H060-017/1: a link to a file whose bytes hold a home path is not followed: no finding."""
        self.link("../" + self.outside("target.md", home(tail="/work") + "\n"))
        self.expect(self.result())

    def test_r017_2_link_text_is_judged(self):
        """R-H060-017/2: a link to nothing whose text holds a home path is a HOME finding on line 1."""
        self.link(home(tail="/notes"))
        self.expect(self.result(), finding("ln", 1, "HOME", HOME_TEXT))

    def test_r017_3_link_to_a_folder_is_not_followed(self):
        """R-H060-017/3: a link to a folder holding a file with a home path is not followed: no finding."""
        self.outside("dir.d", home(tail="/work") + "\n")
        self.link("../dir.d")
        self.expect(self.result())

    def test_r017_4_link_to_nothing_with_clean_text(self):
        """R-H060-017/4: a link to nothing whose text is clean is no finding and no read fault."""
        self.link("no-such-target")
        res = self.result()
        self.expect(res)
        self.assertEqual(res.counts["scanned"], 2)

    def test_r017_5_link_text_deny(self):
        """R-H060-017/5: a link text that holds a deny-list pattern is a DENY finding on line 1."""
        self.link("x-" + DENY_WORD + "-y")
        self.expect(self.result("--deny", self.deny(DENY_WORD)), finding("ln", 1, "DENY", "deny-list line 1"))

    def test_r017_6_link_text_control(self):
        """R-H060-017/6: a link text that holds U+202E is a CTRL finding on line 1."""
        self.link("a" + chr(0x202E) + "b")
        self.expect(self.result(), finding("ln", 1, "CTRL", "control character U+202E"))

    def test_r017_7_link_text_bytes(self):
        """R-H060-017/7: a link text with a byte that is not valid UTF-8 is a UTF8 finding on line 1."""
        self.link(b"a" + bytes([0xFF]) + b"b")
        self.expect(self.result(), finding("ln", 1, "UTF8", "bytes that are not valid UTF-8"))

    def test_r017_8_link_text_replacement(self):
        """R-H060-017/8: a link text that holds the replacement character is an FFFD finding on line 1."""
        self.link("a" + chr(0xFFFD) + "b")
        self.expect(self.result(), finding("ln", 1, "FFFD", "replacement character U+FFFD"))


if __name__ == "__main__":
    unittest.main()
