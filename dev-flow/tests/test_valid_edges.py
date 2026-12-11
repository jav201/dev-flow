"""valid_check.py edges (E5-3, F-R2, J-5): the reviewer's placeholder record, HTML comments (refused by the closed line grammar), the
evidence rule (`..`, staged but not committed, missing) and the usage errors. Each bad record is the toy's record plus ONE asserted edit;
each has a good twin."""
import os
import subprocess
import sys
import tempfile
import unittest

import test_stage_checks as S
from test_stage_valid import REC, VALID, ValidBase, body

PLACEHOLDER = """\
## Verdict
Not yet run; expected PASS.
## Runs
None so far; transcripts will go in `evidence/../01-requirements.md`.
## Mutant score
0/5 killed (planned 2026-10/12).
## Review verdicts
TBD
## Not run
{not_run}
"""
RUNS_OLD = "`evidence/green.txt`."


class Placeholder(ValidBase, unittest.TestCase):
    def run_placeholder(self, not_run, fault="starts with a placeholder"):
        self.rec(lambda t: PLACEHOLDER.format(not_run=not_run))
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", "section Verdict", "does not start with PASS or FAIL")
        self.gap(out, "VALID", "section Mutant score", "N/M")
        self.gap(out, "VALID", "section Review verdicts", "does not start with PASS, BLOCKED or FAIL")
        self.gap(out, "VALID", "section Not run", fault)
        self.gap(out, "VALID", "cites evidence/../01-requirements.md", "'..'")
        self.assertEqual(self.counts(out), {"sections": 1, "evidence": 1})
        return out

    def test_placeholder_record_fails_each_section_and_the_dotdot_path(self):
        """E5-3 / F-R2 (F21), twin: a record of placeholders passed every check once; now each broken section has its VALID line, the
        `..` evidence path has its own, the one honest section (Runs) is counted and the run exits 1 (5 gaps)."""
        out = self.run_placeholder("fill in the list")
        self.assertEqual(sum(1 for x in out.splitlines() if x.startswith("VALID")), 5)
        self.assertTrue(out.splitlines()[-1].endswith("1 of 5 sections, 1 evidence path(s), 5 gap(s) · FAIL"), out)

    def test_placeholder_record_with_a_comment_is_refused_besides(self):
        """E5-3 / J-3 (known-bad of the same record): the Not run body is the comment `<!-- fill in -->`: the grammar refuses the line
        with its number (line 10, the record's last) in addition to the five gaps of the twin; nothing is stripped, so Not run is
        judged as a refused line (L-1), not as a placeholder and not as `no body`."""
        out = self.run_placeholder("<!-- fill in -->", "does not start with a plain line")
        self.gap(out, "VALID", REC + ":10:", "reads as a tag, a comment or a link")
        self.assertEqual(sum(1 for x in out.splitlines() if x.startswith("VALID")), 6)


class Comments(ValidBase, unittest.TestCase):
    def test_comment_is_refused_where_it_stands(self):
        """E5-3 / J-3 (was: a comment hides a body): a body that is only an HTML comment, on one line or over several, is a refused line
        with its number; no comment is stripped any more, so nothing hides. Each has a twin: a plain body that is a placeholder fails as
        a placeholder, and the toy's real line passes."""
        self.refused(body("Not run", "<!-- fill in -->"), "reads as a tag, a comment or a link", line=21)
        self.setUp()
        self.refused(lambda t: t.replace("The hardware panel was not exercised.", "<!--\nThe hardware panel\nwas not exercised.\n-->"),
                     "reads as a tag, a comment or a link", line=21)
        self.setUp()
        self.bad(body("Not run", "fill in the list"), "Not run", "starts with a placeholder")

    def test_comment_around_a_whole_section_is_refused(self):
        """E5-3 / J-3 (was: a comment hides a whole section): `<!--` before `## Not run` and `-->` after it is refused at the opener's
        line (the reader of the page would see no section; the record no longer decides that alone); the twin without the comment is
        the toy and passes."""
        self.refused(lambda t: t.replace("## Not run\n", "<!--\n## Not run\n").rstrip("\n") + "\n-->\n",
                     "reads as a tag, a comment or a link", line=19)

    def test_comment_before_the_verdict_is_refused(self):
        """E5-3 / J-3: a comment before the real verdict line is a refused line (the first non-blank line would be the comment);
        the twin, a plain note after PASS on the same line, passes."""
        self.refused(lambda t: t.replace("## Verdict\n\nPASS", "## Verdict\n\n<!-- reviewed -->\nPASS"),
                     "reads as a tag, a comment or a link", line=5)
        self.setUp()
        self.good(lambda t: t.replace("## Verdict\n\nPASS", "## Verdict\n\nPASS (reviewed)"))


class Evidence(ValidBase, unittest.TestCase):
    def cite(self, extra):
        return lambda t: t.replace(RUNS_OLD, f"`evidence/green.txt`, {extra}.")

    def test_dotdot_path(self):
        """E5-3 / F-R2: an evidence path with `..` can reach outside the record's folder; it is a gap even if the file exists."""
        self.rec(self.cite("`evidence/../../README.md`"))
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", "cites evidence/../../README.md", "'..'")
        self.assertEqual(self.counts(out)["evidence"], 2)

    def test_staged_not_committed(self):
        """E5-3 / F-R2: a file `git add`-ed but not committed is not in HEAD; citing it is a gap, the committed one is not."""
        S.toy._write(self.root, self.inc + "/evidence/staged.txt", "5 passed\n")
        self.sh(list(S.toy.GIT) + ["add", self.inc + "/evidence/staged.txt"])
        self.rec(self.cite("`evidence/staged.txt`"))
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", "cites evidence/staged.txt", "not committed")
        self.assertNotIn("cites evidence/green.txt", out)

    def test_committed_second_path_passes(self):
        """E5-3 / F-R2: the twin of the staged case: the same file once committed passes and is counted."""
        S.toy._write(self.root, self.inc + "/evidence/second.txt", "5 passed\n")
        self.sh(list(S.toy.GIT) + ["add", "-A"])
        self.sh(list(S.toy.GIT) + ["commit", "-q", "-m", "more evidence"])
        self.rec(self.cite("`evidence/second.txt`"))
        code, out, _ = self.valid()
        self.assertEqual((code, self.counts(out)), (0, {"sections": 5, "evidence": 2}), out)

    def test_nonexistent_path(self):
        """E5-3 / F-R2: a cited path that exists nowhere is not committed."""
        self.rec(self.cite("`evidence/nope.txt`"))
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", "cites evidence/nope.txt", "not committed")


class Resolution(ValidBase, unittest.TestCase):
    def cite(self, extra):
        return lambda t: t.replace(RUNS_OLD, f"`evidence/green.txt`, {extra}.")

    def test_exact_file_paths_pass_from_either_base(self):
        """E5-3 / G-11: the twins: an exact committed file, cited relative to the record's folder or to the repository root, passes."""
        for good in ("`.dev-flow/inc-1/evidence/green.txt`", "`evidence/green.txt`"):
            with self.subTest(good=good):
                self.setUp()
                self.rec(self.cite(good))
                self.assertEqual(self.valid()[0], 0, good)

    def test_folder_and_wildcard_citations_are_refused(self):
        """E5-3 / G-11 (was known-good under F-R2): a folder that holds committed files, or a wildcard that matches one, is not
        one committed file (a folder or a pattern vouches for nothing in particular); each is a gap with exit 1."""
        for bad in ("evidence/", "evidence/*", "evidence/*.txt", "*/evidence/*", "evidence/gre?n.txt", "evidence/[g]reen.txt",
                    ".dev-flow/inc-1/evidence/", "evidence/*.log"):
            with self.subTest(bad=bad):
                self.setUp()
                self.rec(self.cite(f"`{bad}`"))
                code, out, _ = self.valid()
                self.assertEqual(code, 1, out)
                self.gap(out, "VALID", f"cites {bad}", "which is not one committed file")

    def test_each_wildcard_character_matching_nothing_is_still_one_file_refused(self):
        """E5-3 / G-11: `?` and `[` are wildcards in their own right, also when they match no file (a check that only tried the match would
        call the path `not committed` and accept it once such a file appeared)."""
        for bad in ("evidence/gre?n.log", "evidence/[z]reen.txt", "evidence/*.log"):
            with self.subTest(bad=bad):
                self.setUp()
                self.rec(self.cite(f"`{bad}`"))
                code, out, _ = self.valid()
                self.assertEqual(code, 1, out)
                self.gap(out, "VALID", f"cites {bad}", "which is not one committed file")

    def test_paths_that_match_nothing_are_not_committed(self):
        """E5-3 / F-R2, G-11: a path under another prefix and a folder with no committed file are `not committed` (a different gap
        from the folder/wildcard one)."""
        for bad in ("other/evidence/green.txt", "evidence/empty.txt"):
            with self.subTest(bad=bad):
                self.setUp()
                self.rec(self.cite(f"`{bad}`"))
                code, out, _ = self.valid()
                self.assertEqual(code, 1, out)
                self.gap(out, "VALID", f"cites {bad}", "which is not committed")

    def test_record_that_is_not_utf8(self):
        """E5-3 / F-R2: a record whose bytes are not UTF-8 cannot be read; it is a gap (exit 1), never a pass or a traceback."""
        with open(os.path.join(self.root, self.inc, REC), "wb") as f:
            f.write(b"## Verdict\n\n\xff\xfe PASS\n")
        code, out, err = self.valid()
        self.assertEqual(code, 1, out + err)
        self.gap(out, "VALID", REC, "not valid UTF-8")
        self.assertNotIn("Traceback", err)


class EmptyEvidence(ValidBase, unittest.TestCase):
    def commit_file(self, name, text):
        S.toy._write(self.root, self.inc + "/evidence/" + name, text)
        self.sh(list(S.toy.GIT) + ["add", "-A"])
        self.sh(list(S.toy.GIT) + ["commit", "-q", "-m", "evidence " + name])
        self.rec(lambda t: t.replace(RUNS_OLD, f"`evidence/green.txt`, `evidence/{name}`."))

    def stage(self):
        argv = [sys.executable, "-X", "utf8", "-I", S.RUNNER, "--skill", S.SKILL, "--stage", "E5", "--workdir", self.root,
                "--arg", "req=" + self.req, "--arg", "base=" + self.t["base"], "--arg", "src=" + self.t["src"]]
        return self.sh(argv)

    def test_empty_committed_file_is_a_gap(self):
        """E5-3 / H-4 (F21): a record that cites a committed file of zero bytes (a transcript nobody wrote) passes as evidence unless
        the size is read: exit 1 with `cites ... which is an empty file`, and the one honest citation is still counted."""
        self.commit_file("empty.txt", "")
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", "cites evidence/empty.txt", "which is an empty file")
        self.assertNotIn("cites evidence/green.txt", out)
        self.assertEqual(self.counts(out)["evidence"], 2)

    def test_one_byte_file_passes(self):
        """E5-3 / H-4: the twin: a committed file of one byte is not empty; the size test is zero, not a quality judgement (a file
        holding only a newline passes: a LIMIT)."""
        self.commit_file("one.txt", "x")
        code, out, _ = self.valid()
        self.assertEqual((code, self.counts(out)), (0, {"sections": 5, "evidence": 2}), out)

    def test_stage_fails_on_the_empty_file_and_passes_on_the_one_byte_one(self):
        """E5-3 / H-4 (stage): through the runner, E5 fails on `E5-valid` when the record cites the empty file; the same stage passes
        with the one-byte file."""
        self.commit_file("empty.txt", "")
        code, out, _ = self.stage()
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL E5-valid")
        self.assertIn("which is an empty file", out)
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)
        self.setUp()
        self.commit_file("one.txt", "x")
        self.assertEqual(self.stage()[0], 0)


@unittest.skipUnless(hasattr(os, "symlink"), "no os.symlink on this platform")
class RegularEvidence(ValidBase, unittest.TestCase):
    """I-1 (F21): evidence must be a regular file entry. Link cases skip where the platform cannot create links."""
    commit_file = EmptyEvidence.commit_file

    def commit_link(self, name, target):
        try:
            os.symlink(target, os.path.join(self.root, self.inc, "evidence", name))
        except (OSError, NotImplementedError):
            self.skipTest("this platform cannot create symbolic links here")
        self.sh(list(S.toy.GIT) + ["add", "-A"])
        self.sh(list(S.toy.GIT) + ["commit", "-q", "-m", "link " + name])
        self.rec(lambda t: t.replace(RUNS_OLD, f"`evidence/green.txt`, `evidence/{name}`."))

    def test_committed_links_are_not_regular_files(self):
        """E5-3 / I-1 (F21): a committed link to nowhere and a link to a real non-empty file both are `not a regular file`, exit 1
        (a link's size is its target's length, so it passed as non-empty evidence); the honest citation is not flagged."""
        for name, target in (("dangling.txt", "/nonexistent"), ("real.txt", "green.txt")):
            with self.subTest(link=name):
                self.setUp()
                self.commit_link(name, target)
                code, out, _ = self.valid()
                self.assertEqual(code, 1, out)
                self.gap(out, "VALID", f"cites evidence/{name}", "which is not a regular file")
                self.assertNotIn("cites evidence/green.txt", out)

    def test_executable_file_with_content_passes(self):
        """E5-3 / I-1: the twin: a regular file of mode 100755 with content is evidence (the mode list holds both regular modes)."""
        S.toy._write(self.root, self.inc + "/evidence/run.sh", "echo ok\n")
        os.chmod(os.path.join(self.root, self.inc, "evidence", "run.sh"), 0o755)
        self.sh(list(S.toy.GIT) + ["add", "-A"])
        self.sh(list(S.toy.GIT) + ["commit", "-q", "-m", "exec"])
        self.assertIn("100755", self.sh(["git", "ls-tree", "-r", "HEAD"])[1])
        self.rec(lambda t: t.replace(RUNS_OLD, "`evidence/green.txt`, `evidence/run.sh`."))
        code, out, _ = self.valid()
        self.assertEqual((code, self.counts(out)), (0, {"sections": 5, "evidence": 2}), out)

    def test_empty_regular_file_keeps_its_own_message(self):
        """E5-3 / I-1, H-4: the empty regular file is still `an empty file`, not `not a regular file` (the two gaps stay distinct)."""
        self.commit_file("empty.txt", "")
        code, out, _ = self.valid()
        self.assertEqual(code, 1, out)
        self.gap(out, "VALID", "cites evidence/empty.txt", "which is an empty file")
        self.assertNotIn("not a regular file", out)


class Usage(ValidBase, unittest.TestCase):
    def test_unreadable_requirements_path(self):
        """F-R2: a requirements path that does not exist exits 2 with a message, not 0 and not a traceback."""
        p = subprocess.run([sys.executable, "-I", VALID, "absent/01-requirements.md"], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(p.returncode, 2, p.stdout)
        self.assertIn("valid_check:", p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        self.assertNotIn("COUNTS", p.stdout)

    def test_wrong_argument_count(self):
        """F-R2: exactly one requirements path; none or two are usage errors."""
        for args in ((), (self.req, self.req)):
            with self.subTest(args=len(args)):
                p = subprocess.run([sys.executable, "-I", VALID, *args], cwd=self.root, capture_output=True, text=True)
                self.assertEqual(p.returncode, 2)

    def test_outside_a_git_repository(self):
        """F-R2: git failing is exit 2 (one `valid_check:` line, no traceback), never a pass on an unverifiable citation."""
        with tempfile.TemporaryDirectory() as plain:
            S.toy._write(plain, "inc/01-requirements.md", "x\n")
            S.toy._write(plain, "inc/" + REC, S.toy.VALID)
            env = dict(os.environ, GIT_CEILING_DIRECTORIES=os.path.dirname(plain))
            p = subprocess.run([sys.executable, "-I", VALID, "inc/01-requirements.md"], cwd=plain, capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertRegex(p.stderr, r"^valid_check: ")
        self.assertNotIn("Traceback", p.stderr)


if __name__ == "__main__":
    unittest.main()
