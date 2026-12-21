"""DF-3: the skill's own commands leave no bytecode folder in the skill folder. A `__pycache__` written beside the scripts is an
artifact nobody asked for and a drift in a folder that is read as a whole; the commands of the skill therefore run with `-B`."""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import toy_full

SKILL = toy_full.SKILL
# These four are pinned or are a template written into a throwaway folder: their bytes are fixed by a source outside this skill.
PINNED = ("run_checks.py", "stage_record.py", "stage_spec.py", "mutant_runner_template.py")


def lines_of(pattern):
    for path in sorted(glob.glob(os.path.join(SKILL, pattern))):
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                yield os.path.relpath(path, SKILL), n, line


def stage_argv(skill, root, t, flags):
    """The stage line as the skill writes it, with the interpreter flags given."""
    return ([sys.executable] + flags + [os.path.join(skill, "scripts", "run_checks.py"), "--skill", skill, "--stage", "E1",
            "--workdir", root, "--arg", "batch=" + t["batch"], "--arg", "inc=" + t["inc"], "--arg", "model=" + toy_full.MODEL])


class Form(unittest.TestCase):
    def test_every_python_argv_of_checks_json_has_dash_i_then_dash_b(self):
        """A check command without -B writes bytecode into the skill folder on every run; the form keeps a new check from forgetting it."""
        with open(os.path.join(SKILL, "checks.json"), encoding="utf-8") as f:
            text = f.read()
        argvs = [a for a in re.findall(r'"argv": (\[.*?\])', text, re.S) if json.loads(a)[0] == "{python}"]
        self.assertGreaterEqual(len(argvs), 30)
        for a in argvs:
            self.assertEqual(json.loads(a)[1:3], ["-I", "-B"], a)

    def test_the_three_e5_checks_of_h2_are_among_those_argv(self):
        """The count above would stay true if one of the three new checks were dropped and another command added: name them."""
        with open(os.path.join(SKILL, "checks.json"), encoding="utf-8") as f:
            text = f.read()
        argvs = [json.loads(a) for a in re.findall(r'"argv": (\[.*?\])', text, re.S)]
        for name in ("guards_check.py", "tests_check.py", "handback_check.py"):
            with self.subTest(check=name):
                found = [a for a in argvs if a[0] == "{python}" and a[3].endswith("/" + name)]
                self.assertEqual(len(found), 1)
                self.assertEqual(found[0][1:3], ["-I", "-B"])

    def test_the_three_new_argv_of_h3_are_among_those_argv(self):
        """The count above stays true if a new check is dropped and another command added: name the three, the evidence check at E5
        and the tree check at E5 and at END, each with `-I` then `-B` at positions 1 and 2."""
        with open(os.path.join(SKILL, "checks.json"), encoding="utf-8") as f:
            stages = json.load(f)["stages"]
        wanted = (("E5", "evidence_check.py"), ("E5", "tree_check.py"), ("END", "tree_check.py"))
        for stage, name in wanted:
            with self.subTest(stage=stage, check=name):
                found = [c["argv"] for c in stages[stage]["checks"] if c["argv"][0] == "{python}" and c["argv"][3].endswith("/" + name)]
                self.assertEqual(len(found), 1)
                self.assertEqual(found[0][1:3], ["-I", "-B"])

    def test_the_three_new_argv_of_c061_are_among_those_argv(self):
        """R-C061-015: E4-comments, E5-comments, and END-comments each invoke comments_check.py with -I then -B."""
        with open(os.path.join(SKILL, "checks.json"), encoding="utf-8") as f:
            stages = json.load(f)["stages"]
        for stage in ("E4", "E5", "END"):
            with self.subTest(stage=stage, check="comments_check.py"):
                found = [c["argv"] for c in stages[stage]["checks"]
                         if c["argv"][0] == "{python}" and c["argv"][3].endswith("/comments_check.py")]
                self.assertEqual(len(found), 1)
                self.assertEqual(found[0][1:3], ["-I", "-B"])

    def test_every_stage_line_in_the_text_runs_python_with_dash_b(self):
        """The stage line a reader copies from the skill text must not write bytecode either: each such line holds `python3 -B `."""
        for pattern in ("SKILL.md", "references/*.md", "roles/*.md"):
            for path, n, line in lines_of(pattern):
                if "python3 " in line and "run_checks.py" in line:
                    self.assertIn("python3 -B ", line, f"{path}:{n}")

    def test_the_text_check_sees_a_stage_line_in_each_of_the_three_files(self):
        """The form test above passes on an empty set; a stage line reworded or split over two lines would leave it checking nothing.
        Each file that tells a reader how to run a stage must still hold at least one line the check can see."""
        for rel in ("SKILL.md", "references/tooling.md", "roles/integrator.md"):
            seen = [n for _, n, line in lines_of(rel) if "python3 " in line and "run_checks.py" in line]
            self.assertTrue(seen, f"{rel} holds no stage line on one line: the form check would see nothing there")

    def test_every_child_command_of_the_scripts_has_dash_b_after_dash_i(self):
        """A script that starts a child python without -B writes bytecode for the child's imports; the four pinned modules are left out
        because their bytes are fixed by the runner they are copied from or are a template, not skill code."""
        seen = 0
        for path, n, line in lines_of("scripts/*.py"):
            if os.path.basename(path) in PINNED or '[sys.executable, "-I"' not in line:
                continue
            seen += 1
            self.assertIn('[sys.executable, "-I", "-B"', line, f"{path}:{n}")
        self.assertGreaterEqual(seen, 1)


class Behaviour(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.skill = os.path.join(tmp.name, "skill")
        shutil.copytree(SKILL, self.skill, ignore=shutil.ignore_patterns("__pycache__"))
        self.root = os.path.join(tmp.name, "work")
        os.makedirs(self.root)
        self.t = toy_full.prepared(self.root, ("E0",))

    def pycaches(self):
        return [h for h, dirs, _ in os.walk(self.skill) if "__pycache__" in dirs]

    def run_stage(self, flags):
        p = subprocess.run(stage_argv(self.skill, self.root, self.t, flags), cwd=self.root, capture_output=True, text=True,
                           encoding="utf-8")
        return p.returncode, p.stdout + p.stderr

    def test_a_stage_run_as_the_skill_writes_it_leaves_no_bytecode_folder(self):
        """The whole chain (runner, checks, child commands) must pass a stage and leave the skill folder as it found it.
        `-X utf8` is the suite's own form (the runner reads its checks in the platform's encoding); `-B` is what is under test."""
        code, out = self.run_stage(["-X", "utf8", "-B"])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.pycaches(), [], "a bytecode folder was written under the skill copy")
