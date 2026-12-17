"""references/forms.md (E0-4, REC-2, E1-1, E2-5, E3-5, E4-6, E5-3; failures F2, F1, F21, F6, F8, F11, F13): the example under each file's
heading is written into a project as the file the heading names, on top of the full toy's code and tests, committed, and the check the
heading names runs on it and must pass. A form the reference shows and its own check refuses would teach a record no stage accepts."""
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import toy_full  # noqa: E402

SKILL = toy_full.SKILL
SCRIPTS = os.path.join(SKILL, "scripts")
FORMS = os.path.join(SKILL, "references", "forms.md")
BATCH = ".dev-flow"
INC = BATCH + "/inc-1"
TARGETS = {
    "<batch>/00-increments.md": BATCH + "/00-increments.md",
    "<batch>/<increment>/01-requirements.md": INC + "/01-requirements.md",
    "<batch>/<increment>/graph.md": INC + "/graph.md",
    "<batch>/<increment>/03-rulings.md": INC + "/03-rulings.md",
    "<batch>/<increment>/02-test-cases-<group>.md": INC + "/02-test-cases-core.md",
    "<batch>/<increment>/suite.json": INC + "/suite.json",
    "<batch>/<increment>/evidence/mutants.txt": INC + "/evidence/mutants.txt",
    "<batch>/<increment>/04-validation.md": INC + "/04-validation.md",
    "REQUIREMENTS.md": "REQUIREMENTS.md",
}


def examples():
    """-> {heading file name: text of the first fenced block under that heading}."""
    found, name, inside, buf = {}, None, False, []
    with open(FORMS, encoding="utf-8") as f:
        for line in f.read().splitlines():
            m = re.match(r"## `([^`]+)`", line)
            if not inside and m:
                name = m.group(1)
            elif not inside and line.startswith("```") and name and name not in found:
                inside, buf = True, []
            elif inside and line.startswith("```"):
                found[name] = "\n".join(buf) + "\n"
                inside = False
            elif inside:
                buf.append(line)
    return found


class FormsReference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = cls.tmp.name
        toy_full.build(cls.root)
        texts = examples()
        missing = sorted(set(TARGETS) - set(texts))
        if missing:
            raise AssertionError(f"forms.md holds no fenced example under: {missing}")
        for heading, rel in TARGETS.items():
            text = texts[heading]
            if rel.endswith("suite.json"):
                text = text.replace("<project interpreter>", sys.executable.replace("\\", "\\\\"))
            toy_full.toy._write(cls.root, rel, text)
        toy_full.toy._git(cls.root, "add", "-A")
        toy_full.toy._git(cls.root, "commit", "-q", "-m", "the reference examples")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_check(self, script, *args):
        p = subprocess.run([sys.executable, "-I", os.path.join(SCRIPTS, script), *args], cwd=self.root, capture_output=True,
                           text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, f"{script} {' '.join(args)}\n{p.stdout}{p.stderr}")
        self.assertTrue(p.stdout.splitlines()[-1].endswith("· PASS"), p.stdout)

    def test_the_toy_stays_the_toy_with_the_examples_in_place(self):
        """The reference examples replaced the toy's files, not its code: the source and the tests the checks read are still there."""
        for rel in ("gaugekit/dial.py", "tests/test_dial.py"):
            self.assertTrue(os.path.isfile(os.path.join(self.root, rel)))

    def test_plan(self):
        """E0-4 / F2: the increment plan example passes plan_check."""
        self.run_check("plan_check.py", BATCH, "--inc", "inc-1")

    def test_requirements(self):
        """E1-1 / F21: the requirements example passes req_lint."""
        self.run_check("req_lint.py", "--", INC + "/01-requirements.md")

    def test_graph(self):
        """E2-5 / F6: the graph example passes graph_check with the stand-in lint (every active requirement has a node with an example)."""
        self.run_check("graph_check.py", "--codewire", toy_full.standin(), BATCH, "inc-1")

    def test_rulings(self):
        """E3-5, E5-2 / F8, R-TAN-001..003: the rulings example passes rulings_check at E3 and E5."""
        self.run_check("rulings_check.py", "--stage", "E3", INC)
        self.run_check("rulings_check.py", "--stage", "E5", INC)

    def test_cases(self):
        """REC-2 / F1: the case example passes case_check."""
        self.run_check("case_check.py", INC)

    def test_suite(self):
        """E4-4 / F12: the suite.json example, with the project interpreter filled in, runs and passes suite_check."""
        self.run_check("suite_check.py", INC)

    def test_mutants(self):
        """E4-6 / F11: the mutants example passes mutant_check together with the rulings example (its survivor is ruled)."""
        self.run_check("mutant_check.py", INC)

    def test_validation(self):
        """E5-3 / F21: the validation example passes valid_check (the record and its evidence file are committed)."""
        self.run_check("valid_check.py", INC + "/01-requirements.md")

    def test_canon(self):
        """END-3 / F25, F26: the REQUIREMENTS.md canon example passes canon_check at END against the requirements example."""
        self.run_check("canon_check.py", "--stage", "END", "--canon", "REQUIREMENTS.md", "--batch", BATCH)


if __name__ == "__main__":
    unittest.main()
