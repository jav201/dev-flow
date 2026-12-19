"""Test support for the hand-back check (R-H060-046 to R-H060-052): a KeptRepo that runs the check and returns its gap lines.

No test lives here. HandbackRepo adds paths, a one-call run, a commit that returns its short hash and the record text builders the
test_handback_* modules share; the toy's committed record carries VALID_NOT_RUN, so ready() is a state the check passes.
"""
import os

import kept_check_base as kb

PREFIX = "HANDBACK  "
RECORD = f"{kb.INC_DIR}/04-validation.md"
NO_FILE = (f"{PREFIX}{kb.INC_DIR}: no hand-back file: save each worker's final message as handback-<role>.md in the increment folder "
           "and commit it")
HOLDS_NONE = "holds no line Not run: write one line Not run: <item> per item, or Not run: None."
NOT_CARRIED = f"the line Not run is not in the Not run section of {RECORD}"
BIG = 1048577


def path_of(role):
    """The repository path of the hand-back of a role."""
    return f"{kb.INC_DIR}/handback-{role}.md"


def padded(head, size=BIG):
    """head as bytes followed by filler lines up to exactly size bytes, so a size limit is crossed by one byte."""
    data = head.encode("utf-8")
    return data + b"x" * (size - len(data))


class HandbackRepo(kb.KeptRepo):
    """A KeptRepo with the hand-back check one call away."""

    def judge(self, *extra, cwd=None):
        """Run the check; -> (exit code, its gap lines). The whole output stays in self.lines, the standard error in self.err."""
        code, self.lines, self.err = self.check("handbacks", *extra, cwd=cwd)
        return code, [x for x in self.lines if x.startswith(PREFIX)]

    def snap(self, message="work"):
        """Commit everything; -> the first 12 hex digits of the new commit."""
        self.commit(message)
        return self.git("rev-parse", "HEAD").strip()[:12]

    def put(self, role, text):
        """Write the hand-back of a role (str or bytes) in the work tree; -> its path from the top level."""
        path = path_of(role)
        self.write(path, text)
        return path

    def put_record(self, not_run=kb.VALID_NOT_RUN):
        """Write the validation record with the given Not run section text."""
        self.write(RECORD, kb.valid_text(not_run))

    def bare(self):
        """The state with a committed record and no hand-back file at all."""
        self.put_record()
        self.snap("record")

    def line_of(self, text, needle):
        """The 1-based line number of the first line of text that is needle."""
        return text.split("\n").index(needle) + 1

    def symlink(self, target, rel):
        """Make the link rel -> target in the work tree, or skip the test when the host cannot."""
        full = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        try:
            os.symlink(target, full)
        except (OSError, NotImplementedError):
            self.skipTest("this host cannot make a symbolic link")
