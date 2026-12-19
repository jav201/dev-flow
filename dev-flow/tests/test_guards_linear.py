"""Keys written twice are found in linear time (R-H060-054): the suite check, the tests check and the guards check each give their
verdict on a JSON file of 1048576 bytes holding one object of 81514 distinct keys within 5 s (a count per key took about 34 s), and the
test still names the key it named before, in every object of the file."""
import os
import subprocess
import sys
import time
import unittest

import kept_check_base as kept
import toy_full
from guards_base import BATCH, GUARDS, GuardsRepo, INC, INC_DIR, PY

sys.path.insert(0, os.path.join(toy_full.SKILL, "scripts"))
import suite_check  # noqa: E402

LIMIT = 5.0
SIZE, KEYS = 1048576, 81514
TOP = 'must be a JSON object with exactly the key "guards", a list'
SUITE_KEYS = 'must be a JSON object with exactly the keys "argv", "form" and "stream"'


def big_object():
    """One JSON object of 81514 distinct keys in exactly 1048576 bytes (spaces after the last brace)."""
    text = "{" + ",".join(f'"k{i:05d}":0' for i in range(KEYS)) + "}"
    data = text.encode("ascii") + b" " * (SIZE - len(text))
    assert len(data) == SIZE and KEYS == len(set(text.split(",")))
    return data


class Pairs(unittest.TestCase):
    def test_the_first_key_in_written_order_that_is_written_twice_is_named(self):
        """R-H060-054/2: the key named is the one named before; a check that kept the last of two keys would raise nothing."""
        with self.assertRaises(suite_check.TwiceError) as raised:
            suite_check.no_twice([("a", 1), ("b", 2), ("b", 3), ("a", 4)])
        self.assertEqual(str(raised.exception), "a")
        with self.assertRaises(suite_check.TwiceError) as raised:
            suite_check.no_twice([("b", 1), ("a", 2), ("a", 3), ("b", 4)])
        self.assertEqual(str(raised.exception), "b")
        self.assertEqual(suite_check.no_twice([("a", 1), ("b", 2)]), {"a": 1, "b": 2})

    def test_81514_distinct_keys_are_tested_in_less_than_a_second(self):
        """R-H060-054/1: a test of a count per key is quadratic: 81514 keys took about 34 s."""
        pairs = [(f"k{i:05d}", 0) for i in range(KEYS)]
        started = time.monotonic()
        self.assertEqual(len(suite_check.no_twice(pairs)), KEYS)
        self.assertLess(time.monotonic() - started, 1.0)


class Checks(GuardsRepo):
    def setUp(self):
        super().setUp()
        self.ready()
        self.data = big_object()

    def timed(self, run):
        started = time.monotonic()
        result = run()
        return result, time.monotonic() - started

    def test_the_guards_check_judges_a_guards_file_of_81514_keys_within_5_seconds(self):
        """R-H060-054/1: the verdict is the key-set reason, not a timeout and not a long wait."""
        self.write(GUARDS, self.data)
        (code, gaps), seconds = self.timed(self.gap_lines)
        self.assertEqual((code, gaps), (1, [f"GUARD  {GUARDS}: {TOP}"]))
        self.assertLess(seconds, LIMIT)

    def test_the_suite_check_judges_a_suite_file_of_81514_keys_within_5_seconds(self):
        """R-H060-054/1: the suite check reads the same object with the same linear test."""
        self.write(f"{INC_DIR}/suite.json", self.data)
        script = os.path.join(kept.SCRIPTS, "suite_check.py")
        run, seconds = self.timed(lambda: subprocess.run([PY, "-I", "-B", script, f"{BATCH}/{INC}"], cwd=self.root, env=self.env,
                                                         capture_output=True, text=True, encoding="utf-8", timeout=120))
        lines = run.stdout.split("\n")
        self.assertEqual(run.returncode, 1)
        self.assertTrue(lines[0].startswith(f"SUITE  {BATCH}/{INC}/suite.json: {SUITE_KEYS}"), lines[0])
        self.assertLess(seconds, LIMIT)

    def test_the_tests_check_judges_a_suite_file_of_81514_keys_within_5_seconds(self):
        """R-H060-054/1: with an importer to run, the tests check reads suite.json; the same verdict, the same time."""
        self.write(f"{kept.SRC}/dial.py", kept.DIAL + "\n# changed since the base\n")
        self.write(f"{INC_DIR}/suite.json", self.data)
        (code, lines, err), seconds = self.timed(lambda: self.check("tests", "--src", kept.SRC, "--tests", kept.TESTS))
        self.assertEqual((code, err), (1, ""))
        self.assertEqual(lines[0], f"TESTS  {INC_DIR}/suite.json: {SUITE_KEYS}, and the key \"file_argv\" if any")
        self.assertLess(seconds, LIMIT)

    def test_a_key_written_twice_in_a_big_file_is_still_named(self):
        """R-H060-054/2: the linear test keeps the answer; one key repeated at the end of the big object is the one named."""
        body = self.data.rstrip().decode("ascii")[:-1] + ',"k00007":1}'
        self.write(GUARDS, body)
        code, gaps = self.gap_lines()
        self.assertEqual((code, gaps), (1, [f'GUARD  {GUARDS}: writes the key "k00007" twice']))

    def test_every_object_of_the_file_is_tested_not_the_top_level_alone(self):
        """R-H060-054/3: a key written twice inside a guard is refused by name."""
        text = '{"guards": [{"name": "a", "argv": ["x"], "form": "line", "stream": "stdout", "stream": "stderr"}]}'
        self.write(GUARDS, text)
        self.assertEqual(self.gap_lines(), (1, [f'GUARD  {GUARDS}: writes the key "stream" twice']))


if __name__ == "__main__":
    unittest.main()
