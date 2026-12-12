"""DF-2 L1 and L2, the two leftovers of the DF-1 verification. L1: a batch spelled through a relative link is placed, and a link that
leaves the repository is `is outside the repository`. L2: a suite whose status line says it failed is `the suite run failed`, never
"shows no count"; a suite file nested too deep is `is nested too deep to be read`, not "is not UTF-8 JSON"."""
import os
import sys
import tempfile
import unittest

from test_stage_base import BATCH, Repo, cli

import suite_check  # noqa: E402


class RelativeLink(Repo):
    def link(self, name, target):
        os.symlink(target, os.path.join(self.root, name))

    def test_l1_a_relative_link_to_the_batch_is_placed(self):
        """L1 twin: `gadgets` is a link to the batch folder inside the repository; the base is the one the plain spelling gives."""
        self.full()
        self.link("gadgets", BATCH)
        code, out, err = cli(self.root, "--batch", "gadgets", "--inc", "inc-1", "--", "--stage", "E4")
        self.assertIn(f"{self.t['inc_base']} (parent of {self.t['base']}", out.splitlines()[0], out + err)

    def test_l1_a_relative_link_leaving_the_repository_is_a_gap(self):
        """L1: the same spelling, the link pointing outside the repository, is named as such and gives no base."""
        self.full()
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        self.link("away", other.name)
        gap = self.gap_of("--batch", "away", "--inc", "inc-1", "--", "--stage", "E4")
        self.assertIn("is outside the repository", gap)


class SuiteMessages(unittest.TestCase):
    def run_printing(self, form, lines, code=1):
        script = "import sys\n" + "".join(f"print({x!r}, file=sys.stderr)\n" for x in lines) + f"sys.exit({code})"
        stream = "stdout" if form == "pytest" else "stderr"
        return suite_check.run_suite([sys.executable, "-c", script], form, stream, 30)[3]

    def test_l2_a_failed_unittest_status_is_a_failed_run(self):
        gaps = self.run_printing("unittest", ["Ran 3 tests in 0.1s", "", "FAILED (failures=1)"])
        self.assertTrue(any(g.startswith("the suite run failed: unittest's status line is `FAILED`") for g in gaps), gaps)
        self.assertFalse(any("shows no count" in g for g in gaps), gaps)

    def test_l2_a_passing_status_is_no_failed_run(self):
        """L2 twin: the same run with an `OK` line and exit 0 has no gap."""
        gaps = self.run_printing("unittest", ["Ran 3 tests in 0.1s", "", "OK"], code=0)
        self.assertEqual(gaps, [])

    def test_l2_a_run_with_no_count_still_shows_no_count(self):
        gaps = self.run_printing("unittest", ["nothing here"], code=0)
        self.assertTrue(any("shows no count" in g for g in gaps), gaps)
        self.assertFalse(any("the suite run failed" in g for g in gaps), gaps)

    def test_l2_a_suite_file_nested_too_deep(self):
        """L2: a file nested past the interpreter's limit is `is nested too deep to be read`; twin: plain bad JSON stays `is not UTF-8 JSON`."""
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "suite.json")
            for text, want in (("[" * 100000, "is nested too deep to be read"), ("{", "is not UTF-8 JSON")):
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
                self.assertEqual(suite_check.read_suite(path), (None, want))


if __name__ == "__main__":
    unittest.main()
