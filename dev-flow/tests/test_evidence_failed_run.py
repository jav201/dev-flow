"""R-H060-062 (failed run in a pass-named file): through the shipped command, a file named as a pass that holds a failed-run line
fails the check on one line that names the file and the first such line, and a file that only looks like it does not.

Why it matters: stage E5 passes on files that claim a green run; a file named green that holds a red run is a false claim that
history then keeps. Each test runs `evidence_check.py` on a real increment folder and asserts the printed line or its absence, so
a check that never judges a name, or judges the wrong ones, shows RED. Each control of the requirement has a test below.
"""
import evidence_support as sup

F = sup.STATUS


class Judged(sup.EvidenceRepo):
    """The failed run of a file named as a pass."""

    def test_the_one_failed_run_among_passing_ones_is_found_at_its_line(self):
        """R-H060-062/1: a failed run followed by a later OK still fails (T-804, T-785); the line is the first failed line."""
        data = b"Ran 2 tests in 0.010s\n\nFAILED (failures=1)\nRan 2 tests in 0.010s\n\nOK\n"
        self.only_failed({"green.txt": data}, "green.txt", 3)
        self.only_failed({"notes.md": "x\n", "evidence/green-e5.txt": b"\n" * 6 + F}, "evidence/green-e5.txt", 7)

    def test_pytest_summary_with_a_failed_item_is_a_failed_run(self):
        """R-H060-062/2: pytest's summary line is read as well as unittest's status line."""
        self.only_failed({"green.txt": "= 1 failed, 3 passed in 0.20s =\n"}, "green.txt", 1)

    def test_pytest_errors_item_is_a_failed_run(self):
        """R-H060-062/3: an `errors` item counts as failed, not the `failed` word alone."""
        self.only_failed({"green.txt": "= 2 errors in 1.02s =\n"}, "green.txt", 1)
        self.only_failed({"green.txt": "1 error in 0.50s\n"}, "green.txt", 1)

    def test_an_expected_failure_item_is_no_failed_run(self):
        """R-H060-062/4: `1 xfailed` is not a failed item (T-811), nor `0 failed`."""
        for text in ("= 3 passed, 1 xfailed in 0.10s =\n", "= 0 failed, 3 passed in 0.10s =\n"):
            with self.subTest(text):
                self.clean({"green.txt": text}, pass_named=1)

    def test_a_label_that_is_not_the_status_line_is_no_failed_run(self):
        """R-H060-062/5: `FAILED: see the log` and `case_x ... FAILED` are not unittest's status line (T-811)."""
        self.clean({"green.txt": "FAILED: see the log\ncase_x ... FAILED\nOK (skipped=1)\n"}, pass_named=1)

    def test_a_red_named_file_is_not_judged(self):
        """R-H060-062/6: `red-e5.txt` holds a failed run by design (T-786)."""
        self.clean({"red-e5.txt": F}, pass_named=0)

    def test_a_name_with_a_pass_word_and_a_red_word_is_not_judged(self):
        """R-H060-062/7: `green-after-failed.txt` holds both kinds of word (T-786), and so do the red folders of T-802."""
        files = {"green-after-failed.txt": b"FAILED (failures=2)\n", "red-then-green.txt": F, "fail-then-green/run.txt": F,
                 "RED/green.txt": F}
        self.clean(files, pass_named=0)

    def test_a_pass_word_in_a_folder_part_judges_the_file(self):
        """R-H060-062/8: `green/run.txt` is pass-named by its folder, not by its base name alone."""
        self.only_failed({"green/run.txt": F}, "green/run.txt", 1)

    def test_a_name_word_is_a_run_of_letters_cut_at_any_other_character(self):
        """R-H060-062/9: `int-green2-a.txt` gives the word `green` (a digit ends a run), `E5-PASSED.log` and `passing/run.txt` too."""
        for rel in ("int-green2-a.txt", "E5-PASSED.log", "passing/run.txt", "green-house.txt", "x_green.txt"):
            with self.subTest(rel):
                self.only_failed({rel: F}, rel, 1)

    def test_pass_and_ok_alone_do_not_claim_a_pass(self):
        """R-H060-062/10 and /11: `mutants-pass3.txt` and `export-ok.txt` hold failed runs by design (T-791); so do the other
        names of T-803 that claim a pass with no pass word."""
        files = {"mutants-pass3.txt": F, "export-ok.txt": F, "ok.txt": F, "greenhouse.txt": F, "GreenRun.txt": F,
                 "gr\u00fcn.txt": F, "run.txt": F, "notes.md": F}
        self.clean(files, pass_named=0)

    def test_a_file_whose_name_starts_with_a_dot_is_judged(self):
        """R-H060-062/12: `.green-e5.txt` is a file of the folder like any other (T-787)."""
        self.only_failed({".green-e5.txt": b"FAILED (errors=1)\n"}, ".green-e5.txt", 1)

    def test_the_text_of_the_failed_run_line_is_never_printed(self):
        """R-H060-062/13: the status line may carry anything between its parentheses; none of it reaches the output."""
        v = self.only_failed({"green.txt": "FAILED (zq-note-17)\n"}, "green.txt", 1)
        self.assertNotIn("zq-note-17", v.out + v.stderr)
        v = self.only_failed({"green.txt": "= 4 failed, 9 passed in 0.31s =\n"}, "green.txt", 1)
        self.assertNotIn("0.31s", v.out)

    def test_the_line_number_is_the_first_failed_line_not_the_last(self):
        """R-H060-062/14: two failed lines give the number of the first (T-810)."""
        self.only_failed({"green.txt": b"FAILED (failures=1)\nFAILED (failures=2)\n"}, "green.txt", 1)
        self.only_failed({"green.txt": b"a\nb\nFAILED (failures=1)\nc\nFAILED (failures=2)\nd\n"}, "green.txt", 3)

    def test_a_file_of_the_batch_folder_outside_the_increment_is_not_judged(self):
        """R-H060-062/15: evidence at the batch level is declared, not judged (T-790)."""
        self.clear()
        self.write(f"{self.batch}/green-batch.txt", F)
        self.write(f"{self.inc_dir}/notes.md", "notes\n")
        v = self.judge()
        self.assertEqual((v.code, v.gaps), (0, []), v.out)
        self.assertEqual(v.counts, {"evidence_files": 1, "pass_named": 0, "failed_runs": 0})

    def test_name_words_are_read_below_the_increment_folder_not_from_the_top_level(self):
        """R-H060-062/16, example T-856: the batch `.dev-flow/fail-fast` gives no red word, so its `green.txt` is judged."""
        self.add_increment(".dev-flow/fail-fast", "inc-1")
        self.only_failed({"green.txt": F}, "green.txt", 1)
        v = self.judge()
        self.assertEqual(v.counts, {"evidence_files": 1, "pass_named": 1, "failed_runs": 1})

    def test_an_increment_named_green_gives_no_pass_word(self):
        """R-H060-062/16, example T-857: in the increment `green-path` the file `run.txt` is not judged, `green.txt` is."""
        self.add_increment(".dev-flow/v2", "green-path")
        v = self.clean({"run.txt": F}, pass_named=0)
        self.assertEqual(v.counts, {"evidence_files": 1, "pass_named": 0, "failed_runs": 0})
        self.only_failed({"green.txt": F}, "green.txt", 1)

    def test_a_two_word_item_of_pytest_is_a_failed_run(self):
        """R-H060-062/17: `= 2 passed, 1 subtest failed in 0.12s =` fails the file."""
        self.only_failed({"green.txt": "= 2 passed, 1 subtest failed in 0.12s =\n"}, "green.txt", 1)

    def test_the_summary_is_found_after_other_text_on_the_line(self):
        """R-H060-062/18: `result: 1 failed, 2 passed in 0.10s` holds a summary tail; so does one after a label of the CI."""
        self.only_failed({"green.txt": "result: 1 failed, 2 passed in 0.10s\n"}, "green.txt", 1)
        self.only_failed({"green.txt": "ok\n[ci] 2 errors in 3.10s\n"}, "green.txt", 2)

    def test_an_item_whose_count_follows_a_letter_is_no_item(self):
        """R-H060-062/19: `run x1 failed in 0.10s` and `1 failed in 0.10sec` hold no summary tail (T-864)."""
        self.clean({"green.txt": "run x1 failed in 0.10s\n1 failed in 0.10sec\n"}, pass_named=1)

    def test_a_two_word_expected_failure_item_is_no_failed_run(self):
        """R-H060-062/20: `1 subtest xfailed` is not failed, nor is a three-word item a summary (T-864)."""
        text = "= 2 passed, 1 subtest xfailed in 0.12s =\n= 2 passed, 1 big subtest failed in 0.12s =\n"
        self.clean({"green.txt": text}, pass_named=1)

    def test_a_count_of_4301_digits_is_judged_on_its_digits_with_no_traceback(self):
        """R-H060-062/21, examples T-875, T-873: a 4301-digit failed count fails the file at line 1; a 4301-digit passed count and
        4301 zeros before `failed` do not (mutant: converts the digit string to a number, so the check ends on a traceback)."""
        digits = "1" * 4301
        self.only_failed({"green.txt": f"{digits} failed in 0.1s\n"}, "green.txt", 1)
        self.clean({"green.txt": f"{digits} passed in 0.1s\n"}, pass_named=1)
        self.clean({"green.txt": f"{'0' * 4301} failed in 0.1s\n"}, pass_named=1)


class Reported(sup.EvidenceRepo):
    """The summary of a run over several files."""

    def test_two_failed_files_are_sorted_by_the_bytes_of_their_paths_with_the_counts(self):
        """The lines come in byte order of the paths and the counts add up (T-787, T-788): `.green-e5.txt` before `runs/...`."""
        files = {"runs/out-green/r1.log": "ok\nok\n= 1 failed, 2 passed in 0.31s =\n", ".green-e5.txt": b"FAILED (errors=1)\n",
                 "notes.md": "n\n"}
        v = self.verdict(files)
        want = [sup.failed(f"{self.inc_dir}/.green-e5.txt", 1), sup.failed(f"{self.inc_dir}/runs/out-green/r1.log", 3)]
        self.assertEqual((v.code, v.gaps), (1, want), v.out)
        self.assertEqual(v.counts, {"evidence_files": 3, "pass_named": 2, "failed_runs": 2})
