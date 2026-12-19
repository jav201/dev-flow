"""Builders for the scope tests of scan_check.py (batch scope, line ends, size, git faults, unreadable files, links, nested entries).

ScopeRepo extends the shared ScanRepo: rebuild(...) starts the history over with chosen files at the base and the plan placed as the
test needs it, result(...) runs the scan and splits its output into the finding lines, the counts and the exit code, and expect(...)
asserts them together. Every expected line is built from its parts (finding), and every home path is joined at run time.
"""
import os
import shutil
import subprocess
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_check_base  # noqa: E402
import toy  # noqa: E402
import toy_full  # noqa: E402
from scan_check_base import BATCH, PLAN_FILE, SCAN, ScanRepo, counts, home  # noqa: E402

CAP = 16777216
HOME_TEXT = "account home path"
EOL_TEXT = "both CRLF and LF line ends"
SIZE_TEXT = f"larger than {CAP} bytes, not read"
MASKED = "<masked>"


def finding(path, line, rule, text):
    """The SCAN line of one finding: with the line number, or without it when line is 0 (a whole file or a path name)."""
    where = f"{path}:{line}" if line else path
    return f"SCAN  {where}: {rule}: {text}"


def hline(prefix="cd "):
    """A line of text that holds an account home path (an invented name), built at run time."""
    return prefix + home(tail="/work")


class ScopeRepo(ScanRepo):
    """ScanRepo with a history that a test can start over, a scan with a time limit and one-call expectations."""

    def run_scan(self, *argv, cwd=None):
        """As ScanRepo.run_scan, with a time limit so that a scan that opens a named pipe fails the test instead of hanging."""
        self.last = subprocess.run([sys.executable, "-I", "-B", SCAN, *argv], cwd=cwd or self.root, env=self.env,
                                   capture_output=True, text=True, encoding="utf-8", timeout=120)
        return self.last.returncode, self.last.stdout.split("\n")[:-1], self.last.stderr

    def rebuild(self, base_files=None, plan="after", plan_text=None, prepare=None):
        """Start the history over. base_files (rel -> str or bytes) is the first commit; plan is 'after' (a second commit adds the
        plan, so the base is the first commit), 'root' (the plan is in the first commit), 'worktree' (written, in no commit) or
        'none'; plan_text replaces the toy plan; prepare() runs after the base files are written and before they are committed."""
        toy.rmtree_force(self.root)
        os.makedirs(self.root)
        self.git("init", "-q")
        text = toy_full.PLAN if plan_text is None else plan_text
        for rel, data in (base_files or {"README.md": "seed\n"}).items():
            self.write(rel, data)
        if plan == "root":
            self.write(PLAN_FILE, text)
        if prepare:
            prepare()
        self.commit("source")
        if plan == "after":
            self.write(PLAN_FILE, text)
            self.commit("plan")
        elif plan == "worktree":
            self.write(PLAN_FILE, text)

    def git_in(self, folder, *args):
        """Run git inside another repository (a nested one, a submodule) with the test identity and the isolated settings."""
        p = subprocess.run(toy.GIT + args, cwd=folder, env=self.env, capture_output=True, text=True, encoding="utf-8", check=True)
        return p.stdout

    def result(self, *extra, cwd=None, batch=BATCH):
        """Run the scan; -> a record with code, lines (all output lines), finds (the SCAN lines), counts, summary and stderr."""
        code, lines, err = self.scan(*extra, cwd=cwd, batch=batch)
        finds = [x for x in lines if x.startswith("SCAN  ")]
        return types.SimpleNamespace(code=code, lines=lines, finds=finds, counts=counts(lines), summary=lines[-1], err=err)

    def expect(self, res, *lines):
        """The SCAN lines are exactly these, in this order; the exit code, the gaps count and the verdict agree with them."""
        self.assertEqual(res.finds, list(lines))
        self.assertEqual(res.code, 1 if lines else 0)
        self.assertEqual(res.counts["gaps"], len(lines))
        self.assertTrue(res.summary.endswith("FAIL" if lines else "PASS"), res.summary)

    def fault(self, res, text):
        """One SCAN line, equal to text, nothing judged: exit 1, scanned 0, gaps 1."""
        self.expect(res, text)
        self.assertEqual(res.counts["scanned"], 0)

    def link(self, text, name="ln"):
        """Make the symbolic link `name` under the repository whose link text is text (str or bytes); -> its full path."""
        path = os.path.join(self.root, name)
        os.symlink(text, path)
        return path


def sparse(path, size, tail=b""):
    """A file of exactly size bytes made sparsely (NUL bytes), the last bytes being tail; never committed."""
    with open(path, "wb") as f:
        f.truncate(size)
        if tail:
            f.seek(size - len(tail))
            f.write(tail)


def dense_text(path, size, tail):
    """A text file of exactly size bytes: a first line of one letter repeated, then a line holding tail; -> nothing."""
    tail_line = tail + b"\n"
    with open(path, "wb") as f:
        f.write(b"a" * (size - len(tail_line) - 1) + b"\n" + tail_line)


__all__ = ["ScopeRepo", "finding", "hline", "sparse", "dense_text", "CAP", "HOME_TEXT", "EOL_TEXT", "SIZE_TEXT", "MASKED", "BATCH",
           "PLAN_FILE", "home", "scan_check_base"]
