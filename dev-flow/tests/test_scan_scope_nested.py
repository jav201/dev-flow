"""Submodule and nested repository entries (R-H060-023) of scan_check.py: a folder entry is never opened, and only the path name of
an entry that is untracked or added since the base is judged. Every test runs the scan as a child process."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_scope_base as sb  # noqa: E402
from scan_scope_base import MASKED, hline  # noqa: E402

DENY_WORD = "orchid-gate"
NAME_LINE = "deny-list line 1 in the path name"
ALLOW = ("-c", "protocol.file.allow=always")


class Nested(sb.ScopeRepo):
    """R-H060-023: the untracked nested repository."""

    def nested(self, name):
        """An untracked nested repository `name` with one committed and one untracked file, each holding a home path."""
        folder = os.path.join(self.root, name)
        os.makedirs(folder)
        self.git_in(folder, "init", "-q")
        self.write(f"{name}/inner.md", hline() + "\n")
        self.git_in(folder, "add", "-A")
        self.git_in(folder, "commit", "-q", "-m", "inner")
        self.write(f"{name}/loose.md", hline() + "\n")

    def test_r023_1_nested_repository_is_no_fault(self):
        """R-H060-023/1: an untracked nested repository is no `not a regular file` fault and prints no line; its entry is judged."""
        self.nested("vendor-lib")
        res = self.result()
        self.expect(res)
        self.assertEqual(res.counts["scanned"], 2)

    def test_r023_2_nested_repository_is_not_opened(self):
        """R-H060-023/2: the home paths in the committed and the untracked file of a nested repository are not judged."""
        self.nested("vendor-lib")
        res = self.result()
        self.assertEqual([x for x in res.finds if "inner.md" in x or "loose.md" in x], [])
        self.assertEqual(res.code, 0)

    def test_r023_3_nested_repository_path_name(self):
        """R-H060-023/3: the path name of an untracked nested repository is judged by DENY, and the printed line holds no pattern."""
        self.nested("lib-" + DENY_WORD)
        res = self.result("--deny", self.deny(DENY_WORD))
        self.assertEqual(len(res.finds), 1, res.finds)
        self.assertRegex(res.finds[0], r"^SCAN  .*" + MASKED + r".*: DENY: " + NAME_LINE + "$")
        self.assertNotIn(DENY_WORD, res.finds[0])
        self.assertEqual((res.code, res.counts["patterns"], res.counts["gaps"]), (1, 1, 1))


class Submodules(sb.ScopeRepo):
    """R-H060-023: the submodule entries, changed since the base or added since it."""

    def make_source(self):
        """The repository a submodule is added from, beside the test repository, with a file holding a home path."""
        src = os.path.join(self.tmp, "subsrc")
        os.makedirs(src)
        self.git_in(src, "init", "-q")
        with open(os.path.join(src, "lib.md"), "w", encoding="utf-8") as f:
            f.write(hline() + "\n")
        self.git_in(src, "add", "-A")
        self.git_in(src, "commit", "-q", "-m", "lib")

    def add_submodule(self, path):
        self.git(*ALLOW, "submodule", "add", "-q", "../subsrc", path)

    def bump(self, path):
        """A new commit inside the submodule, holding a home path, so that the superproject sees the entry as changed."""
        folder = os.path.join(self.root, path)
        self.write(f"{path}/more.md", hline() + "\n")
        self.git_in(folder, "add", "-A")
        self.git_in(folder, "commit", "-q", "-m", "more")

    def at_base(self, path):
        """Restart the history with the submodule at `path` present at the base, then change it after the plan."""
        self.make_source()
        self.rebuild(prepare=lambda: self.add_submodule(path))
        self.bump(path)

    def test_r023_4_changed_submodule_at_the_base(self):
        """R-H060-023/4: a changed submodule that existed at the base is judged by nothing, its path name included, though the
        name holds a deny pattern; nothing inside it is opened."""
        self.at_base("vendor/" + DENY_WORD)
        self.expect(self.result("--deny", self.deny(DENY_WORD)))

    def test_r023_5_ignore_submodules_setting(self):
        """R-H060-023/5: a changed submodule is a judged path with or without diff.ignoreSubmodules=all in the git settings."""
        self.at_base("vendor/lib")
        plain = self.result()
        self.expect(plain)
        self.git("config", "diff.ignoreSubmodules", "all")
        ignored = self.result()
        self.expect(ignored)
        self.assertEqual(plain.counts["scanned"], 2)
        self.assertEqual(ignored.counts["scanned"], plain.counts["scanned"])

    def test_r023_6_added_submodule_path_name(self):
        """R-H060-023/6: a submodule added since the base has its path name judged by DENY; nothing inside it is opened."""
        self.make_source()
        self.add_submodule("vendor/" + DENY_WORD)
        res = self.result("--deny", self.deny(DENY_WORD))
        entry = f"SCAN  vendor/{MASKED}: DENY: {NAME_LINE}"
        self.assertIn(entry, res.finds)
        self.assertEqual([x for x in res.finds if x != entry and not x.startswith("SCAN  .gitmodules")], [])
        self.assertEqual(res.code, 1)


if __name__ == "__main__":
    unittest.main()
