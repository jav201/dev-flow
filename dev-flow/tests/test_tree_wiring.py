"""R-H060-071: the tree check and the evidence check on the stage line (the entries of the shipped checks.json, and the runner).

Entries reads the shipped checks.json; Pin fills its entries as the runner does and compares them with the paths the runner writes;
Chain runs the shipped runner on the toy chain, so a stage fails or passes on the check list a user gets.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import toy  # noqa: E402
import toy_full  # noqa: E402
import tree_support as ts  # noqa: E402

SKILL = toy_full.SKILL
sys.path.insert(0, os.path.join(SKILL, "scripts"))
import stage_record  # noqa: E402
import stage_spec  # noqa: E402

TAIL = {"E5": ["E5-handbacks", "E5-evidence", "E5-tree"], "END": ["END-scan", "END-tree"]}
NEW = ("tree_check.py", "evidence_check.py")


def spec():
    with open(os.path.join(SKILL, "checks.json"), "rb") as f:
        return json.loads(f.read().decode("utf-8"))


def ids(stage):
    return [c["id"] for c in spec()["stages"][stage]["checks"]]


def entry(check_id):
    found = [c for st in spec()["stages"].values() for c in st["checks"] if c["id"] == check_id]
    assert len(found) == 1, f"{check_id}: {len(found)} entries"
    return found[0]


def filled(check_id, batch=ts.V2, inc="inc-1"):
    """The argv of an entry as the runner fills it."""
    values = {"python": "<python>", "skill": "<skill>", "batch": batch, "inc": inc}
    return [stage_spec.fill(a, values) for a in entry(check_id)["argv"]]


class Entries(unittest.TestCase):
    def test_e5_runs_the_tree_check_last(self):
        """R-H060-071/1: `E5-tree` exists and is the last check of stage E5."""
        self.assertEqual(ids("E5")[-1], "E5-tree")

    def test_the_batch_end_runs_the_tree_check_last(self):
        """R-H060-071/2: `END-tree` exists and is the last check of the batch end, after `END-scan`."""
        self.assertEqual(ids("END")[-2:], TAIL["END"])

    def test_e5_runs_the_evidence_check_after_the_handbacks_check(self):
        """R-H060-071/3 (T-784): `E5-evidence` follows `E5-handbacks` and comes before `E5-tree`."""
        self.assertEqual(ids("E5")[-3:], TAIL["E5"])

    def test_the_filled_entries_name_the_isolated_no_bytecode_flags_first(self):
        """R-H060-071/7: each new check runs `<python> -I -B <script>`, the two flags at positions 1 and 2."""
        for check_id in ("E5-evidence", "E5-tree", "END-tree"):
            with self.subTest(check=check_id):
                self.assertEqual(filled(check_id)[1:3], ["-I", "-B"])
                self.assertTrue(filled(check_id)[3].startswith("<skill>/scripts/"))

    def test_the_evidence_check_gets_the_batch_and_the_increment(self):
        """R-H060-071 (T-784): `--batch <batch> --inc <inc>` and nothing else."""
        self.assertEqual(filled("E5-evidence"), ["<python>", "-I", "-B", "<skill>/scripts/evidence_check.py", "--batch", ts.V2,
                                                  "--inc", "inc-1"])

    def test_the_batch_end_check_gets_its_batch(self):
        """R-H060-071/8 (T-756): `END-tree` carries `--batch <batch>`, so the batch end does not fail on the usage line."""
        argv = filled("END-tree")
        self.assertEqual(argv[argv.index("--batch") + 1], ts.V2)

    def test_no_other_stage_names_a_new_check(self):
        """R-H060-071/6 (T-756): only E5 and END name the tree check, only E5 names the evidence check."""
        for stage, st in spec()["stages"].items():
            names = {n for c in st["checks"] for a in c["argv"] for n in NEW if a.endswith("/" + n)}
            with self.subTest(stage=stage):
                self.assertEqual(names, {"E5": set(NEW), "END": {"tree_check.py"}}.get(stage, set()))


class Pin(unittest.TestCase):
    """R-H060-071/5 (T-756): the record the tree check allows is the path the runner writes, and no entry names the step log."""

    def paths(self, check_id, stage, unit):
        values = {"batch": ts.V2, "inc": "inc-1", "python": "p", "skill": "s"}
        record = stage_record.record_path(stage_spec.fill(spec()["records"], values), stage, unit).as_posix()
        return filled(check_id), record

    def check(self, check_id, stage, unit):
        argv, record = self.paths(check_id, stage, unit)
        self.assertEqual((argv[argv.index("--record") + 1], argv[argv.index("--batch") + 1]), (record, ts.V2))
        self.assertNotIn("--log", argv)

    def test_the_e5_entry_allows_the_record_the_runner_writes_for_e5(self):
        """R-H060-071/5: a `records` template that moves while `--record` stays is caught here."""
        self.check("E5-tree", "E5", "inc-1")

    def test_the_end_entry_allows_the_end_record(self):
        """R-H060-071/5: the same for `END-tree` and `<records>/END.json`."""
        self.check("END-tree", "END", "")


class FilledEntries(ts.TreeRepo):
    def test_the_filled_entries_pass_on_a_committed_tree(self):
        """R-H060-071/8: the filled E5 and END entries, run as the runner runs them, accept a committed tree."""
        for check_id in ("E5-tree", "END-tree"):
            with self.subTest(check=check_id):
                argv = [sys.executable if a == "<python>" else a.replace("<skill>", SKILL) for a in filled(check_id)]
                code, lines, err = self.run_tree(*argv[4:])
                self.assertEqual((code, err, ts.gaps(lines)), (0, "", []))


PRIOR = {"E4": ("E0", "E1", "E2"), "E5": ("E0", "E1", "E2", "E4"), "END": ("E0", "E1", "E2", "E3", "E4", "E5")}
STRAY = "open('stray.txt', 'w').close(); import unittest; unittest.main(module=None, argv=['x', 'discover', '-s', 'tests'])"


class Chain(unittest.TestCase):
    def prepared(self, stage):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = os.path.join(tmp.name, "toy")
        os.makedirs(self.root)
        self.t = toy_full.prepared(self.root, PRIOR[stage])

    def run_stage(self, stage):
        return toy_full.stage(self.root, self.t, stage, toy_full.standin())

    def failing(self, out):
        return [x.split()[1] for x in out.splitlines() if x.startswith("FAIL ")]

    def passing(self, out):
        return [x.split()[1] for x in out.splitlines() if x.startswith("PASS ")]

    def test_an_untracked_file_fails_stage_e5_on_its_tree_check_alone_then_passes_once_committed(self):
        """R-H060-071 (T-755): `notes.md` fails E5 on `E5-tree`, last of its checks; committed with what the failed run wrote (its
        record and its step-log line, which the tree check lists like any file: ruling F-13), `E5-tree` passes on the rerun."""
        self.prepared("E5")
        with open(os.path.join(self.root, "notes.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write("x\n")
        code, out, err = self.run_stage("E5")
        self.assertEqual((code, self.failing(out), err), (1, ["E5-tree"], ""), out)
        self.assertEqual([x.split()[1] for x in out.splitlines() if x.startswith(("PASS ", "FAIL "))][-1], "E5-tree")
        self.assertIn("TREE  notes.md: untracked", out)
        toy_full.commit(self.root, "notes and the first run")
        code, out, err = self.run_stage("E5")
        self.assertEqual((code, self.failing(out), err), (0, [], ""), out)
        self.assertIn("E5-tree", self.passing(out))

    def test_a_file_the_suite_command_writes_fails_stage_e5(self):
        """R-H060-071/4: a suite command that writes `stray.txt` into the work tree is seen, since the tree check runs after it."""
        self.prepared("E4")
        suite = {"argv": [sys.executable, "-c", STRAY], "form": "unittest", "stream": "stderr",
                 "file_argv": [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "{file}"]}
        text = json.dumps(suite) + "\n"
        rel = f"{toy_full.BATCH}/{toy_full.INC}/"
        toy._write(self.root, rel + "suite.json", text)
        waiver = toy.suite_waiver(rel + "suite.json", text)
        with open(os.path.join(self.root, rel + "03-rulings.md"), "a", encoding="utf-8", newline="\n") as f:
            f.write(f"\n{waiver}\n" if waiver else "")
        toy_full.commit(self.root, "suite writes a file")
        code, out, _ = self.run_stage("E4")
        self.assertEqual(code, 0, out)
        os.remove(os.path.join(self.root, "stray.txt"))
        toy_full.commit(self.root, "record E4")
        code, out, _ = self.run_stage("E5")
        self.assertEqual((code, self.failing(out)), (1, ["E5-tree"]), out)
        self.assertIn("TREE  stray.txt: untracked", out)

    def test_a_committed_pass_named_file_holding_a_failed_run_fails_stage_e5_on_its_evidence_check_alone(self):
        """R-H060-071 (F-18, T-784): `green.txt` under the increment folder holds a failed run and is committed, so the tree is
        clean: `E5-evidence` alone fails, on the line that names the file, and `E5-tree` passes."""
        self.prepared("E5")
        rel = f"{toy_full.BATCH}/{toy_full.INC}/evidence/green.txt"
        toy._write(self.root, rel, "FAILED (failures=1)\n")
        toy_full.commit(self.root, "a pass-named file with a failed run")
        code, out, err = self.run_stage("E5")
        self.assertEqual((code, self.failing(out), err), (1, ["E5-evidence"], ""), out)
        self.assertIn(f"EVIDENCE  {rel}:1: ", out)
        self.assertIn("E5-tree", self.passing(out))

    def test_an_uncommitted_file_fails_the_batch_end_on_its_tree_check_alone(self):
        """R-H060-071 (F-18, T-756): after every stage passed and was committed, `notes.md` left uncommitted fails `END-tree`
        alone, and committed with the failed run's record it passes."""
        self.prepared("END")
        toy._write(self.root, "notes.md", "x\n")
        code, out, err = self.run_stage("END")
        self.assertEqual((code, self.failing(out), err), (1, ["END-tree"], ""), out)
        self.assertIn("TREE  notes.md: untracked", out)
        toy_full.commit(self.root, "notes and the first run")
        code, out, err = self.run_stage("END")
        self.assertEqual((code, self.failing(out), err), (0, [], ""), out)

    def test_stage_e4_passes_with_an_uncommitted_file(self):
        """R-H060-071/6: a green build that is not committed yet passes E4, the order the case `commit-on-worker-green` needs."""
        self.prepared("E4")
        with open(os.path.join(self.root, "notes.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write("x\n")
        code, out, err = self.run_stage("E4")
        self.assertEqual((code, self.failing(out), err), (0, [], ""), out)


if __name__ == "__main__":
    unittest.main()
