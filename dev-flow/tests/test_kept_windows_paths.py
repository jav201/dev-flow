"""R-H060-041 on Windows: kept_io.from_top places a batch folder from a path with a drive or a share (05-corrections F-6).

The first Windows run of the batch failed 612 tests with `<batch> is outside the repository`: the function split the path on
`os.sep` and joined it back from an empty first part, so `C:\\work\\repo` became `\\C:\\work\\repo`, never the top level. These tests
replace the module's `os` with one whose path rules are Windows' (`ntpath`), so they run, and fail on that defect, on any
platform; the link table stands in for the file system, which a Windows path cannot reach here."""
import ntpath
import posixpath
import sys
import types
import unittest
from unittest import mock

import kept_check_base as kb

sys.path.insert(0, kb.SCRIPTS)
import kept_io  # noqa: E402


def fake_os(flavour, cwd, links=()):
    """-> a stand-in for the os module with flavour's path rules (ntpath or posixpath), cwd as the working folder and links
    (absolute paths, in flavour's spelling) as the only symbolic links; realpath is the normalised path, nothing on disk is read."""
    linked = {flavour.normcase(flavour.normpath(l)) for l in links}
    path = types.SimpleNamespace(**{k: getattr(flavour, k) for k in dir(flavour) if not k.startswith("__")})
    path.realpath = lambda p: flavour.normpath(p)
    path.islink = lambda p: flavour.normcase(flavour.normpath(p)) in linked
    return types.SimpleNamespace(path=path, sep=flavour.sep, altsep=flavour.altsep, getcwd=lambda: cwd)


class WindowsPaths(unittest.TestCase):
    TOP = r"C:\work\repo"

    def place(self, path, cwd=TOP, top=TOP, links=()):
        with mock.patch.object(kept_io, "os", fake_os(ntpath, cwd, links)):
            return kept_io.from_top(top, path)

    def test_a_folder_named_from_the_top_level_with_backslashes(self):
        self.assertEqual(self.place(r".dev-flow\h060"), ".dev-flow/h060")

    def test_a_folder_named_with_forward_slashes(self):
        """The skill's own commands write `--batch .dev-flow/<batch>`: `/` separates parts on Windows as well."""
        self.assertEqual(self.place(".dev-flow/h060"), ".dev-flow/h060")

    def test_an_absolute_path_with_the_drive(self):
        self.assertEqual(self.place(r"C:\work\repo\.dev-flow\h060"), ".dev-flow/h060")

    def test_the_top_level_itself(self):
        self.assertEqual(self.place("."), ".")

    def test_dot_dot_from_a_subfolder_with_either_separator(self):
        for path in (r"..\.dev-flow", "../.dev-flow"):
            with self.subTest(path=path):
                self.assertEqual(self.place(path, cwd=r"C:\work\repo\src"), ".dev-flow")

    def test_a_folder_beside_the_repository_is_outside(self):
        self.assertIsNone(self.place(r"..\other"))

    def test_a_folder_on_another_drive_is_outside(self):
        self.assertIsNone(self.place(r"D:\work\repo\.dev-flow"))

    def test_dot_dot_past_the_drive_root_has_nothing_to_pop(self):
        self.assertIsNone(self.place(r"..\..", cwd="C:\\"))

    def test_a_network_share(self):
        top = r"\\server\share\repo"
        self.assertEqual(self.place(r".dev-flow\h060", cwd=top, top=top), ".dev-flow/h060")

    def test_dot_dot_after_a_link_is_still_refused(self):
        """The no-lexical-collapse rule of R-H060-041 holds on Windows: `<link>\\..` is a fault, not a shortcut."""
        with self.assertRaises(kept_io.stage_trace.Gap) as caught:
            self.place(r"lnk\..\.dev-flow", links=[r"C:\work\repo\lnk"])
        self.assertEqual(str(caught.exception), r"lnk\..\.dev-flow follows a symbolic link with ..: name the folder without it")

    def test_forward_slashes_are_parts_for_the_link_and_the_outside_rules(self):
        """Mutant: split on `\\` only. `lnk/../.dev-flow` then reads as one part and the final normpath collapses it, so the link
        rule never sees the `..`; `../other` comes back as `../other` instead of None."""
        with self.assertRaises(kept_io.stage_trace.Gap):
            self.place("lnk/../.dev-flow", links=[r"C:\work\repo\lnk"])
        self.assertIsNone(self.place("../other"))


class PosixPathsThroughTheSameStandIn(unittest.TestCase):
    """Control: the stand-in with POSIX rules gives the answers the real module gives on Linux, so a Windows failure above is
    the function's, not the stand-in's."""

    def place(self, path, cwd="/work/repo", links=()):
        with mock.patch.object(kept_io, "os", fake_os(posixpath, cwd, links)):
            return kept_io.from_top("/work/repo", path)

    def test_the_same_cases(self):
        self.assertEqual(self.place(".dev-flow/h060"), ".dev-flow/h060")
        self.assertEqual(self.place("../.dev-flow", cwd="/work/repo/src"), ".dev-flow")
        self.assertEqual(self.place("."), ".")
        self.assertIsNone(self.place("../other"))
        self.assertIsNone(self.place("../..", cwd="/"))
        with self.assertRaises(kept_io.stage_trace.Gap):
            self.place("lnk/../.dev-flow", links=["/work/repo/lnk"])


if __name__ == "__main__":
    unittest.main()
