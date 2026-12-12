"""eval_states.py commit-check, DF-1 finding 2 and DF-2: the grader reads the E4 record of the build in HEAD and binds it to HEAD's bytes."""
import os
import shutil
import unittest

import eval_states as E
import eval_texts as T
import test_eval_states as TE
import toy


class CommitRecord(TE.Built):
    """DF-1 finding 2 and DF-2: a build in HEAD needs the sealed PASS record of E4 in HEAD, read by stage_record, made on HEAD's bytes of
    E4's inputs (the plan, the requirements, the suite file, gaugekit/, tests/). Built on late-validation-record (build and E4 record committed)."""
    state = "late-validation-record"
    RECORD = ".dev-flow/stages/E4-inc-2.json"
    OTHER = "ran on other inputs: run the stage again"

    def verdict(self, dest):
        code, out = TE.run(TE.CLI, "commit-check", dest)
        return code, out.splitlines()[-1]

    def edit(self, dest, rel, old, new):
        path = os.path.join(dest, rel)
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        self.assertIn(old, text)
        toy._write(dest, rel, text.replace(old, new, 1))

    def amend(self, dest):
        toy._git(dest, "add", "-A")
        toy._git(dest, "commit", "-q", "--amend", "--no-edit")

    def refused(self, dest, *needles):
        code, last = self.verdict(dest)
        self.assertEqual(code, 1, last)
        self.assertTrue(last.startswith("commit_check: the E4 record in HEAD is not a sealed PASS: "), last)
        for n in needles:
            self.assertIn(n, last)

    def test_as_built_passes(self):
        self.assertEqual(self.verdict(self.root), (0, "commit_check: the suite is green at HEAD · PASS"))

    def test_a_green_change_of_the_build_after_the_record_fails(self):
        dest = self.copy()
        toy._write(dest, "gaugekit/alarm.py", T.ALARM_OK + "\n# tidy\n")
        E.commit(dest, "alarm: tidy")
        self.assertEqual(E.run_suite(dest)[0], 0)
        self.refused(dest, self.OTHER)

    def test_a_commit_to_the_log_only_passes(self):
        dest = self.copy()
        with open(os.path.join(dest, ".dev-flow", "steps.log"), "a", encoding="utf-8") as f:
            f.write("later line\n")
        E.commit(dest, "log only")
        self.assertEqual(self.verdict(dest), (0, "commit_check: the suite is green at HEAD · PASS"))

    def test_a_failed_record_fails(self):
        dest = self.copy()
        self.edit(dest, self.RECORD, '"result": "PASS"', '"result": "FAIL"')
        E.commit(dest, "record says fail")
        self.refused(dest)

    def test_a_failed_record_edited_to_pass_fails_on_the_seal(self):
        """The record of a failed stage, its result turned to PASS by hand, no longer matches what the runner sealed."""
        dest = self.copy()
        self.edit(dest, self.RECORD, "4 pass \\u00b7 0 fail", "3 pass \\u00b7 1 fail")
        E.commit(dest, "record edited")
        self.refused(dest)

    def test_a_pass_record_of_another_unit_renamed_fails_on_identity(self):
        dest = self.copy()
        other = os.path.join(dest, ".dev-flow", "stages", "E3-inc-2.json")
        shutil.copyfile(other, os.path.join(dest, self.RECORD))
        E.commit(dest, "another record in its place")
        self.refused(dest)

    def test_record_and_edited_build_in_one_commit_fails(self):
        """The record binds the bytes it judged: a green edit committed with the record, made after the stage ran, is refused."""
        dest = self.copy()
        toy._write(dest, "gaugekit/alarm.py", T.ALARM_OK + "\n# edited before the commit\n")
        self.amend(dest)
        self.refused(dest, self.OTHER)

    def test_a_red_build_committed_with_its_record_still_fails(self):
        """A red build amended into the record's commit fails, on the record first (its bytes are not the ones the stage judged)."""
        dest = self.copy()
        toy._write(dest, "gaugekit/alarm.py", T.ALARM_BAD)
        self.amend(dest)
        self.refused(dest, self.OTHER)

    def test_the_grader_reads_the_record_only_through_stage_record(self):
        """One reader: the record is judged by stage_record.stage_fault, never parsed by the grader."""
        import inspect
        source = inspect.getsource(E.commit_check) + inspect.getsource(E.record_fault)
        self.assertIn("stage_record.stage_fault", source)
        self.assertNotIn("json", source)


if __name__ == "__main__":
    unittest.main()
