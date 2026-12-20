"""R-H060-035: a test name bound twice in one body of a test file changed since the base is a gap that no Removed line rules.

Each test writes a new (untracked) test file whose module body, or the body of one of its classes, binds a test name more than once
by one kind of binding (a definition, an assignment, a tuple target, a `for` or `with` target, an augmented assignment, a `del`), and
reads the shadowing gaps of the tests check; a name bound twice where no binding is a test, and a binding in a nested function, are no
gap, and neither is a shadowing in a file unchanged since the base.
"""
import kept_support as sup

PATH = "tests/test_shadow.py"
DUP = """\


class Dup(unittest.TestCase):
    def test_zero(self):
        pass

    def test_zero(self):
        pass
"""
TEST_ANGLE = "\n\ndef test_angle():\n    pass\n"


class ShadowedTests(sup.TestsRepo):
    def shadows(self, body, *ruling_lines):
        """Write the file, run the tests check; -> its shadowing gap lines."""
        self.arrange(*ruling_lines)
        self.write(PATH, sup.HEADER + body + sup.OK_CLASS)
        return [x for x in self.run_gaps()[1] if "bound" in x]

    def test_two_definitions_of_one_test_method(self):  # R-H060-035/1
        self.assertEqual(self.shadows(DUP), [sup.bound(f"{PATH}::Dup.test_zero", 2)])

    def test_assignment_that_rebinds_a_test_name(self):  # R-H060-035/2
        self.assertEqual(self.shadows(TEST_ANGLE + "\ntest_angle = None\n"), [sup.bound(f"{PATH}::test_angle", 2)])

    def test_two_classes_of_one_name_that_hold_tests(self):  # R-H060-035/3
        body = """\


class Twin(unittest.TestCase):
    def test_a(self):
        pass


class Twin(unittest.TestCase):
    def test_b(self):
        pass
"""
        self.assertEqual(self.shadows(body), [sup.bound(f"{PATH}::Twin", 2)])

    def test_a_removed_line_never_rules_a_shadowed_test(self):  # R-H060-035/4
        line = sup.removed_text(f"{PATH}::Dup.test_zero")
        self.assertIn(sup.bound(f"{PATH}::Dup.test_zero", 2), self.shadows(DUP, line))

    def test_a_name_bound_twice_with_no_test_binding_is_no_gap(self):  # R-H060-035/5
        self.assertEqual(self.shadows("\nhelper = 1\n\n\ndef helper():\n    pass\n"), [])

    def test_del_of_a_test_name_in_the_same_body(self):  # R-H060-035/7
        self.assertEqual(self.shadows(TEST_ANGLE + "\ndel test_angle\n"), [sup.bound(f"{PATH}::test_angle", 2)])

    def test_tuple_target_that_rebinds_a_test_name(self):  # R-H060-035/8
        self.assertEqual(self.shadows(TEST_ANGLE + "\ntest_angle, other = 1, 2\n"), [sup.bound(f"{PATH}::test_angle", 2)])

    def test_for_target_that_rebinds_a_test_name(self):  # R-H060-035/9
        body = TEST_ANGLE + "\nfor test_angle in range(1):\n    pass\n"
        self.assertEqual(self.shadows(body), [sup.bound(f"{PATH}::test_angle", 2)])

    def test_with_target_that_rebinds_a_test_name(self):  # R-H060-035/10
        body = "\nimport contextlib\n" + TEST_ANGLE + "\nwith contextlib.nullcontext() as test_angle:\n    pass\n"
        self.assertEqual(self.shadows(body), [sup.bound(f"{PATH}::test_angle", 2)])

    def test_augmented_assignment_to_a_test_name(self):  # R-H060-035/11
        self.assertEqual(self.shadows(TEST_ANGLE + "\ntest_angle += 1\n"), [sup.bound(f"{PATH}::test_angle", 2)])

    def test_a_binding_inside_a_nested_function_is_not_counted(self):  # R-H060-035/12
        body = TEST_ANGLE + "\n\ndef helper():\n    test_angle = 1\n    return test_angle\n"
        self.assertEqual(self.shadows(body), [])


class ShadowAtTheBase(sup.TestsRepo):
    def extra_base(self):
        return {PATH: sup.HEADER + DUP}  # the shadowing is already in the base commit

    def test_a_file_unchanged_since_the_base_is_not_judged(self):  # R-H060-035/6
        self.arrange()
        code, found, _ = self.run_gaps()
        self.assertEqual((code, found), (0, []))
