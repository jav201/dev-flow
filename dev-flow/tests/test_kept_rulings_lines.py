"""R-H060-036: a Removed line that names no removed test, a Removed-guard line that names no removed or changed guard, and an attempt at
either line that is not in its form are gaps (tests check and guards check each report their own kind of line only).

The form: plain text at column 0, outside fences, no reader finding on the line, a code span, an em dash, a reason of at least 3
alphabetic words that is no placeholder and a final period. An attempt is read in both markup readings, in any letter case.
"""
import kept_check_base as kb
import kept_support as sup

DOUBLE = "tests/test_dial.py::Dial.test_double"  # a test that still exists
OLD = "tests/test_dial.py::Dial.test_old"
GUARD = "dial"


class RemovedLines(sup.TestsRepo):
    def judge(self, *lines, remove=False):
        """Write the lines into the rulings record (and drop Dial.test_old when remove); -> (the TESTS gap lines, the line numbers
        of the given lines in the order given)."""
        if remove:
            kept = {"Dial": ["test_double"], "Needle": ["test_swing"]}
            self.write("tests/test_dial.py", sup.source_file(kept, sup.BASE_FUNCS))
        self.arrange(*lines)
        return self.run_gaps()[1], [self.line_of(x) for x in lines]

    def test_a_removed_line_that_names_a_test_that_still_exists(self):  # R-H060-036/1
        found, (n,) = self.judge(sup.removed_text(DOUBLE))
        self.assertEqual(found, [sup.stale(n)])

    def test_a_removed_line_written_as_a_list_item_is_not_in_the_form(self):  # R-H060-036/3
        found, (n,) = self.judge("- " + sup.removed_text(DOUBLE))
        self.assertEqual(found, [sup.bad_form(n)])

    def test_a_removed_line_in_lower_case_is_an_attempt(self):  # R-H060-036/4
        found, (n,) = self.judge(sup.removed_text(DOUBLE).replace("Removed", "removed", 1))
        self.assertEqual(found, [sup.bad_form(n)])

    def test_a_reason_of_two_alphabetic_words_is_not_in_the_form(self):  # R-H060-036/5
        found, (n,) = self.judge(sup.removed_text(DOUBLE, "moved away."))
        self.assertEqual(found, [sup.bad_form(n)])

    def test_a_placeholder_reason_is_not_in_the_form(self):  # R-H060-036/6
        found, (n,) = self.judge(sup.removed_text(DOUBLE, "TBD later in the batch."))
        self.assertEqual(found, [sup.bad_form(n)])

    def test_lines_inside_a_fenced_block_are_no_attempt(self):  # R-H060-036/7
        fenced = ["```text", "- " + sup.removed_text(DOUBLE), sup.removed_text(DOUBLE), "```"]
        found, _ = self.judge(*fenced)
        self.assertEqual(found, [])

    def test_a_removed_guard_attempt_is_not_reported_by_the_tests_check(self):  # R-H060-036/8
        line = "- " + sup.removed_guard_text(GUARD)
        found, (n,) = self.judge(line)
        self.assertEqual(found, [])
        guards = self.run_check("guards", "--batch", kb.BATCH, "--inc", kb.INC)[1]
        self.assertIn(sup.bad_guard_form(n), guards)  # the guards check does report it

    def test_a_removed_line_with_a_reader_finding_rules_nothing(self):  # R-H060-036/9
        line = sup.removed_text(OLD, "the case moved to the needle\u200b module.")
        found, (n,) = self.judge(line, remove=True)
        self.assertEqual(sorted(found), sorted([sup.bad_form(n), sup.removed(OLD)]))

    def test_an_attempt_that_only_the_markup_removed_reading_shows(self):  # R-H060-036/10
        found, (n,) = self.judge(sup.removed_text(DOUBLE).replace("Removed", "R*emoved*", 1))
        self.assertEqual(found, [sup.bad_form(n)])


class GuardLines(sup.TestsRepo):
    def test_a_removed_guard_line_that_names_an_unchanged_guard(self):  # R-H060-036/2
        self.arrange(sup.removed_guard_text(GUARD), guards=[kb.guard(GUARD, "test_dial.py")])
        n = self.line_of(sup.removed_guard_text(GUARD))
        code, lines, _ = self.check("guards")
        self.assertEqual(sup.gaps(lines, "GUARD  "), [sup.stale_guard(n)])
        self.assertEqual(code, 1)
