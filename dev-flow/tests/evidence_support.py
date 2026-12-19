"""Test support for the evidence check (increment h3): a KeptRepo whose increment folder the test fills, and one way to run the check.

EvidenceRepo.verdict(files) clears the increment folder, writes each `path -> str or bytes` of files below it, runs
`evidence_check.py --batch <batch> --inc <inc>` from the top level and returns a Verdict (exit code, output lines, standard error).
The check reads the work tree only, so nothing here is committed except the plan and the requirements of an extra increment
(add_increment), which the placement needs. The expected lines come from the pinned texts of interfaces.md section 2.
"""
import os
import shutil
import subprocess
import sys

import kept_check_base as kb
import scan_check_base as base
import toy_full

EVIDENCE = os.path.join(kb.SCRIPTS, "evidence_check.py")
FAILED_TAIL = "named as a pass and holds a failed run: save the passing run alone, or rename the file or its folder"
UNJUDGED_TAIL = ("so it cannot be shown to hold no failed run: save the run as UTF-8 text of at most 1048576 bytes, "
                 "or rename the file or its folder")
LINK_TAIL = "is a symbolic link: keep only regular files and folders in the increment folder"
OTHER_TAIL = "is not a regular file or a folder: keep only regular files and folders in the increment folder"
UNLISTED_TAIL = "is a folder that cannot be listed"
NOT_FOLDER = "is not a folder of the work tree"
NO_MODES = os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0)
SKIP_MODES = "a mode 000 file or folder is still readable on Windows and by the superuser"
SKIP_DEEP = "a path of 4096 bytes is built through directory descriptors: POSIX only"
STATUS = b"FAILED (failures=1)\n"
OK_RUN = b"Ran 3 tests in 0.010s\n\nOK\n"


def failed(path, n):
    return f"EVIDENCE  {path}:{n}: {FAILED_TAIL}"


def unjudged(path, fault):
    return f"EVIDENCE  {path}: named as a pass and {fault}, {UNJUDGED_TAIL}"


class Verdict:
    """What one run of the check printed: code, lines (standard output split at LF), stderr, and the dict of its COUNTS line."""

    def __init__(self, run):
        self.code, self.stderr = run.returncode, run.stderr
        self.out = run.stdout
        self.lines = run.stdout.split("\n")[:-1]
        self.gaps = [x for x in self.lines if x.startswith("EVIDENCE  ")]
        self.counts = base.counts(self.lines) if any(x.startswith("COUNTS ") for x in self.lines) else None


class EvidenceRepo(kb.KeptRepo):
    """A KeptRepo whose increment folder (self.inc_dir, `.dev-flow/inc-1` unless add_increment moved it) the tests fill and judge."""

    def setUp(self):
        super().setUp()
        self.batch, self.inc = kb.BATCH, kb.INC
        self.inc_dir = kb.INC_DIR

    def add_increment(self, batch, inc):
        """Commit a plan row `inc` in `batch` and its requirements, so the check can place that increment; moves self.inc_dir."""
        self.write(f"{batch}/00-increments.md", toy_full.PLAN.replace("| inc-1 |", f"| {inc} |"))
        self.commit("plan of the extra increment")
        self.write(f"{batch}/{inc}/01-requirements.md", "# requirements\n")
        self.commit("requirements of the extra increment")
        self.batch, self.inc, self.inc_dir = batch, inc, f"{batch}/{inc}"

    def folder(self):
        return os.path.join(self.root, self.inc_dir)

    def clear(self):
        """Make the increment folder an empty folder again (a mode 000 child is opened first)."""
        os.makedirs(self.folder(), exist_ok=True)
        for name in os.listdir(self.folder()):
            path = os.path.join(self.folder(), name)
            if os.path.isdir(path) and not os.path.islink(path):
                os.chmod(path, 0o755)
                shutil.rmtree(path)
            else:
                os.unlink(path)

    def put(self, files):
        for rel, data in files.items():
            self.write(f"{self.inc_dir}/{rel}", data)

    def run_evidence(self, *argv, timeout=60, cwd=None):
        run = subprocess.run([sys.executable, "-I", "-B", EVIDENCE, *argv], cwd=cwd or self.root, env=self.env,
                             capture_output=True, text=True, encoding="utf-8", timeout=timeout)
        return Verdict(run)

    def judge(self, timeout=60):
        return self.run_evidence("--batch", self.batch, "--inc", self.inc, timeout=timeout)

    def verdict(self, files, timeout=60):
        """Clear the increment folder, write files (path below it -> str or bytes), run the check; -> a Verdict."""
        self.clear()
        self.put(files)
        return self.judge(timeout)

    def only_failed(self, files, rel, n, **counts):
        """The run flags `rel` at line n and nothing else: exit 1, exactly that gap line, one failed run counted."""
        v = self.verdict(files)
        self.assertEqual((v.code, v.gaps), (1, [failed(f"{self.inc_dir}/{rel}", n)]), v.out)
        self.assertEqual(v.counts["failed_runs"], 1, v.out)
        self.assertNotIn("Traceback", v.stderr)
        return v

    def clean(self, files, pass_named=None):
        """The run flags nothing: exit 0, no gap line, `evidence_files` the number of files written."""
        v = self.verdict(files)
        self.assertEqual((v.code, v.gaps), (0, []), v.out + v.stderr)
        self.assertEqual(v.counts["evidence_files"], len(files), v.out)
        if pass_named is not None:
            self.assertEqual(v.counts["pass_named"], pass_named, v.out)
        self.assertEqual(v.counts["failed_runs"], 0, v.out)
        return v
