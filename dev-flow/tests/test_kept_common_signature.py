"""R-H060-042 (git settings): `log.showSignature` true must not put signature text among the commits the checks read.

Why it matters: git prints the verification text of a signed commit before its hash when that setting is on; a check that takes every
output line of `git log` for a hash reads text as a commit, fails to place the base or reads no hand-back history, and does so only on
the machine of an operator who signs commits. The crafted signed commit is the one of increment h1's fixture
(test_scan_review_fixes.PlanBaseUnderShowSignature.sign_plan_commit, which skips when the host's git prints no signature text).
"""
import subprocess
import sys
import unittest

import kept_check_base as kb
import test_kept_common_folder as folder
import kept_common_support as sup
import test_scan_review_fixes as fixes


class ShowSignature(sup.CommonRepo):
    """The signed commit is the one whose log output the check reads."""

    def sign_head(self):
        """Replace HEAD by a copy that carries a bogus signature, with log.showSignature on (skips when git prints none)."""
        fixes.PlanBaseUnderShowSignature.sign_plan_commit(self)

    def test_the_base_is_placed_when_the_requirements_commit_is_signed(self):
        """R-H060-042/8: the commit that adds the requirements is signed; the base is still its parent and all three checks pass."""
        self.sign_head()
        first = self.git("rev-parse", "HEAD").strip()
        code = folder.TRACE.format(scripts=kb.SCRIPTS, batch=kb.BATCH, inc=kb.INC)
        run = subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=self.root, env=self.env, capture_output=True,
                             text=True, encoding="utf-8")
        self.assertEqual((run.returncode, run.stdout.strip()), (0, "|".join((self.base, first, folder.ANCHOR))), run.stderr)
        self.ready()
        for which in sup.WHICH:
            with self.subTest(which):
                code, lines, err = self.check(which)
                self.assertEqual((code, err), (0, ""), lines)
                self.assertEqual(sup.gap_lines(lines), [])

    def test_the_hand_back_history_is_read_when_the_last_commit_is_signed(self):
        """R-H060-042/9: the commit that adds the hand-back is signed; its history is still read and its Not run line carried."""
        self.ready()
        self.sign_head()
        code, lines, err = self.check("handbacks")
        self.assertEqual((code, err), (0, ""), lines)
        self.assertEqual(sup.gap_lines(lines), [], lines)

    def test_a_gap_is_still_found_when_the_last_commit_is_signed(self):
        """R-H060-042/9: with signed history, a hand-back whose Not run line the record lacks is a gap, not a silent pass."""
        self.ready(commit=False)
        self.write(f"{kb.INC_DIR}/04-validation.md", kb.valid_text("Something else was not exercised."))
        self.commit("record that carries another line")
        self.sign_head()
        code, lines, _ = self.check("handbacks")
        self.assertEqual(code, 1, lines)
        self.assertTrue([x for x in sup.gap_lines(lines) if "the line Not run is not in the Not run section" in x], lines)


if __name__ == "__main__":
    unittest.main()
