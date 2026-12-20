"""The usage errors of scan_check.py (R-H060-018): exit code 2, nothing judged, nothing on standard output, one line on standard error."""
import unittest

import scan_check_base as sb
from scan_lines_base import USAGE, LinesRepo, home_text

B = sb.BATCH


class UsageTests(LinesRepo):
    """R-H060-018: each bad command line gives the one usage line on standard error and exit code 2."""

    def setUp(self):
        super().setUp()
        self.write("notes.md", home_text())

    def assert_usage(self, *argv):
        """The run with exactly this command line is a usage error; a finding in the repository proves that nothing was judged."""
        code, out, err = self.run_scan(*argv)
        self.assertEqual(code, 2, argv)
        self.assertEqual((self.last.stdout, err), ("", USAGE + "\n"), argv)
        self.assertEqual(out, [])

    def test_r_h060_018_no_arguments(self):
        """R-H060-018/9: a run with no argument is a usage error."""
        self.assert_usage()

    def test_r_h060_018_batch_is_required(self):
        """R-H060-018/1: a run with no --batch is a usage error, whether or not --deny is given."""
        self.assert_usage("--deny", self.deny("abc-def"))

    def test_r_h060_018_a_repeated_option_is_refused(self):
        """R-H060-018/2: a repeated --deny or --batch is a usage error, never the last one."""
        listed = self.deny("abc-def")
        self.assert_usage("--batch", B, "--deny", listed, "--deny", listed)
        self.assert_usage("--batch", B, "--batch", B)

    def test_r_h060_018_an_empty_value_is_refused(self):
        """R-H060-018/3: an empty --deny or --batch value is a usage error."""
        self.assert_usage("--batch", B, "--deny", "")
        self.assert_usage("--batch", "")

    def test_r_h060_018_an_option_with_no_value_is_refused(self):
        """R-H060-018/10: --batch or --deny as the last word, with no value, is a usage error."""
        self.assert_usage("--batch")
        self.assert_usage("--batch", B, "--deny")

    def test_r_h060_018_an_abbreviation_is_refused(self):
        """R-H060-018/4: an abbreviated option, as `--bat` or `--de`, is not accepted for the full one."""
        self.assert_usage("--bat", B)
        self.assert_usage("--batch", B, "--de", self.deny("abc-def"))

    def test_r_h060_018_the_equals_form_is_refused(self):
        """R-H060-018/11: `--batch=<value>` and `--deny=<value>` are usage errors."""
        self.assert_usage("--batch=" + B)
        self.assert_usage("--batch", B, "--deny=" + self.deny("abc-def"))

    def test_r_h060_018_a_positional_argument_is_refused(self):
        """R-H060-018/5: an argument that is no option, before or after the options, is a usage error."""
        self.assert_usage("--batch", B, "extra")
        self.assert_usage("extra", "--batch", B)

    def test_r_h060_018_an_unknown_option_is_refused(self):
        """R-H060-018/6: an option the check does not have, such as --inc, is a usage error."""
        self.assert_usage("--batch", B, "--inc", "inc-1")

    def test_r_h060_018_help_is_a_usage_error_on_standard_error(self):
        """R-H060-018/7 and /8: --help and -h exit with 2, print no help on standard output, and name the usage on standard error."""
        self.assert_usage("--help")
        self.assert_usage("-h")
        self.assert_usage("--batch", B, "--help")
        self.assert_usage("-h", "--batch", B)

    def test_r_h060_018_the_usage_line_names_the_script_file(self):
        """R-H060-018/12: the usage line starts with `usage: ` and the file name of the check, never a path."""
        self.run_scan()
        first = self.last.stderr.split("\n")
        self.assertEqual(first[1:], [""])
        self.assertTrue(first[0].startswith("usage: scan_check.py --batch"), first[0])


if __name__ == "__main__":
    unittest.main()
