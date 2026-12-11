"""valid_check.py and the record's commit (REC-3, REC-4; F1, F12): the record 04-validation.md must be in the HEAD commit as a regular file
and identical to the file on disk. Each known-bad has its known-good twin: the same project with the record committed."""
import os
import unittest

import test_stage_checks as S
from test_stage_valid import REC, ValidBase

GIT = list(S.toy.GIT)


class RecordCommit(ValidBase, unittest.TestCase):
    def path(self):
        return os.path.join(self.root, self.inc, REC)

    def test_committed_unchanged_record_passes(self):
        """REC-3 / F1 (twin): the toy's committed, unchanged record passes with no commit gap."""
        code, out, _ = self.valid()
        self.assertEqual(code, 0, out)
        self.assertNotIn("commit", out)

    def test_edited_after_commit_fails_and_passes_once_committed(self):
        """REC-4 / F12: a record edited on disk after its commit differs from it; committing the edit makes the same file pass."""
        self.edit(self.inc + "/" + REC, lambda t: t.replace("5/5 killed.", "5/5 killed, twice."))
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", REC, "differs from its commit: commit it, then run the stage")
        self.commit_only(self.inc + "/" + REC)
        self.assertEqual(self.valid()[0], 0)

    def test_never_committed_record_fails_and_passes_once_committed(self):
        """REC-3 / F1: a record that exists but was never committed is `not committed`; committing it makes it pass."""
        self.sh(GIT + ["rm", "-q", "--cached", self.inc + "/" + REC])
        self.sh(GIT + ["commit", "-q", "-m", "drop the record"])
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", REC, "is not committed")
        self.assertNotIn("differs from its commit", out)
        self.sh(GIT + ["add", self.inc + "/" + REC])
        self.sh(GIT + ["commit", "-q", "-m", "restore the record"])
        self.assertEqual(self.valid()[0], 0)

    def test_staged_but_not_committed_fails(self):
        """REC-3 / F1: a record staged but not committed does not count: it is `not committed` (twin: the commit above passes)."""
        self.sh(GIT + ["rm", "-q", "--cached", self.inc + "/" + REC])
        self.sh(GIT + ["commit", "-q", "-m", "drop the record"])
        self.sh(GIT + ["add", self.inc + "/" + REC])
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", REC, "is not committed")

    def test_symbolic_link_in_the_commit_fails(self):
        """REC-3 / F1: a record that is a symbolic link in the commit is `not a regular file in the commit`, whatever it points at."""
        target = os.path.join(self.root, self.inc, "record-copy.md")
        os.replace(self.path(), target)
        try:
            os.symlink("record-copy.md", self.path())
        except (OSError, NotImplementedError):
            self.skipTest("this platform cannot create a symbolic link")
        self.sh(GIT + ["add", "-A"])
        self.sh(GIT + ["commit", "-q", "-m", "record as a link"])
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", REC, "is not a regular file in the commit")

    def test_other_gaps_are_still_reported_with_the_commit_gap(self):
        """REC-4 / F12: an uncommitted edit that also breaks a section reports both the section gap and the commit gap."""
        self.edit(self.inc + "/" + REC, lambda t: t.split("## Not run")[0])
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", "section Not run is missing")
        self.gap(out, "VALID", REC, "differs from its commit")


    def test_executable_record_in_the_commit_is_a_regular_file(self):
        """REC-3 / F1: a record committed with the executable bit is still a regular file: no commit gap (a mode that is not a link
        must not be refused)."""
        os.chmod(self.path(), 0o755)
        self.sh(GIT + ["update-index", "--chmod=+x", self.inc + "/" + REC])
        self.sh(GIT + ["commit", "-q", "-m", "record with the executable bit"])
        code, out, _ = self.valid()
        self.assertEqual(code, 0, out)
        self.assertNotIn("regular file", out)

    def test_missing_record_is_a_gap(self):
        """REC-3 / F1: no 04-validation.md beside the requirements is the gap `is missing`, exit 1, never a crash or a pass."""
        os.remove(self.path())
        code, out, err = self.valid()
        self.assertEqual((code, err), (1, ""), out)
        self.gap(out, "VALID", REC, "is missing")


if __name__ == "__main__":
    unittest.main()
