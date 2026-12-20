"""R-H060-038: a rulings record that cannot be read (a link on its way, no regular file, over 1048576 bytes, not UTF-8) gives no
Removed line and no Removed-guard line, and one fault line in the guards check and in the tests check.

Every case below holds a record that WOULD rule both a removed test (`tests/test_knob.py` is deleted) and a removed guard (the guard
`dial` of the base is gone), so a check that read the record anyway would show no unruled line; each case asserts the fault line and
the two unruled lines.
"""
import os
import sys

import kept_check_base as kb
import kept_support as sup
import toy_full

sys.path.insert(0, kb.SCRIPTS)
import kept_io  # noqa: E402

KNOB = "tests/test_knob.py::Knob.test_turn"
GOOD = (toy_full.RULINGS + "\n" + sup.removed_text(KNOB) + "\n\n" + sup.removed_guard_text("dial") + "\n").encode("utf-8")
LIMIT_PLUS_ONE = 1048577


def unruled_guard():
    return f"GUARD  dial: removed or changed since the increment base with no line Removed guard in {sup.RULINGS}"


class UnreadableRecord(sup.TestsRepo):
    def state(self, inc_dir=kb.INC_DIR, record=GOOD):
        """The removals (the knob test file deleted, the guard gone), the suite file, and the record bytes at inc_dir."""
        os.remove(os.path.join(self.root, "tests", "test_knob.py"))
        self.write(kb.GUARDS, kb.guards_text())
        self.write(f"{inc_dir}/suite.json", kb.suite_text())
        if record is not None:
            self.write(f"{inc_dir}/03-rulings.md", record)

    def expect(self, fault, inc_dir=kb.INC_DIR, batch=kb.BATCH):
        """Both checks print the fault line of the record at inc_dir and leave both removals unruled."""
        guards, tests = self.run_both(batch)
        path = f"{inc_dir}/03-rulings.md"
        self.assertIn(f"GUARD  {path}: {fault}", guards)
        self.assertIn(f"TESTS  {path}: {fault}", tests)
        self.assertIn(unruled_guard().replace(sup.RULINGS, path), guards)
        self.assertIn(sup.removed(KNOB).replace(sup.RULINGS, path), tests)

    def test_a_record_read_through_a_linked_increment_folder(self):  # R-H060-038/1
        self.state()
        real = os.path.join(self.root, kb.INC_DIR)
        os.rename(real, real + "-real")
        os.symlink("inc-1-real", real)
        self.expect("is not a regular file")

    def test_a_record_that_is_not_a_regular_file(self):  # R-H060-038/2: a folder where the record should be
        self.state(record=None)
        os.makedirs(os.path.join(self.root, kb.INC_DIR, "03-rulings.md"))
        self.expect("is not a regular file")

    def test_a_record_of_one_byte_over_the_limit(self):  # R-H060-038/3
        self.state(record=GOOD + b"x" * (LIMIT_PLUS_ONE - len(GOOD)))
        self.expect("exceeds the 1048576-byte size limit")

    def test_a_record_that_is_not_utf8_is_not_decoded_with_replacement(self):  # R-H060-038/4
        self.state(record=GOOD + b"\xff\n")
        self.expect("is not valid UTF-8")

    def test_a_removal_is_not_ruled_by_a_record_that_could_not_be_read(self):  # R-H060-038/5
        self.state(record=b"\xff\n" + GOOD)
        guards, tests = self.run_both()
        self.assertIn(unruled_guard(), guards)
        self.assertIn(sup.removed(KNOB), tests)

    def test_a_record_read_through_a_batch_folder_that_is_a_link(self):  # R-H060-038/6
        # The record is committed in the batch folder; the batch folder is named through a link to it, and both checks, run as commands,
        # print the fault of the record reached through the link and leave both removals unruled.
        self.state()
        link = f"{kb.BATCH}/link-v2"
        os.symlink(".", os.path.join(self.root, link))
        self.expect("is not a regular file", inc_dir=f"{link}/{kb.INC}", batch=link)
