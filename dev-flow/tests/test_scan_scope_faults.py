"""Git and base faults (R-H060-015) and unreadable or non-regular files (R-H060-016) of scan_check.py, through the command in a
throwaway repository; the vanished path is also driven by import, inside its test body."""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_scope_base as sb  # noqa: E402
from scan_scope_base import HOME_TEXT, finding, home, hline  # noqa: E402

PLAN_FILE = sb.PLAN_FILE
NO_COMMIT = f"SCAN  base: {PLAN_FILE} is in no commit of HEAD: commit the work of E0 before this stage (REC-5)"


class BaseFaults(sb.ScopeRepo):
    """R-H060-015: the one line a git or base fault prints, with nothing judged."""

    def test_r015_1_no_git_on_the_path(self):
        """R-H060-015/1: with no git on the search path the one line is `SCAN  base: cannot run git: <error>`; no file is judged."""
        empty = os.path.join(self.tmp, "emptybin")
        os.makedirs(empty)
        self.env["PATH"] = empty
        self.write("notes.md", hline() + "\n")
        res = self.result()
        self.assertEqual(len(res.finds), 1)
        self.assertTrue(res.finds[0].startswith("SCAN  base: cannot run git: "), res.finds)
        self.assertEqual((res.code, res.counts["scanned"], res.counts["gaps"]), (1, 0, 1))

    def test_r015_2_no_repository(self):
        """R-H060-015/2: a working folder in no git repository exits 1 with the one line `SCAN  base: git rev-parse failed`."""
        plain = os.path.join(self.tmp, "plain")
        os.makedirs(plain)
        self.env["GIT_CEILING_DIRECTORIES"] = self.tmp
        self.fault(self.result(cwd=plain), "SCAN  base: git rev-parse failed")

    def test_r015_3_batch_outside_the_repository(self):
        """R-H060-015/3: a batch folder outside the repository gives the one line `SCAN  base: <batch> is outside the repository`."""
        self.write("notes.md", hline() + "\n")
        self.fault(self.result(batch="../elsewhere"), "SCAN  base: ../elsewhere is outside the repository")

    def test_r015_4_plan_in_no_commit(self):
        """R-H060-015/4: a plan only in the work tree is in no commit of HEAD; the untracked file with a home path is not judged."""
        self.rebuild(plan="worktree")
        self.write("notes.md", hline() + "\n")
        self.fault(self.result(), NO_COMMIT)

    def test_r015_5_later_git_command_fails(self):
        """R-H060-015/5: a git command run after the base that fails is the one line `SCAN  git: git <command> failed`."""
        with open(os.path.join(self.root, ".git", "index"), "wb") as f:
            f.write(b"not an index")
        res = self.result()
        self.assertEqual(len(res.finds), 1, res.finds)
        self.assertRegex(res.finds[0], r"^SCAN  git: git (diff|ls-files) failed$")
        self.assertEqual((res.code, res.counts["scanned"], res.counts["gaps"]), (1, 0, 1))

    def test_r015_6_plan_with_a_gap(self):
        """R-H060-015/6: a committed plan with a gap the plan check reports is one `SCAN  base: <gap>` line; no waiver is read."""
        self.rebuild(plan_text="# Increment plan\n")
        self.write("notes.md", hline() + "\n")
        self.rulings("Scan: HOME `notes.md` (1) \u2014 the notes name an example folder on purpose.")
        res = self.result()
        self.assertEqual(len(res.finds), 1, res.finds)
        self.assertTrue(res.finds[0].startswith("SCAN  base: "), res.finds)
        self.assertNotIn("is in no commit of HEAD", res.finds[0])
        self.assertEqual((res.code, res.counts["scanned"], res.counts["waived"], res.counts["gaps"]), (1, 0, 0, 1))

    def test_r015_7_batch_outside_is_masked(self):
        """R-H060-015/7: a batch given as a home-shaped absolute path outside the repository is printed with the span masked."""
        res = self.result(batch=home(tail="/elsewhere"))
        self.fault(res, f"SCAN  base: {sb.MASKED}/elsewhere is outside the repository")
        self.assertNotIn(sb.scan_check_base.NAME, "\n".join(res.lines))

    def test_r015_8_staged_plan_is_in_no_commit(self):
        """R-H060-015/8: a plan staged and not committed is in no commit of HEAD."""
        self.rebuild(plan="worktree")
        self.git("add", PLAN_FILE)
        self.fault(self.result(), NO_COMMIT)


class ReadFaults(sb.ScopeRepo):
    """R-H060-016: a judged file that cannot be read, or that is no regular file, gets its line and the others are judged."""

    @unittest.skipUnless(os.name == "posix" and hasattr(os, "geteuid") and os.geteuid() != 0,
                         "POSIX only and not as root: a mode 000 file must be unreadable")
    def test_r016_1_unreadable_file_is_named_and_the_scan_goes_on(self):
        """R-H060-016/1, R-H060-016/2: a file that cannot be read has its own `cannot be read` line and the next file is judged."""
        locked = self.write("a-locked.md", "x\n")
        os.chmod(locked, 0)
        self.addCleanup(os.chmod, locked, 0o600)
        self.write("z-home.md", hline() + "\n")
        self.expect(self.result(), "SCAN  a-locked.md: cannot be read", finding("z-home.md", 1, "HOME", HOME_TEXT))

    @unittest.skipUnless(hasattr(os, "mkfifo"), "POSIX only: a named pipe needs os.mkfifo")
    def test_r016_3_named_pipe_is_not_a_regular_file(self):
        """R-H060-016/3: a tracked file replaced by a named pipe (git lists no untracked pipe) is reported as not a regular file
        and is never opened (the scan would wait forever)."""
        self.rebuild({"p.md": "x\n"})
        os.remove(os.path.join(self.root, "p.md"))
        os.mkfifo(os.path.join(self.root, "p.md"))
        self.write("q-home.md", hline() + "\n")
        self.expect(self.result(), "SCAN  p.md: not a regular file", finding("q-home.md", 1, "HOME", HOME_TEXT))

    def test_r016_4_vanished_path_is_a_read_fault(self):
        """R-H060-016/4: a judged path that vanished before the read is a read fault, and the other path is still judged."""
        sys.path.insert(0, os.path.join(sb.scan_check_base.SKILL, "scripts"))
        import scan_check
        self.write("b.md", b"\x08\n")
        findings, faults = scan_check.judge(self.root, "HEAD", [("gone.md", "?"), ("b.md", "?")], [])
        self.assertEqual(faults, [("gone.md", "cannot be read")])
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0][:3], ("b.md", 1, "CTRL"))
        self.assertTrue(re.fullmatch(r"control character U\+0008", findings[0][3]), findings[0])


if __name__ == "__main__":
    unittest.main()
