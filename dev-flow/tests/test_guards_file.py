"""The guards file of the work tree and of the increment base as a file (R-H060-028, the file-level reasons): missing, link, size, bytes,
a key written twice, nesting, the folder .dev-flow as a link, the base copy. A fault runs no guard and judges no removal."""
import json
import os
import shutil
import stat
import unittest

from guards_base import GUARDS, GuardsRepo, MISSING, marker, passing

SIZE = 1048576
AT_BASE = f"GUARD  {GUARDS} at the increment base: "
HERE = f"GUARD  {GUARDS}: "
ZERO = {"guards": 0, "guard_tests": 0, "guards_removed": 0}


def padded(total):
    """A valid guards file of exactly `total` bytes: an empty list, then spaces."""
    text = b'{"guards": []}'
    return text + b" " * (total - len(text))


class WorkTree(GuardsRepo):
    def setUp(self):
        super().setUp()
        self.ready(marker("probe"))

    def only(self, reason, where=HERE):
        """The check fails with exactly this one gap line, runs no guard and counts none."""
        code, gaps = self.gap_lines()
        self.assertEqual((code, gaps), (1, [where + reason]))
        self.assertEqual(self.ran(), [], "a guards file with a fault runs no guard")
        self.assertEqual(self.counts(), ZERO)

    def test_a_missing_guards_file_fails_and_shows_the_form_to_write(self):
        """R-H060-028/1, R-H060-028/2: a repository with no guards file is not a repository with no guards, and the line says what to write."""
        os.remove(os.path.join(self.root, GUARDS))
        self.only(MISSING)

    def test_a_guards_file_that_is_a_symbolic_link_is_not_read(self):
        """R-H060-028/3: a link could point at a file outside the repository."""
        self.write("elsewhere.json", json.dumps({"guards": [passing("a")]}))
        os.remove(os.path.join(self.root, GUARDS))
        os.symlink("../elsewhere.json", os.path.join(self.root, GUARDS))
        self.only("is not a regular file")

    def test_a_guards_file_that_is_a_folder_or_a_fifo_is_not_a_regular_file(self):
        """R-H060-028/3: the same reason for any file kind that is not regular, and a FIFO is never opened (it would block)."""
        path = os.path.join(self.root, GUARDS)
        os.remove(path)
        os.mkdir(path)
        self.only("is not a regular file")
        if not hasattr(os, "mkfifo"):  # Windows has no FIFO in its file system; the folder case above still runs there
            return
        os.rmdir(path)
        os.mkfifo(path)
        self.only("is not a regular file")

    def test_a_guards_file_over_the_size_limit_is_not_read_and_one_at_the_limit_is(self):
        """R-H060-028/4: the limit is 1048576 bytes, so the file of 1048577 is refused and the file of 1048576 reads."""
        self.write(GUARDS, padded(SIZE + 1))
        self.only("exceeds the 1048576-byte size limit")
        self.write(GUARDS, padded(SIZE))
        self.assertEqual(self.gap_lines(), (0, []))

    def test_a_guards_file_that_is_not_utf_8_is_not_decoded_with_replacement(self):
        """R-H060-028/5: a replacement character would let a damaged file read as a good one."""
        self.write(GUARDS, b'{"guards": [], "note": "\xff"}')
        self.only("is not UTF-8 JSON")
        self.write(GUARDS, b'{"guards": []}\xff')
        self.only("is not UTF-8 JSON")

    def test_a_key_written_twice_is_refused_and_not_resolved_to_the_last(self):
        """R-H060-028/6: two keys of one name mean two readings of the file; none is chosen."""
        self.write(GUARDS, '{"guards": [], "guards": []}')
        self.only('writes the key "guards" twice')

    def test_a_guards_file_nested_100000_levels_is_a_reason_and_no_error(self):
        """R-H060-028/7: the reader's own recursion error must not end the check with a traceback."""
        self.write(GUARDS, b"[" * 100000)
        self.only("is nested too deep to be read")

    def test_a_guards_file_with_no_valid_json_is_a_reason(self):
        """R-H060-028 (reason `is not UTF-8 JSON`): text that is no JSON at all has the same reason as one that is no UTF-8."""
        self.write(GUARDS, "guards: none")
        self.only("is not UTF-8 JSON")

    def test_a_folder_dev_flow_that_is_a_link_is_not_followed(self):
        """R-H060-028/15: the guards file is reached through each folder of its path; a link on the way is a file that is not regular."""
        self.write("store/guards.json", json.dumps({"guards": [passing("a")]}))
        shutil.rmtree(os.path.join(self.root, ".dev-flow"))
        os.symlink("store", os.path.join(self.root, ".dev-flow"))
        self.only("is not a regular file")

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                     "a superuser reads a file whatever its mode, and mode 000 does not make a file unreadable on Windows")
    def test_a_guards_file_that_cannot_be_read_is_a_reason(self):
        """R-H060-028 (reason `cannot be read`): a file the user cannot read is refused with its own reason, no error."""
        path = os.path.join(self.root, GUARDS)
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, stat.S_IRUSR | stat.S_IWUSR)
        self.only("cannot be read")


class AtBase(GuardsRepo):
    """The guards file of the increment base, read from the base commit: a missing one is no guard, a faulty one is a gap."""

    def start(self, **kwargs):
        self.history(**kwargs)
        self.ready(marker("probe"))

    def only(self, reason):
        code, gaps = self.gap_lines()
        self.assertEqual((code, gaps), (1, [AT_BASE + reason]))
        self.assertEqual(self.ran(), [], "a base guards file with a fault runs no guard")
        self.assertEqual(self.counts(), ZERO)

    def test_a_base_guards_file_out_of_form_is_a_gap_and_not_an_empty_list(self):
        """R-H060-028/14: read as an empty list, a damaged base would let every removal pass."""
        self.start(guards='{"guards": {}}')
        self.only('must be a JSON object with exactly the key "guards", a list')

    def test_a_base_guards_file_that_is_a_link_is_not_read(self):
        """R-H060-028/14: the base blob is read as a regular blob only; a link in the commit is `is not a regular file`."""
        self.start(link="elsewhere.json")
        self.only("is not a regular file")

    def test_a_base_guards_file_over_the_size_limit_is_not_read(self):
        """R-H060-028/14: the size limit holds for the blob at the base as for the file."""
        self.start(guards=padded(SIZE + 1))
        self.only("exceeds the 1048576-byte size limit")

    def test_a_base_guards_file_that_is_not_utf_8_is_a_gap(self):
        """R-H060-028/14: no replacement decoding at the base either."""
        self.start(guards=b'{"guards": [], "note": "\xff"}')
        self.only("is not UTF-8 JSON")

    def test_a_base_guards_file_that_writes_a_key_twice_is_a_gap(self):
        """R-H060-028/14: a base the file cannot be read from names the key written twice, as the work tree does."""
        self.start(guards='{"guards": [], "guards": []}')
        self.only('writes the key "guards" twice')

    def test_a_missing_base_guards_file_means_no_guard_at_the_base(self):
        """R-H060-028/14: twin: a repository that had no guards file at the base is no fault; the guards of the work tree run."""
        self.start()
        self.assertEqual(self.gap_lines(), (0, []))
        self.assertEqual(self.ran(), ["probe"])
        self.assertEqual(self.counts(), {"guards": 1, "guard_tests": 1, "guards_removed": 0})


if __name__ == "__main__":
    unittest.main()
