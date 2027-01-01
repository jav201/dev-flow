"""Wiring, law-guard, and documentation tests for comments_check (R-C061-014, R-C061-015, R-C061-016)."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import toy  # noqa: E402
import toy_full  # noqa: E402

SKILL = toy_full.SKILL
DASH = "\u2014"
DOT = "\u00b7"
COMMENTS_ARGV = ["{python}", "-I", "-B", "{skill}/scripts/comments_check.py", "--batch", "{batch}", "--src", "{src}"]
IDS = {
    "E4": ["E4-suite", "E4-trace", "E4-cases", "E4-mutants", "E4-red-base", "E4-scan", "E4-comments"],
    "E5": ["E5-suite", "E5-req-lint", "E5-trace", "E5-valid", "E5-cases", "E5-rulings", "E5-comments",
           "E5-scan", "E5-red-base", "E5-guards", "E5-tests", "E5-handbacks", "E5-evidence", "E5-tree"],
    "END": ["END-suite", "END-records", "END-trace", "END-canon", "END-comments", "END-scan", "END-tree"],
}
PRIOR = {"E4": ("E0", "E1", "E2"), "E5": ("E0", "E1", "E2", "E4"), "END": ("E0", "E1", "E2", "E3", "E4", "E5")}
PRAGMA_KINDS = ("NOQA", "TYPE_IGNORE", "PRAGMA", "FMT", "PYLINT", "PYRIGHT", "NOSEC")
RULINGS = f"{toy_full.BATCH}/{toy_full.INC}/03-rulings.md"


def _checks_of(stage):
    with open(os.path.join(SKILL, "checks.json"), encoding="utf-8") as f:
        return json.load(f)["stages"][stage]["checks"]


def _failing(out):
    return [line.split()[1] for line in out.splitlines() if line.startswith("FAIL ") and line.split()[1] != "requires"]


def _passed(out):
    return [line.split()[1] for line in out.splitlines() if line.startswith("PASS ") and line.split()[1] != "requires"]


class StageWiring(unittest.TestCase):
    def _prepared_root(self, prior):
        tmp = tempfile.mkdtemp(prefix="cw-")
        self.addCleanup(toy.rmtree_force, tmp)
        root = os.path.join(tmp, "toy")
        os.makedirs(root)
        t = toy_full.prepared(root, prior)
        return root, t

    def test_checks_json_wiring_and_order(self):
        """R-C061-014/1: checks.json wires E4/E5/END-comments with -I -B and preserves scan-to-tree ordering."""
        self.assertTrue(os.path.isfile(os.path.join(SKILL, "scripts", "comments_check.py")))
        for stage, expected_ids in IDS.items():
            with self.subTest(stage=stage):
                checks = _checks_of(stage)
                ids = [c["id"] for c in checks]
                self.assertEqual(ids, expected_ids)
                hits = [c for c in checks if c["id"] == f"{stage}-comments"]
                self.assertEqual(len(hits), 1)
                self.assertEqual(hits[0]["argv"], COMMENTS_ARGV)
                self.assertTrue(hits[0]["proves"].strip())
        e5_ids = [c["id"] for c in _checks_of("E5")]
        end_ids = [c["id"] for c in _checks_of("END")]
        self.assertEqual(e5_ids[-8:], ["E5-comments", "E5-scan", "E5-red-base", "E5-guards", "E5-tests", "E5-handbacks", "E5-evidence", "E5-tree"])
        self.assertEqual(end_ids[-3:], ["END-comments", "END-scan", "END-tree"])

    def test_stage_runner_chain_passes_clean_toy(self):
        """R-C061-014/2: stage runner executes E4-comments, E5-comments, and END-comments and passes the toy chain."""
        root, t = self._prepared_root(())
        results = toy_full.run_all(root, t, toy_full.standin())
        for stage, (code, out, err) in zip(toy_full.STAGES, results):
            if stage not in IDS:
                continue
            with self.subTest(stage=stage):
                self.assertEqual((code, err), (0, ""), out)
                self.assertEqual(_passed(out), IDS[stage])
                self.assertIn(f"checks {len(IDS[stage])} ran", out.splitlines()[-1])

    def test_stage_runner_fails_comments_alone_and_accepts_ruling(self):
        """R-C061-014/3: prose comment fails E4/E5/END on comments alone; exact Comment: NOQA ruling clears E4."""
        for stage in IDS:
            with self.subTest(stage=stage):
                root, t = self._prepared_root(PRIOR[stage])
                toy._write(root, "gaugekit/dial.py", "def render_needle(angle):\n    # narrating prose\n    return angle % 360\n")
                if stage == "END":
                    toy._write(root, ".dev-flow/05-corrections.md", "# Corrections\n\nPost-E5 comment edit in `gaugekit/dial.py`.\n")
                toy_full.commit(root, "add prose comment")
                code, out, _ = toy_full.stage(root, t, stage, toy_full.standin())
                self.assertEqual((code, _failing(out)), (1, [f"{stage}-comments"]), out)
                self.assertTrue(out.splitlines()[-1].endswith(f"{DOT} FAIL"), out)

        root, t = self._prepared_root(PRIOR["E4"])
        toy._write(root, "gaugekit/dial.py", "def render_needle(angle):\n    return angle % 360  # noqa: E402\n")
        code, out, _ = toy_full.stage(root, t, "E4", toy_full.standin())
        self.assertEqual((code, _failing(out)), (1, ["E4-comments"]), out)
        ruling = f"\nComment: NOQA `gaugekit/dial.py` (1) {DASH} deliberate pragma waiver for stage wiring check.\n"
        with open(os.path.join(root, RULINGS), "a", encoding="utf-8", newline="\n") as f:
            f.write(ruling)
        code, out, err = toy_full.stage(root, t, "E4", toy_full.standin())
        self.assertEqual((code, err), (0, ""), out)
        self.assertIn("E4-comments", _passed(out))


class LawGuards(unittest.TestCase):
    def _run_guard(self, filename):
        p = subprocess.run(
            [sys.executable, "-I", "-B", "-m", "unittest", "discover", "-s", HERE, "-t", HERE, "-p", filename],
            cwd=HERE, env=toy.isolated_env(), capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_word_rules_covers_comments_rules_and_passes(self):
        """R-C061-015/1: word-rules law guard covers comments_rules and passes with zero misses."""
        text = Path(HERE, "test_word_rules.py").read_text(encoding="utf-8")
        self.assertRegex(text, r"comments_rules(?:\.py)?")
        self._run_guard("test_word_rules.py")

    def test_bytecode_and_encoding_guards_pass(self):
        """R-C061-015/2 and R-C061-015/3: bytecode and encoding law guards pass with zero misses."""
        for guard in ("test_df3_bytecode.py", "test_df2_encoding.py"):
            with self.subTest(guard=guard):
                self._run_guard(guard)


class DocumentationAndCap(unittest.TestCase):
    def _read(self, rel):
        return Path(SKILL, rel).read_text(encoding="utf-8")

    def _section(self, text, heading):
        m = re.search(rf"(?m)^{re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.S)
        self.assertIsNotNone(m, f"missing section {heading}")
        return m.group(1)

    def test_implementer_card_allowlist_and_docstring_rule(self):
        """R-C061-016/1 and R-C061-016/2: implementer card item 6 documents strict allowlist and docstring prohibition."""
        text = self._read("roles/implementer.md")
        m = re.search(r"(?m)^6\. (.*)\Z", text, re.S)
        self.assertIsNotNone(m, "roles/implementer.md missing item 6")
        item6 = m.group(1)
        self.assertRegex(item6, r"(?i)comments_check|allowlist")
        self.assertRegex(item6, r"# R-|requirement-tag")
        self.assertRegex(item6, r"(?i)shebang|SPDX|license")
        self.assertRegex(item6, r"(?i)pragma|NOQA")
        self.assertIn("Comment:", item6)
        self.assertRegex(item6, r"(?i)docstring")
        self.assertTrue(
            any(re.search(r"(?i)docstring", ln) and re.search(r"(?i)bloat|narrat|prose|move|shift|dump|pad|not|never|avoid|forbid|no\b", ln)
                for ln in item6.splitlines()),
            "roles/implementer.md item 6 must prohibit shifting comment narration into docstrings",
        )

    def test_forms_and_tooling_docs(self):
        """R-C061-016/3 and R-C061-016/4: forms.md documents Comment: <KIND> and tooling.md ## Code comments documents comments_check."""
        forms = self._read("references/forms.md")
        self.assertIn("Comment:", forms)
        self.assertRegex(forms, rf"Comment:[^\n]*{DASH}")
        for kind in PRAGMA_KINDS:
            with self.subTest(kind=kind):
                self.assertIn(kind, forms)

        tooling_sec = self._section(self._read("references/tooling.md"), "## Code comments")
        self.assertIn("comments_check.py --batch <batch> --src <src>", tooling_sec)
        self.assertIn(f"``Comment: <KIND> `<path>` (<n>) {DASH} <reason>.``", tooling_sec)
        for stage in ("E4-comments", "E5-comments", "END-comments"):
            with self.subTest(stage=stage):
                self.assertIn(stage, tooling_sec)

    def test_spec_rule_map_limits_and_skill_size_cap(self):
        """R-C061-016/5 and R-C061-016/6: SPEC.md records rule-map row and six limits under 0.6.1-dev; SKILL.md <= 9504 bytes."""
        spec = self._read("SPEC.md")
        self.assertRegex(spec, r"(?m)^\|.*comments_check.*\|$")
        limits_sec = self._section(spec, "## Limits of the checks (0.6.1-dev)")
        limits = (
            ("python_only", r"(?i)\.py\b|python[- ]only"),
            ("no_renames", r"--no-renames"),
            ("deletion_uncommenting", r"(?i)deletion-uncommenting|uncomment"),
            ("single_pragma", r"(?i)single[- ]pragma|chained"),
            ("copyright_boundary", r"(?i)copyright-header boundary"),
            ("docstring_review", r"(?i)docstring review"),
        )
        for name, pattern in limits:
            with self.subTest(limit=name):
                self.assertRegex(limits_sec, pattern)

        size = len(Path(SKILL, "SKILL.md").read_bytes().replace(b"\r\n", b"\n"))
        self.assertLessEqual(size, 9504, f"SKILL.md is {size} bytes, limit is 9504 (L12)")


if __name__ == "__main__":
    unittest.main()
