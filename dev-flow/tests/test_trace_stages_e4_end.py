"""trace_check --stage E4 and --stage END (E4-4, END-3, END-6; F12, F21): every link of each stage has a known-bad project made by ONE
asserted change to the invented gauge toy, and the unbroken toy as its known-good twin. E4 reads no record (EVID is not selected);
END adds EVID and CANON and reads the --fixes records. The toy has no canon file: the tests write one."""
import json
import os
import re
import unittest

import test_stage_checks as S

CANON = "REQUIREMENTS.md"
SUMMARY = r"^trace_check: 2 US, 5 active requirements \(1 withdrawn\), checks run: {ran}, {gaps} gap\(s\)$"


class Stages(S.Toy, unittest.TestCase):
    def setUp(self):
        super().setUp()
        S.toy._write(self.root, CANON, "# Canon\n\n" + "".join(f"- {i}\n" for i in S.toy.IDS))

    def e4(self, *extra):
        return self.trace("--stage", "E4", "--base", self.t["base"], "--src", self.t["src"], "--counts", *extra)

    def end(self, *extra):
        return self.trace("--stage", "END", "--base", self.t["base"], "--src", self.t["src"], "--canon", CANON, "--counts", *extra)

    def summary(self, out):
        return out.splitlines()[-2]

    def counts(self, out):
        return json.loads(out.splitlines()[-1][len("COUNTS "):])

    def one_gap(self, run, check, *needles):
        code, out, _ = run()
        self.assertEqual(code, 1, out)
        self.gap(out, check, *needles)
        self.assertIn(" 1 gap(s)", self.summary(out))
        self.assertEqual(self.counts(out)["gaps"], 1)

    def break_story(self):
        self.edit(self.req, lambda t: t.replace("## Requirements", "**US-3.** As an operator, I want a hum.\n\n## Requirements"))

    def break_case(self):
        self.edit(os.path.join(self.inc, "02-test-cases-core.md"), lambda t: t.replace("| R-GAUGE-003/1 | Verify R-GAUGE-003 | test_r_gauge_003 | full |\n", ""))

    def break_test(self):
        self.edit("tests/test_gauges.py", lambda t: t.replace("r_gauge_002", "other"))

    def break_slice(self):
        self.edit(self.req, lambda t: t.replace("gaugekit/dial.py", "gaugekit/gone.py"))

    def test_e4_passes_with_exact_summary_and_counts(self):
        """E4-4 / F12: the good toy passes E4; the summary names exactly US, CASE, TEST, SLICE; COUNTS is 4 links, 0 gaps."""
        code, out, _ = self.e4()
        self.assertEqual(code, 0, out)
        self.assertRegex(self.summary(out), SUMMARY.format(ran="US, CASE, TEST, SLICE", gaps=0))
        self.assertEqual(self.counts(out), {"links": 4, "gaps": 0})

    def test_end_passes_with_exact_summary_and_counts(self):
        """END-3 / F12: the good toy passes END; the summary names the six links; COUNTS is 6 links, 0 gaps."""
        code, out, _ = self.end()
        self.assertEqual(code, 0, out)
        self.assertRegex(self.summary(out), SUMMARY.format(ran="US, CASE, TEST, SLICE, EVID, CANON", gaps=0))
        self.assertEqual(self.counts(out), {"links": 6, "gaps": 0})

    def test_each_link_bad_under_e4_and_end(self):
        """E4-4, END-3 / F21: a story no requirement names, a requirement with no case, one no test names, a changed file no requirement
        names: each is one gap of its own link, under E4 and under END (a stage that skipped a link would print PASS)."""
        cases = [(self.break_story, "US", ("US-3", "named by no active requirement")),
                 (self.break_case, "CASE", ("R-GAUGE-003",)),
                 (self.break_test, "TEST", ("R-GAUGE-002",)),
                 (self.break_slice, "SLICE", ("gaugekit/dial.py", "no requirement file names it"))]
        for run in (self.e4, self.end):
            for brk, check, needles in cases:
                with self.subTest(stage=run.__name__, link=check):
                    self.setUp()
                    brk()
                    self.one_gap(run, check, *needles)

    def test_end_evidence_not_committed(self):
        """END-3 / F12: a cited evidence path that is not committed is an EVID gap under END, and not under E4 (twin)."""
        self.sh(list(S.toy.GIT) + ["rm", "-q", "--cached", self.inc + "/evidence/green.txt"])
        self.one_gap(self.end, "EVID", "evidence/green.txt", "not committed")
        self.assertEqual(self.e4()[0], 0)

    def test_end_requirement_missing_from_canon(self):
        """END-6 / F12: a requirement absent from the canon is a CANON gap under END; E4 does not read the canon."""
        self.edit(CANON, lambda t: t.replace("- R-GAUGE-004\n", ""))
        self.one_gap(self.end, "CANON", "R-GAUGE-004", CANON)
        self.assertEqual(self.e4()[0], 0)

    def test_e4_does_not_need_the_validation_record_but_e5_and_end_do(self):
        """E4-4 / F21: with no 04-validation.md E4 passes (EVID is not selected); E5 and END each report the EVID gap."""
        os.remove(os.path.join(self.root, self.inc, "04-validation.md"))
        self.assertEqual(self.e4()[0], 0)
        for run in (self.e5, self.end):
            with self.subTest(stage=run.__name__):
                code, out, _ = run("--counts") if run == self.e5 else run()
                self.assertEqual(code, 1, out)
                self.gap(out, "EVID", "no 04-validation.md")

    def test_end_fixes_record_closes_the_slice_gap(self):
        """END-3 / F12: a changed file no requirement names is a gap; a --fixes record that names it closes it (END only)."""
        self.break_slice()
        self.one_gap(self.end, "SLICE", "gaugekit/dial.py")
        S.toy._write(self.root, "fixes.md", "# Corrections\n\nFixed the angle wrap in `gaugekit/dial.py`.\n")
        code, out, _ = self.end("--fixes", "fixes.md")
        self.assertEqual(code, 0, out)

    def test_usage_errors_exit_2_with_no_counts(self):
        """E4-4, END-3: each refused combination exits 2 and prints no COUNTS line (a stage never ignores an option)."""
        base, src = self.t["base"], self.t["src"]
        bad = [("--stage", "E4", "--src", src), ("--stage", "E4", "--base", base), ("--stage", "END", "--base", base, "--src", src),
               ("--stage", "E4", "--base", base, "--src", src, "--canon", CANON),
               ("--stage", "E5", "--base", base, "--src", src, "--canon", CANON),
               ("--stage", "END", "--base", base, "--src", src, "--canon", CANON, "--ids", "R-*"),
               ("--stage", "E4", "--base", base, "--src", src, "--ids", "R-*"), ("--stage", "END", "--src", src, "--canon", CANON)]
        for args in bad:
            with self.subTest(args=args):
                code, out, _ = self.trace(*args, "--counts")
                self.assertEqual(code, 2)
                self.assertNotIn("COUNTS", out)

    def test_src_is_normalised_and_dot_is_strict_under_both(self):
        """E4-4, END-3: `./gaugekit/` is `gaugekit`; a --src path with no change fails (SLICE is strict), as under E5."""
        for run in (self.e4, self.end):
            with self.subTest(stage=run.__name__, src="./gaugekit/"):
                code, out, _ = self.trace("--stage", run.__name__.upper(), "--base", self.t["base"], "--src", "./gaugekit/",
                                          *(["--canon", CANON] if run == self.end else []))
                self.assertEqual(code, 0, out)
            with self.subTest(stage=run.__name__, src="unchanged"):
                code, out, _ = self.trace("--stage", run.__name__.upper(), "--base", self.t["base"], "--src", "gaugekit/pipeline.py",
                                          *(["--canon", CANON] if run == self.end else []))
                self.assertEqual(code, 1, out)
                self.gap(out, "SLICE", "no file under gaugekit/pipeline.py changed since")

    def test_tests_scope_rules_apply(self):
        """E4-4, END-3: a --tests folder that holds the source root is refused (exit 2), under both stages, as under E5."""
        for run in (self.e4, self.end):
            with self.subTest(stage=run.__name__):
                code, _, err = run("--tests", "gaugekit")
                self.assertEqual(code, 2, err)
                self.assertIn("tests folder must hold tests only", err)


    def test_end_reads_the_canon_it_is_given(self):
        """END-6 / F12: the --canon path is the file read, whatever its name: a canon of another name that lacks a requirement is a
        CANON gap naming that file (the default REQUIREMENTS.md written by setUp holds every id and must not be read instead)."""
        S.toy._write(self.root, "docs-canon.md", "# Canon\n\n" + "".join(f"- {i}\n" for i in S.toy.IDS if i != "R-GAUGE-004"))
        code, out, _ = self.trace("--stage", "END", "--base", self.t["base"], "--src", self.t["src"], "--canon", "docs-canon.md", "--counts")
        self.assertEqual(code, 1, out)
        self.gap(out, "CANON", "R-GAUGE-004", "docs-canon.md")
        self.assertEqual(self.counts(out)["gaps"], 1)

    def test_stage_with_no_user_story_defined_is_a_gap(self):
        """E4-4, END-3 / F12: a requirement file that defines no user story is the US gap under E4 and under END (nothing inspected is
        not a pass); the twin is the good toy of the pass tests above."""
        self.edit(self.req, lambda t: "".join(x for x in t.splitlines(True) if not x.startswith(("**US-1.**", "**US-2.**"))))
        for run in (self.e4, self.end):
            with self.subTest(stage=run.__name__):
                code, out, _ = run()
                self.assertEqual(code, 1, out)
                self.gap(out, "US", "no user story is defined in")

    def test_usage_errors_say_why(self):
        """E4-4, END-3: each refused combination names its reason on stderr (exit 2 alone could be any other mistake)."""
        base, src = self.t["base"], self.t["src"]
        bad = [(("--stage", "E4", "--src", src), "needs --base and --src"), (("--stage", "E4", "--base", base), "--base needs --src"),
               (("--stage", "END", "--base", base, "--src", src), "needs --canon"),
               (("--stage", "E4", "--base", base, "--src", src, "--canon", CANON), "--canon only at END"),
               (("--stage", "E5", "--base", base, "--src", src, "--canon", CANON), "--canon only at END"),
               (("--stage", "END", "--base", base, "--src", src, "--canon", CANON, "--ids", "R-*"), "takes no --ids"),
               (("--stage", "E4", "--base", base, "--src", src, "--ids", "R-*"), "takes no --ids"),
               (("--stage", "END", "--src", src, "--canon", CANON), "needs --base and --src")]
        for args, reason in bad:
            with self.subTest(args=args):
                code, out, err = self.trace(*args, "--counts")
                self.assertEqual(code, 2)
                self.assertIn(reason, err)


if __name__ == "__main__":
    unittest.main()
