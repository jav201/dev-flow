"""Black-box CLI and integration tests for comments_check.py on throwaway git repositories."""
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import test_df2_encoding  # noqa: E402
import toy  # noqa: E402
import toy_full  # noqa: E402

SCRIPTS = os.path.join(toy_full.SKILL, "scripts")
SCRIPT = os.path.join(SCRIPTS, "comments_check.py")
BATCH, DASH, DOT = ".dev-flow/b1", "\u2014", "\u00b7"
USAGE = "usage: comments_check --batch <batch> --src <src>"
PLAN_TWO = (
    "# Increment plan\n\n| Increment | Stories | Scope | Order | Shared interfaces |\n|---|---|---|---|---|\n"
    "| inc-1 | US-1 | First increment scope | 1 | none |\n| inc-2 | US-2 | Second increment scope | 2 | none |\n"
    + toy_full.PLAN_TAIL
)


def _check_mod():
    if SCRIPTS not in sys.path:
        sys.path.insert(0, SCRIPTS)
    import comments_check
    return comments_check


class CommentsRepo(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="cc-"))
        self.addCleanup(toy.rmtree_force, self.tmp)
        self.root = os.path.join(self.tmp, "repo")
        os.makedirs(self.root)
        self.git("init", "-q")
        for rel, txt in (("pkg/__init__.py", ""), ("pkg/mod.py", "# pre-existing prose\ndef f():\n    return 1\n"),
                         ("pkg/gone.py", "# old gone\nx = 1\n"), ("pkg/reborn.py", "# reborn prose\nx = 1\n"),
                         (".gitignore", "ignored.py\n")):
            self.write(rel, txt)
        self.commit("base")
        self.base = self.git("rev-parse", "HEAD")
        self.write(f"{BATCH}/00-increments.md", PLAN_TWO)
        self.commit("plan")

    def write(self, rel, text):
        self.write_bytes(rel, text.encode("utf-8"))

    def write_bytes(self, rel, data):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)

    def git(self, *args):
        p = subprocess.run(toy.GIT + args, cwd=self.root, env=toy.isolated_env(),
                           capture_output=True, text=True, encoding="utf-8", check=True)
        return p.stdout.strip()

    def commit(self, msg):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)

    def run_cli(self, *args, cwd=None):
        p = subprocess.run([sys.executable, "-I", "-B", SCRIPT] + list(args), cwd=cwd or self.root,
                           env=toy.isolated_env(), capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout.splitlines(), p.stderr

    def gaps(self, lines):
        return [ln for ln in lines if ln.startswith("COMMENT  ")]

    def counts(self, lines):
        hit = [ln for ln in lines if ln.startswith("COUNTS ")]
        self.assertEqual(len(hit), 1, lines)
        return json.loads(hit[0][7:])


class CliOptions(CommentsRepo):
    def test_bad_cli_options(self):
        """R-C061-001/1..6: unknown, missing, repeated, empty, positional, =, and abbreviated args exit 2."""
        bad = (
            ["--batch", BATCH, "--src", "pkg", "--foo", "x"], ["--batch", BATCH], ["--src", "pkg"],
            ["--batch", BATCH, "--src", "pkg", "--src", "pkg"], ["--batch", BATCH, "--batch", BATCH, "--src", "pkg"],
            ["--batch", BATCH, "--src", ""], ["--batch", "", "--src", "pkg"],
            ["--batch", BATCH, "--src", "pkg", "extra"], ["--batch", BATCH, "--src=pkg"], ["--ba", BATCH, "--src", "pkg"],
        )
        for argv in bad:
            with self.subTest(argv=argv):
                code, lines, err = self.run_cli(*argv)
                self.assertEqual((code, lines, err.strip()), (2, [], USAGE))

    def test_valid_options_and_subdir_cwd(self):
        """R-C061-001/7, R-C061-002/6, R-C061-013/6: valid args work from root and subdir with PASS output."""
        self.assertEqual(_check_mod().parse_args(["--batch", BATCH, "--src", "pkg"]), {"batch": BATCH, "src": "pkg"})
        self.write("pkg/clean.py", "# R-C061-001\nx = 1\n")
        self.commit("add clean")
        expected_counts = {"py_files": 1, "comments": 1, "comments_allowed": 1, "comments_ruled": 0, "gaps": 0}
        summary = f"comments_check: 1 file(s), 1 comment(s), 1 allowed, 0 ruled, 0 gap(s) {DOT} PASS"
        for cwd, b_arg, s_arg in ((self.root, BATCH, "pkg"), (os.path.join(self.root, "pkg"), f"../{BATCH}", ".")):
            with self.subTest(cwd=os.path.basename(cwd)):
                code, lines, err = self.run_cli("--batch", b_arg, "--src", s_arg, cwd=cwd)
                self.assertEqual((code, err, self.gaps(lines), self.counts(lines), lines[-1]),
                                 (0, "", [], expected_counts, summary), lines)


class FileSelection(CommentsRepo):
    def test_added_and_untracked_judge_all_lines(self):
        """R-C061-002/1 and R-C061-002/2: added and untracked .py files judge all lines; others skipped."""
        self.write("pkg/new.py", "# added prose\nx = 1\n")
        self.commit("add new")
        for rel, txt in (("pkg/tmp.py", "# untracked prose\nx = 1\n"), ("pkg/ignored.py", "# ignored\n"),
                         ("pkg/notes.txt", "# txt\n"), ("pkg/stub.pyi", "# stub\n"), ("tests/t.py", "# outside\n")):
            self.write(rel, txt)
        code, lines, _ = self.run_cli("--batch", BATCH, "--src", "pkg")
        self.assertEqual((code, self.counts(lines)["py_files"]), (1, 2), lines)
        self.assertEqual(self.gaps(lines),
                         ["COMMENT  pkg/new.py:1: disallowed comment", "COMMENT  pkg/tmp.py:1: disallowed comment"])

    def test_deleted_then_untracked_judges_all_lines(self):
        """R-C061-002/3: deleted-then-untracked .py file with unchanged content still judges all lines."""
        self.git("rm", "-q", "pkg/reborn.py")
        self.commit("rm reborn")
        self.write("pkg/reborn.py", "# reborn prose\nx = 1\n")
        self.assertEqual(_check_mod().select_files(self.root, self.base, "pkg"), [("?", "pkg/reborn.py")])
        code, lines, _ = self.run_cli("--batch", BATCH, "--src", "pkg")
        self.assertEqual((code, self.gaps(lines)), (1, ["COMMENT  pkg/reborn.py:1: disallowed comment"]))

    def test_modified_judges_added_only_and_skips_deleted(self):
        """R-C061-002/4, /5, /6: modified file ignores old comments, judges added lines, and skips deleted files."""
        self.git("rm", "-q", "pkg/gone.py")
        self.commit("rm gone")
        base_mod = "# pre-existing prose\ndef f():\n    return 1\ny = 2  # R-C061-002\n"
        self.write("pkg/mod.py", base_mod)
        code, lines, _ = self.run_cli("--batch", BATCH, "--src", "pkg")
        self.assertEqual((code, self.counts(lines)["py_files"], self.counts(lines)["comments_allowed"]), (0, 1, 1), lines)
        self.write("pkg/mod.py", base_mod + "# added prose\n")
        code, lines, _ = self.run_cli("--batch", BATCH, "--src", "pkg")
        self.assertEqual((code, self.gaps(lines)), (1, ["COMMENT  pkg/mod.py:5: disallowed comment"]))


class HostilePathsAndFiles(CommentsRepo):
    def _assert_fault(self, label, argv, masked_tail=None):
        code, lines, err = self.run_cli(*argv)
        gaps = self.gaps(lines)
        self.assertEqual((code, self.counts(lines)["py_files"], len(gaps)), (1, 0, 1), lines)
        self.assertTrue(gaps[0].startswith(f"COMMENT  {label}: "), gaps)
        if masked_tail:
            self.assertIn(f"<masked>{masked_tail}", gaps[0])
            self.assertNotIn("alice", "\n".join(lines) + err)

    def test_hostile_batch_and_src_faults(self):
        """R-C061-003/1..5: outside, top-level, non-folder, symlink, and link/.. paths fail under base or src."""
        fake_home = "/" + "hom" + "e/" + "alice" + "/elsewhere"
        cases = [
            ("base", ["--batch", fake_home, "--src", "pkg"], "/elsewhere"), ("base", ["--batch", ".", "--src", "pkg"], None),
            ("base", ["--batch", "pkg/mod.py", "--src", "pkg"], None), ("src", ["--batch", BATCH, "--src", fake_home], "/elsewhere"),
            ("src", ["--batch", BATCH, "--src", "."], None), ("src", ["--batch", BATCH, "--src", "pkg/mod.py"], None),
        ]
        if os.name != "nt":
            os.symlink(os.path.join(self.root, BATCH), os.path.join(self.root, "b_link"))
            os.symlink(os.path.join(self.root, "pkg"), os.path.join(self.root, "s_link"))
            cases += [("base", ["--batch", "b_link", "--src", "pkg"], None),
                      ("base", ["--batch", f"b_link/../{BATCH}", "--src", "pkg"], None),
                      ("src", ["--batch", BATCH, "--src", "s_link"], None),
                      ("src", ["--batch", BATCH, "--src", "s_link/../pkg"], None)]
        for label, argv, tail in cases:
            with self.subTest(label=label, argv=argv):
                self._assert_fault(label, argv, tail)

    def test_hostile_plan_and_git_faults(self):
        """R-C061-003/6, /7, /8: uncommitted, invalid, sibling, or symlinked plan fails base; git fault fails git."""
        self.write(".dev-flow/b_uncom/00-increments.md", PLAN_TWO)
        self.write(".dev-flow/b_bad/00-increments.md", "# broken\n")
        self.write(".dev-flow-bad/00-increments.md", PLAN_TWO)
        self.git("add", ".dev-flow/b_bad/00-increments.md", ".dev-flow-bad/00-increments.md")
        self.git("commit", "-q", "-m", "bad plans")
        bad_batches = [(".dev-flow/b_uncom", "in no commit"), (".dev-flow/b_bad", ""), (".dev-flow-bad", "sibling batch folder")]
        if os.name != "nt":
            os.makedirs(os.path.join(self.root, ".dev-flow", "b_sym"))
            os.symlink(os.path.join(self.root, BATCH, "00-increments.md"),
                       os.path.join(self.root, ".dev-flow", "b_sym", "00-increments.md"))
            self.git("add", ".dev-flow/b_sym/00-increments.md")
            self.git("commit", "-q", "-m", "symlinked plan")
            bad_batches.append((".dev-flow/b_sym", "is not a regular file"))
        for b, needle in bad_batches:
            with self.subTest(batch=b):
                code, lines, _ = self.run_cli("--batch", b, "--src", "pkg")
                gaps = self.gaps(lines)
                self.assertEqual((code, self.counts(lines)["py_files"]), (1, 0), lines)
                self.assertTrue(gaps and all(g.startswith("COMMENT  base: ") for g in gaps), gaps)
                self.assertNotIn(self.root, "\n".join(gaps))
                if needle:
                    self.assertIn(needle, gaps[0])
        blob = self.git("rev-parse", f"{self.base}:pkg/mod.py")
        obj = os.path.join(self.root, ".git", "objects", blob[:2], blob[2:])
        os.chmod(obj, stat.S_IWRITE | stat.S_IREAD)
        os.remove(obj)
        self.write("pkg/mod.py", "# pre-existing prose\nx = 2\n")
        self._assert_fault("git", ["--batch", BATCH, "--src", "pkg"])

    def test_hostile_source_files_continue_judging(self):
        """R-C061-004/1..7: hostile source files report exact faults and continue judging remaining files."""
        C = _check_mod()
        if os.name != "nt":
            self.write("pkg/pipe.py", "x = 1\n")
            self.commit("add pipe placeholder")
            os.remove(os.path.join(self.root, "pkg", "pipe.py"))
            os.mkfifo(os.path.join(self.root, "pkg", "pipe.py"))
            os.symlink(os.path.join(self.root, "pkg", "mod.py"), os.path.join(self.root, "pkg", "link.py"))
        for rel, data in (("pkg/a_ok_max.py", b"x = 1\n" + b" " * (1048576 - 6)), ("pkg/big.py", b"x = 1\n" + b" " * (1048577 - 6)),
                          ("pkg/cr.py", b"x = 1  # R-C061-001\r# smuggled\n"), ("pkg/err.py", b"x = $\n"), ("pkg/nul.py", b"x = 1\x00\n"),
                          ("pkg/syn.py", b's = """\nunclosed\n'), ("pkg/utf8.py", b"x = '\xff'\n"), ("pkg/z_prose.py", b"# sibling\n")):
            self.write_bytes(rel, data)
        expected = ["COMMENT  pkg/big.py: exceeds the 1048576-byte size limit", "COMMENT  pkg/cr.py: contains bare CR",
                    "COMMENT  pkg/err.py: cannot tokenize Python source", "COMMENT  pkg/nul.py: contains NUL byte",
                    "COMMENT  pkg/syn.py: cannot tokenize Python source", "COMMENT  pkg/utf8.py: is not valid UTF-8",
                    "COMMENT  pkg/z_prose.py:1: disallowed comment"]
        if os.name != "nt":
            expected += ["COMMENT  pkg/link.py: is not a regular file", "COMMENT  pkg/pipe.py: is not a regular file"]
        code, lines, _ = self.run_cli("--batch", BATCH, "--src", "pkg")
        self.assertEqual((code, self.gaps(lines)), (1, sorted(expected)), lines)
        self.assertEqual(C.read_source(self.root, "pkg/big.py"), (None, "exceeds the 1048576-byte size limit"))
        self.assertEqual(C.read_source(self.root, "pkg/missing.py"), (None, "cannot be read"))
        if os.name != "nt":
            self.assertEqual(C.read_source(self.root, "pkg/pipe.py"), (None, "is not a regular file"))
            self.assertEqual(C.read_source(self.root, "pkg/link.py"), (None, "is not a regular file"))


class RulingsAndOutput(CommentsRepo):
    def test_rulings_end_to_end_and_hostile_rulings(self):
        """R-C061-008/7, 009/8, 010/7..9, 011/1..3, 012/1..4: pragma ruling lifecycle and hostile rulings files."""
        self.write("pkg/p.py", "x = 1  # noqa: E402\ny = 2  # nosec B101\n")
        code, lines, _ = self.run_cli("--batch", BATCH, "--src", "pkg")
        self.assertEqual((code, self.gaps(lines)),
                         (1, ["COMMENT  pkg/p.py:1: unruled tool pragma (NOQA)", "COMMENT  pkg/p.py:2: unruled tool pragma (NOSEC)"]))
        r1, r2 = f"{BATCH}/inc-1/03-rulings.md", f"{BATCH}/inc-2/03-rulings.md"
        self.write(r1, f"# Rulings\n\nComment: NOQA `pkg/p.py` (1) {DASH} sibling import follows path setup.\n")
        self.write(r2, f"# Rulings\n\nComment: NOSEC `pkg/p.py` (1) {DASH} static path check verified safe.\n")
        code, lines, _ = self.run_cli("--batch", BATCH, "--src", "pkg")
        self.assertEqual((code, self.counts(lines)["comments_ruled"], self.counts(lines)["gaps"]), (0, 2, 0), lines)
        self.write(r2, f"# Rulings\n\nComment: NOQA `pkg/p.py` (1) {DASH} duplicate ruling across plan increments.\n")
        code, lines, _ = self.run_cli("--batch", BATCH, "--src", "pkg")
        self.assertEqual(code, 1, lines)
        self.assertIn(f"COMMENT  {r2}:3: duplicate comment ruling for NOQA pkg/p.py", self.gaps(lines))
        self.write_bytes(r2, b"\xff\n")
        code, lines, _ = self.run_cli("--batch", BATCH, "--src", "pkg")
        self.assertEqual(code, 1, lines)
        self.assertIn(f"COMMENT  {r2}: is not valid UTF-8", self.gaps(lines))
        if os.name != "nt":
            os.remove(os.path.join(self.root, r2))
            os.symlink(os.path.join(self.root, r1), os.path.join(self.root, r2))
            code, lines, _ = self.run_cli("--batch", BATCH, "--src", "pkg")
            self.assertEqual(code, 1, lines)
            self.assertIn(f"COMMENT  {r2}: is not a regular file", self.gaps(lines))
            os.remove(os.path.join(self.root, r2))
            os.rmdir(os.path.join(self.root, f"{BATCH}/inc-2"))
            os.symlink(os.path.join(self.root, f"{BATCH}/inc-1"), os.path.join(self.root, f"{BATCH}/inc-2"))
            code, lines, _ = self.run_cli("--batch", BATCH, "--src", "pkg")
            self.assertEqual(code, 1, lines)
            self.assertIn(f"COMMENT  {r2}: is not a regular file", self.gaps(lines))

    def test_output_cap_sort_masking_privacy_and_utf8(self):
        """R-C061-013/1..6: UTF-8 reconfigure, cap=5, exact sort, all COUNTS keys, masking, and privacy."""
        with open(SCRIPT, encoding="utf-8") as f:
            self.assertEqual(test_df2_encoding.miss_a(f.read()), [])
        secret = "SECRET_COMMENT_SENTINEL_99"
        self.write("pkg/a.py", "".join(f"v{i} = {i}  # {secret} {i}\n" for i in range(1, 8)))
        self.write("pkg/z_pragma.py", "x = 1  # noqa: E402\n")
        self.write("pkg/bad\u202e.py", "# bidi file\n")
        if os.name != "nt":
            self.write("pkg/a\nb.py", "# lf file\n")
            self.write("pkg/e\x1bx.py", "# esc file\n")
        r1, r2 = f"{BATCH}/inc-1/03-rulings.md", f"{BATCH}/inc-2/03-rulings.md"
        r1_u = f"Comment: NOQA `pkg/none.py` (1) {DASH} unused ruling on earlier line."
        r1_m = "Comment: malformed line later"
        r1_lines = ["# Rulings", "", "Note line.", "", r1_u, "", "Second note.", r1_m]
        r2_u = f"Comment: FMT `pkg/none.py` (1) {DASH} unused ruling in second increment."
        r2_lines = ["# Rulings", "", r2_u]
        self.write(r1, "\n".join(r1_lines) + "\n")
        self.write(r2, "\n".join(r2_lines) + "\n")
        code, lines, err = self.run_cli("--batch", BATCH, "--src", "pkg")
        self.assertEqual(code, 1, lines)
        for hidden in (secret, "E402", "\u202e", "\x1b"):
            self.assertNotIn(hidden, "\n".join(lines) + err)
        gaps = self.gaps(lines)
        expected_file_gaps = [f"COMMENT  pkg/a.py:{i}: disallowed comment" for i in range(1, 6)]
        expected_file_gaps.append("COMMENT  pkg/a.py: 2 more finding(s) not printed")
        if os.name != "nt":
            expected_file_gaps.insert(0, "COMMENT  pkg/a?b.py:1: disallowed comment")
            expected_file_gaps.append("COMMENT  pkg/bad?.py:1: disallowed comment")
            expected_file_gaps.append("COMMENT  pkg/e?x.py:1: disallowed comment")
        else:
            expected_file_gaps.append("COMMENT  pkg/bad?.py:1: disallowed comment")
        expected_file_gaps.append("COMMENT  pkg/z_pragma.py:1: unruled tool pragma (NOQA)")
        expected_ruling_gaps = [
            f"COMMENT  {r1}:{r1_lines.index(r1_u) + 1}: comment ruling matches no tool pragma",
            f"COMMENT  {r1}:{r1_lines.index(r1_m) + 1}: comment ruling line is not in the comment ruling form",
            f"COMMENT  {r2}:{r2_lines.index(r2_u) + 1}: comment ruling matches no tool pragma",
        ]
        self.assertEqual(gaps, expected_file_gaps + expected_ruling_gaps)
        n_files = 5 if os.name != "nt" else 3
        n_comments = 11 if os.name != "nt" else 9
        self.assertEqual(
            self.counts(lines),
            {"py_files": n_files, "comments": n_comments, "comments_allowed": 0, "comments_ruled": 0, "gaps": len(gaps)},
        )
        self.assertTrue(lines[-1].endswith(f", {len(gaps)} gap(s) {DOT} FAIL"), lines[-1])


if __name__ == "__main__":
    unittest.main()
