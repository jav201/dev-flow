"""Unit tests for comments_rules: parse_rulings, apply_rulings, and cap_findings."""
import os
import sys
import tempfile
import unittest

SCRIPTS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "scripts"))
WHERE = ".dev-flow/c1/inc-1/03-rulings.md"
BAD_FORM = "comment ruling line is not in the comment ruling form"
DASH = "\u2014"


def _mods():
    if SCRIPTS not in sys.path:
        sys.path.insert(0, SCRIPTS)
    import comments_rules
    import md_lines
    return comments_rules, md_lines


def _parse_md(text, where=WHERE):
    R, M = _mods()
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "03-rulings.md")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        lines, finds = M.load(path)
    return R.parse_rulings(where, lines, finds)


def _ruling(kind, path, count, n=4, where=WHERE):
    return {"kind": kind, "path": path, "count": count, "where": where, "n": n}


class ParseRulings(unittest.TestCase):
    def test_valid_and_fenced_ruling_lines(self):
        """R-C061-010/1: column-0 rulings parse for all seven families; fenced Comment lines are ignored."""
        R, _ = _mods()
        body = ["# Rulings", ""]
        expected = []
        for idx, kind in enumerate(R.PRAGMA_KINDS, start=3):
            path = f"pkg/mod_{idx}.py"
            body.append(f"Comment: {kind} `{path}` ({idx}) {DASH} deliberate pragma waiver for tool check.")
            expected.append(_ruling(kind, path, idx, n=idx))
        body += ["", "```text", "Comment: bad line inside a code fence", "```", "", "Plain note without prefix.", ""]
        parsed, gaps = _parse_md("\n".join(body))
        self.assertEqual((parsed, gaps), (expected, []))

    def test_non_text_kinds_refused(self):
        """R-C061-010/2: indented cont, quote, field, and bad lines holding Comment: are refused."""
        cases = (
            ("cont", f"Intro text.\n  Comment: NOQA `pkg/a.py` (1) {DASH} sibling import follows path setup.\n", 2),
            ("quote", f"> Comment: NOQA `pkg/a.py` (1) {DASH} sibling import follows path setup.\n", 1),
            ("field", f"- **Comment:** NOQA `pkg/a.py` (1) {DASH} sibling import follows path setup.\n", 1),
            ("bad", f"Comment: NOQA `pkg/a.py` (1) {DASH} sibling <tag> follows path setup.\n", 1),
        )
        for name, text, lineno in cases:
            with self.subTest(kind=name):
                parsed, gaps = _parse_md(text)
                self.assertEqual(parsed, [])
                self.assertEqual(gaps, [f"{WHERE}:{lineno}: {BAD_FORM}"])

    def test_missing_or_unknown_kind_refused(self):
        """R-C061-010/3: missing, unknown, lowercase, or DISALLOWED pragma kinds are refused."""
        lines = (
            f"Comment: `pkg/a.py` (1) {DASH} sibling import follows path setup.\n",
            f"Comment: BOGUS `pkg/a.py` (1) {DASH} sibling import follows path setup.\n",
            f"Comment: DISALLOWED `pkg/a.py` (1) {DASH} cannot waive disallowed prose comment.\n",
            f"Comment: noqa `pkg/a.py` (1) {DASH} sibling import follows path setup.\n",
        )
        for text in lines:
            with self.subTest(line=text.strip()):
                parsed, gaps = _parse_md(text)
                self.assertEqual((parsed, gaps), ([], [f"{WHERE}:1: {BAD_FORM}"]))

    def test_non_canonical_paths_refused(self):
        """R-C061-010/4: non-canonical, rooted, backslash, parent-segment, dot, and glob paths are refused."""
        bad_paths = (
            "./pkg/a.py",
            "/pkg/a.py",
            "pkg\\a.py",
            "pkg/../pkg/a.py",
            "pkg/./a.py",
            ".",
            "pkg/*.py",
            "pkg/?.py",
            "pkg/[a].py",
            "pkg/a.py/",
        )
        for path in bad_paths:
            with self.subTest(path=path):
                text = f"Comment: NOQA `{path}` (1) {DASH} sibling import follows path setup.\n"
                parsed, gaps = _parse_md(text)
                self.assertEqual((parsed, gaps), ([], [f"{WHERE}:1: {BAD_FORM}"]))

    def test_bad_count_dash_or_period_refused(self):
        """R-C061-010/5: zero, zero-padded, negative counts, ASCII dash, bare path, or missing period fail."""
        lines = (
            f"Comment: NOQA `pkg/a.py` (0) {DASH} sibling import follows path setup.\n",
            f"Comment: NOQA `pkg/a.py` (01) {DASH} sibling import follows path setup.\n",
            f"Comment: NOQA `pkg/a.py` (-1) {DASH} sibling import follows path setup.\n",
            "Comment: NOQA `pkg/a.py` (1) -- sibling import follows path setup.\n",
            f"Comment: NOQA `pkg/a.py` (1) {DASH} sibling import follows path setup\n",
            f"Comment: NOQA pkg/a.py (1) {DASH} sibling import follows path setup.\n",
        )
        for text in lines:
            with self.subTest(line=text.strip()):
                parsed, gaps = _parse_md(text)
                self.assertEqual((parsed, gaps), ([], [f"{WHERE}:1: {BAD_FORM}"]))

    def test_placeholder_or_short_reason_refused(self):
        """R-C061-010/6: placeholder reasons and reasons under 3 alpha words in either reading fail."""
        reasons = (
            "TBD.",
            "TODO fix later.",
            "none needed here.",
            "n/a for now.",
            "two words.",
            "**a**b word.",
            "123 456 789.",
        )
        for reason in reasons:
            with self.subTest(reason=reason):
                text = f"Comment: NOQA `pkg/a.py` (1) {DASH} {reason}\n"
                parsed, gaps = _parse_md(text)
                self.assertEqual((parsed, gaps), ([], [f"{WHERE}:1: {BAD_FORM}"]))


class ApplyRulings(unittest.TestCase):
    def test_single_and_multi_family_exact_waiver(self):
        """R-C061-011/1 and R-C061-011/2: single and multi-family exact rulings waive matches and sum ruled."""
        R, _ = _mods()
        findings = [("pkg/a.py", 2, "NOQA"), ("pkg/a.py", 5, "NOQA")]
        self.assertEqual(R.apply_rulings(findings, [_ruling("NOQA", "pkg/a.py", 2, n=3)]), ([], 2, []))

        multi = [("pkg/a.py", 2, "NOQA"), ("pkg/a.py", 4, "TYPE_IGNORE"), ("pkg/a.py", 9, "TYPE_IGNORE")]
        rulings = [_ruling("NOQA", "pkg/a.py", 1, n=3), _ruling("TYPE_IGNORE", "pkg/a.py", 2, n=4)]
        self.assertEqual(R.apply_rulings(multi, rulings), ([], 3, []))

    def test_disallowed_never_waived(self):
        """R-C061-008/7: DISALLOWED comments are never waived by pragma rulings."""
        R, _ = _mods()
        findings = [("pkg/a.py", 4, "NOQA"), ("pkg/a.py", 5, "DISALLOWED")]
        kept, ruled, gaps = R.apply_rulings(findings, [_ruling("NOQA", "pkg/a.py", 1, n=3)])
        self.assertEqual((kept, ruled, gaps), ([("pkg/a.py", 5, "DISALLOWED")], 1, []))

        kept2, ruled2, gaps2 = R.apply_rulings([("pkg/a.py", 5, "DISALLOWED")], [_ruling("DISALLOWED", "pkg/a.py", 1, n=4)])
        self.assertEqual(kept2, [("pkg/a.py", 5, "DISALLOWED")])
        self.assertEqual(ruled2, 0)
        self.assertEqual(gaps2, [f"{WHERE}:4: comment ruling matches no tool pragma"])

    def test_cross_family_non_substitution_and_unused(self):
        """R-C061-011/3, R-C061-012/1, and R-C061-012/2: cross-family and unused rulings fail and keep findings."""
        R, _ = _mods()
        findings = [("pkg/a.py", 4, "NOSEC")]
        kept, ruled, gaps = R.apply_rulings(findings, [_ruling("NOQA", "pkg/a.py", 1, n=5)])
        self.assertEqual((kept, ruled, gaps), (findings, 0, [f"{WHERE}:5: comment ruling matches no tool pragma"]))

        kept2, ruled2, gaps2 = R.apply_rulings([], [_ruling("FMT", "pkg/other.py", 1, n=6)])
        self.assertEqual((kept2, ruled2, gaps2), ([], 0, [f"{WHERE}:6: comment ruling matches no tool pragma"]))

    def test_under_and_over_count_refused(self):
        """R-C061-012/3 and R-C061-012/4: under-count and over-count rulings keep findings and emit count gaps."""
        R, _ = _mods()
        two = [("pkg/a.py", 4, "NOQA"), ("pkg/a.py", 6, "NOQA")]
        self.assertEqual(
            R.apply_rulings(two, [_ruling("NOQA", "pkg/a.py", 1, n=7)]),
            (two, 0, [f"{WHERE}:7: comment ruling covers 1 pragma(s), the file has 2"]),
        )
        one = [("pkg/a.py", 4, "NOQA")]
        self.assertEqual(
            R.apply_rulings(one, [_ruling("NOQA", "pkg/a.py", 2, n=8)]),
            (one, 0, [f"{WHERE}:8: comment ruling covers 2 pragma(s), the file has 1"]),
        )

    def test_duplicate_ruling_refused(self):
        """R-C061-010/7: a second ruling for the same (kind, path) emits a duplicate gap without double counting."""
        R, _ = _mods()
        one = [("pkg/a.py", 4, "NOQA")]
        rulings = [_ruling("NOQA", "pkg/a.py", 1, n=4), _ruling("NOQA", "pkg/a.py", 1, n=9)]
        kept, ruled, gaps = R.apply_rulings(one, rulings)
        self.assertEqual((kept, ruled, gaps), ([], 1, [f"{WHERE}:9: duplicate comment ruling for NOQA pkg/a.py"]))


class CapFindings(unittest.TestCase):
    def test_cap_five_per_file_and_messages(self):
        """R-C061-013/3: cap_findings translates labels, sorts by path and line, and caps at 5 per file."""
        R, _ = _mods()
        seven = [("pkg/a.py", n, "DISALLOWED") for n in (12, 2, 10, 4, 8, 6, 14)]
        expected = [("pkg/a.py", n, "disallowed comment") for n in (2, 4, 6, 8, 10)]
        expected.append(("pkg/a.py", 0, "2 more finding(s) not printed"))
        self.assertEqual(R.cap_findings(seven), expected)

        self.assertEqual(R.cap_findings([("pkg/a.py", 3, "NOQA")]), [("pkg/a.py", 3, "unruled tool pragma (NOQA)")])

        mixed = [
            ("pkg/b.py", 7, "NOQA"),
            ("pkg/b.py", 1, "DISALLOWED"),
            ("pkg/b.py", 6, "NOQA"),
            ("pkg/b.py", 2, "DISALLOWED"),
            ("pkg/b.py", 5, "NOQA"),
            ("pkg/b.py", 3, "DISALLOWED"),
            ("pkg/b.py", 4, "DISALLOWED"),
            ("pkg/a.py", 9, "NOSEC"),
        ]
        self.assertEqual(
            R.cap_findings(mixed),
            [
                ("pkg/a.py", 9, "unruled tool pragma (NOSEC)"),
                ("pkg/b.py", 1, "disallowed comment"),
                ("pkg/b.py", 2, "disallowed comment"),
                ("pkg/b.py", 3, "disallowed comment"),
                ("pkg/b.py", 4, "disallowed comment"),
                ("pkg/b.py", 5, "unruled tool pragma (NOQA)"),
                ("pkg/b.py", 0, "2 more finding(s) not printed"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
