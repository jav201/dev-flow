"""R-H060-012, the hostile deny list: each fault of parse_deny, and the scan command that prints the one `SCAN  deny list:` line, judges no
file and never prints a pattern or the path of the list."""
import os
import unittest

from scan_rules_base import BATCH, NAME, RulesRepo, counts, home, rules

LIMIT = 65536
E_ACUTE = chr(0xE9)


def patterns_of(n):
    return [f"p{i:03d}" for i in range(1, n + 1)]


def exact_size_list():
    """500 valid patterns whose bytes, line ends included, come to exactly 65536."""
    rows = patterns_of(500)
    rows[-1] += "x" * (LIMIT - len(("\n".join(rows) + "\n").encode("utf-8")))
    data = ("\n".join(rows) + "\n").encode("utf-8")
    assert len(data) == LIMIT
    return data


class ParseDenyFaults(unittest.TestCase):
    def fault(self, data):
        got, fault = rules().parse_deny(data)
        self.assertEqual(got, [] if fault else got)
        return fault

    def test_short_pattern(self):
        """R-H060-012/5 (T-40): a pattern of 2 characters is refused with its line; 3 characters pass, and characters are not bytes."""
        self.assertEqual(self.fault(b"ok-one\nab\n"), "line 2: pattern shorter than 3 characters")
        self.assertEqual(self.fault(b"  ab  \n"), "line 1: pattern shorter than 3 characters")
        self.assertEqual(self.fault((E_ACUTE * 2 + "\n").encode("utf-8")), "line 1: pattern shorter than 3 characters")
        self.assertIsNone(self.fault(b"abc\n"))
        self.assertIsNone(self.fault((E_ACUTE * 3 + "\n").encode("utf-8")))

    def test_control_character(self):
        """R-H060-012/6 (T-41): a tab, U+0001, DEL and U+0085 inside a pattern are refused with their line."""
        for cp in (0x9, 0x1, 0x7F, 0x85):
            with self.subTest(cp=cp):
                data = ("good-one\norchid" + chr(cp) + "gate\n").encode("utf-8")
                self.assertEqual(self.fault(data), "line 2: pattern with a control character")

    def test_not_valid_utf8(self):
        """R-H060-012/3 (T-42): a byte that is no UTF-8 is refused, never replaced."""
        self.assertEqual(self.fault(b"\xff\xfe"), "is not valid UTF-8")
        self.assertEqual(self.fault(b"orchid-gate\nbad \xc3\n"), "is not valid UTF-8")

    def test_count_edges(self):
        """R-H060-012/4 (T-43): 500 patterns pass, 501 are refused."""
        self.assertEqual(self.fault(("\n".join(patterns_of(501)) + "\n").encode("utf-8")), "holds more than 500 patterns")
        got, fault = rules().parse_deny(("\n".join(patterns_of(500)) + "\n").encode("utf-8"))
        self.assertEqual((len(got), fault), (500, None))

    def test_size_edges(self):
        """R-H060-012/2 (T-44, T-45): 65536 bytes with 500 valid patterns pass, 65537 bytes are refused."""
        got, fault = rules().parse_deny(exact_size_list())
        self.assertEqual((len(got), fault), (500, None))
        self.assertEqual(self.fault(exact_size_list() + b"x"), "is larger than 65536 bytes")

    def test_order_of_the_checks(self):
        """R-H060-012/2, 3, 4, 5: size comes before the encoding, the encoding before the lines, a short line before a control
        character, and the lines before the count."""
        self.assertEqual(self.fault(b"\xff" * (LIMIT + 1)), "is larger than 65536 bytes")
        self.assertEqual(self.fault(b"a\t\n"), "line 1: pattern shorter than 3 characters")
        rows = patterns_of(501) + ["ab"]
        self.assertEqual(self.fault(("\n".join(rows) + "\n").encode("utf-8")), "line 502: pattern shorter than 3 characters")


class HostileThroughTheCommand(RulesRepo):
    def setUp(self):
        super().setUp()
        self.write("notes.md", "see " + home("posix") + "\n")

    def refuse(self, reason, *extra):
        """Run the scan with --deny; the output is the one line, the counts and the summary, and nothing was judged."""
        code, lines, _ = self.scan(*extra)
        self.assertEqual(code, 1)
        self.assertEqual(lines[0], f"SCAN  deny list: {reason}")
        self.assertEqual(sum(x.startswith("SCAN") for x in lines), 1)
        self.assertEqual((counts(lines)["scanned"], counts(lines)["gaps"]), (0, 1))
        self.assertTrue(lines[-1].endswith("FAIL"), lines[-1])
        return lines

    def named(self, data):
        path = os.path.join(self.tmp, "list.txt")
        with open(path, "wb") as f:
            f.write(data)
        return path

    def test_each_fault_prints_its_one_line(self):
        """R-H060-012/2, 3, 4, 5, 6, 8, 9: size, encoding, count, short pattern and control character each end the run with the one
        line and judge no file (the file with a home path is not reported)."""
        rows = {"is larger than 65536 bytes": b"x" * (LIMIT + 1), "is not valid UTF-8": b"\xff\xfe\n",
                "holds more than 500 patterns": "\n".join(patterns_of(501)).encode("utf-8"),
                "line 2: pattern shorter than 3 characters": b"zq-ok\nzq\n",
                "line 1: pattern with a control character": ("zq" + chr(9) + "ok\n").encode("utf-8")}
        for reason, data in rows.items():
            with self.subTest(reason=reason):
                lines = self.refuse(reason, "--deny", self.named(data))
                text = self.everything(lines)
                self.assertNotIn("zq", text)
                self.assertNotIn(os.path.join(self.tmp, "list.txt"), text)
                self.assertNotIn(NAME, text)

    def test_edges_that_pass(self):
        """R-H060-012/2, 4: a list of 500 patterns, and one of exactly 65536 bytes, are read; the home path is then a finding."""
        for data in ("\n".join(patterns_of(500)).encode("utf-8"), exact_size_list()):
            code, lines, _ = self.scan("--deny", self.named(data))
            self.assertEqual((code, counts(lines)["patterns"], counts(lines)["scanned"] > 0), (1, 500, True))
            self.assertIn("SCAN  notes.md:1: HOME: account home path", lines)

    def test_folder_named_by_deny_is_not_a_regular_file(self):
        """R-H060-012/1: a folder is refused with `is not a regular file`."""
        self.refuse("is not a regular file", "--deny", self.tmp)

    @unittest.skipIf(os.name == "nt", "named pipes and device links are POSIX only")
    def test_pipe_and_device_link_are_never_opened(self):
        """R-H060-012/1: a named pipe and a link to /dev/zero are refused; a reader that opens the pipe would block, so the run is bounded."""
        pipe = os.path.join(self.tmp, "pipe")
        os.mkfifo(pipe)
        link = os.path.join(self.tmp, "zero")
        os.symlink("/dev/zero", link)
        for path in (pipe, link):
            with self.subTest(path=os.path.basename(path)):
                code, lines, _ = self.scan_timed("--batch", BATCH, "--deny", path)
                self.assertEqual((code, lines[0]), (1, "SCAN  deny list: is not a regular file"))

    def test_missing_named_file_is_cannot_be_read(self):
        """R-H060-012/7: `--deny` naming a file that does not exist fails and judges no file (it is not zero patterns)."""
        self.refuse("cannot be read", "--deny", os.path.join(self.tmp, "absent.txt"))

    @unittest.skipIf(os.name == "nt", "symbolic links are POSIX only here")
    def test_dangling_link_at_the_default_place_is_cannot_be_read(self):
        """R-H060-012/10 (T-216): a link at the default place whose target is missing fails; with no entry at all there is no fault."""
        place = os.path.join(self.root, ".git", "info", "dev-flow-deny")
        os.makedirs(os.path.dirname(place), exist_ok=True)
        os.symlink(os.path.join(self.tmp, "nowhere"), place)
        self.refuse("cannot be read")
        os.unlink(place)
        code, lines, _ = self.scan()
        self.assertEqual((code, counts(lines)["patterns"]), (1, 0))

    def test_default_place_is_judged_like_a_named_file(self):
        """R-H060-012/11: a list at the default place that holds a short pattern gives the same line, and names no path."""
        place = os.path.join(self.root, ".git", "info", "dev-flow-deny")
        os.makedirs(os.path.dirname(place), exist_ok=True)
        with open(place, "wb") as f:
            f.write(b"zq-ok\nzq\n")
        lines = self.refuse("line 2: pattern shorter than 3 characters")
        self.assertNotIn(place, self.everything(lines))


if __name__ == "__main__":
    unittest.main()
