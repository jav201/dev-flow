"""R-H060-065 (entries that are not a regular file or a folder): a link, a FIFO, a socket, a device or an unlistable folder in the
increment folder is a gap whatever its name, and the check reads nothing through it.

Why it matters: a symbolic link named `green.txt` can point at any passing file on the machine, and a FIFO named like a transcript
blocks a check that opens it. The check types every entry without following a link, opens nothing but the pass-named regular
files it listed, and names each entry it refused. A missing or linked increment folder is a gap of its own, never a traceback.
"""
import os
import socket
import sys
import unittest

import evidence_support as sup
import kept_check_base as kb

sys.path.insert(0, kb.SCRIPTS)
import evidence_check as ev  # noqa: E402

LINKS = hasattr(os, "symlink") and os.name == "posix"
FIFOS = hasattr(os, "mkfifo")


def link_line(inc, rel):
    return f"EVIDENCE  {inc}/{rel}: {sup.LINK_TAIL}"


def other_line(inc, rel):
    return f"EVIDENCE  {inc}/{rel}: {sup.OTHER_TAIL}"


@unittest.skipUnless(LINKS, "symbolic links of a work tree are a POSIX case here")
class Links(sup.EvidenceRepo):
    """A symbolic link anywhere below the increment folder."""

    def outside(self, files):
        """A folder of the work tree outside the increment folder holding files; -> its path."""
        for rel, data in files.items():
            self.write(f"elsewhere/{rel}", data)
        return os.path.join(self.root, "elsewhere")

    def test_a_link_named_as_a_pass_is_refused_and_its_target_never_judged(self):
        """R-H060-065/1: a link `green.txt` to a file that holds a failed run gives the link line and no failed-run line."""
        target = self.outside({"real.txt": sup.STATUS, "good.txt": sup.OK_RUN})
        for name in ("real.txt", "good.txt"):
            with self.subTest(name):
                self.clear()
                os.symlink(os.path.join(target, name), os.path.join(self.folder(), "green.txt"))
                v = self.judge()
                self.assertEqual((v.code, v.gaps), (1, [link_line(self.inc_dir, "green.txt")]), v.out)
                self.assertEqual(v.counts["evidence_files"], 0, v.out)

    def test_a_link_to_a_folder_of_green_files_is_refused_whatever_its_name(self):
        """R-H060-065/2 and /3: the link `runs` is no pass-named name; the green files it leads to are never walked."""
        target = self.outside({"green.txt": sup.STATUS, "sub/green-2.txt": sup.STATUS})
        self.clear()
        os.symlink(target, os.path.join(self.folder(), "runs"))
        v = self.judge()
        self.assertEqual((v.code, v.gaps), (1, [link_line(self.inc_dir, "runs")]), v.out)
        self.assertEqual(v.counts, {"evidence_files": 0, "pass_named": 0, "failed_runs": 0})

    def test_a_dangling_link_and_a_link_below_a_folder_are_named(self):
        """Any depth, any target (T-788): by the bytes of the paths: `a-link`, `c/deep-link`, `c/green.txt:2`, `d-link` (a fault line sorts among file lines)."""
        self.clear()
        self.write(f"{self.inc_dir}/b.md", "b\n")
        self.write(f"{self.inc_dir}/c/green.txt", b"ok\n" + sup.STATUS)
        os.symlink(os.path.join(self.root, "nothing-here"), os.path.join(self.folder(), "a-link"))
        os.symlink(os.path.join(self.root, "nothing-here"), os.path.join(self.folder(), "c", "deep-link"))
        os.symlink(os.path.join(self.root, "nothing-here"), os.path.join(self.folder(), "d-link"))
        v = self.judge()
        want = [link_line(self.inc_dir, "a-link"), link_line(self.inc_dir, "c/deep-link"), sup.failed(f"{self.inc_dir}/c/green.txt", 2),
                link_line(self.inc_dir, "d-link")]
        self.assertEqual((v.code, v.gaps), (1, want), v.out)

    def test_an_increment_folder_that_is_a_link_is_not_listed(self):
        """R-H060-065/9, example T-799: the link to the folder of another increment is a gap and what it leads to is never read."""
        target = self.outside({"green.txt": sup.STATUS})
        self.clear()
        os.rmdir(self.folder())
        os.symlink(target, self.folder())
        v = self.judge()
        self.assertEqual((v.code, v.gaps), (1, [f"EVIDENCE  {self.inc_dir}: {sup.NOT_FOLDER}"]), v.out)
        self.assertEqual(v.counts, {"evidence_files": 0, "pass_named": 0, "failed_runs": 0})


class Folder(sup.EvidenceRepo):
    """The increment folder itself and the entries of kinds other than file and folder."""

    def test_a_missing_increment_folder_is_a_gap_not_a_traceback(self):
        """R-H060-065/8, example T-789."""
        self.clear()
        os.rmdir(self.folder())
        v = self.judge()
        self.assertEqual((v.code, v.gaps), (1, [f"EVIDENCE  {self.inc_dir}: {sup.NOT_FOLDER}"]), v.out)
        self.assertEqual(v.counts, {"evidence_files": 0, "pass_named": 0, "failed_runs": 0})
        self.assertNotIn("Traceback", v.stderr)

    def test_an_increment_path_that_is_a_file_is_not_a_folder(self):
        """R-H060-065: `is not a folder` covers a regular file at the increment path."""
        self.clear()
        os.rmdir(self.folder())
        self.write(self.inc_dir, "not a folder\n")
        v = self.judge()
        self.assertEqual((v.code, v.gaps), (1, [f"EVIDENCE  {self.inc_dir}: {sup.NOT_FOLDER}"]), v.out)

    @unittest.skipUnless(FIFOS, "no os.mkfifo here")
    def test_a_fifo_named_as_a_pass_is_never_opened(self):
        """R-H060-065/4 and /5, example T-794: the check returns (a timeout of 20 s fails the test) with the line for the FIFO."""
        self.clear()
        os.mkfifo(os.path.join(self.folder(), "green.txt"))
        v = self.judge(timeout=20)
        self.assertEqual((v.code, v.gaps), (1, [other_line(self.inc_dir, "green.txt")]), v.out)
        self.assertEqual(v.counts, {"evidence_files": 0, "pass_named": 0, "failed_runs": 0})

    @unittest.skipUnless(FIFOS, "no os.mkfifo here")
    def test_a_fifo_with_any_name_and_a_socket_are_named(self):
        """R-H060-065/5: a FIFO `notes.fifo`, one below a folder, and a socket are each one line, never a pass."""
        self.clear()
        os.makedirs(os.path.join(self.folder(), "d"))
        os.mkfifo(os.path.join(self.folder(), "notes.fifo"))
        os.mkfifo(os.path.join(self.folder(), "d", "run"))
        with socket.socket(socket.AF_UNIX) as s:
            s.bind(os.path.join(self.folder(), "a.sock"))
            v = self.judge(timeout=20)
        want = [other_line(self.inc_dir, x) for x in ("a.sock", "d/run", "notes.fifo")]
        self.assertEqual((v.code, v.gaps), (1, want), v.out)

    @unittest.skipIf(sup.NO_MODES, sup.SKIP_MODES)
    def test_a_folder_that_cannot_be_listed_is_named_not_skipped(self):
        """R-H060-065/6, example T-796: a folder of mode 000 gives its line; its sibling files are still judged."""
        self.clear()
        self.write(f"{self.inc_dir}/locked/green.txt", sup.STATUS)
        self.write(f"{self.inc_dir}/green.txt", sup.STATUS)
        os.chmod(os.path.join(self.folder(), "locked"), 0)
        self.addCleanup(os.chmod, os.path.join(self.folder(), "locked"), 0o755)
        v = self.judge()
        want = [sup.failed(f"{self.inc_dir}/green.txt", 1), f"EVIDENCE  {self.inc_dir}/locked: {sup.UNLISTED_TAIL}"]
        self.assertEqual((v.code, v.gaps), (1, want), v.out)
        self.assertNotIn("Traceback", v.stderr)

    @unittest.skipIf(sup.NO_MODES, sup.SKIP_MODES)
    def test_a_pass_named_file_under_a_folder_that_cannot_be_listed_is_never_read_as_absent(self):
        """R-H060-065/10, example T-876: the folder `locked` of mode 000 holds a failed `green.txt`; the check names the folder (files
        `[]`, one fault) and does not pass. Mutants: an `except PermissionError: continue` before the `except OSError` of
        `folder_files`, or any failure to list read as an absent folder, leave no line and the check passes."""
        self.clear()
        self.write(f"{self.inc_dir}/locked/green.txt", sup.STATUS)
        locked = os.path.join(self.folder(), "locked")
        os.chmod(locked, 0)
        self.addCleanup(os.chmod, locked, 0o755)
        v = self.judge()
        want = [f"EVIDENCE  {self.inc_dir}/locked: {sup.UNLISTED_TAIL}"]
        self.assertEqual((v.code, v.gaps), (1, want), v.out)
        self.assertEqual(v.counts, {"evidence_files": 0, "pass_named": 0, "failed_runs": 0})
        self.assertNotIn("Traceback", v.stderr)
        files, faults = ev.folder_files(self.root, self.inc_dir)
        self.assertEqual((files, [line for _, line in faults]), ([], want))

    @unittest.skipIf(os.name == "nt", sup.SKIP_DEEP)
    def test_a_folder_whose_path_is_too_long_to_list_is_named_not_a_traceback(self):
        """R-H060-065/7, example T-797: folders nested until the path of the deepest passes 4096 bytes."""
        self.clear()
        fd = os.open(self.folder(), os.O_RDONLY | os.O_DIRECTORY)
        try:
            for _ in range(24):
                os.mkdir("d" * 200, dir_fd=fd)
                nxt = os.open("d" * 200, os.O_RDONLY | os.O_DIRECTORY, dir_fd=fd)
                os.close(fd)
                fd = nxt
        finally:
            os.close(fd)
        v = self.judge(timeout=30)
        self.assertEqual(v.code, 1, v.out + v.stderr)
        self.assertEqual(len(v.gaps), 1, v.out)
        self.assertTrue(v.gaps[0].endswith(f": {sup.UNLISTED_TAIL}"), v.gaps)
        self.assertNotIn("Traceback", v.stderr)
