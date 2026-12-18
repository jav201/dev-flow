"""R-H060-006 (bytes that are not valid UTF-8, U+FFFD and the control set on an added line) and R-H060-009 (a file with a binary suffix
is judged by HOME and DENY alone), by line_findings, is_binary, file_findings and the scan command."""
import unittest

from scan_rules_base import NAME, RulesRepo, code_point_line, counts, home, rules

BAD = ("UTF8", "bytes that are not valid UTF-8")
FFFD = ("FFFD", "replacement character U+FFFD")
CTRL_POINTS = [0x0, 0x8] + list(range(0x202A, 0x202F)) + list(range(0x2066, 0x206A))
NOT_CTRL = [0x9, 0xB, 0x7F, 0x85, 0x2029, 0x202F, 0x2065, 0x206A, 0x200B]
BINARY_SUFFIXES = (".png .jpg .jpeg .gif .webp .bmp .ico .pdf .zip .gz .tgz .bz2 .xz .7z .tar .jar .whl .woff .woff2 .ttf .otf .eot "
                   ".mp3 .mp4 .wav .ogg .webm .mov .pyc .so .dll .dylib .exe .bin .db .sqlite .sqlite3 .pkl .npy .npz .parquet .glb "
                   ".stl .xlsx .docx .pptx").split()


def line_of(cp):
    return b"x" + chr(cp).encode("utf-8") + b"y"


class LineFindingsOfBytes(unittest.TestCase):
    def test_clean_lines_give_nothing(self):
        """R-H060-006/7 (T-27, T-34): a trailing carriage return, a tab and a multibyte letter are no finding."""
        for raw in (b"plain text\r", b"col\tone", "caf\u00e9".encode("utf-8"), b""):
            with self.subTest(raw=raw):
                self.assertEqual(rules().line_findings(raw), [])

    def test_invalid_bytes_give_utf8(self):
        """R-H060-006/1 (T-28): bytes that no UTF-8 decode accepts are one UTF8 finding."""
        for raw in (b"a\xff\xfeb", b"\xc3", b"x\x80y", b"\xed\xa0\x80"):
            with self.subTest(raw=raw):
                self.assertEqual(rules().line_findings(raw), [BAD])

    def test_encoded_replacement_character_gives_fffd(self):
        """R-H060-006/2, 3 (T-29): the three bytes of U+FFFD are FFFD and not UTF8; an invalid byte is UTF8 and not FFFD."""
        self.assertEqual(rules().line_findings(b"a\xef\xbf\xbdb"), [FFFD])
        self.assertEqual(rules().line_findings(b"a\xffb"), [BAD])
        self.assertEqual(rules().line_findings(b"\xff\xef\xbf\xbd\x00"), [BAD, FFFD, ("CTRL", code_point_line(0))])

    def test_each_control_character_of_the_set_is_flagged(self):
        """R-H060-006/4, 5, 6 (T-30 to T-33): U+0000, U+0008, U+202A to U+202E and U+2066 to U+2069, each with its four hex digits."""
        for cp in CTRL_POINTS:
            with self.subTest(cp=cp):
                self.assertEqual(rules().line_findings(line_of(cp)), [("CTRL", code_point_line(cp))])

    def test_characters_next_to_the_set_are_not_flagged(self):
        """R-H060-006/6, 7 (T-34): a tab, a vertical tab, DEL, U+0085, U+2029, U+202F, U+2065, U+206A and U+200B are no CTRL finding."""
        for cp in NOT_CTRL:
            with self.subTest(cp=cp):
                self.assertEqual(rules().line_findings(line_of(cp)), [])

    def test_first_control_character_is_the_one_named(self):
        """R-H060-006/5, 6: a line with U+0008 before U+202E names U+0008 once."""
        raw = b"a" + chr(0x8).encode() + chr(0x202E).encode("utf-8")
        self.assertEqual(rules().line_findings(raw), [("CTRL", code_point_line(8))])

    def test_a_file_judges_each_added_line_only(self):
        """R-H060-006/8 (T-54, T-55): a bad line that is not an added line gives no finding, and every line is judged for an added file."""
        data = b"x\ny\xffz\n"
        self.assertEqual(rules().file_findings("a.md", "file", data, [1], []), [])
        self.assertEqual(rules().file_findings("a.md", "file", data, None, []), [(2,) + BAD])


class BytesThroughTheCommand(RulesRepo):
    def lines_for(self, data):
        self.write("t.txt", data)
        code, found, lines = self.finds_of()
        return code, found, lines

    def test_invalid_utf8_line(self):
        """R-H060-006/1, 3, 8: the UTF8 line names its line number, and no FFFD line goes with it."""
        code, found, lines = self.lines_for(b"ok\nbad \xff byte\nok\n")
        self.assertEqual((code, found), (1, ["SCAN  t.txt:2: UTF8: bytes that are not valid UTF-8"]))
        self.assertEqual(counts(lines)["gaps"], 1)

    def test_encoded_replacement_character_line(self):
        """R-H060-006/2: the encoded U+FFFD gives an FFFD line at its line."""
        code, found, _ = self.lines_for(b"ok\nok\nlost \xef\xbf\xbd text\n")
        self.assertEqual((code, found), (1, ["SCAN  t.txt:3: FFFD: replacement character U+FFFD"]))

    def test_each_control_character_through_the_command(self):
        """R-H060-006/4, 5, 6: every character of the set is a CTRL line with its hex, and two findings of one line print once."""
        for cp in CTRL_POINTS:
            with self.subTest(cp=cp):
                code, found, _ = self.lines_for(b"ok\n" + line_of(cp) + b"\n")
                self.assertEqual((code, found), (1, [f"SCAN  t.txt:2: CTRL: {code_point_line(cp)}"]))

    def test_tab_and_carriage_return_are_clean(self):
        """R-H060-006/7: a file with tabs and CRLF line ends only passes."""
        code, found, _ = self.lines_for(b"col\tone\r\ntwo\tthree\r\n")
        self.assertEqual((code, found), (0, []))

    def test_changed_tracked_file_judges_its_added_line(self):
        """R-H060-006/8: a bad line added to a tracked file since the base is a finding at the work-tree line number."""
        self.write("README.md", b"seed\nadded \xff\n")
        self.commit("edit")
        code, found, _ = self.finds_of()
        self.assertEqual((code, found), (1, ["SCAN  README.md:2: UTF8: bytes that are not valid UTF-8"]))

    def test_one_line_with_three_rules_prints_three_lines(self):
        """R-H060-006/9: a line with an invalid byte, a U+FFFD and U+0008 gives the UTF8, FFFD and CTRL lines in that order."""
        code, found, _ = self.lines_for(b"a \xff \xef\xbf\xbd \x08\n")
        self.assertEqual(found, ["SCAN  t.txt:1: UTF8: bytes that are not valid UTF-8", "SCAN  t.txt:1: FFFD: replacement character U+FFFD",
                                 "SCAN  t.txt:1: CTRL: control character U+0008"])


class IsBinary(unittest.TestCase):
    def test_examples(self):
        """R-H060-009/5 (T-46 to T-52, T-182): the suffix decides; a lone leading dot is no suffix and only the last suffix counts."""
        want = {"logo.png": True, "notes.md": False, "LOGO.PNG": True, "Makefile": False, ".png": False, "main.c": False,
                "data.bin": True, "archive.tar.gz": True, "a.png.txt": False}
        for name, binary in want.items():
            with self.subTest(name=name):
                self.assertIs(rules().is_binary(name), binary)

    def test_every_suffix_of_the_closed_list(self):
        """R-H060-009/5: each suffix of the closed list, in lower and upper case, is binary."""
        for suffix in BINARY_SUFFIXES:
            for name in ("f" + suffix, "f" + suffix.upper()):
                with self.subTest(name=name):
                    self.assertIs(rules().is_binary(name), True)

    def test_bytes_play_no_part(self):
        """R-H060-009/1, 2 (T-51, T-60): a NUL in a `.c` file is a CTRL finding, and a `.bin` file has no EOL and no CTRL finding."""
        self.assertEqual(rules().file_findings("main.c", "file", b"int a;\x00\n", None, []), [(1, "CTRL", code_point_line(0))])
        self.assertEqual(rules().file_findings("img.bin", "file", b"\x00\r\n\n", None, []), [])


class BinaryThroughTheCommand(RulesRepo):
    def test_nul_in_a_text_suffix_is_judged_as_text(self):
        """R-H060-009/1: a NUL byte in a `.c` file is a CTRL finding at its line, not a skipped binary."""
        self.write("main.c", b"int a;\x00\n")
        code, found, _ = self.finds_of()
        self.assertEqual((code, found), (1, [f"SCAN  main.c:1: CTRL: {code_point_line(0)}"]))

    def test_suffix_decides_not_the_first_bytes(self):
        """R-H060-009/2: PNG magic bytes in a `.dat` file are judged as text (UTF8 on line 1); a `.png` of plain text with a home path
        gives a HOME line with no line number."""
        self.write("blob.dat", b"\x89PNG\x1a\nrest\n")
        code, found, _ = self.finds_of()
        self.assertEqual((code, found), (1, ["SCAN  blob.dat:1: UTF8: bytes that are not valid UTF-8"]))
        self.write("blob.dat", b"ok\n")
        self.write("img.png", "see " + home("posix") + "\n")
        code, found, _ = self.finds_of()
        self.assertEqual((code, found), (1, ["SCAN  img.png: HOME: account home path"]))

    def test_binary_file_is_not_judged_by_utf8_ctrl_or_eol(self):
        """R-H060-009/3 (T-60): invalid bytes, a NUL, an encoded U+FFFD and mixed line ends in a `.png` give no finding."""
        self.write("img.png", b"\x89PNG\x00\xff\xef\xbf\xbd\x08\r\n\n\xe2\x80\xae")
        code, found, _ = self.finds_of()
        self.assertEqual((code, found), (0, []))

    def test_suffix_is_compared_with_letter_case(self):
        """R-H060-009/4 (T-48): `LOGO.PNG` is binary: its bytes give a line-less HOME finding and no UTF8 one."""
        self.write("LOGO.PNG", b"\xff" + home("mac", NAME).encode("utf-8"))
        code, found, _ = self.finds_of()
        self.assertEqual((code, found), (1, ["SCAN  LOGO.PNG: HOME: account home path"]))

    def test_binary_file_is_judged_by_deny(self):
        """R-H060-009/5: a pattern in the bytes of a `.pdf` is one DENY line with no line number."""
        self.write("doc.pdf", b"%PDF orchid-gate \x00")
        code, found, _ = self.finds_of("--deny", self.deny("orchid-gate"))
        self.assertEqual((code, found), (1, ["SCAN  doc.pdf: DENY: deny-list line 1"]))


if __name__ == "__main__":
    unittest.main()
