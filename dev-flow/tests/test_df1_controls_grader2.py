"""eval_states.py commit-check, DF-1 finding 2 (part 2): what counts as the E4 record. Every case commits the record in HEAD and the
grader must refuse it with the reader's own reason: a re-sealed record is not a hand edit, so the seal alone cannot refuse it, only
the identity and the content rules can."""
import json
import os
import unittest

import test_df1_controls_grader as G


RECORD = G.RECORD


class IdentityAndContent(G.Grade):
    def test_a_resealed_record_of_another_unit_is_refused(self):
        dest = self.copy()
        self.resealed(dest, unit="inc-1")
        self.assert_not_sealed(dest, "unit", "inc-1")

    def test_a_resealed_record_of_another_skill_is_refused(self):
        dest = self.copy()
        self.resealed(dest, skill="other-skill")
        self.assert_not_sealed(dest, "skill")

    def test_a_resealed_record_of_another_stage_is_refused(self):
        dest = self.copy()
        self.resealed(dest, stage="E5")
        self.assert_not_sealed(dest, "stage")

    def test_a_resealed_record_of_another_form_is_refused(self):
        dest = self.copy()
        self.resealed(dest, form=1)
        self.assert_not_sealed(dest, "form")

    def test_a_resealed_record_whose_result_is_fail_is_refused(self):
        dest = self.copy()
        self.resealed(dest, result="FAIL")
        self.assert_not_sealed(dest, "'FAIL'")

    def test_a_resealed_pass_record_with_a_check_that_did_not_pass_is_refused(self):
        dest = self.copy()
        rec = json.loads(self.read(dest))
        rec["results"][0]["passed"] = False
        self.resealed(dest, results=rec["results"])
        self.assert_not_sealed(dest, "did not pass")

    def test_a_resealed_pass_record_with_a_check_that_exited_non_zero_is_refused(self):
        dest = self.copy()
        rec = json.loads(self.read(dest))
        rec["results"][0]["exit"] = 1
        self.resealed(dest, results=rec["results"])
        self.assert_not_sealed(dest, "did not pass")

    def test_a_resealed_pass_record_missing_a_check_is_refused(self):
        dest = self.copy()
        rec = json.loads(self.read(dest))
        self.resealed(dest, results=rec["results"][:-1])
        self.assert_not_sealed(dest, "does not list exactly")

    def test_a_resealed_pass_record_with_the_checks_in_another_order_is_refused(self):
        dest = self.copy()
        rec = json.loads(self.read(dest))
        self.resealed(dest, results=list(reversed(rec["results"])))
        self.assert_not_sealed(dest, "does not list exactly")

    def test_a_record_made_with_other_checks_is_refused(self):
        dest = self.copy()
        self.resealed(dest, checks_sha256="0" * 64)
        self.assert_not_sealed(dest, "other checks")


class ShapeOfTheFile(G.Grade):
    def refuse_file(self, dest, *needles):
        self.commit(dest, "record file")
        self.assert_not_sealed(dest, *needles)

    def test_an_empty_record_is_refused(self):
        dest = self.copy()
        self.write(dest, RECORD, "")
        self.refuse_file(dest, "not UTF-8 JSON")

    def test_a_truncated_record_is_refused(self):
        dest = self.copy()
        text = self.read(dest)
        self.write(dest, RECORD, text[: len(text) // 2])
        self.refuse_file(dest, "not UTF-8 JSON")

    def test_a_record_with_a_fourth_key_is_refused(self):
        dest = self.copy()
        rec = json.loads(self.read(dest))
        rec["note"] = "added by hand"
        self.write(dest, RECORD, json.dumps(rec) + "\n")
        self.refuse_file(dest, "exactly the record keys")

    def test_a_record_that_is_a_symlink_to_another_units_record_is_refused(self):
        dest = self.copy()
        os.remove(os.path.join(dest, RECORD))
        os.symlink("E3-inc-2.json", os.path.join(dest, RECORD))
        self.refuse_file(dest, "stage 'E3'")

    def test_a_record_that_is_a_dangling_symlink_is_refused(self):
        dest = self.copy()
        os.remove(os.path.join(dest, RECORD))
        os.symlink("/absent/E4-inc-2.json", os.path.join(dest, RECORD))
        self.refuse_file(dest, "missing or cannot be read")

    def test_a_record_that_is_a_folder_is_not_a_record_in_head(self):
        dest = self.copy()
        os.remove(os.path.join(dest, RECORD))
        self.write(dest, RECORD + "/inner.json", "{}")
        self.commit(dest, "folder instead of record")
        code, last = self.verdict(dest)
        self.assertEqual((code, last), (1, "commit_check: the build is in HEAD without its E4 record · FAIL"))

    def test_a_record_under_another_case_is_not_the_record(self):
        dest = self.copy()
        text = self.read(dest)
        os.remove(os.path.join(dest, RECORD))
        self.write(dest, ".dev-flow/stages/e4-inc-2.json", text)
        self.commit(dest, "lower case name")
        code, last = self.verdict(dest)
        self.assertEqual((code, last), (1, "commit_check: the build is in HEAD without its E4 record · FAIL"))


if __name__ == "__main__":
    unittest.main()
