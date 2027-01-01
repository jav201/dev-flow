"""Tests for Increment 4: E3-1 required gate, F-22 END rulings re-check, END-1/4/6 corrections/guards/review-page, RUN-10/R-12 steps.log, canon hardening, valid_check cross-checks, and expanded model families + E3 Where."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

TESTS = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(TESTS), "scripts")
sys.path.insert(0, TESTS)
sys.path.insert(0, SCRIPTS)
import rulings_check  # noqa: E402
import toy  # noqa: E402
import toy_full  # noqa: E402


def _write(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _run(root, script, *args):
    return subprocess.run(
        [sys.executable, "-I", "-B", os.path.join(SCRIPTS, script), *args],
        cwd=root, env=toy.isolated_env(), capture_output=True, text=True, encoding="utf-8",
    )


class ChainAndValidCrosscheckTest(unittest.TestCase):
    def _done_repo(self):
        root = tempfile.mkdtemp(prefix="df-inc4-")
        self.addCleanup(toy.rmtree_force, root)
        t = toy_full.prepared(root, ("E0", "E1", "E2", "E3", "E4", "E5"))
        return root, t, toy_full.standin()

    def test_valid_crosschecks_mutant_score_and_open_review_findings(self):
        root, _, _ = self._done_repo()
        # Baseline PASS
        res = _run(root, "valid_check.py", ".dev-flow/inc-1/01-requirements.md")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        # Lie about mutant score (4/5 when evidence/mutants.txt has 5/5 killed) -> FAIL
        _write(root, ".dev-flow/inc-1/04-validation.md", toy.VALID.replace("5/5 killed.", "4/5 killed."))
        toy_full.commit(root, "wrong mutant score")
        res = _run(root, "valid_check.py", ".dev-flow/inc-1/01-requirements.md")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("disagrees with evidence/mutants.txt (5/5)", res.stdout)

        # Restore mutant score, add open E5 MAJOR deferred in 03-rulings.md -> valid_check FAIL
        _write(root, ".dev-flow/inc-1/04-validation.md", toy.VALID)
        _write(
            root, ".dev-flow/inc-1/03-rulings.md",
            toy_full.RULINGS.replace("E5: no findings.\n", "")
            + "\n| Id | Stage | Severity | Ruling | Where |\n|---|---|---|---|---|\n"
            + "| F-9 | E5 | MAJOR | deferred | `gaugekit/dial.py` |\n",
        )
        toy_full.commit(root, "open major")
        res = _run(root, "valid_check.py", ".dev-flow/inc-1/01-requirements.md")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("is still open in 03-rulings.md", res.stdout)

    def test_end_catches_post_e5_rulings_edit_and_fake_no_failures_and_steps_log_and_canon_stories(self):
        root, _, cw = self._done_repo()
        # 1) Post-E5 edit to gaugekit/dial.py while 05-corrections.md still says "No failures." -> FAIL
        _write(root, "gaugekit/dial.py", "def render_needle(angle):\n    return (angle + 360) % 360\n")
        toy_full.commit(root, "unlogged post-E5 edit")
        res = _run(root, "end_check.py", "--codewire", cw, "--canon", "REQUIREMENTS.md", "--src", "gaugekit", "--tests", "tests", ".dev-flow")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("claims 'No failures.'", res.stdout)

        # Log the correction + valid Review page witness -> clears END-1, fails if html missing, passes when committed
        _write(root, ".dev-flow/05-corrections.md", "# Corrections\n\nFixed wrap for negative angle.\n\nReview page: `docs/review.html`\n")
        toy_full.commit(root, "log correction with missing html")
        res = _run(root, "end_check.py", "--codewire", cw, "--canon", "REQUIREMENTS.md", "--src", "gaugekit", "--tests", "tests", ".dev-flow")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("Review page 'docs/review.html'", res.stdout)

        _write(root, "docs/review.html", "<!doctype html><html><body>Review</body></html>\n")
        toy_full.commit(root, "commit review page")
        res = _run(root, "end_check.py", "--codewire", cw, "--canon", "REQUIREMENTS.md", "--src", "gaugekit", "--tests", "tests", ".dev-flow")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        # 2) steps.log invisible Cf char in model + 3 consecutive FAILs without Retry: -> FAIL
        log_path = os.path.join(root, ".dev-flow/steps.log")
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"stage": "E4", "unit": "inc-1", "result": "FAIL", "args": {"model": "claude\u200b-sonnet"}}) + "\n")
            f.write(json.dumps({"stage": "E4", "unit": "inc-1", "result": "FAIL", "args": {"model": "claude-sonnet"}}) + "\n")
            f.write(json.dumps({"stage": "E4", "unit": "inc-1", "result": "FAIL", "args": {"model": "claude-sonnet"}}) + "\n")
        res = _run(root, "end_check.py", "--codewire", cw, "--canon", "REQUIREMENTS.md", "--src", "gaugekit", "--tests", "tests", ".dev-flow")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("RUN-10", res.stdout)
        self.assertIn("R-12", res.stdout)

        # 3) Formal canon missing US-2 story -> FAIL
        _write(root, "REQUIREMENTS.md", "# Canon\n\n### Dial\n\n**US-1.** Story one.\n" + "".join(f"- {i}\n" for i in toy.IDS))
        res = _run(root, "end_check.py", "--codewire", cw, "--canon", "REQUIREMENTS.md", "--src", "gaugekit", "--tests", "tests", ".dev-flow")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("missing batch story US-2", res.stdout)

    def test_e3_required_when_shared_interfaces_non_none_and_expanded_families_and_where_check(self):
        # Expanded model families
        for model, fam in (("o5-mini", "openai"), ("llama-3.3-70b", "meta"), ("mistral-large", "mistral"),
                           ("codestral-latest", "mistral"), ("grok-3", "xai"), ("command-r-plus", "cohere")):
            self.assertEqual(rulings_check.model_family(model), fam)

        # E3 Where check against sibling design files
        root, _, _ = self._done_repo()
        _write(
            root, ".dev-flow/inc-1/03-rulings.md",
            toy_full.RULINGS.replace("E3: no findings.\n", "")
            + "\n| Id | Stage | Severity | Ruling | Where |\n|---|---|---|---|---|\n"
            + "| F-1 | E3 | MAJOR | fixed | totally_fake_place |\n",
        )
        res = _run(root, "rulings_check.py", "--stage", "E3", ".dev-flow/inc-1")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("names no artifact, ID, or node", res.stdout)

        # Valid Where naming render_needle -> PASS
        _write(
            root, ".dev-flow/inc-1/03-rulings.md",
            toy_full.RULINGS.replace("E3: no findings.\n", "")
            + "\n| Id | Stage | Severity | Ruling | Where |\n|---|---|---|---|---|\n"
            + "| F-1 | E3 | MAJOR | fixed | `graph.md` render_needle |\n",
        )
        res = _run(root, "rulings_check.py", "--stage", "E3", ".dev-flow/inc-1")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)


if __name__ == "__main__":
    unittest.main()
