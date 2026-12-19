"""stage_trace.py, DF-1 finding 3: oracle controls from an independent tester. Histories and spellings the base derivation must place
or refuse. Written against the contract (the base is the first parent of the first first-parent commit that ADDS the requirements),
not against the code."""
import os
import subprocess
import sys
import tempfile
import unittest

import test_stage_base as SB
import toy

BATCH = SB.BATCH
REQ_OF = f"{BATCH}/{{}}/01-requirements.md"
E4 = ("--stage", "E4")


def cli_env(root, *argv, **env):
    """Run the CLI with extra git configuration given as GIT_CONFIG_* variables."""
    pairs = list(env.items())
    full = toy.isolated_env(GIT_CONFIG_COUNT=str(len(pairs)))
    for i, (k, v) in enumerate(pairs):
        full[f"GIT_CONFIG_KEY_{i}"], full[f"GIT_CONFIG_VALUE_{i}"] = k.replace("__", "."), v
    p = subprocess.run([sys.executable, "-I", "-B", SB.STAGE_TRACE, *argv], cwd=root, capture_output=True, text=True, encoding="utf-8", env=full)
    return p.returncode, p.stdout, p.stderr


class Placed(SB.Repo):
    def first_line(self, *argv, root=None):
        code, out, err = SB.cli(root or self.root, *argv)
        return code, (out.splitlines() or [err])[0]

    def test_a_later_edit_of_the_requirements_does_not_move_the_base(self):
        """The base belongs to the commit that ADDS the file, not to the newest commit that touches it."""
        self.full()
        toy._write(self.root, REQ_OF.format("inc-1"), toy.REQ + "\nA later note.\n")
        SB.commit(self.root, "edit the requirements")
        self.assertEqual(self.base_of("inc-1")[0], self.t["inc_base"])

    def test_a_requirements_file_added_deleted_and_added_again_keeps_the_first_base(self):
        self.full()
        toy._git(self.root, "rm", "-q", REQ_OF.format("inc-1"))
        SB.commit(self.root, "drop")
        toy._write(self.root, REQ_OF.format("inc-1"), toy.REQ)
        SB.commit(self.root, "add again")
        self.assertEqual(self.base_of("inc-1")[0], self.t["inc_base"])

    def test_a_file_renamed_away_and_added_again_keeps_the_first_base(self):
        self.full()
        toy._git(self.root, "mv", REQ_OF.format("inc-1"), f"{BATCH}/inc-1/old.md")
        SB.commit(self.root, "rename away")
        toy._write(self.root, REQ_OF.format("inc-1"), toy.REQ)
        SB.commit(self.root, "add again")
        self.assertEqual(self.base_of("inc-1")[0], self.t["inc_base"])

    def test_a_detached_head_is_placed(self):
        self.full()
        toy._git(self.root, "checkout", "-q", "--detach")
        self.assertEqual(self.base_of("inc-1")[0], self.t["inc_base"])

    def test_a_shallow_clone_cut_at_the_requirements_commit_is_a_gap(self):
        self.full()
        shallow = self.root + "-cut"
        subprocess.run(["git", "clone", "-q", "--depth", "2", "file://" + self.root, shallow], check=True, capture_output=True,
                       env=toy.isolated_env())
        self.addCleanup(subprocess.run, ["rm", "-r", shallow])
        code, line = self.first_line("--batch", BATCH, "--inc", "inc-1", "--", *E4, root=shallow)
        self.assertEqual(code, 1, line)
        self.assertIn("root commit", line)

    def test_an_orphan_branch_with_everything_in_one_commit_is_a_gap(self):
        self.full()
        toy._git(self.root, "checkout", "-q", "--orphan", "solo")
        SB.commit(self.root, "everything at once")
        self.assertIn("added by the root commit", self.gap_of("--batch", BATCH, "--inc", "inc-1", "--", *E4))

    def test_the_same_file_added_on_both_sides_of_a_merge_takes_the_first_parents_commit(self):
        self.full()
        toy._git(self.root, "checkout", "-q", "-b", "side")
        SB.add_increment(self.root, "inc-2", ("inc-1", "inc-2"), message="side: inc-2")
        toy._git(self.root, "checkout", "-q", "-")
        tip = SB.add_increment(self.root, "inc-2", ("inc-1", "inc-2"), message="main: inc-2")
        toy._git(self.root, "merge", "-q", "--no-ff", "-m", "merge side", "side")
        toy._git(self.root, "checkout", "-q", "HEAD")
        base, first, _ = self.base_of("inc-2")
        self.assertEqual(first, tip)
        self.assertEqual(base, toy._git(self.root, "rev-parse", tip + "^1"))

    def test_the_batch_base_with_two_increments_added_in_one_commit(self):
        self.full()
        for n in ("inc-2", "inc-3"):
            toy._write(self.root, f"{BATCH}/{n}/01-requirements.md", toy.REQ + f"\nNote for {n}.\n")
        SB.add_increment(self.root, "inc-2", ("inc-1", "inc-2", "inc-3"), requirements=False)
        with SB.cd(self.root):
            base, first, anchor = SB.stage_trace.batch_base(BATCH)
        self.assertEqual(base, self.t["inc_base"])

    def test_requirements_differing_by_one_line_from_an_earlier_increment_are_an_add_with_a_base(self):
        """Pins the ruling: a copy is refused on byte identity only; one changed line makes the file an add."""
        self.full()
        toy._write(self.root, f"{BATCH}/inc-2/01-requirements.md", toy.REQ.replace("Labels", "Label text", 1))
        tip = SB.add_increment(self.root, "inc-2", ("inc-1", "inc-2"), requirements=False)
        base, first, _ = self.base_of("inc-2")
        self.assertEqual((first, base), (tip, toy._git(self.root, "rev-parse", tip + "^1")))


class Spellings(SB.Repo):
    def test_a_batch_written_with_a_dot_or_a_trailing_slash_gives_the_same_base(self):
        self.full()
        for batch in (BATCH, "./" + BATCH, BATCH + "/"):
            with self.subTest(batch=batch):
                code, out, err = SB.cli(self.root, "--batch", batch, "--inc", "inc-1", "--", *E4)
                self.assertIn(f"{self.t['inc_base']} (parent of {self.t['base']}, which adds {REQ_OF.format('inc-1')})", out.splitlines()[0])

    def test_a_batch_folder_with_a_non_ascii_name_is_placed(self):
        """Git quotes non-ASCII paths in `diff --name-status` unless told not to: an honest folder must not become a gap."""
        for name in (BATCH + "/é", "my batch"):
            with self.subTest(name=name):
                tmp = tempfile.TemporaryDirectory()
                self.addCleanup(tmp.cleanup)
                toy._git(tmp.name, "init", "-q")
                toy._write(tmp.name, "src/a.py", "x = 1\n")
                source = SB.commit(tmp.name, "source")
                toy._write(tmp.name, f"{name}/00-increments.md", SB.plan_text("inc-1"))
                toy._write(tmp.name, f"{name}/inc-1/01-requirements.md", toy.REQ)
                SB.commit(tmp.name, "inc-1: work of E1")
                code, out, err = SB.cli(tmp.name, "--batch", name, "--inc", "inc-1", "--", *E4)
                self.assertTrue(out.startswith(f"BASE  {name}/inc-1: {source} "), out + err)

    def test_a_move_is_a_gap_whatever_rename_detection_the_users_git_config_has(self):
        """The script asks for -M itself; a user's `diff.renames=false` must not turn a moved folder into an add."""
        self.full()
        toy._git(self.root, "mv", f"{BATCH}/inc-1", f"{BATCH}/inc-9")
        toy._write(self.root, f"{BATCH}/00-increments.md", SB.plan_text("inc-9"))
        SB.commit(self.root, "rename the increment")
        code, out, err = cli_env(self.root, "--batch", BATCH, "--inc", "inc-9", "--", *E4, diff__renames="false")
        self.assertEqual(code, 1, out + err)
        self.assertIn("moved or copied", out)

    def test_a_copy_whose_source_is_edited_in_the_same_commit_is_a_gap(self):
        self.full()
        SB.add_increment(self.root, "inc-2", ("inc-1", "inc-2"), requirements=False, message="plan lists inc-2")
        toy._write(self.root, REQ_OF.format("inc-2"), toy.REQ)
        toy._write(self.root, REQ_OF.format("inc-1"), toy.REQ + "\nedited in the copying commit\n")
        SB.commit(self.root, "copy and edit the source")
        self.assertIn("moved or copied", self.gap_of("--batch", BATCH, "--inc", "inc-2", "--", *E4))

    def test_a_copy_of_an_unmodified_folder_is_a_gap(self):
        """Found by the tester: `-C` finds a copy only when its source also changes in the commit, so a whole increment folder copied
        from an untouched one reads as an add and its base is derived; the contract lists copies beside moves as gaps."""
        self.full()
        toy._write(self.root, f"{BATCH}/00-increments.md", SB.plan_text("inc-1", "inc-2"))
        toy._write(self.root, REQ_OF.format("inc-2"), toy.REQ)
        SB.commit(self.root, "inc-2 copied from inc-1, which is not touched")
        self.assertIn("moved or copied", self.gap_of("--batch", BATCH, "--inc", "inc-2", "--", *E4))


class UsageAndFailures(SB.Repo):
    def test_a_repeated_option_is_a_usage_error_that_prints_no_base(self):
        self.full()
        for argv in (["--batch", BATCH, "--inc", "inc-1", "--inc", "inc-1", "--", *E4], ["--batch", BATCH, "--inc", "", "--", *E4]):
            with self.subTest(argv=argv):
                code, out, err = SB.cli(self.root, *argv)
                self.assertEqual((code, out), (2, ""), err)

    def test_a_line_without_the_separator_prints_no_base(self):
        self.full()
        code, out, err = SB.cli(self.root, "--batch", BATCH, "--inc", "inc-1")
        self.assertEqual((code, out), (2, ""), err)

    def test_a_directory_that_is_not_a_repository_names_git_in_its_gap(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        toy._write(tmp.name, f"{BATCH}/00-increments.md", SB.plan_text("inc-1"))
        toy._write(tmp.name, f"{BATCH}/inc-1/01-requirements.md", toy.REQ)
        # git stops its search at the parent of the folder, so the result holds whatever the temporary folder is inside
        env = toy.isolated_env(GIT_CEILING_DIRECTORIES=os.path.dirname(os.path.realpath(tmp.name)))
        p = subprocess.run([sys.executable, "-I", "-B", SB.STAGE_TRACE, "--batch", BATCH, "--inc", "inc-1", "--", *E4],
                           cwd=tmp.name, capture_output=True, text=True, encoding="utf-8", env=env)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("git", p.stdout.splitlines()[0])

    def test_an_increment_name_that_climbs_out_of_the_batch_is_not_a_plan_row(self):
        self.full()
        for inc in ("../inc-1", "inc-1/..", "inc-1/", "*", ""):
            with self.subTest(inc=inc):
                code, out, err = SB.cli(self.root, "--batch", BATCH, "--inc", inc, "--", *E4)
                self.assertIn(code, (1, 2), out + err)
                self.assertNotIn("(parent of", out)

    def test_an_absolute_batch_path_inside_the_repository_is_placed_or_refused_for_its_real_reason(self):
        """Found by the tester (LOW): git prints repository-relative paths, so an absolute batch path never matches the anchor and
        the gap blames a move that never happened."""
        self.full()
        code, out, err = SB.cli(self.root, "--batch", os.path.join(self.root, BATCH), "--inc", "inc-1", "--", *E4)
        line = out.splitlines()[0]
        self.assertTrue("(parent of" in line or "moved or copied" not in line, line)


if __name__ == "__main__":
    unittest.main()
