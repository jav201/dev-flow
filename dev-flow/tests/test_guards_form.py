"""The guards-file form (R-H060-028, the form reasons, and the keys-twice rule of R-H060-054/3): each fault of the shape of the file or of
a guard has its closed reason, the first that applies is the one printed, and no guard runs. A guard is judged with its place from 1."""
import json
import unittest

from guards_base import GUARDS, GuardsRepo, marker, prog

HERE = f"GUARD  {GUARDS}: "
KEYS = 'must be an object with exactly the keys "name", "argv", "form" and "stream"'
TOP = 'must be a JSON object with exactly the key "guards", a list'
NAME = '"name" must match [a-z0-9-]{1,40}'
ARGV = '"argv" must be a list of one or more non-empty strings with no control character'
FORM = '"form" must be one of the strings "unittest", "pytest", "line"'
STREAM = '"stream" must be "stdout" or "stderr" ("stdout" for the pytest form)'


def one(**changes):
    """A guard that is in form, with the given keys replaced; a value of None leaves the key out."""
    item = {"name": "lint", "argv": prog("print('TESTS 1')"), "form": "line", "stream": "stdout"}
    item.update(changes)
    return {k: v for k, v in item.items() if v is not None}


class Form(GuardsRepo):
    def setUp(self):
        super().setUp()
        self.ready(marker("probe"))

    def refuse_text(self, text, reason):
        """The text is written as the guards file: one gap line with this reason, no guard run, exit 1."""
        self.write(GUARDS, text)
        code, gaps = self.gap_lines()
        self.assertEqual((code, gaps), (1, [HERE + reason]), text)
        self.assertEqual(self.ran(), [])

    def refuse(self, data, reason):
        """The same for the JSON text of `data`."""
        self.refuse_text(json.dumps(data), reason)

    def test_the_top_level_is_an_object_with_the_key_guards_alone(self):
        """R-H060-028/8: a second top-level key, or a list or an object where the list goes, is out of form."""
        for data in ({"guards": [], "note": 1}, {"guards": {}}, {"guards": "none"}, {"guard": []}, [], {}, "text", 3, None):
            with self.subTest(data=data):
                self.refuse(data, TOP)

    def test_a_guard_has_exactly_the_four_keys(self):
        """R-H060-028/9: a guard with no key `stream`, or with a fifth key, or one that is no object, is out of form."""
        for item in (one(stream=None), one(note="x"), one(name=None), one(argv=None), one(form=None), ["lint"], "lint", 4):
            with self.subTest(item=item):
                self.refuse({"guards": [item]}, "guard 1: " + KEYS)

    def test_a_name_matches_the_closed_pattern_in_full(self):
        """R-H060-028/10: `Word-Rules`, a name with a newline after it, one of 41 letters and an empty one are not names."""
        for name in ("Word-Rules", "lint\n", "a" * 41, "", "word_rules", "word rules"):
            with self.subTest(name=name):
                self.refuse({"guards": [one(name=name)]}, "guard 1: " + NAME)
        self.write(GUARDS, json.dumps({"guards": [one(name="a" * 40), one(name="0-9")]}))
        self.assertEqual(self.gap_lines(), (0, []))

    def test_a_name_an_earlier_guard_uses_is_refused_at_the_later_guard(self):
        """R-H060-028/11: two guards of one name could not be ruled apart; the later one is named, counting from 1."""
        self.refuse({"guards": [one(name="lint"), one(name="lint")]}, "guard 2: the name lint is used by an earlier guard")
        self.refuse({"guards": [one(name="a"), one(name="b"), one(name="a")]}, "guard 3: the name a is used by an earlier guard")

    def test_an_argv_is_a_non_empty_list_of_non_empty_strings_with_no_control_character(self):
        """R-H060-028/12: an item with NUL, DEL or an escape, an empty item, an empty list or a text in place of a list is refused."""
        bad = (prog("print('TESTS 1')", "x\u0000"), prog("print('TESTS 1')", "x\u007f"), prog("x", "\u001b"), [], "python", [""],
               ["python", 3])
        for argv in bad:
            with self.subTest(argv=argv):
                self.refuse({"guards": [one(argv=argv)]}, "guard 1: " + ARGV)

    def test_a_character_of_the_second_control_block_is_no_argument_control_character(self):
        """R-H060-028/12: twin: U+0085 is not U+0000 to U+001F or U+007F, so an argv holding it is in form (and runs)."""
        self.write(GUARDS, json.dumps({"guards": [one(argv=prog("print('TESTS 1')", "x\u0085"))]}))
        self.assertEqual(self.gap_lines(), (0, []))

    def test_a_form_is_one_of_three_strings(self):
        """R-H060-028/13: `nose`, a different case and a value that is no string are refused with the form reason."""
        for form in ("nose", "Unittest", "", 1, ["unittest"]):
            with self.subTest(form=form):
                self.refuse({"guards": [one(form=form)]}, "guard 1: " + FORM)

    def test_a_stream_belongs_to_its_form(self):
        """R-H060-028/13: the form `pytest` with the stream `stderr`, an unknown stream and a stream that is no string are refused."""
        for form, stream in (("pytest", "stderr"), ("line", "out"), ("unittest", ""), ("unittest", 2), ("pytest", "both")):
            with self.subTest(form=form, stream=stream):
                self.refuse({"guards": [one(form=form, stream=stream)]}, "guard 1: " + STREAM)
        for form, stream in (("unittest", "stdout"), ("unittest", "stderr"), ("pytest", "stdout"), ("line", "stdout"), ("line", "stderr")):
            with self.subTest(accepted=(form, stream)):
                self.write(GUARDS, json.dumps({"guards": [one(form=form, stream=stream)]}))
                _, lines, _ = self.guards()
                self.assertEqual([x for x in lines if x.startswith(HERE)], [])

    def test_the_first_fault_in_the_closed_order_is_the_one_printed(self):
        """R-H060-028: a guard that breaks two rules shows the first (the keys before the name, the name before the argv, the argv before
        the form, the form before the stream) and a file that also breaks an earlier guard shows that guard's fault."""
        self.refuse({"guards": [one(name="Bad", argv=[], form="nose", stream="x")]}, "guard 1: " + NAME)
        self.refuse({"guards": [one(argv=[], form="nose", stream="x")]}, "guard 1: " + ARGV)
        self.refuse({"guards": [one(form="nose", stream="x")]}, "guard 1: " + FORM)
        self.refuse({"guards": [one(), one(name="Bad")]}, "guard 2: " + NAME)
        self.refuse_text('{"guards": [{"name": "a"}], "guards": []}', 'writes the key "guards" twice')

    def test_a_key_written_twice_inside_a_guard_is_refused(self):
        """R-H060-054/3: the test of keys written twice covers every object of the file, not the top level alone."""
        text = ('{"guards": [{"name": "a", "name": "b", "argv": ["x"], "form": "line", "stream": "stdout"}]}')
        self.refuse_text(text, 'writes the key "name" twice')


if __name__ == "__main__":
    unittest.main()
