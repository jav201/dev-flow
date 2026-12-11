"""trace_check --stage E5 scope rules: the tests folder may not start with a dot (G-9) and source roots are normalised, `.` meaning every file
outside the tests folder (G-10). Each case is the toy plus ONE asserted change; each has a good twin."""
import sys
import unittest

import test_stage_checks as S


class DotTestsFolder(S.Toy, unittest.TestCase):
    def test_dot_component_is_a_usage_error(self):
        """TEST / G-9: `.git`, `.dev-flow/inc-1` and `./.hidden/x` each have a component that starts with `.`: exit 2 with the dot-component
        line, no PASS and no COUNTS (`--tests .git` made TEST read the repository's own commit messages as tests)."""
        for folder in (".git", ".dev-flow/inc-1", "./.hidden/x", "tests/.cache"):
            with self.subTest(tests=folder):
                code, out, err = self.e5("--tests", folder, "--counts")
                self.assertEqual(code, 2, out + err)
                self.assertIn("has a path component starting with '.'", err)
                self.assertNotIn("COUNTS", out)
                self.assertNotIn("PASS", out)

    def test_visible_tests_folders_pass(self):
        """TEST / G-9: the twins: `tests` and `./tests` pass the stage."""
        for folder in ("tests", "./tests"):
            with self.subTest(tests=folder):
                self.assertEqual(self.e5("--tests", folder)[0], 0)

    def test_reviewer_case_commit_messages_as_tests(self):
        """TEST / G-9 (stage): tests/ removed and committed, every requirement id named in the commit message, the runner given
        `--arg tests=.git`: TEST used to find the ids in `.git/COMMIT_EDITMSG` and the stage passed; now it fails on E5-trace."""
        ids = " ".join(S.toy.IDS)
        self.sh(list(S.toy.GIT) + ["rm", "-rq", "tests"])
        self.sh(list(S.toy.GIT) + ["commit", "-q", "-m", "drop the tests " + ids])
        argv = [sys.executable, "-X", "utf8", "-I", S.RUNNER, "--skill", S.SKILL, "--stage", "E5", "--workdir", self.root,
                "--arg", "req=" + self.req, "--arg", "base=" + self.t["base"], "--arg", "src=" + self.t["src"]]
        code, out, _ = self.sh(argv + ["--arg", "tests=.git"])
        self.assertNotEqual(code, 0, out)
        self.assertRegex(out, r"(?m)^FAIL E5-trace")
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        self.assertEqual(self.sh(argv + ["--arg", "tests=tests"])[0], 1)


class SourceRoots(S.Toy, unittest.TestCase):
    def test_equivalent_spellings_of_the_root_pass_like_the_plain_one(self):
        """SLICE / G-10: `./gaugekit` and `gaugekit/` are the folder `gaugekit`: the changed, named file is seen and the stage passes
        (`./gaugekit` used to see no file and fail `no file under ... changed`)."""
        for src in ("gaugekit", "./gaugekit", "gaugekit/", ".//gaugekit/"):
            with self.subTest(src=src):
                code, out, _ = self.trace("--stage", "E5", "--base", self.t["base"], "--src", src, "--counts")
                self.assertEqual(code, 0, out)
                self.assertNotRegex(out, r"(?m)^SLICE\s")

    def test_normalised_root_still_sees_an_unnamed_new_file(self):
        """SLICE / G-10: the twin of the above must not be vacuous: with an unnamed new file under gaugekit, `./gaugekit` and `gaugekit/`
        report it exactly as `gaugekit` does."""
        S.toy._write(self.root, "gaugekit/extra.py", "x = 1\n")
        for src in ("gaugekit", "./gaugekit", "gaugekit/"):
            with self.subTest(src=src):
                code, out, _ = self.trace("--stage", "E5", "--base", self.t["base"], "--src", src)
                self.assertEqual(code, 1, out)
                self.gap(out, "SLICE", "gaugekit/extra.py", "no requirement file names it")

    def test_dot_is_every_file_outside_the_tests_folder(self):
        """SLICE / G-10: `--src .` passes on the toy; an unnamed new file at the root is a SLICE gap, an unnamed new file under the
        tests folder is not (the tests folder is not source)."""
        base = ("--stage", "E5", "--base", self.t["base"], "--src", ".")
        self.assertEqual(self.trace(*base)[0], 0)
        S.toy._write(self.root, "tests/test_more.py", "def test_more():\n    pass\n")
        code, out, _ = self.trace(*base)
        self.assertEqual(code, 0, out)
        self.assertNotIn("test_more", out)
        S.toy._write(self.root, "stray.py", "x = 1\n")
        code, out, _ = self.trace(*base)
        self.assertEqual(code, 1, out)
        self.gap(out, "SLICE", "stray.py", "no requirement file names it")
        self.assertNotIn("test_more", out)

    def test_dot_root_with_a_dotted_spelling_of_the_tests_folder(self):
        """SLICE / G-10: `--tests ./tests` is the folder `tests`: with `--src .` a new unnamed file under it is not source (an unnormalised
        `./tests` would not exclude it)."""
        S.toy._write(self.root, "tests/test_more.py", "def test_more():\n    pass\n")
        for tests in ("tests", "./tests", "tests/"):
            with self.subTest(tests=tests):
                code, out, _ = self.trace("--stage", "E5", "--base", self.t["base"], "--src", ".", "--tests", tests)
                self.assertEqual(code, 0, out)
                self.assertNotIn("test_more", out)

    def test_legacy_mode_keeps_the_raw_root(self):
        """SLICE / G-10 (legacy, unchanged): without --stage a root spelled `./gaugekit` is not normalised: the toy exits 0 with no SLICE
        line (as before G-10), and an unnamed new file under it is NOT reported there while `gaugekit` reports it. Pinned so a later
        change of the legacy mode is a decision, not an accident."""
        legacy = ("--base", self.t["base"], "--src")
        code, out, _ = self.trace(*legacy, "./gaugekit")
        self.assertEqual(code, 0, out)
        self.assertNotRegex(out, r"(?m)^SLICE\s")
        S.toy._write(self.root, "gaugekit/extra.py", "x = 1\n")
        self.assertEqual(self.trace(*legacy, "./gaugekit")[0], 0)
        code, out, _ = self.trace(*legacy, "gaugekit")
        self.assertEqual(code, 1, out)
        self.gap(out, "SLICE", "gaugekit/extra.py")


    def test_legacy_dot_is_not_every_file(self):
        """SLICE / O-3 (V-2, legacy): without --stage, `--src .` and `--src ./` read as before I2 (no file is `.` or under `./`): the
        toy plus an untracked unnamed file exits 0 with `0 gap(s)`. The strict twin: under --stage the same file is a SLICE gap."""
        S.toy._write(self.root, "notes.txt", "x\n")
        for src in (".", "./"):
            with self.subTest(src=src):
                code, out, _ = self.trace("--base", self.t["base"], "--src", src)
                self.assertEqual(code, 0, out)
                self.assertIn("0 gap(s)", out)
        code, out, _ = self.trace("--stage", "E5", "--base", self.t["base"], "--src", ".")
        self.assertEqual(code, 1, out)
        self.gap(out, "SLICE", "notes.txt", "no requirement file names it")


class EvidenceInTrace(S.Toy, unittest.TestCase):
    """trace_check's own EVID step keeps the lax rule of T.committed (wildcards and folders match committed files); valid_check owns the
    strict one (G-11). Pinned so the two cannot drift unnoticed."""

    def cite(self, path):
        self.edit(self.inc + "/04-validation.md", lambda t: t.replace("`evidence/green.txt`.", f"`evidence/green.txt`, `{path}`."))
        return self.e5()

    def test_wildcard_matching_a_committed_file_passes_the_trace(self):
        """EVID / F-R2 (unchanged): `evidence/*.txt` matches a committed file: no EVID gap in trace_check (valid_check refuses it, G-11)."""
        self.assertEqual(self.cite("evidence/*.txt")[0], 0)

    def test_wildcard_matching_nothing_is_a_trace_gap(self):
        """EVID / F-R2: the twin: `evidence/*.log` matches no committed file: EVID gap, exit 1."""
        code, out, _ = self.cite("evidence/*.log")
        self.assertEqual(code, 1, out)
        self.gap(out, "EVID", "evidence/*.log", "not committed")


if __name__ == "__main__":
    unittest.main()
