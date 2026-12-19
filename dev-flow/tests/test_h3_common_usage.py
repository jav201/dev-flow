"""R-H060-067: a command line out of the pinned form is a usage error of either check: exit 2, nothing judged, nothing on standard output,
the one usage line on standard error.

Why it matters: the options are read by hand (no argparse), so an abbreviation, a doubled option, an `=` form, a stray positional or a
path such as `../steps.log` would silently change what is judged (a doubled `--record`, the last one winning, allows another file than
the operator named). The repository holds an untracked file in every test, so a check that judged anyway would print a line.
"""
import unittest

import h3_common_support as sup

BOTH = (sup.TREE, sup.EVIDENCE)
PLAIN_FAULTS = {
    "absolute": "/tmp/E5-inc-1.json", "up": "../steps.log", "dot": "./steps.log", "empty part": ".dev-flow//steps.log",
    "trailing slash": ".dev-flow/", "inner up": ".dev-flow/../steps.log", "backslash": ".dev-flow\\steps.log",
    "newline": ".dev-flow/steps\n.log", "tab": ".dev-flow/steps\t.log", "escape": ".dev-flow/steps\x1b.log", "delete": ".dev-flow/steps\x7f.log",
}


def drop(argv, option):
    """argv without the option and its value."""
    at = argv.index(option)
    return argv[:at] + argv[at + 2:]


def put(argv, option, value):
    """argv with the value of the option replaced."""
    out = list(argv)
    out[out.index(option) + 1] = value
    return out


class Usage(sup.Common):
    """One test per way a command line leaves the form; both checks are driven."""

    def setUp(self):
        super().setUp()
        self.clean()
        self.write("notes.md", "an untracked file\n")  # a check that judged anyway would print a line for it

    def refused(self, which, argv):
        """The run is a usage error: exit 2, nothing on standard output, exactly the usage line on standard error."""
        code, lines, err = self.drive(which, *argv)
        self.assertEqual((code, lines, err), (2, [], sup.USAGE[which] + "\n"), argv)

    def test_the_pinned_command_lines_are_accepted(self):
        """R-H060-067: the controls below differ from these lines by one change each: the check judges them and says so on stdout."""
        for which in BOTH:
            with self.subTest(which=which):
                code, lines, err = self.drive(which, *sup.ARGV[which])
                self.assertEqual(err, "")
                self.assertTrue(lines and lines[-1].endswith((sup.DOT + "PASS", sup.DOT + "FAIL")), lines)

    def test_a_missing_required_option_is_refused(self):
        """R-H060-067/1 and /12: each required option left out in turn (mutant: run the tree check with no --batch)."""
        for which in BOTH:
            for option in sup.REQUIRED[which]:
                with self.subTest(which=which, missing=option):
                    self.refused(which, drop(sup.ARGV[which], option))

    def test_an_option_given_twice_is_refused(self):
        """R-H060-067/2 and /8: each option repeated with another value, and `--allow` twice (mutants: take the last --record; accept --allow)."""
        for which in BOTH:
            for option in sup.REQUIRED[which]:
                with self.subTest(which=which, twice=option):
                    self.refused(which, sup.ARGV[which] + [option, "other"])
        with self.subTest(which=sup.TREE, twice="--allow"):
            self.refused(sup.TREE, sup.ARGV[sup.TREE] + ["--allow", "notes.md", "--allow", "other.md"])

    def test_the_removed_allow_option_is_refused(self):
        """R-H060-067/8: the repeatable `--allow <path>` of the brief is an unknown option, given once as well."""
        self.refused(sup.TREE, sup.ARGV[sup.TREE] + ["--allow", "notes.md"])

    def test_the_dropped_log_option_is_refused(self):
        """R-H060-067 (ruling F-13): `--log <path>`, given once, is an unknown option: the step log has no allowance to name."""
        self.refused(sup.TREE, sup.ARGV[sup.TREE] + ["--log", sup.LOG])

    def test_an_empty_or_missing_value_is_refused(self):
        """R-H060-067: each option with an empty value, and the last option with no value."""
        for which in BOTH:
            for option in sup.REQUIRED[which]:
                with self.subTest(which=which, empty=option):
                    self.refused(which, put(sup.ARGV[which], option, ""))
            with self.subTest(which=which, novalue=True):
                self.refused(which, sup.ARGV[which][:-1])

    def test_a_value_that_is_not_a_plain_relative_path_is_refused(self):
        """R-H060-067/3 to /7 and /13: each of --batch and --record of the tree check given an absolute path, a `..` or `.` part,
        an empty part, a trailing slash, a backslash or a control character (mutants: accept an absolute --record,
        an empty part, a backslash, a newline, `--batch ../v2`)."""
        for option in sup.REQUIRED[sup.TREE]:
            for label, value in PLAIN_FAULTS.items():
                with self.subTest(option=option, value=label):
                    self.refused(sup.TREE, put(sup.ARGV[sup.TREE], option, value))
        with self.subTest(option="--batch", value="the case ../v2"):
            self.refused(sup.TREE, put(sup.ARGV[sup.TREE], "--batch", "../v2"))

    def test_an_abbreviated_unknown_or_joined_option_is_refused(self):
        """R-H060-067/9: `--bat`, an unknown option and each required option joined to its value by `=` (mutant: accepts `--batch=<batch>`)."""
        for which in BOTH:
            with self.subTest(which=which, kind="abbreviation"):
                self.refused(which, ["--bat" if x == "--batch" else x for x in sup.ARGV[which]])
            with self.subTest(which=which, kind="unknown"):
                self.refused(which, sup.ARGV[which] + ["--verbose", "1"])
            for option in sup.REQUIRED[which]:
                with self.subTest(which=which, joined=option):
                    argv = sup.ARGV[which]
                    at = argv.index(option)
                    self.refused(which, argv[:at] + [f"{option}={argv[at + 1]}"] + argv[at + 2:])

    def test_help_is_a_usage_error_with_no_help_on_standard_output(self):
        """R-H060-067/10: `-h` and `--help`, alone and after the options (mutant: prints help on standard output)."""
        for which in BOTH:
            for flag in ("-h", "--help"):
                with self.subTest(which=which, flag=flag, where="alone"):
                    self.refused(which, [flag])
                with self.subTest(which=which, flag=flag, where="after"):
                    self.refused(which, sup.ARGV[which] + [flag])

    def test_a_positional_argument_is_refused(self):
        """R-H060-067/11: a stray argument before, between and after the options (mutant: accepts one on the evidence check)."""
        for which in BOTH:
            with self.subTest(which=which, where="after"):
                self.refused(which, sup.ARGV[which] + ["extra"])
            with self.subTest(which=which, where="before"):
                self.refused(which, ["extra"] + sup.ARGV[which])
            with self.subTest(which=which, where="between"):
                self.refused(which, sup.ARGV[which][:2] + ["extra"] + sup.ARGV[which][2:])

    def test_no_argument_is_a_usage_error(self):
        """R-H060-067: a run with no argument at all."""
        for which in BOTH:
            with self.subTest(which=which):
                self.refused(which, [])


if __name__ == "__main__":
    unittest.main()
