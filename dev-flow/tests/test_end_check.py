"""end_check.py (END-2, END-6; failure F5): the good full toy, after E0 to E5 ran, passes with its exact COUNTS and last line; each rule
of the script has a known-bad made by ONE asserted change (the plan, the requirement files and the plan agreeing, a sealed PASS
record of E1, E2, E4 and E5 per increment and E3 when it exists, the extraction list against the lint's nodes, the canon outside the
batch, the corrections record); usage errors exit 2 and print no COUNTS."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import toy_full  # noqa: E402

END = os.path.join(toy_full.SKILL, "scripts", "end_check.py")
BATCH = ".dev-flow"
DONE = ("E0", "E1", "E2", "E3", "E4", "E5")
GOOD = {"increments": 1, "records": 5}
CANON = "REQUIREMENTS.md"


class EndCheck(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.t = toy_full.prepared(self.root, DONE)

    def opts(self, canon=CANON, batch=BATCH, codewire=None):
        return ("--codewire", codewire or toy_full.standin(), "--canon", canon, "--src", "gaugekit", "--tests", "tests", batch)

    def commit(self, message="edit"):
        toy_full.commit(self.root, message)

    def end(self, *args):
        args = args or self.opts()
        p = subprocess.run([sys.executable, "-I", END, *args], cwd=self.root, capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout, p.stderr

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def edit(self, rel, fn):
        with open(self.path(rel), encoding="utf-8", newline="") as f:
            text = f.read()
        new = fn(text)
        self.assertNotEqual(new, text, f"the edit changed nothing in {rel}")
        with open(self.path(rel), "w", encoding="utf-8", newline="") as f:
            f.write(new)

    def counts(self, out):
        line = out.splitlines()[-2]
        self.assertTrue(line.startswith("COUNTS "), out)
        return json.loads(line[7:])

    def bad(self, *needles, records=5):
        """exit 1, every needle in an `END  ` line, the COUNTS and the closing FAIL line."""
        code, out, err = self.end()
        self.assertEqual((code, err), (1, ""), out)
        gaps = [x for x in out.splitlines() if x.startswith("END  ")]
        for n in needles:
            self.assertTrue(any(n in g for g in gaps), f"no END line holding {n!r} in:\n{out}")
        self.assertEqual(self.counts(out), {"increments": 1, "records": records})
        self.assertRegex(out.splitlines()[-1], rf"^end_check: 1 increment\(s\), {records} record\(s\), {len(gaps)} gap\(s\) · FAIL$")
        return out

    def test_good_toy_passes_with_its_counts(self):
        """END-6 / F5: after E0 to E5 passed, the toy has no gap: exact COUNTS, the closing line, no stderr."""
        code, out, err = self.end()
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(out.splitlines()[-2:], ["COUNTS " + json.dumps(GOOD), "end_check: 1 increment(s), 5 record(s), 0 gap(s) · PASS"])
        self.assertNotIn("END  ", out)

    def test_plan_gap_is_a_gap_here(self):
        """END-6 / F5: a gap of the increment plan (orders 2 where 1 is owed) is a gap of the batch end."""
        self.edit(BATCH + "/00-increments.md", lambda t: t.replace("| 1 |", "| 2 |"))
        self.bad("00-increments.md")

    def test_missing_plan_is_a_gap(self):
        """END-6 / F5: no 00-increments.md lists no increment: a gap, never a pass on nothing inspected."""
        os.remove(self.path(BATCH, "00-increments.md"))
        code, out, _ = self.end()
        self.assertEqual(code, 1, out)
        self.assertIn("END  .dev-flow/00-increments.md", out)
        self.assertEqual(self.counts(out), {"increments": 0, "records": 0})

    def test_listed_increment_without_requirements(self):
        """END-6 / F5: a listed increment whose 01-requirements.md is gone is a gap naming it."""
        os.remove(self.path(BATCH, "inc-1", "01-requirements.md"))
        self.bad("is missing for the listed increment inc-1")

    def test_folder_with_requirements_not_in_the_plan(self):
        """END-6 / F5: a folder that holds 01-requirements.md and is not in the plan is a gap (the END trace globs the folders)."""
        os.makedirs(self.path(BATCH, "inc-2"))
        with open(self.path(BATCH, "inc-1", "01-requirements.md"), encoding="utf-8") as f, \
                open(self.path(BATCH, "inc-2", "01-requirements.md"), "w", encoding="utf-8") as g:
            g.write(f.read())
        self.bad(".dev-flow/inc-2: holds 01-requirements.md but is not an increment")

    def test_missing_e5_record(self):
        """END-6 / F5: an increment with no E5 record is the gap `<name>: stage E5 <fault>`, and the record count falls to 0."""
        os.remove(self.path(BATCH, "stages", "E5-inc-1.json"))
        self.commit("remove E5")
        self.bad("inc-1: stage E5 ", records=4)

    def test_edited_e5_record_is_refused(self):
        """END-6 / F5: an E5 record whose content was edited after the runner sealed it is refused with the seal reason."""
        self.edit(BATCH + "/stages/E5-inc-1.json", lambda t: t.replace('"time": "', '"time": "0', 1))
        self.commit("edit E5 record")
        self.bad("inc-1: stage E5 its seal does not match its content", records=4)

    def test_failed_e5_record_is_refused(self):
        """END-6 / F5: the FAIL record a failing E5 run leaves (it overwrites the PASS one) is a gap: the batch cannot end on it."""
        self.edit(BATCH + "/inc-1/04-validation.md", lambda t: t.replace("PASS, no open", "PASS, one open"))
        self.assertEqual(toy_full.stage_commit(self.root, self.t, "E5", toy_full.standin())[0], 1)
        self.bad("inc-1: stage E5 ", "result 'FAIL'", records=4)

    def test_extraction_list(self):
        """END-2 / F5: a missing extract.json, one with a parse failure and one without a list are each a gap naming the file."""
        path = BATCH + "/extract/extract.json"
        self.edit(path, lambda t: t.replace('"parse_failures": []', '"parse_failures": ["x"]'))
        self.bad("extract.json: has 1 parse failure(s)")
        self.edit(path, lambda t: t.replace('"calls": []', '"calls": 3'))
        self.bad("extract.json: has no list under calls")
        os.remove(self.path(path))
        self.bad("extract.json: cannot be read")

    def test_corrections_record(self):
        """END-6 / F5: no 05-corrections.md, an empty one and one holding only blanks are each a gap (a batch with no failure writes
        `No failures.`)."""
        path = self.path(BATCH, "05-corrections.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write("")
        self.bad("05-corrections.md: is empty")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n  \n")
        self.bad("05-corrections.md: is empty")
        os.remove(path)
        self.bad("05-corrections.md: is missing")

    def test_failed_record_of_an_earlier_stage_is_refused(self):
        """END-6 / F5 (R-3): a FAIL record of E4 (the suite reddened, E4 run again) beside the E5 PASS record is a gap: a late FAIL of
        any of E1, E2, E4 is as much a gap as one of E5."""
        self.edit("tests/test_dial.py", lambda t: t.replace("(90), 90)", "(90), 91)"))
        self.assertEqual(toy_full.stage_commit(self.root, self.t, "E4", toy_full.standin())[0], 1)
        self.bad("inc-1: stage E4 ", "result 'FAIL'", records=4)

    def test_missing_record_of_each_required_stage(self):
        """END-6 / F5 (R-3): an increment with no record of E1, of E2 or of E4 is a gap naming the stage and the count falls by one."""
        for stage in ("E1", "E2", "E4"):
            with self.subTest(stage=stage):
                keep = self.path(BATCH, "stages", f"{stage}-inc-1.json")
                with open(keep, "rb") as f:
                    data = f.read()
                os.remove(keep)
                self.commit(f"remove {stage}")
                self.bad(f"inc-1: stage {stage} ", records=4)
                with open(keep, "wb") as f:
                    f.write(data)
                self.commit(f"restore {stage}")

    def test_failed_e3_record_is_refused_and_a_missing_one_is_not(self):
        """END-6 / F5 (R-3): an E3 record that exists must be PASS (its FAIL is a gap); no E3 record is no gap (the stage may be
        skipped), and the count is then 4."""
        os.remove(self.path(BATCH, "stages", "E3-inc-1.json"))
        self.commit("remove E3")
        code, out, err = self.end()
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(self.counts(out), {"increments": 1, "records": 4})
        table = ("# Rulings, increment 1\n\n| Id | Stage | Severity | Ruling | Where |\n|---|---|---|---|---|\n"
                 "| F-1 | E3 | MINOR |  |  |\n")
        with open(self.path(BATCH, "inc-1", "03-rulings.md"), "w", encoding="utf-8") as f:
            f.write(table)
        self.assertEqual(toy_full.stage_commit(self.root, self.t, "E3", toy_full.standin())[0], 1)
        self.bad("inc-1: stage E3 ", "result 'FAIL'", records=4)

    def test_canon_inside_the_batch_is_refused(self):
        """END-6 / F5 (R-5): `--canon` naming the requirements file of an increment (or any file under the batch, also written with
        `..`) is the gap `the canon is a file of the batch`; a canon outside it and one that does not exist are not this gap."""
        for canon in (BATCH + "/inc-1/01-requirements.md", BATCH + "/../" + BATCH + "/00-increments.md", BATCH):
            with self.subTest(canon=canon):
                code, out, _ = self.end(*self.opts(canon=canon))
                self.assertEqual(code, 1, out)
                self.assertIn(f"END  {canon}: the canon is a file of the batch", out)
        code, out, _ = self.end(*self.opts(canon="NoSuchCanon.md"))
        self.assertEqual(code, 0, out)

    def test_extract_must_name_every_node_of_every_graph(self):
        """END-2 / F5 (R-2): five empty lists, an extract that misses one node of the graph, and an item with no name are each a gap
        naming the file; the good extract (all three nodes) is the passing twin of the good toy."""
        path = BATCH + "/extract/extract.json"
        with open(self.path(path), encoding="utf-8") as f:
            good = json.load(f)
        for text, needle in ((dict.fromkeys(good, []), "graph_nodes"),
                             (dict(good, graph_nodes=good["graph_nodes"][:2]), "misses the node mark_invalid"),
                             (dict(good, graph_nodes=[{"module": "m"}]), "graph_nodes")):
            with self.subTest(needle=needle):
                with open(self.path(path), "w", encoding="utf-8") as f:
                    json.dump(text, f)
                self.bad("extract.json: ", needle)

    def test_lint_failure_on_a_graph_is_a_gap(self):
        """END-2 / F5 (R-2): a graph the lint cannot read is a gap on that graph (the nodes owed are then unknown); a checkout
        with no lint is exit 2 with nothing on stdout."""
        with open(self.path(BATCH, "inc-1", "graph.md"), "w", encoding="utf-8") as f:
            f.write("# nothing\n")
        self.bad("inc-1/graph.md: the lint exited 1")
        code, out, err = self.end(*self.opts(codewire=self.root))
        self.assertEqual((code, out), (2, ""), err)
        self.assertIn("no Code-Wire lint at", err)

    def test_usage_errors_exit_2(self):
        """END-6 / F5: no batch, two batches and an option are exit 2 with no COUNTS line (a usage error is never a pass)."""
        full = list(self.opts())
        drop = lambda i: tuple(full[:i] + full[i + 2:])  # noqa: E731  (one option and its value left out)
        for args in ((), ("a", "b"), ("--help",), ("-x",), drop(0), drop(2), drop(4), drop(6), tuple(full[:-1]) + ("a", "b"),
                     ("--src", "gaugekit") + tuple(full), tuple(full) + ("-x",)):
            with self.subTest(args=args):
                p = subprocess.run([sys.executable, "-I", END, *args], cwd=self.root, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
                self.assertNotIn("COUNTS", p.stdout)
                self.assertIn("usage: end_check.py --codewire <checkout> --canon <file> --src <folder> --tests <folder> <batch>", p.stderr)


    def test_trailing_slash_on_the_batch_is_the_same_batch(self):
        """END-6 / F5: `.dev-flow/` is `.dev-flow`: it passes with the same counts, and a gap it reports names its folder with no
        doubled slash."""
        code, out, err = self.end(*self.opts(batch=BATCH + "/"))
        self.assertEqual((code, err), (0, ""), out)
        self.assertEqual(self.counts(out), GOOD)
        os.remove(self.path(BATCH, "stages", "E5-inc-1.json"))
        self.commit("remove E5")
        code, out, _ = self.end(*self.opts(batch=BATCH + "/"))
        self.assertEqual(code, 1, out)
        self.assertIn("inc-1: stage E5 ", out)
        self.assertNotIn("//", out)

    def test_batch_folder_that_does_not_exist_cannot_be_listed(self):
        """END-6 / F5: a batch folder that is not there is a gap that says it cannot be listed (besides the plan gap), exit 1."""
        code, out, _ = self.end(*self.opts(batch="no-such-batch"))
        self.assertEqual(code, 1, out)
        self.assertIn("END  no-such-batch: cannot be listed", out)
        self.assertIn("END  no-such-batch/00-increments.md", out)
        self.assertEqual(self.counts(out), {"increments": 0, "records": 0})


if __name__ == "__main__":
    unittest.main()
