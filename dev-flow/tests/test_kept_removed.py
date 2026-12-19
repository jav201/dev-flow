"""R-H060-034: a test of a test file at the increment base that is gone from the work tree needs a Removed line (tests check).

A removal is judged against the base commit, never against HEAD, by test name (a module-level function and a method of a
module-level class), for a modified file and for a deleted one. A test added since the base is no gap, and a ruled removal passes.
"""
import os

import kept_support as sup

KNOB = "tests/test_knob.py::Knob.test_turn"
DIAL = "tests/test_dial.py"


def dial_file(drop=(), funcs=sup.BASE_FUNCS, rename=None, add=()):
    """The base test file with the given method names dropped, the classes renamed and the given methods added to Dial."""
    classes = {}
    for cls, methods in sup.BASE_CLASSES.items():
        kept = [m for m in methods if f"{cls}.{m}" not in drop]
        if cls == "Dial":
            kept += list(add)
        classes[(rename or {}).get(cls, cls)] = kept
    return sup.source_file(classes, funcs)


class RemovedTests(sup.TestsRepo):
    def test_deleted_test_file_names_each_of_its_tests(self):  # R-H060-034/1: a deleted file must not pass
        os.remove(os.path.join(self.root, "tests", "test_knob.py"))
        self.arrange()
        code, found, _ = self.run_gaps()
        self.assertEqual(found, [sup.removed(KNOB)])
        self.assertEqual(code, 1)

    def test_renamed_function_is_a_removed_test(self):  # R-H060-034/2
        self.write(DIAL, dial_file(funcs=("test_free_renamed",)))
        self.arrange()
        code, found, _ = self.run_gaps()
        self.assertEqual(found, [sup.removed(f"{DIAL}::test_free")])
        self.assertEqual(code, 1)

    def test_renamed_class_removes_each_of_its_methods(self):  # R-H060-034/3
        self.write(DIAL, dial_file(rename={"Dial": "DialRenamed"}))
        self.arrange()
        _, found, _ = self.run_gaps()
        self.assertEqual(sorted(found), sorted(sup.removed(f"{DIAL}::Dial.{m}") for m in ("test_double", "test_old")))

    def test_a_removal_committed_after_the_base_is_still_judged_against_the_base(self):  # R-H060-034/4
        self.write(DIAL, dial_file(funcs=()))
        self.commit("drop a test")  # HEAD and the work tree now agree; only the base still holds the name
        self.arrange()
        code, found, _ = self.run_gaps()
        self.assertEqual(found, [sup.removed(f"{DIAL}::test_free")])
        self.assertEqual(code, 1)

    def test_a_test_added_since_the_base_is_no_gap(self):  # R-H060-034/5
        self.write(DIAL, dial_file(add=("test_extra",)))
        self.arrange()
        code, found, _ = self.run_gaps()
        self.assertEqual((code, found), (0, []))

    def test_a_method_dropped_from_a_class_is_a_removed_test(self):  # R-H060-034/7: methods count, not module functions alone
        self.write(DIAL, dial_file(drop=("Dial.test_old",)))
        self.arrange()
        code, found, _ = self.run_gaps()
        self.assertEqual(found, [sup.removed(f"{DIAL}::Dial.test_old")])
        self.assertEqual(code, 1)

    def test_file_listed_deleted_and_untracked_is_judged_against_the_base(self):  # R-H060-034/8: its base names are not skipped
        self.write(DIAL, dial_file(drop=("Dial.test_old",)))
        self.git("rm", "--cached", "-q", DIAL)  # git now lists it as deleted (the index) and as untracked (the work tree)
        self.arrange()
        _, found, _ = self.run_gaps()
        self.assertIn(sup.removed(f"{DIAL}::Dial.test_old"), found)

    def test_file_listed_deleted_and_untracked_is_one_file_not_two(self):  # R-H060-034/9: its surviving tests are not removed
        self.write(DIAL, dial_file(drop=("Dial.test_old",)))
        self.git("rm", "--cached", "-q", DIAL)
        self.arrange()
        _, found, _ = self.run_gaps()
        self.assertEqual(found, [sup.removed(f"{DIAL}::Dial.test_old")])

    def test_a_removal_with_its_removed_line_passes(self):  # R-H060-034/10: the ruled route
        self.write(DIAL, dial_file(drop=("Dial.test_old",)))
        self.arrange(sup.removed_text(f"{DIAL}::Dial.test_old"))
        code, found, _ = self.run_gaps()
        self.assertEqual((code, found), (0, []))


class BrokenAtBase(sup.TestsRepo):
    def extra_base(self):
        return {"tests/test_old.py": "def (\n"}  # a test file that did not parse at the base

    def test_a_file_that_did_not_parse_at_the_base_has_no_removed_test(self):  # R-H060-034/6
        self.write("tests/test_old.py", sup.source_file({"Old": ["test_new"]}))
        self.arrange()
        code, found, _ = self.run_gaps()
        self.assertEqual((code, found), (0, []))
