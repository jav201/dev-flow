"""R-H060-063 (a pass-named file that cannot be judged): a file named as a pass that cannot be read, passes the size limit or holds
a NUL byte is a gap of its own, because a file the check cannot read cannot be shown to hold no failed run.

Why it matters: the easy way out of the check is a file it cannot parse: a transcript saved as UTF-16 (a NUL byte after each
letter), a log of many megabytes, a file with no read permission. Each such file is refused with its own fault word, and a file of
the same names that is not named as a pass is left alone. Boundaries have a test on each side (1048576 and 1048577 bytes).
"""
import os
import unittest

import evidence_support as sup

LIMIT = 1048576


class Faults(sup.EvidenceRepo):
    """One fault line per file that cannot be shown to hold no failed run."""

    def refused(self, files, rel, fault, **kept):
        v = self.verdict(files)
        self.assertEqual((v.code, v.gaps), (1, [sup.unjudged(f"{self.inc_dir}/{rel}", fault)]), v.out + v.stderr)
        self.assertEqual(v.counts["failed_runs"], 0, v.out)
        self.assertNotIn("Traceback", v.stderr)
        return v

    def test_a_file_one_byte_over_the_limit_is_refused_though_its_start_passes(self):
        """R-H060-063/1: 1048577 bytes of passing text, one line (T-792, T-813): the first 1048576 bytes hold no failed run."""
        v = self.refused({"green.txt": b"a" * (LIMIT + 1)}, "green.txt", "exceeds the 1048576-byte size limit")
        self.assertEqual(v.counts, {"evidence_files": 1, "pass_named": 1, "failed_runs": 0})

    def test_a_file_of_exactly_the_limit_is_judged(self):
        """R-H060-063/2: 1048576 bytes is not over the limit (T-813): no gap, and its failed run is found when it holds one."""
        self.clean({"green.txt": b"a" * LIMIT}, pass_named=1)
        data = b"FAILED (failures=1)\n" + b"a" * (LIMIT - 20)
        self.assertEqual(len(data), LIMIT)
        self.only_failed({"green.txt": data}, "green.txt", 1)

    def test_a_utf16_transcript_is_refused_not_read_as_utf8(self):
        """R-H060-063/3: UTF-16 text holds a NUL byte after each ASCII letter, so a failed run in it would not be found (T-812)."""
        data = "FAILED (failures=1)\n".encode("utf-16")
        self.refused({"green.txt": data}, "green.txt", "holds a NUL byte")
        self.refused({"green.txt": b"Ran 1 test in 0.01s\n\nOK\n\x00"}, "green.txt", "holds a NUL byte")

    @unittest.skipIf(sup.NO_MODES, sup.SKIP_MODES)
    def test_a_file_that_cannot_be_opened_is_a_gap_not_a_pass_and_not_a_traceback(self):
        """R-H060-063/4 and /5, example T-814: mode 000 reads `cannot be read`, exit 1, no traceback on standard error."""
        self.clear()
        path = self.write(f"{self.inc_dir}/green.txt", "OK\n")
        os.chmod(path, 0)
        v = self.judge()
        self.assertEqual((v.code, v.gaps), (1, [sup.unjudged(f"{self.inc_dir}/green.txt", "cannot be read")]), v.out)
        self.assertEqual(v.stderr, "")
        self.assertEqual(v.counts, {"evidence_files": 1, "pass_named": 1, "failed_runs": 0})

    def test_a_file_that_is_not_named_as_a_pass_is_never_refused(self):
        """R-H060-063/6: the same 1048577 bytes, a NUL byte and UTF-16 text in files named `big.txt`, `notes.bin` and `red.log`."""
        files = {"big.txt": b"a" * (LIMIT + 1), "notes.bin": b"\x00\x01", "red.log": "x\n".encode("utf-16")}
        self.clean(files, pass_named=0)

    def test_the_first_fault_that_applies_names_a_file_over_the_limit_that_holds_a_nul(self):
        """The fault word is the first that applies: size before NUL byte (section 2 of the interfaces)."""
        self.refused({"green.txt": b"\x00" * (LIMIT + 1)}, "green.txt", "exceeds the 1048576-byte size limit")

    def test_each_fault_is_counted_in_pass_named_alone(self):
        """A file that cannot be judged counts as pass-named and never as a failed run, whatever it holds."""
        v = self.verdict({"green-a.txt": "FAILED (failures=1)\n".encode("utf-16"), "green-b.txt": b"FAILED (failures=1)\n"})
        self.assertEqual(v.counts, {"evidence_files": 2, "pass_named": 2, "failed_runs": 1}, v.out)
        self.assertEqual(len(v.gaps), 2, v.out)
