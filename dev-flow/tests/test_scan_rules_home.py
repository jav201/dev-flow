"""R-H060-004, the account home path: the five shapes, the token start, the name and the placeholder list, by home_spans and by the
scan command (line, binary file, path name, changed tracked file)."""
import os
import unittest

from scan_rules_base import BS, NAME, PLACEHOLDERS, RulesRepo, counts, drive, home, rules

LINE = "HOME: account home path"
SHAPES = ("posix", "mac", "drive", "wsl", "gitbash")


def spans_of(text):
    return rules().home_spans(text)


def whole(text, shape):
    """The span of the one occurrence of shape in text."""
    start = text.index(shape)
    return [(start, start + len(shape))]


class ShapeSpans(unittest.TestCase):
    def test_posix_shape_gives_its_span(self):
        """R-H060-004/12 (T-7, T-11): `/home/<name>` is a span inside a command and inside a file URL."""
        for text in (f"cd {home('posix')}/src", f"file://{home('posix')}/a"):
            with self.subTest(text=text):
                self.assertEqual(spans_of(text), whole(text, home("posix")))

    def test_mac_shape_gives_its_span(self):
        """R-H060-004/1: `/Users/<name>` is a span, and the lower-case `/users/<name>` is no shape (case as written)."""
        text = f"open {home('mac')}/x"
        self.assertEqual(spans_of(text), whole(text, home("mac")))
        self.assertEqual(spans_of("/" + "users/" + NAME), [])
        self.assertEqual(spans_of("/" + "HOME/" + NAME), [])

    def test_drive_shape_with_each_separator_and_letter_case(self):
        """R-H060-004/2, 13 (T-12, T-13): one slash, one backslash and two backslashes, `Users` in any case, a drive letter in either case."""
        for sep in ("/", BS, BS * 2):
            for users in ("Users", "users", "USERS"):
                for letter in ("C", "d"):
                    text = "x " + drive(sep, NAME, letter, users) + sep + "x"
                    with self.subTest(sep=sep, users=users, letter=letter):
                        self.assertEqual(spans_of(text), whole(text, drive(sep, NAME, letter, users)))

    def test_wsl_shape(self):
        """R-H060-004/10 (T-143, T-144, T-145, T-146, T-147): the Windows home seen from WSL, `Users` in any case."""
        text = home("wsl", tail="/x")
        self.assertEqual(spans_of(text), whole(text, home("wsl")))
        text = "cp " + "/mnt/d/users/" + NAME
        self.assertEqual(spans_of(text), whole(text, "/mnt/d/users/" + NAME))
        for text in ("x" + home("wsl"), f"/mnt/cd/Users/{NAME}", "/mnt/c/Users/Public/x"):
            with self.subTest(text=text):
                self.assertEqual(spans_of(text), [])

    def test_gitbash_shape(self):
        """R-H060-004/7 (T-161, T-162, T-163, T-164, T-165): the Windows home seen from Git Bash, one span for the WSL text."""
        text = home("gitbash", tail="/x")
        self.assertEqual(spans_of(text), whole(text, home("gitbash")))
        text = "cd /d/users/" + NAME
        self.assertEqual(spans_of(text), whole(text, "/d/users/" + NAME))
        for text in ("x" + home("gitbash"), f"/cd/Users/{NAME}"):
            with self.subTest(text=text):
                self.assertEqual(spans_of(text), [])
        wsl = home("wsl")
        self.assertEqual(spans_of(wsl), [(0, len(wsl))])

    def test_other_roots_are_no_shape(self):
        """R-H060-004/12 (T-168 and the declared limit): a service folder, `/root` and `/var/home/<name>` give no span."""
        for text in ("log /srv/svc-a/x", "/root/x", "/var" + home("posix")):
            with self.subTest(text=text):
                self.assertEqual(spans_of(text), [])


class TokenStartAndName(unittest.TestCase):
    def test_shape_after_a_name_character_is_no_span(self):
        """R-H060-004/3 (T-9, T-10): a letter, a digit, an underscore, a dot or a hyphen before the shape, in every shape."""
        shapes = [home(s) for s in SHAPES if s != "drive"] + [drive("/", users="users"), drive(BS), drive(BS * 2)]
        for before in ("x", "7", "_", ".", "-"):
            for shape in shapes:
                with self.subTest(before=before, shape=shape):
                    self.assertEqual(spans_of(before + shape), [])

    def test_shape_after_a_separator_is_a_span(self):
        """R-H060-004/3: the same shapes after a space, a quote, an equals sign, a bracket or the text start are spans."""
        for before in ("", " ", "'", '"', "=", "("):
            for shape in (home("posix"), home("mac"), drive("/", users="users")):
                with self.subTest(before=before, shape=shape):
                    self.assertEqual(spans_of(before + shape), [(len(before), len(before + shape))])

    def test_name_ends_on_a_letter_digit_or_underscore(self):
        """R-H060-004/14 (T-17): the final dot or hyphen of a sentence is no part of the name; inner dots, hyphens and a final underscore are."""
        text = f"see {home('posix')}."
        self.assertEqual(spans_of(text), whole(text, home("posix")))
        text = f"see {home('posix')}-"
        self.assertEqual(spans_of(text), whole(text, home("posix")))
        for name in (NAME + ".v-2", NAME + "_", "9" + NAME):
            with self.subTest(name=name):
                text = f"a {home('posix', name)} b"
                self.assertEqual(spans_of(text), whole(text, home("posix", name)))

    def test_name_starting_with_no_letter_or_digit_is_no_span(self):
        """R-H060-004/6 (T-15): an underscore, a hyphen or a dot first gives no span, a digit first does."""
        for first in ("_", "-", "."):
            for shape in ("posix", "mac", "drive", "wsl", "gitbash"):
                with self.subTest(first=first, shape=shape):
                    self.assertEqual(spans_of(home(shape, first + NAME)), [])
        self.assertEqual(spans_of(home("posix", "9")), [(0, len(home("posix", "9")))])


class PlaceholderNames(unittest.TestCase):
    def test_each_placeholder_is_no_span_in_each_shape(self):
        """R-H060-004/4 (T-8, T-16): the closed list of fifteen names gives no span in any of the five shapes."""
        for name in PLACEHOLDERS:
            for shape in SHAPES:
                with self.subTest(name=name, shape=shape):
                    self.assertEqual(spans_of(home(shape, name, "/x")), [])

    def test_placeholder_is_compared_with_letter_case(self):
        """R-H060-004/5 (T-16): `RUNNER`, `User`, `Public`, `DEFAULT` and `Ec2-User` are placeholders as well."""
        for name in ("RUNNER", "User", "Public", "DEFAULT", "Ec2-User", "UBUNTU", "Vagrant"):
            with self.subTest(name=name):
                self.assertEqual(spans_of(home("posix", name, "/x")), [])

    def test_cloud_account_names_are_placeholders(self):
        """R-H060-004/11 (T-166, T-167): `ubuntu`, `ec2-user`, `vagrant` and `linuxbrew` in the posix and mac shapes."""
        for text in ("/home/ubuntu/x and /home/ec2-user/x", "/Users/vagrant and /home/linuxbrew/.linuxbrew"):
            with self.subTest(text=text):
                self.assertEqual(spans_of(text), [])

    def test_a_name_only_starting_with_a_placeholder_is_a_span(self):
        """R-H060-004/4: the list is exact words: `username2`, `users` and `user-x` are names."""
        for name in ("username2", "users", "user-x", "me.you"):
            with self.subTest(name=name):
                self.assertEqual(spans_of(home("posix", name)), [(0, len(home("posix", name)))])


class LineAndFileFindings(unittest.TestCase):
    def test_line_finding_of_a_home_path(self):
        """R-H060-004/12 (T-36, T-37): the HOME finding comes first, and an invalid byte before it gives UTF8 and no FFFD."""
        raw = ("cd " + home("posix")).encode("utf-8")
        self.assertEqual(rules().line_findings(raw), [("HOME", "account home path")])
        raw = b"\xff " + home("posix").encode("utf-8")
        self.assertEqual(rules().line_findings(raw), [("HOME", "account home path"), ("UTF8", "bytes that are not valid UTF-8")])

    def test_path_name_is_not_judged_by_home(self):
        """R-H060-004/8 (T-186): a path name that holds a home shape gives no finding."""
        path = "snap/" + drive("/") + "/x.md"
        self.assertEqual(rules().file_findings(path, "file", b"ok\n", None, []), [])

    def test_binary_file_is_judged_whole_by_home(self):
        """R-H060-004/9 (T-57): a `.png` holding a home shape gives one HOME finding on line 0 and no UTF8 one."""
        data = b"\x89PNG\x00" + home("mac", tail="/a").encode("utf-8") + b"\xff"
        self.assertEqual(rules().file_findings("img.png", "file", data, None, []), [(0, "HOME", "account home path")])


class HomeThroughTheCommand(RulesRepo):
    def test_each_shape_is_a_finding_with_its_line(self):
        """R-H060-004/1, 2, 7, 10, 12, 13: the command prints the HOME line of each shape, no name and no path in any line."""
        shapes = [home(s) for s in SHAPES] + [drive(BS), drive(BS * 2)]
        for shape in shapes:
            with self.subTest(shape=shape):
                self.write("notes.md", "intro\ncd " + shape + "/x\n")
                code, found, lines = self.finds_of()
                self.assertEqual((code, found), (1, [f"SCAN  notes.md:2: {LINE}"]))
                self.assertEqual(counts(lines)["gaps"], 1)
                self.assertNotIn(NAME, self.everything(lines))

    def test_placeholders_and_token_starts_are_clean(self):
        """R-H060-004/3, 4, 5, 6, 11: a file of placeholder names, preceded shapes and odd names passes with no finding."""
        rows = [home("posix", n, "/x") for n in PLACEHOLDERS + ("RUNNER", "Public")]
        rows += ["x" + home("posix"), "." + home("mac"), "-" + drive("/", users="users"), home("posix", "_" + NAME)]
        self.write("notes.md", "\n".join(rows) + "\n")
        code, found, _ = self.finds_of()
        self.assertEqual((code, found), (0, []))

    def test_only_the_real_name_is_flagged_among_placeholders(self):
        """R-H060-004/4: a placeholder line before and after the real one leaves exactly one finding, on the right line."""
        rows = [home("posix", "user", "/x"), home("posix", NAME, "/x"), home("posix", "Shared", "/x")]
        self.write("notes.md", "\n".join(rows) + "\n")
        code, found, _ = self.finds_of()
        self.assertEqual((code, found), (1, [f"SCAN  notes.md:2: {LINE}"]))

    @unittest.skipIf(os.name == "nt", "Windows refuses a colon in a file name")
    def test_path_name_with_a_home_shape_is_not_a_finding(self):
        """R-H060-004/8 (T-186): an untracked file whose path holds a home shape and whose lines are clean passes."""
        self.write("snap/" + drive("/") + "/x.md", "ok\n")
        code, found, _ = self.finds_of()
        self.assertEqual((code, found), (0, []))

    def test_binary_file_gives_a_finding_with_no_line_number(self):
        """R-H060-004/9: the home shape inside a `.png` is one `SCAN  <path>: HOME` line, whatever its other bytes."""
        self.write("img.png", b"\x89PNG\x00" + home("mac", tail="/a").encode("utf-8") + b"\xff" + home("posix").encode("utf-8"))
        code, found, _ = self.finds_of()
        self.assertEqual((code, found), (1, [f"SCAN  img.png: {LINE}"]))

    def test_changed_tracked_file_is_judged_on_its_added_line(self):
        """R-H060-004/12: a line added to a tracked file since the base is a finding at its line in the work-tree file."""
        self.write("README.md", "seed\n" + "cd " + home("posix") + "\n")
        self.commit("edit")
        code, found, _ = self.finds_of()
        self.assertEqual((code, found), (1, [f"SCAN  README.md:2: {LINE}"]))


if __name__ == "__main__":
    unittest.main()
