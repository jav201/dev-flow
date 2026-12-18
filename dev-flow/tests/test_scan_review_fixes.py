"""E5 fix round of the scan check: invalid UTF-8 found in linear time (R-H060-006), mask merging overlapping spans (R-H060-010),
a linked increment folder (R-H060-014), the printed rulings path with the plan at the repository root (R-H060-014), the plan base
under log.showSignature (R-H060-001) and the waiver count of 7 findings through the command (R-H060-025)."""
import os
import subprocess
import time
import tracemalloc
import unittest

import scan_check_base as sb
import toy_full
import toy
from scan_rules_base import RulesRepo, counts, finds, home, rules, waiver

BOUND = 10
LINES = 1048576


class InvalidBytesInLinearTime(unittest.TestCase):
    """R-H060-006/10, /11: the invalid lines of a big file are found in one pass, not once per line over the rest of the file."""

    def judged(self, data):
        start = time.monotonic()
        found = rules().file_findings("big.txt", "file", data, None, [])
        return found, time.monotonic() - start

    def test_a_file_of_ff_lines_is_judged_in_the_bound(self):
        """R-H060-006/10: 2097152 bytes of b"\\xff\\n" lines give one UTF8 finding per line in under 10 s (35 s before the fix)."""
        found, took = self.judged(b"\xff\n" * LINES)
        self.assertEqual(len(found), LINES)
        self.assertEqual((found[0], found[-1]), ((1, "UTF8", "bytes that are not valid UTF-8"), (LINES, "UTF8", "bytes that are not valid UTF-8")))
        self.assertLess(took, BOUND)

    def test_a_latin1_text_is_judged_in_the_bound(self):
        """R-H060-006/11: a 4 MiB Latin-1 text with one accented letter per short line gives one UTF8 finding per line in under 10 s."""
        line = "a\u00e9\n".encode("latin-1")
        count = 4194304 // len(line)
        found, took = self.judged(line * count)
        self.assertEqual([k for k, r, _ in found if r == "UTF8"], list(range(1, count + 1)))
        self.assertLess(took, BOUND)

    def test_the_lines_of_mixed_invalid_shapes_stay_the_same(self):
        """R-H060-006/10: a truncated multi-byte start before a newline, two bad bytes on one line and valid text give one UTF8 each."""
        data = b"ok\n\xe2\x82\n\xff\xfe\nfine \xc3\xa9\n\xed\xa0\x80\n\xc3\n"
        found = rules().file_findings("t.txt", "file", data, None, [])
        self.assertEqual([k for k, r, _ in found if r == "UTF8"], [2, 3, 5, 6])


class InvalidBytesInBoundedMemory(unittest.TestCase):
    """R-H060-006/12: finding the invalid lines keeps one position per invalid line, not one per invalid byte."""

    def test_a_line_of_invalid_bytes_keeps_no_position_per_byte(self):
        """R-H060-006/12: 4194304 invalid bytes on one line are one UTF8 finding on line 1, judged under 64 MiB of peak allocation
        (about 24 MiB; over 190 MiB when a position is kept for every invalid byte)."""
        data = b"\xff" * 4194304
        tracemalloc.start()
        try:
            found = rules().file_findings("big.txt", "file", data, None, [])
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertEqual(found, [(1, "UTF8", "bytes that are not valid UTF-8")])
        self.assertLess(peak, 64 * 1048576)


class MaskMergesOverlaps(unittest.TestCase):
    def test_a_deny_span_overlapping_a_home_span_is_one_mask(self):
        """R-H060-010/9: a deny pattern that starts inside a home path and ends after it prints one `<masked>`, not two."""
        text = home("posix", sb.NAME, "/secret-file")
        pattern = sb.NAME[3:] + "/secret"
        self.assertEqual(rules().mask(text, [(1, pattern)]), "<masked>-file")

    def test_two_overlapping_deny_spans_are_one_mask(self):
        """R-H060-010/9: two deny patterns that overlap in the text print one `<masked>`."""
        self.assertEqual(rules().mask("docs/alpha-beta-gamma.md", [(1, "alpha-beta"), (2, "beta-gamma")]), "docs/<masked>.md")


class WaiverCountOfSevenThroughTheCommand(RulesRepo):
    def test_a_count_of_five_for_seven_findings_is_refused(self):
        """R-H060-025/3: 7 HOME findings of one file and a waiver of 5 exit 1, keep the findings and name the covers line; waived 0."""
        self.write("t.md", "".join("cd " + home("posix") + "\n" for _ in range(7)))
        (n,) = self.rulings_with(waiver("HOME", "t.md", 5))
        code, found, lines = self.finds_of()
        expect = [f"SCAN  t.md:{i}: HOME: account home path" for i in range(1, 6)]
        expect += ["SCAN  t.md: HOME: 2 more finding(s) not printed", f"SCAN  {sb.RULINGS_FILE}:{n}: waiver covers 5 finding(s), the file has 7"]
        self.assertEqual((code, found), (1, expect))
        self.assertEqual((counts(lines)["waived"], counts(lines)["gaps"]), (0, 7))


class LinkedIncrementFolder(RulesRepo):
    """R-H060-014/18, /19, /20: a link in place of the increment folder is a fault whether or not a record lies behind it."""

    def link_to(self, target):
        os.makedirs(os.path.join(self.root, sb.BATCH), exist_ok=True)
        os.symlink(target, os.path.join(self.root, sb.BATCH, sb.INC))
        return self.scan()

    def check(self, code, lines):
        self.assertEqual(code, 1)
        self.assertIn(f"SCAN  {sb.RULINGS_FILE}: is not a regular file", lines)
        self.assertEqual(counts(lines)["waived"], 0)

    @unittest.skipIf(os.name == "nt", "POSIX symbolic link")
    def test_a_dangling_link_is_a_fault(self):
        """R-H060-014/18: the increment folder is a link to nothing."""
        code, lines, _ = self.link_to(os.path.join(self.tmp, "nowhere"))
        self.check(code, lines)

    @unittest.skipIf(os.name == "nt", "POSIX symbolic link")
    def test_a_link_to_an_empty_folder_is_a_fault(self):
        """R-H060-014/19: the increment folder is a link to a folder that holds no record."""
        os.makedirs(os.path.join(self.tmp, "empty"))
        code, lines, _ = self.link_to(os.path.join(self.tmp, "empty"))
        self.check(code, lines)

    @unittest.skipIf(os.name == "nt", "POSIX symbolic link")
    def test_a_link_to_a_file_is_a_fault(self):
        """R-H060-014/20: the increment folder is a link to a regular file."""
        code, lines, _ = self.link_to(self.write(os.path.join("..", "plain.txt"), "x\n"))
        self.check(code, lines)


class RulingsPathAtTheRepositoryRoot(RulesRepo):
    """R-H060-014/21, /22: with the plan at the repository root (`--batch .`) the paths the scan builds (a rulings record, the plan in
    the base reason) never start with `./`. A gap inside the plan is the plan check's own text and names the plan as typed."""

    def test_a_rulings_gap_is_printed_without_a_dot_prefix(self):
        """R-H060-014/21: the rulings gap of `--batch .` is `inc-1/03-rulings.md:<n>: ...`."""
        self.write("00-increments.md", toy_full.PLAN)
        self.commit("plan at the root")
        self.write("inc-1/03-rulings.md", toy_full.RULINGS + "\nScan: HOME notes.md (1) no span here.\n")
        code, lines, _ = self.scan(batch=".")
        got = finds(lines)
        self.assertEqual(code, 1)
        self.assertTrue(any(x.startswith("SCAN  inc-1/03-rulings.md:") and x.endswith("not in the waiver form") for x in got), got)
        self.assertFalse(any("./" in x for x in got), got)

    def test_a_missing_plan_reason_is_printed_without_a_dot_prefix(self):
        """R-H060-014/22: the base reason of an uncommitted plan at the root names `00-increments.md`."""
        self.write("00-increments.md", toy_full.PLAN)
        code, lines, _ = self.scan(batch=".")
        got = finds(lines)
        self.assertEqual(code, 1)
        self.assertTrue(any(x.startswith("SCAN  base: 00-increments.md is in no commit") for x in got), got)


class PlanBaseUnderShowSignature(RulesRepo):
    """R-H060-001/19: log.showSignature=true with a signed plan commit prints verification text before the hash; the base is placed."""

    def sign_plan_commit(self):
        gnupg = os.path.join(self.tmp, "gnupg")
        os.makedirs(gnupg, mode=0o700)
        self.env["GNUPGHOME"] = gnupg
        raw = self.git("cat-file", "commit", "HEAD")
        head, _, message = raw.partition("\n\n")
        head += "\ngpgsig -----BEGIN PGP SIGNATURE-----\n \n bogus\n -----END PGP SIGNATURE-----"
        done = subprocess.run(toy.GIT + ("hash-object", "-t", "commit", "-w", "--stdin"), cwd=self.root, env=self.env, check=True,
                              input=(head + "\n\n" + message).encode("utf-8"), capture_output=True)
        new = done.stdout.decode("utf-8").strip()
        self.git("update-ref", "HEAD", new)
        self.git("config", "log.showSignature", "true")
        if self.git("log", "-1", "--format=%H").strip() == new:
            self.skipTest("this host's git prints no signature text on log (needs a gpg program on the PATH); nothing to guard")

    def test_the_base_is_placed_when_log_prints_a_signature_check(self):
        """R-H060-001/19: the scan places the base and passes although git log prints a signature check before the hash."""
        self.sign_plan_commit()
        code, lines, _ = self.scan()
        self.assertEqual((code, finds(lines)), (0, []), lines)


if __name__ == "__main__":
    unittest.main()
