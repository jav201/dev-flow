"""A guard of the increment base that is gone or runs another command needs a Removed guard line (R-H060-029): the base is the commit
before the requirements, not HEAD; a changed stream alone and a guard added since the base are no removal."""
import unittest

import kept_check_base as kept
import toy_full
from guards_base import DOT, GuardsRepo, RULINGS, line_guard, passing, removed_line, summary_of

LOST = "GUARD  {name}: removed or changed since the increment base with no line Removed guard in " + RULINGS


def base_text(*items):
    return kept.guards_text(*items)


class Removed(GuardsRepo):
    def start(self, base, *now, commit_now=False):
        """The base commit holds the guards `base`; the work tree holds `now` (committed when told to) and the toy rulings."""
        self.history(guards=base_text(*base))
        self.ready(*now, commit=False)
        if commit_now:
            self.commit("guards of the work")

    def test_a_guard_removed_since_the_base_is_a_gap_whatever_head_holds(self):
        """R-H060-029/1, R-H060-029/4: with the removal committed, HEAD already equals the work tree; the base is what is compared."""
        self.start([passing("word-rules"), passing("lint", 2)], passing("lint", 2), commit_now=True)
        code, gaps = self.gap_lines()
        self.assertEqual((code, gaps), (1, [LOST.format(name="word-rules")]))
        self.assertEqual(self.counts(), {"guards": 1, "guard_tests": 2, "guards_removed": 1})
        self.assertEqual(summary_of(self.last.stdout.split("\n")[:-1]), f"guards_check: 1 guard(s), 2 test(s), 1 removed, 1 gap(s) {DOT} FAIL")

    def test_a_guard_whose_argv_changed_is_a_gap(self):
        """R-H060-029/2: the same name with another command is another guard; its old command is gone."""
        self.start([passing("word-rules")], line_guard("word-rules", "print('TESTS 1'); print('x')"))
        code, gaps = self.gap_lines()
        self.assertEqual((code, gaps), (1, [LOST.format(name="word-rules")]))
        self.assertEqual(self.counts()["guards_removed"], 1)

    def test_a_guard_whose_stream_alone_changed_is_no_gap(self):
        """R-H060-029/3: a change of form or stream alone is no removal; the command, the name and the guard are the same."""
        both = "import sys; print('TESTS 1'); print('TESTS 1', file=sys.stderr)"
        old = line_guard("word-rules", both, stream="stdout")
        self.start([old], dict(old, stream="stderr"))
        self.assertEqual(self.gap_lines(), (0, []))
        self.assertEqual(self.counts(), {"guards": 1, "guard_tests": 1, "guards_removed": 0})

    def test_a_removed_guard_line_in_the_rulings_clears_the_removal(self):
        """R-H060-029: with the line in form for the name, the removal is ruled, and it still counts as removed."""
        self.start([passing("word-rules")])
        self.rulings(removed_line("word-rules"))
        code, gaps = self.gap_lines()
        self.assertEqual((code, gaps), (0, []))
        self.assertEqual(self.counts(), {"guards": 0, "guard_tests": 0, "guards_removed": 1})

    def test_a_removed_guard_line_written_as_a_list_item_is_no_ruling(self):
        """R-H060-029/5: the line in form is plain text at column 0; a list item rules nothing and is reported as out of form."""
        self.start([passing("word-rules")])
        self.rulings("- " + removed_line("word-rules"))
        line = len(toy_full.RULINGS.splitlines()) + 2
        code, gaps = self.gap_lines()
        self.assertEqual(code, 1)
        self.assertEqual(sorted(gaps), sorted([LOST.format(name="word-rules"), f"GUARD  {RULINGS}:{line}: a line Removed guard is not in the form"]))

    def test_a_guard_added_since_the_base_is_no_gap(self):
        """R-H060-029/6: a new guard has nothing to remove; it only runs."""
        self.start([passing("old")], passing("old"), passing("new", 3))
        self.assertEqual(self.gap_lines(), (0, []))
        self.assertEqual(self.counts(), {"guards": 2, "guard_tests": 4, "guards_removed": 0})

    def test_a_guard_unchanged_since_the_base_is_no_gap(self):
        """R-H060-029: twin of the removals: the same guard in the base and now is not removed."""
        self.start([passing("word-rules")], passing("word-rules"))
        self.assertEqual(self.gap_lines(), (0, []))
        self.assertEqual(self.counts()["guards_removed"], 0)


if __name__ == "__main__":
    unittest.main()
