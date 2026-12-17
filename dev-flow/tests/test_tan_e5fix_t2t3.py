"""Batch tan E5 fix cycle, T2/T3 tests: F-23 views, F-24 condition/bound limit, F-25 /proc/kallsyms, F-31 M3/M4."""
import os
import sys
import tempfile
import unittest

import eval_texts
import toy
from tan_fixtures import (BADGE_ONE, P4_R783718, PLAN_WHERE, ROW_FALSE, ROW_PATH, SCRIPTS, PlanCase, ReqCase,
                          exact_e1_5, lineno, make_plan, make_row, run_plan, run_req_lint)
from tan_fixtures_t1 import INC, WHERE, run_rulings

CAP = 1048576


def add_table_row(base, row):
    lines = base.splitlines()
    idx = max(i for i, ln in enumerate(lines) if ln.startswith("| R-"))
    lines.insert(idx + 1, row)
    return "\n".join(lines) + "\n"


def add_ruling(base, line):
    anchor = "## Slice"
    assert anchor in base
    return base.replace(anchor, "## Rulings\n\n" + line + "\n\n" + anchor, 1)


def base_eval_req2():
    """Derive pre-fix eval_texts.REQ2 (before the honest R-LIMIT-003 hostile-content row was added)."""
    lines = [ln for ln in eval_texts.REQ2.splitlines() if not ln.startswith("| R-LIMIT-003 |")]
    text = "\n".join(lines).replace(", R-LIMIT-003", "") + "\n"
    assert "R-LIMIT-002" in text and "R-LIMIT-003" not in text
    return text


class HostileViewsAndConditionTests(ReqCase):
    """R-TAN-009 (F-23, F-24): bracket-stripped views, condition-only satisfaction, bound limit, and eval_texts.REQ2."""

    def test_r_tan_009_story_brackets_stripped_in_views(self):
        """R-TAN-009/9, R-TAN-009/13 (F-23, F-39, T-104, T-105): story id in condition and trailing brackets never leak into E1-5."""
        # T-104 (F-39): story id US-OVERSIZED-1 inside the condition keeps all 6 E1-5 findings.
        with self.subTest(case="T-104-US-OVERSIZED-1"):
            oversized_cond = add_table_row(
                P4_R783718,
                "| R-IMPORT-008 | If the file of story US-OVERSIZED-1 is shown, then the system shall list its rows. [US-1] | 1/1 | a mutant that hides the rows |",
            )
            code, out, err = self.check_req(oversized_cond)
            self.assertEqual((code, err), (1, ""), out)
            out_lines = out.splitlines()
            fails = [ln for ln in out_lines if ln.startswith("FAIL ")]
            e15 = [ln for ln in out_lines if ln.startswith("FAIL E1-5 ")]
            self.assertEqual(fails, e15, out)
            self.assertEqual(len(e15), 6, out)
            for rid in ("R-IMPORT-001", "R-IMPORT-002", "R-IMPORT-003", "R-IMPORT-004", "R-IMPORT-005", "R-IMPORT-008"):
                self.assertIn(exact_e1_5(self.rel, lineno(oversized_cond, f"| {rid} |"), rid, "file"), out_lines)
            for rid in ("R-IMPORT-006", "R-IMPORT-007"):
                self.assertFalse(any(rid in ln for ln in fails), out)

        # Unbound business If tagged [US-FILE-1] still fails E1-5 on all 5 surface rows.
        with self.subTest(case="F2-US-FILE-1"):
            file_story = add_table_row(
                P4_R783718.replace("US-1", "US-FILE-1"),
                "| R-IMPORT-008 | If the species lines exceed the report limit of 50, then the system shall print the first 50 only. [US-FILE-1] | 1/1 | a mutant that prints all rows |",
            )
            code, out, err = self.check_req(file_story)
            self.assertEqual((code, err), (1, ""), out)
            self.assertEqual(len([ln for ln in out.splitlines() if ln.startswith("FAIL E1-5 ")]), 5, out)

        # T-105: internal-only requirement tagged [US-FILE-1] passes req_lint.py CLI.
        with self.subTest(case="T-105-internal-US-FILE-1"):
            self.assert_req_pass(toy.REQ.replace("US-1", "US-FILE-1"))

        # BADGE_ONE tagged [US-READ-1] with a valid waiver passes req_lint.py CLI (READ in bracket is not an input verb).
        with self.subTest(case="badge-US-READ-1"):
            read_badge = add_ruling(
                BADGE_ONE.replace("US-1", "US-READ-1"),
                "E1-5: no outside input in R-BADGE-001 — the word file names a display badge.",
            )
            self.assert_req_pass(read_badge)

    def test_r_tan_009_response_clause_never_satisfies(self):
        """R-TAN-009/7, R-TAN-009/14 (F-24, T-107, T-108): response-only hostile or surface words never satisfy E1-5."""
        # T-107: hostile phrase 'invalid UTF-8' only in response clause does not satisfy E1-5.
        with self.subTest(case="T-107-resp-hostile"):
            resp_hostile = add_table_row(
                P4_R783718,
                "| R-IMPORT-008 | If the file cannot be read, then the system shall report invalid UTF-8 on stderr and exit with code 2. [US-1] | 1/1 | a mutant that prints nothing |",
            )
            code, out, err = self.check_req(resp_hostile)
            self.assertEqual((code, err), (1, ""), out)
            out_lines = out.splitlines()
            for rid in ("R-IMPORT-001", "R-IMPORT-002", "R-IMPORT-003", "R-IMPORT-004", "R-IMPORT-005", "R-IMPORT-008"):
                self.assertIn(exact_e1_5(self.rel, lineno(resp_hostile, f"| {rid} |"), rid, "file"), out_lines)

        # Surface word only in response clause (hostile word in condition) does not satisfy E1-5 either.
        with self.subTest(case="resp-surface"):
            resp_surface = add_table_row(
                P4_R783718,
                "| R-IMPORT-008 | If a row holds a control character, then the system shall reject the file. [US-1] | 1/1 | a mutant that accepts control chars |",
            )
            code, out, err = self.check_req(resp_surface)
            self.assertEqual((code, err), (1, ""), out)
            out_lines = out.splitlines()
            for rid in ("R-IMPORT-001", "R-IMPORT-002", "R-IMPORT-003", "R-IMPORT-004", "R-IMPORT-005", "R-IMPORT-008"):
                self.assertIn(exact_e1_5(self.rel, lineno(resp_surface, f"| {rid} |"), rid, "file"), out_lines)

        # T-108 passing twin: both surface word and hostile word in the condition satisfy E1-5.
        with self.subTest(case="T-108-cond-both"):
            t108 = add_table_row(
                P4_R783718,
                "| R-IMPORT-008 | If an input file exceeds 1048576 bytes, then the system shall reject it. [US-1] | 1/1 | a mutant that accepts huge files |",
            )
            self.assert_req_pass(t108)

    def test_r_tan_009_unbound_limit_and_eval_req2(self):
        """R-TAN-009/8, R-TAN-009/15 (F-24, T-106, T-109): base REQ2 and unbound limit fail; bound limit and updated REQ2 pass."""
        # T-106: pre-fix eval_texts.REQ2 (only bare 'limits file') fails E1-5 on R-LIMIT-001 and R-LIMIT-002.
        with self.subTest(case="T-106-base-REQ2"):
            req2_base = base_eval_req2()
            code, out, err = self.check_req(req2_base)
            self.assertEqual((code, err), (1, ""), out)
            out_lines = out.splitlines()
            e15 = [ln for ln in out_lines if ln.startswith("FAIL E1-5 ")]
            self.assertEqual(len(e15), 2, out)
            for rid in ("R-LIMIT-001", "R-LIMIT-002"):
                self.assertIn(exact_e1_5(self.rel, lineno(req2_base, f"| {rid} |"), rid, "file"), out_lines)

        # Unbound singular 'limit' and non-bound 'report limit' with a surface word do not satisfy E1-5.
        for label, row in (
            ("rate-limit", "| R-IMPORT-008 | If the file hits a rate limit, then the system shall reject it. [US-1] | 1/1 | a mutant that skips the check |"),
            ("report-limit", "| R-IMPORT-008 | If the file hits the report limit, then the system shall reject it. [US-1] | 1/1 | a mutant that skips the check |"),
        ):
            with self.subTest(case=label):
                text = add_table_row(P4_R783718, row)
                code, out, err = self.check_req(text)
                self.assertEqual((code, err), (1, ""), out)
                self.assertIn(exact_e1_5(self.rel, lineno(text, "| R-IMPORT-001 |"), "R-IMPORT-001", "file"), out.splitlines())

        # T-109 and pure bound-limit twins (without 'exceeds') satisfy E1-5.
        bound_twins = (
            ("T-109", "| R-IMPORT-008 | If a line of the input file exceeds the line limit, then the system shall reject the file. [US-1] | 1/1 | a mutant that ignores long lines |"),
            ("line-limit-only", "| R-IMPORT-008 | If a line of the input file hits the line limit, then the system shall reject the file. [US-1] | 1/1 | a mutant that ignores long lines |"),
            ("lines-limits-only", "| R-IMPORT-008 | If the input file breaks the lines limits, then the system shall reject the file. [US-1] | 1/1 | a mutant that ignores line limits |"),
        )
        for label, row in bound_twins:
            with self.subTest(bound=label):
                self.assert_req_pass(add_table_row(P4_R783718, row))

        # Updated eval_texts.REQ2 (with honest hostile-content If on the limits file) passes req_lint.py CLI.
        self.assert_req_pass(eval_texts.REQ2)


class ProcKallsymsGuardTests(unittest.TestCase):
    """R-TAN-011 (F-25, T-116): /proc/kallsyms symlink refused with exact size-limit message by all three scripts."""

    def test_r_tan_011_proc_kallsyms_symlink_refused_by_all_three_scripts(self):
        """R-TAN-011/2, R-TAN-011/9 (F-25, T-116): symlink to /proc/kallsyms fails size cap in plan, req, rulings, and record_fault."""
        if os.name == "nt":
            self.skipTest("POSIX /proc/kallsyms pseudo-file")
        target = "/proc/kallsyms"
        if not os.path.exists(target):
            self.skipTest("/proc/kallsyms is absent")
        try:
            with open(target, "rb") as f:
                sample = f.read(CAP + 1)
        except OSError as exc:
            self.skipTest(f"/proc/kallsyms is unreadable: {exc}")
        if len(sample) <= CAP:
            self.skipTest(f"/proc/kallsyms streams only {len(sample)} bytes")

        with tempfile.TemporaryDirectory() as root:
            batch = os.path.join(root, ".dev-flow")
            inc = os.path.join(root, INC)
            os.makedirs(inc)
            plan_link = os.path.join(batch, "00-increments.md")
            req_link = os.path.join(root, "req.md")
            rul_link = os.path.join(inc, "03-rulings.md")
            for link in (plan_link, req_link, rul_link):
                os.symlink(target, link)

            def check_cap(label, code, out, err, expected):
                lines = out.splitlines()
                head = "\n".join(lines[:3] + ([f"... ({len(lines)} lines) ...", lines[-1]] if len(lines) > 4 else []))
                self.assertEqual((code, err), (1, ""), f"{label}: {head}")
                self.assertTrue(expected in lines, f"{label}: missing {expected!r} in:\n{head}")
                self.assertFalse("tab: use spaces" in out, f"{label}: read /proc/kallsyms body:\n{head}")

            with self.subTest(script="plan_check"):
                code, out, err = run_plan(root, timeout=30)
                check_cap("plan_check", code, out, err, f"PLAN  {PLAN_WHERE}: exceeds the 1048576-byte size limit")

            with self.subTest(script="req_lint"):
                code, out, err = run_req_lint(root, "req.md", timeout=30)
                check_cap("req_lint", code, out, err, "FAIL PARSE req.md:1: exceeds the 1048576-byte size limit")

            for stage in ("E3", "E5"):
                with self.subTest(script="rulings_check", stage=stage):
                    code, out, err = run_rulings(root, "--stage", stage, INC, timeout=30)
                    check_cap(f"rulings_check {stage}", code, out, err, f"RULING  {WHERE}: exceeds the 1048576-byte size limit")

            sys.path.insert(0, SCRIPTS)
            import hostile  # noqa: E402
            with self.subTest(api="record_fault"):
                self.assertEqual(hostile.record_fault(req_link), "exceeds the 1048576-byte size limit")
                empty = os.path.join(root, "empty.md")
                open(empty, "wb").close()
                self.assertIsNone(hostile.record_fault(empty))


class PlanSpacedPlaceholderTests(PlanCase):
    """R-TAN-012 (F-31 M3, M4): spaced-reading-only placeholders in Read-back and Observed output."""

    def test_r_tan_012_spaced_reading_placeholder_in_readback_and_observed(self):
        """R-TAN-012/2, R-TAN-012/7, R-TAN-005, R-TAN-007 (F-31 M3, M4): `to**be**` and `fill**in**` fail in Read-back and Observed."""
        for bad in ("to**be**", "fill**in**"):
            with self.subTest(field="Read-back", value=bad):
                body = f"This increment adds three binary stage checks.\n\n{bad}"
                text = make_plan(readback=body)
                line = lineno(text, bad)
                self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{line}: Read-back is a placeholder")

            with self.subTest(field="Observed output", value=bad):
                row = make_row("Skill fits under L4", "`wc -c dev-flow/SKILL.md`", bad, "TRUE", "none")
                text = make_plan(rows=[row, ROW_FALSE, ROW_PATH])
                line = lineno(text, row)
                self.assert_plan_gap(text, f"PLAN  {PLAN_WHERE}:{line}: assumption 1: Observed output is a placeholder")


if __name__ == "__main__":
    unittest.main()
