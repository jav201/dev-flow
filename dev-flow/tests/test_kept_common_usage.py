"""R-H060-040: a command line out of the pinned form is a usage error: exit 2, nothing judged, nothing on standard output, one line on standard error.

Why it matters: the options are read by hand (no argparse), so an abbreviation, a doubled option, an `=` form or a stray positional
would silently change what is judged (a doubled --batch, the last one winning, judges another increment than the operator named).
"""
import unittest

import kept_common_support as sup

REQUIRED = {"guards": ["--batch", "--inc"], "tests": ["--batch", "--inc", "--src", "--tests"], "handbacks": ["--batch", "--inc"]}
VALUES = {"--batch": ".dev-flow", "--inc": "inc-1", "--src": "src", "--tests": "tests"}
TIMED = ("guards", "tests")


def good(which):
    """The argument list of a valid command line of a check, with no --timeout."""
    return [x for option in REQUIRED[which] for x in (option, VALUES[option])]


class Usage(sup.CommonRepo):
    """One test per way a command line leaves the form; every check that has the option is driven."""

    def refused(self, which, argv):
        """The run is a usage error: exit 2, nothing on standard output, exactly the usage line on standard error."""
        code, lines, err = self.run_check(which, *argv)
        self.assertEqual((code, lines, err), (2, [], sup.usage(which) + "\n"), argv)

    def test_a_missing_required_option_is_refused(self):
        """R-H060-040/1: each required option left out in turn (mutant: runs the guards check with no --inc)."""
        for which in sup.WHICH:
            for option in REQUIRED[which]:
                with self.subTest(which=which, missing=option):
                    argv = good(which)
                    at = argv.index(option)
                    self.refused(which, argv[:at] + argv[at + 2:])

    def test_an_option_given_twice_is_refused(self):
        """R-H060-040/2: each option repeated with another value (mutant: takes the last of two --batch)."""
        for which in sup.WHICH:
            for option in REQUIRED[which]:
                with self.subTest(which=which, twice=option):
                    self.refused(which, good(which) + [option, "other"])
        for which in TIMED:
            with self.subTest(which=which, twice="--timeout"):
                self.refused(which, good(which) + ["--timeout", "5", "--timeout", "6"])

    def test_an_empty_or_missing_value_is_refused(self):
        """R-H060-040/3: each option with an empty value, and the last option with no value (mutant: accepts an empty --src)."""
        for which in sup.WHICH:
            for option in REQUIRED[which]:
                with self.subTest(which=which, empty=option):
                    argv = good(which)
                    argv[argv.index(option) + 1] = ""
                    self.refused(which, argv)
            with self.subTest(which=which, novalue=True):
                self.refused(which, good(which)[:-1])
        for which in TIMED:
            with self.subTest(which=which, timeout="no value"):
                self.refused(which, good(which) + ["--timeout"])

    def test_a_timeout_that_is_not_a_whole_number_from_1_is_refused(self):
        """R-H060-040/4 and /5: 0, 05 (leading zero), a sign, a fraction, a word, empty and padded values (mutants: accept 0; accept 05)."""
        for which in TIMED:
            for value in ("0", "05", "00", "-3", "+3", "1.5", "1e2", "x", "", " 5", "5 ", "\u0663"):
                with self.subTest(which=which, timeout=value):
                    self.refused(which, good(which) + ["--timeout", value])

    def test_an_abbreviated_or_unknown_option_is_refused(self):
        """R-H060-040/6: `--bat` for `--batch` and an unknown option (mutant: accepts the abbreviation, as argparse would)."""
        for which in sup.WHICH:
            with self.subTest(which=which, kind="abbreviation"):
                argv = good(which)
                argv[argv.index("--batch")] = "--bat"
                self.refused(which, argv)
            with self.subTest(which=which, kind="unknown"):
                self.refused(which, good(which) + ["--verbose", "1"])
        with self.subTest(kind="abbreviated timeout"):
            self.refused("guards", good("guards") + ["--time", "5"])

    def test_a_positional_argument_is_refused(self):
        """R-H060-040/7: one extra word after the options and one before them (mutant: accepts a positional argument)."""
        for which in sup.WHICH:
            with self.subTest(which=which, where="after"):
                self.refused(which, good(which) + ["extra"])
            with self.subTest(which=which, where="before"):
                self.refused(which, ["extra"] + good(which))

    def test_help_is_a_usage_error_with_nothing_on_standard_output(self):
        """R-H060-040/8: -h and --help, alone and among valid options, exit 2 with the usage line on standard error only."""
        for which in sup.WHICH:
            for flag in ("-h", "--help"):
                with self.subTest(which=which, flag=flag):
                    self.refused(which, [flag])
                    self.refused(which, good(which) + [flag])

    def test_the_hand_back_check_takes_no_timeout(self):
        """R-H060-040/9: --timeout with a valid value is a usage error for the hand-back check (mutant: accepts it)."""
        self.refused("handbacks", good("handbacks") + ["--timeout", "9"])

    def test_an_equals_form_is_refused(self):
        """R-H060-040/10: `--batch=<batch>` and `--timeout=5` (mutant: accepts the joined form)."""
        for which in sup.WHICH:
            with self.subTest(which=which, form="--batch="):
                self.refused(which, ["--batch=.dev-flow"] + good(which)[2:])
            with self.subTest(which=which, form="--inc="):
                argv = good(which)
                at = argv.index("--inc")
                self.refused(which, argv[:at] + ["--inc=inc-1"] + argv[at + 2:])
        for which in TIMED:
            with self.subTest(which=which, form="--timeout="):
                self.refused(which, good(which) + ["--timeout=5"])

    def test_a_valid_timeout_is_accepted(self):
        """R-H060-040: the bounds of the rule are not usage errors (1, 10 and the default's 540 run the check); guards the refusals above."""
        self.ready()
        for which in TIMED:
            for value in ("1", "10", "540"):
                with self.subTest(which=which, timeout=value):
                    code, lines, err = self.check(which, "--timeout", value)
                    self.assertEqual((code, err), (0, ""), lines)


if __name__ == "__main__":
    unittest.main()
