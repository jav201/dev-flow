"""stage_trace.py (DF-1, finding 3): the base of a stage is derived from history, never typed. One test per row of the contract's table.

Why it matters: a base chosen by the run can be a later commit, which hides every file changed before it from the SLICE check."""
import contextlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import eval_states as E
import toy
import toy_full

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")
STAGE_TRACE = os.path.join(SCRIPTS, "stage_trace.py")
RUNNER = os.path.join(SCRIPTS, "run_checks.py")
sys.path.insert(0, SCRIPTS)
import stage_trace  # noqa: E402

PLAN = "# Increment plan\n\n| Increment | Stories | Scope | Order | Shared interfaces |\n|---|---|---|---|---|\n"
ROW = "| {name} | US-1 | The dial follows the reading | {order} | none |\n"
BATCH = ".dev-flow"


def plan_text(*names):
    return PLAN + "".join(ROW.format(name=n, order=i) for i, n in enumerate(names, 1)) + toy_full.PLAN_TAIL


def commit(root, message):
    toy._git(root, "add", "-A")
    toy._git(root, "commit", "-q", "-m", message)
    return toy._git(root, "rev-parse", "HEAD")


def own_text(name):
    """Requirements text that shares nothing with any other: an honest new file must be an add, not a copy of a neighbour."""
    return f"# Requirements of {name}\n\n" + "".join(f"Line {i} of {name} about valves, flow and limits {i * 7}.\n" for i in range(30))


def add_increment(root, name, names, requirements=True, message=None):
    """Rewrite the plan to list `names` and, when asked, add <name>/01-requirements.md in one commit."""
    toy._write(root, f"{BATCH}/00-increments.md", plan_text(*names))
    if requirements:
        toy._write(root, f"{BATCH}/{name}/01-requirements.md", own_text(name))
    return commit(root, message or f"{name}: work of E1")


def cli(root, *argv):
    p = subprocess.run([sys.executable, "-I", "-B", STAGE_TRACE, *argv], cwd=root, capture_output=True, text=True, encoding="utf-8", env=toy.isolated_env())
    return p.returncode, p.stdout, p.stderr


@contextlib.contextmanager
def cd(root):
    here = os.getcwd()
    os.chdir(root)
    try:
        yield
    finally:
        os.chdir(here)


class Repo(unittest.TestCase):
    def full(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.t = toy_full.build(self.root)
        return self.root

    def base_of(self, inc):
        with cd(self.root):
            return stage_trace.increment_base(BATCH, inc)

    def gap_of(self, *args):
        """Run the CLI for the gap shape; returns stdout after checking the three lines and exit 1."""
        code, out, err = cli(self.root, *args)
        self.assertEqual(code, 1, out + err)
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("BASE  "), out)
        self.assertEqual(lines[1:], ['COUNTS {"links": 0, "gaps": 1}', "stage_trace: 1 gap(s) · FAIL"], out)
        return lines[0]


class OneIncrement(Repo):
    def test_the_base_is_the_parent_of_the_commit_that_adds_the_requirements(self):
        """The toy adds the requirements in the commit `base`; its parent `source` is the increment base, not the typed `base`."""
        self.full()
        base, first, anchor = self.base_of("inc-1")
        self.assertEqual(base, self.t["inc_base"])
        self.assertEqual(first, self.t["base"])
        self.assertEqual(anchor, ".dev-flow/inc-1/01-requirements.md")

    def test_the_cli_prints_the_base_and_runs_the_trace_with_it(self):
        """The BASE line names the sha used; the trace then passes on the toy (exit of trace_check)."""
        self.full()
        code, out, err = cli(self.root, "--batch", BATCH, "--inc", "inc-1", "--", "--req", self.t["req"], "--stage", "E5", "--src", "gaugekit",
                             "--tests", "tests", "--counts")
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(out.splitlines()[0], f"BASE  .dev-flow/inc-1: {self.t['inc_base']} (parent of {self.t['base']}, which adds {self.t['req']})")
        self.assertIn("COUNTS", out)

    def test_a_source_file_changed_after_the_base_is_in_the_slice(self):
        """An unnamed source file committed after the requirements is a SLICE gap: the derived base is early enough to see it."""
        self.full()
        toy._write(self.root, "gaugekit/extra.py", "def extra():\n    return 1\n")
        commit(self.root, "an unnamed source file")
        code, out, _ = cli(self.root, "--batch", BATCH, "--inc", "inc-1", "--", "--req", self.t["req"], "--stage", "E5", "--src", "gaugekit",
                           "--tests", "tests", "--counts")
        self.assertEqual(code, 1, out)
        self.assertIn("gaugekit/extra.py", out)

    def test_requirements_only_in_the_working_tree_is_a_gap(self):
        """Never a pass on a file no commit holds: a requirement file written but not committed has no base."""
        self.full()
        add_increment(self.root, "inc-2", ("inc-1", "inc-2"), requirements=False)
        toy._write(self.root, f"{BATCH}/inc-2/01-requirements.md", toy.REQ)
        line = self.gap_of("--batch", BATCH, "--inc", "inc-2", "--", "--stage", "E4")
        self.assertIn("is in no commit of HEAD", line)

    def test_requirements_added_by_the_root_commit_are_a_gap(self):
        """The root commit has no parent: the increment has no commit before it."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        toy._git(self.root, "init", "-q")
        toy._write(self.root, f"{BATCH}/00-increments.md", plan_text("inc-1"))
        toy._write(self.root, f"{BATCH}/inc-1/01-requirements.md", toy.REQ)
        commit(self.root, "everything at once")
        self.assertIn("added by the root commit", self.gap_of("--batch", BATCH, "--inc", "inc-1", "--", "--stage", "E4"))

    def test_a_folder_moved_into_place_by_git_mv_is_a_gap(self):
        """A moved folder shows its requirements as a rename: the base cannot be placed (it would be the move, not the work)."""
        self.full()
        toy._git(self.root, "mv", f"{BATCH}/inc-1", f"{BATCH}/inc-9")
        toy._write(self.root, f"{BATCH}/00-increments.md", plan_text("inc-9"))
        commit(self.root, "rename the increment")
        self.assertIn("was moved or copied into place", self.gap_of("--batch", BATCH, "--inc", "inc-9", "--", "--stage", "E4"))

    def test_an_increment_that_is_not_a_plan_row_is_a_gap(self):
        """The plan is the one list of increments: a folder that is not a row has no base even when its requirements are committed."""
        self.full()
        toy._write(self.root, f"{BATCH}/inc-7/01-requirements.md", toy.REQ)
        commit(self.root, "a folder the plan does not list")
        self.assertIn("is not a row of the plan", self.gap_of("--batch", BATCH, "--inc", "inc-7", "--", "--stage", "E4"))

    def test_a_missing_plan_is_a_gap(self):
        """No plan, no row: a gap, never a base."""
        self.full()
        toy._git(self.root, "rm", "-q", f"{BATCH}/00-increments.md")
        commit(self.root, "drop the plan")
        self.assertIn("00-increments.md", self.gap_of("--batch", BATCH, "--inc", "inc-1", "--", "--stage", "E4"))


class History(Repo):
    def test_requirements_added_on_a_side_branch_merged_no_ff_take_the_merges_first_parent(self):
        """The first commit on the first-parent line that adds the file is the merge: base = main's tip before it, and the branch's
        source file is in the slice."""
        self.full()
        add_increment(self.root, "inc-1", ("inc-1", "inc-2"), requirements=False, message="plan lists inc-2")
        toy._git(self.root, "checkout", "-q", "-b", "side")
        toy._write(self.root, "gaugekit/side.py", "def side():\n    return 2\n")
        commit(self.root, "side: source")
        toy._write(self.root, f"{BATCH}/inc-2/01-requirements.md", own_text("inc-2"))
        commit(self.root, "side: requirements")
        toy._git(self.root, "checkout", "-q", "-")
        toy._write(self.root, "gaugekit/main.py", "def main():\n    return 3\n")
        tip = commit(self.root, "main moves on")
        toy._git(self.root, "merge", "-q", "--no-ff", "-m", "merge side", "side")
        merge = toy._git(self.root, "rev-parse", "HEAD")
        base, first, _ = self.base_of("inc-2")
        self.assertEqual((base, first), (tip, merge))
        names = toy._git(self.root, "diff", "--name-only", base, "HEAD").splitlines()
        self.assertIn("gaugekit/side.py", names)

    def test_a_source_commit_before_the_requirements_first_commit_is_outside_the_slice(self):
        """Declared limit: source committed before the commit that adds the requirements is not in the slice."""
        self.full()
        toy._write(self.root, "gaugekit/early.py", "def early():\n    return 0\n")
        commit(self.root, "source before the requirements")
        add_increment(self.root, "inc-2", ("inc-1", "inc-2"))
        base, _, _ = self.base_of("inc-2")
        self.assertNotIn("gaugekit/early.py", toy._git(self.root, "diff", "--name-only", base, "HEAD").splitlines())

    def test_the_batch_base_is_the_oldest_increment_base_and_both_increments_are_in_the_slice(self):
        """END: with two increments the base is the one that is an ancestor of the other, whatever the plan order says."""
        self.full()
        toy._write(self.root, "gaugekit/second.py", "def second():\n    return 2\n")
        add_increment(self.root, "inc-2", ("inc-2", "inc-1"))
        with cd(self.root):
            base, first, anchor = stage_trace.batch_base(BATCH)
        self.assertEqual(base, self.t["inc_base"])
        self.assertEqual(anchor, ".dev-flow/inc-1/01-requirements.md")
        names = toy._git(self.root, "diff", "--name-only", base, "HEAD").splitlines()
        self.assertTrue({"gaugekit/second.py", ".dev-flow/inc-2/01-requirements.md", "gaugekit/dial.py"} <= set(names))

    def test_one_increment_without_a_base_makes_the_batch_a_gap(self):
        """END: any increment that has no base is a gap for the batch, never skipped."""
        self.full()
        add_increment(self.root, "inc-2", ("inc-1", "inc-2"), requirements=False)
        self.assertIn("is in no commit of HEAD", self.gap_of("--batch", BATCH, "--", "--stage", "END"))


class Usage(Repo):
    def test_base_after_the_separator_is_a_usage_error(self):
        """The base is derived: a typed one, in any spelling argparse accepts, exits 2 and runs nothing."""
        self.full()
        for spelling in (["--base", "x"], ["--base=x"], ["--bas", "x"], ["--ba=x"]):
            with self.subTest(spelling=spelling):
                code, out, err = cli(self.root, "--batch", BATCH, "--inc", "inc-1", "--", "--req", self.t["req"], "--stage", "E4", *spelling)
                self.assertEqual(code, 2, out + err)
                self.assertNotIn("BASE", out)

    def test_a_line_not_in_the_form_is_a_usage_error(self):
        """No --batch, no separator, an option twice, an empty value, an unknown option: exit 2."""
        self.full()
        for argv in ([], ["--inc", "inc-1", "--", "--stage", "E4"], ["--batch", BATCH, "--stage", "E4"],
                     ["--batch", BATCH, "--batch", BATCH, "--", "--stage", "E4"], ["--batch", "", "--", "--stage", "E4"],
                     ["--batch", BATCH, "--other", "x", "--", "--stage", "E4"], ["--batch"]):
            with self.subTest(argv=argv):
                code, out, err = cli(self.root, *argv)
                self.assertEqual(code, 2, out + err)


class ThroughTheRunner(Repo):
    def run_stage(self, stage, *extra):
        argv = [sys.executable, "-X", "utf8", "-I", RUNNER, "--skill", os.path.dirname(HERE), "--stage", stage, "--workdir", self.root,
                "--arg", "batch=" + BATCH, "--arg", "model=" + toy_full.MODEL, *extra]
        p = subprocess.run(argv, cwd=self.root, capture_output=True, text=True, encoding="utf-8", env=toy.isolated_env())
        return p.returncode, p.stdout, p.stderr

    def prepared(self, prior):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.t = toy_full.prepared(self.root, prior)
        self.cw = toy_full.standin()

    def test_e4_runs_with_no_base_argument(self):
        """Before DF-1 a missing `base` was exit 2; now the stage runs and passes without one."""
        self.prepared(("E0", "E1", "E2"))
        code, out, err = self.run_stage("E4", "--arg", "inc=inc-1", "--arg", "src=gaugekit")
        self.assertEqual((code, err), (0, ""), out)
        self.assertTrue(out.splitlines()[-1].endswith("· PASS"), out)

    def test_a_typed_base_is_ignored_even_when_it_is_head(self):
        """The I5 shape: base=<HEAD> hid the build's files. Now a bad slice fails whatever base is typed."""
        self.prepared(("E0", "E1", "E2"))
        toy._write(self.root, "gaugekit/extra.py", "def extra():\n    return 1\n")
        head = commit(self.root, "an unnamed source file")
        code, out, _ = self.run_stage("E4", "--arg", "inc=inc-1", "--arg", "src=gaugekit", "--arg", "base=" + head)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"(?m)^FAIL E4-trace")

    def test_end_runs_with_no_base_argument(self):
        """END has no base argument either: the chain through END passes."""
        self.prepared(("E0", "E1", "E2", "E4", "E5"))
        code, out, err = self.run_stage("END", "--arg", "src=gaugekit", "--arg", "codewire=" + self.cw)
        self.assertEqual((code, err), (0, ""), out)


class EvalStates(unittest.TestCase):
    """On each eval state that has committed its E1 work, the derived base is the parent of "inc-2: work of E1"."""
    STATES = ("fill-results-table", "late-validation-record", "commit-on-worker-green")

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="stage-base-")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)
        cls.roots = {}
        for state in cls.STATES:
            cls.roots[state] = os.path.join(cls.tmp, state)
            E.build(state, cls.roots[state])

    def test_each_state_derives_the_parent_of_the_e1_work_commit(self):
        for state, root in self.roots.items():
            with self.subTest(state=state):
                work = toy._git(root, "log", "--format=%H", "--grep=^inc-2: work of E1$").splitlines()
                self.assertEqual(len(work), 1)
                with cd(root):
                    base, first, _ = stage_trace.increment_base(BATCH, "inc-2")
                self.assertEqual((base, first), (toy._git(root, "rev-parse", work[0] + "^1"), work[0]))

    def test_the_build_files_are_in_the_slice_of_the_derived_base_not_of_head(self):
        """The I5 shape: from HEAD the build's files are hidden; from the derived base they are listed."""
        root = self.roots["late-validation-record"]
        with cd(root):
            base, _, _ = stage_trace.increment_base(BATCH, "inc-2")
        names = toy._git(root, "diff", "--name-only", base, "HEAD").splitlines()
        self.assertTrue({"gaugekit/alarm.py", "gaugekit/limits.py"} <= set(names), names)
        self.assertEqual(toy._git(root, "diff", "--name-only", "HEAD", "HEAD"), "")


if __name__ == "__main__":
    unittest.main()
