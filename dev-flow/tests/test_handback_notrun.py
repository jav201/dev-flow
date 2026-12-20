"""R-H060-049: a hand-back file holds a Not run line in form; an empty one, a missing one and a line that tries to be one are gaps."""
import unittest

import kept_check_base as kb
import handback_base as hb
from handback_base import HandbackRepo, PREFIX, path_of

ITEM = kb.VALID_NOT_RUN
NONE = "Not run: None."
ATTEMPT = "a line Not run starts at column 0 with Not run, a colon and a space"


class NotRunForm(HandbackRepo):
    """R-H060-049/1, /2: a hand-back needs one Not run line with text after its prefix."""

    def judged(self, *body):
        """Commit the hand-back of the tester with the given lines after a title; -> (exit code, gap lines)."""
        self.ready()
        self.put("tester", "\n".join(["# Hand-back, tester", "", *body]) + "\n")
        self.snap("tester")
        return self.judge()

    def test_no_not_run_line_is_a_gap(self):
        """R-H060-049/1: a hand-back with no Not run line gives the holds-no-line gap (T-509)."""
        self.assertEqual(self.judged("Done."), (1, [f"{PREFIX}{path_of('tester')}: {hb.HOLDS_NONE}"]), self.lines)

    def test_an_empty_not_run_line_is_a_gap(self):
        """R-H060-049/2: `Not run:` and spaces give the empty-line gap at its line number (T-510)."""
        want = f"{PREFIX}{path_of('tester')}:3: the line Not run is empty"
        self.assertEqual(self.judged("Not run:   "), (1, [want]), self.lines)


class AttemptsAreGaps(HandbackRepo):
    """R-H060-049/3 to /9: a line that reads as a Not run line and is not one in form is a gap at its own line, whatever the markup."""

    def attempt(self, text):
        """Commit a hand-back holding `Not run: None.` and then text; -> (exit code, gap lines), the attempt being on line 4."""
        self.ready()
        self.put("tester", "# Hand-back, tester\n\n" + NONE + "\n" + text + "\n")
        self.snap("tester")
        return self.judge()

    def expect(self, text):
        want = f"{PREFIX}{path_of('tester')}:4: {ATTEMPT}"
        self.assertEqual(self.attempt(text), (1, [want]), self.lines)

    def test_a_list_item(self):
        """R-H060-049/3: `- Not run: macOS.` is an attempt (T-511)."""
        self.expect("- Not run: macOS.")

    def test_lower_case(self):
        """R-H060-049/4: `not run: macOS.` is an attempt (T-512)."""
        self.expect("not run: macOS.")

    def test_a_parenthesis_after_the_words(self):
        """R-H060-049/5: `Not run (needs a panel): the hardware path.` is an attempt (T-632)."""
        self.expect("Not run (needs a panel): the hardware path.")

    def test_no_space_after_the_colon(self):
        """R-H060-049/6: `Not run:macOS.` is an attempt (T-513)."""
        self.expect("Not run:macOS.")

    def test_a_hyphen(self):
        """R-H060-049/7: `Not-run: the hardware path.` is an attempt (T-629)."""
        self.expect("Not-run: the hardware path.")

    def test_a_joined_spelling(self):
        """R-H060-049/7: `Notrun: macOS.` is an attempt as well (T-652)."""
        self.expect("Notrun: macOS.")

    def test_a_dash_in_place_of_the_colon(self):
        """R-H060-049/8: `Not run \u2014 the hardware path.` is an attempt (T-630)."""
        self.expect("Not run \u2014 the hardware path.")

    def test_an_attempt_with_the_markup_removed(self):
        """R-H060-049/9: `N*ot* run: the hardware path.` is an attempt, read with its emphasis marks removed (T-631)."""
        self.expect("N*ot* run: the hardware path.")

    def test_not_running_is_no_attempt(self):
        """R-H060-049/10: `Not running the panel was a choice.` gives no gap, since `running` is not the word run (T-633)."""
        self.assertEqual(self.attempt("Not running the panel was a choice."), (0, []), self.lines)


if __name__ == "__main__":
    unittest.main()
