"""R-H060-042 (working folder and git settings): the base and every file the checks read are the same from a subfolder and under `diff.relative`.

Why it matters: the stage runner runs from the top level but an operator runs a check from wherever the shell is; a path read relative
to the working folder, or a diff cut to it, makes the same increment pass in one place and fail (or worse, pass with nothing read)
in another. Each test compares the output from the top level with the output from a folder below it, and also asserts that what the
check had to read shows in both, so two equally blind runs cannot agree by accident.
"""
import os
import subprocess
import sys
import unittest

import kept_check_base as kb
import scan_check_base
import kept_common_support as sup

TRACE = "import sys; sys.path.insert(0, {scripts!r}); import stage_trace; print('|'.join(stage_trace.increment_base({batch!r}, {inc!r})))"
REMOVED_TEST = (f"TESTS  {kb.TESTS}/test_dial.py::Dial.test_gone: removed since the increment base with no line Removed in "
                f"{kb.INC_DIR}/03-rulings.md")
GONE = "\n    def test_gone(self):\n        self.assertTrue(True)\n"
ANCHOR = f"{kb.INC_DIR}/01-requirements.md"


class Folder(sup.CommonRepo):
    """Placement and reads from a folder below the top level."""

    def trace_base(self, sub):
        """Run stage_trace.increment_base from the folder `sub`; -> (exit code, its output line, standard error)."""
        code = TRACE.format(scripts=kb.SCRIPTS, batch=f"../{kb.BATCH}", inc=kb.INC)
        run = subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=os.path.join(self.root, sub), env=self.env,
                             capture_output=True, text=True, encoding="utf-8")
        return run.returncode, run.stdout.strip(), run.stderr

    def expected_base(self):
        """What the placement must give for the toy increment: the base, the commit that adds the requirements, the anchor."""
        return "|".join((self.base, self.git("rev-parse", "HEAD").strip(), ANCHOR))

    def same_from(self, which, sub):
        """The output from the folder `sub` equals the output from the top level; -> that output's lines."""
        top = self.check(which)
        below = self.from_folder(which, sub)
        self.assertEqual(below[:2], top[:2], below)
        self.assertEqual(below[2], top[2])
        return top[1]

    def test_the_base_is_the_same_from_a_subfolder(self):
        """R-H060-042/1: the requirements path reaches git as a path from the top level, so a folder below it still finds the commit."""
        for sub in (kb.SRC, kb.TESTS):
            with self.subTest(sub):
                self.assertEqual(self.trace_base(sub), (0, self.expected_base(), ""))

    def test_the_base_is_the_same_under_diff_relative(self):
        """R-H060-042/2: with diff.relative true, the diff that tells an add from a move is not cut to the working folder."""
        self.git("config", "diff.relative", "true")
        for sub in (kb.SRC, kb.TESTS):
            with self.subTest(sub):
                self.assertEqual(self.trace_base(sub), (0, self.expected_base(), ""))

    def test_the_guards_file_of_the_work_tree_is_read_from_the_top_level(self):
        """R-H060-042/3: from a folder below the top level the guards file is still found and its guard still runs."""
        self.ready(commit=False)
        self.write(kb.GUARDS, kb.guards_text(kb.guard("dial", "test_dial.py")))
        self.commit("guard")
        lines = self.same_from("guards", kb.SRC)
        self.assertEqual(scan_check_base.counts(lines)["guards"], 1, lines)

    def test_the_guards_file_at_the_base_is_read_from_the_top_level(self):
        """R-H060-042/4: a guard of the base file that is gone is found from a folder below, as from the top level."""
        self.rebase({kb.GUARDS: kb.guards_text(kb.guard("word-rules", "test_dial.py"))})
        self.ready()
        lines = self.same_from("guards", kb.SRC)
        self.assertEqual(scan_check_base.counts(lines)["guards_removed"], 1, lines)
        self.assertEqual(len(sup.gap_lines(lines)), 1, lines)

    def test_the_changed_files_are_listed_from_the_top_level(self):
        """R-H060-042/5: a changed source file is selected from any folder and under diff.relative (mutant: lists relative to it)."""
        self.pass_state()
        for sub, relative in ((kb.SRC, False), (kb.TESTS, False), (kb.TESTS, True), (kb.SRC, True)):
            with self.subTest(sub=sub, relative=relative):
                self.git("config", "diff.relative", "true" if relative else "false")
                lines = self.same_from("tests", sub)
                counts = scan_check_base.counts(lines)
                self.assertEqual((counts["changed"], counts["importers"]), (1, 1), lines)

    def test_a_test_file_at_the_base_is_read_from_the_top_level(self):
        """R-H060-042/6: a test that the base holds and the work tree dropped is found from a folder below (mutant: reads it relative)."""
        self.rebase({f"{kb.TESTS}/test_dial.py": kb.DIAL_TEST + GONE})
        self.ready(commit=False)
        self.write(f"{kb.TESTS}/test_dial.py", kb.DIAL_TEST)
        self.commit("drop a test")
        for sub in (kb.SRC, kb.TESTS):
            with self.subTest(sub):
                lines = self.same_from("tests", sub)
                self.assertIn(REMOVED_TEST, lines)

    def test_the_committed_hand_backs_are_listed_from_the_top_level(self):
        """R-H060-042/7: a hand-back deleted from the work tree is still found in the commit from a folder below (mutant: lists relative):
        its missing line is printed, and with no other hand-back file the no-hand-back line too (R-H060-046/10)."""
        self.ready()
        os.remove(os.path.join(self.root, kb.INC_DIR, "handback-implementer.md"))
        for sub in (kb.SRC, kb.INC_DIR):
            with self.subTest(sub):
                top = self.check("handbacks")
                below = self.run_check("handbacks", "--batch", os.path.relpath(kb.BATCH, sub), "--inc", kb.INC,
                                       cwd=os.path.join(self.root, sub))
                self.assertEqual(below, top)
                self.assertEqual([x for x in top[1] if x.startswith("HANDBACK")][0].split(": ", 1)[1], "is missing from the work tree")
                self.assertTrue([x for x in top[1] if "no hand-back file" in x], top[1])


if __name__ == "__main__":
    unittest.main()
