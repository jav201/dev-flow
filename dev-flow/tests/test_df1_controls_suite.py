"""suite_check.py, DF-1 finding 1: oracle controls from an independent tester. Shapes of suite.json the reader must refuse without
running the command, and the one input found that crashes instead of giving a gap. Written against the contract, not the code."""
import json
import os
import unittest

import test_suite_stream as SS

PY = SS.PY
LINE_FILE = {"form": "line", "stream": "stdout"}


class RefusedShapes(SS.StreamBase):
    """Every shape below must be one `SUITE  ` gap, exit 1, and the command must not run (a marker file stays absent)."""

    def cmd(self):
        return json.dumps(self.marker_cmd())

    def check(self, raw, *needles):
        self.refused(raw, *needles)
        if os.path.exists(self.marker):
            os.remove(self.marker)

    def test_a_suite_file_that_is_not_an_object(self):
        for raw in ("[]", "null", "3", '"line"', json.dumps([self.marker_cmd(), "line", "stdout"])):
            with self.subTest(raw=raw[:30]):
                self.check(raw, "exactly the keys")

    def test_a_file_that_cannot_be_read_as_json(self):
        for raw in ("", "   ", "{", "\xef\xbb\xbf{}", '{"argv": [}', "{} {}", "{}\n[]"):
            with self.subTest(raw=raw[:20]):
                self.check(raw, "is not UTF-8 JSON")

    def test_a_key_twice_even_when_written_with_an_escape(self):
        raw = f'{{"argv": {self.cmd()}, "form": "line", "stre\\u0061m": "stdout", "stream": "stdout"}}'
        self.check(raw, 'writes the key "stream" twice')

    def test_a_key_twice_with_the_same_value(self):
        raw = f'{{"argv": {self.cmd()}, "form": "line", "form": "line", "stream": "stdout"}}'
        self.check(raw, 'writes the key "form" twice')

    def test_keys_that_differ_only_by_case_are_a_third_key_or_a_missing_one(self):
        base = {"argv": self.marker_cmd(), "form": "line", "stream": "stdout"}
        for old, new in (("form", "Form"), ("stream", "STREAM"), ("argv", "argv ")):
            with self.subTest(key=old):
                raw = {(new if k == old else k): v for k, v in base.items()}
                self.check(raw, "exactly the keys")

    def test_the_key_file_argv_only_by_its_exact_name(self):
        """`File_argv` or `file_argv ` is a third key, not the optional one: the key-set message names the optional key."""
        base = {"argv": self.marker_cmd(), "form": "line", "stream": "stdout"}
        for key in ("File_argv", "file_argv ", "fileargv", "file-argv"):
            with self.subTest(key=key):
                self.check(dict(base, **{key: [PY, "{file}"]}), 'and the key "file_argv" if any')

    def test_a_form_word_that_is_not_exactly_the_word(self):
        for form in ("Unittest", "unittest ", "LINE", "", None, 1, ["line"]):
            with self.subTest(form=form):
                self.check({"argv": self.marker_cmd(), "form": form, "stream": "stdout"}, '"form" must be one of')

    def test_a_stream_that_is_not_exactly_the_word(self):
        for stream in ("stderr\n", "stdout\x00", True, 0, {}, float("nan")):
            with self.subTest(stream=repr(stream)):
                self.check({"argv": self.marker_cmd(), "form": "line", "stream": stream}, '"stream" must be')

    def test_an_argv_that_is_not_a_list_of_non_empty_strings(self):
        for argv in ([], "python", [PY, ""], [PY, None], [[PY]], {"0": PY}, None):
            with self.subTest(argv=repr(argv)):
                self.check({"argv": argv, "form": "line", "stream": "stdout"}, '"argv" must be a list')

    def test_a_suite_file_that_is_a_directory_or_a_dangling_link(self):
        path = os.path.join(self.root, ".dev-flow", "inc-1", "suite.json")
        os.makedirs(path)
        code, out = self.run_sc(".dev-flow/inc-1")
        self.assertEqual(code, 1, out)
        self.assertIn("cannot be read", out)
        os.rmdir(path)
        os.symlink(os.path.join(self.root, "absent.json"), path)
        code, out = self.run_sc(".dev-flow/inc-1")
        self.assertEqual((code, "cannot be read" in out), (1, True), out)


class BrokenDeclarationsInABatch(SS.StreamBase):
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.root, ".dev-flow"))
        with open(os.path.join(self.root, ".dev-flow", "00-increments.md"), "w", encoding="utf-8") as f:
            f.write(SS.PLAN)

    def test_a_broken_declaration_in_one_increment_does_not_hide_a_conflict_in_the_others(self):
        """inc-1 is broken; inc-2 is fine: inc-2 still runs, the batch fails at inc-1 only, and the count is inc-2's."""
        self.put("inc-1", "{")
        self.put("inc-2", dict(LINE_FILE, argv=SS.writes(stdout="TESTS 2\n")))
        code, out = self.run_sc("--batch", ".dev-flow")
        gaps = [x for x in out.splitlines() if x.startswith("SUITE  ")]
        self.assertEqual((code, len(gaps)), (1, 1), out)
        self.assertIn(".dev-flow/inc-1/suite.json", gaps[0])
        self.assertIn('COUNTS {"tests": 2,', out)

    def test_an_increment_without_a_suite_file_is_a_gap_even_when_the_other_passes(self):
        self.put("inc-2", dict(LINE_FILE, argv=SS.writes(stdout="TESTS 2\n")))
        code, out = self.run_sc("--batch", ".dev-flow")
        self.assertEqual(code, 1, out)
        self.assertIn("SUITE  .dev-flow/inc-1/suite.json: cannot be read", out)

    def test_the_other_stream_still_shows_in_the_last_lines_of_a_failing_run(self):
        """DF-1: the other stream is never read for the count, but a non-zero exit shows it among the last 15 lines."""
        code_text = "import sys; sys.stderr.write('stderr-clue\\n'); print('TESTS 1'); sys.exit(3)"
        code, out = self.declared([PY, "-c", code_text], "line", "stdout")
        self.assertEqual(code, 1, out)
        self.assertIn("the suite exited 3", out)
        self.assertIn("    stderr-clue", out)

    def test_the_declared_stream_is_still_the_count_when_the_run_exits_non_zero(self):
        code_text = "import sys; print('TESTS 5'); sys.stderr.write('TESTS 1\\n'); sys.exit(1)"
        code, out = self.declared([PY, "-c", code_text], "line", "stdout")
        self.assertEqual(code, 1, out)
        self.assertIn('COUNTS {"tests": 5,', out)


class CrashInsteadOfGap(SS.StreamBase):
    def test_a_deeply_nested_suite_file_is_a_gap_not_a_traceback(self):
        """Found by the tester: `json.load` raises RecursionError (not a ValueError) on 100000 open brackets; read_suite lets it
        escape, so no `SUITE  ` line, no COUNTS and no final line are printed (stage_record catches RecursionError for its reader)."""
        self.put("inc-1", "[" * 100000)
        code, out = self.run_sc(".dev-flow/inc-1")
        self.assertEqual(code, 1, out)
        self.assertTrue([x for x in out.splitlines() if x.startswith("SUITE  ")], "no gap line was printed: " + repr(out))
        self.assertTrue(out.splitlines()[-1].endswith("· FAIL"), out)


if __name__ == "__main__":
    unittest.main()
