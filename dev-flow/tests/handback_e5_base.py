"""Test support for the E5 fix modules of the hand-back check (test_handback_e5_fixes*.py): constants, gap lines and the Judge repository.

No test lives here. Judge commits a passing state once, then resets to it before each further case, so one test may judge many texts.
"""
import kept_check_base as kb
from handback_base import HandbackRepo, PREFIX, path_of

ITEM = kb.VALID_NOT_RUN
LOST = "the radar sweep was skipped."
NONE = "Not run: None."
FORM = "a line Not run starts at column 0 with Not run, a colon and a space"
PART = "under the Not run part every line is a line Not run: <item>"


def gap(role, n, text):
    """The gap line of a hand-back of a role at a line."""
    return f"{PREFIX}{path_of(role)}:{n}: {text}"


class Judge(HandbackRepo):
    """A committed passing state and a tester hand-back made of the given lines after a title and a blank line."""

    def lines_of(self, *body):
        return "\n".join(["# Hand-back, tester", "", *body]) + "\n"

    def judged(self, *body):
        if getattr(self, "prepared", None):
            self.git("reset", "-q", "--hard", self.prepared)
        else:
            self.ready()
            self.prepared = self.git("rev-parse", "HEAD").strip()
        self.put("tester", self.lines_of(*body))
        self.snap("tester")
        return self.judge()
