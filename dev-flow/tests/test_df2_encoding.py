"""test_df2_encoding.py: one output-encoding form for every entry point and every reader of a child (read with ast).

(a) a module with a main block that prints reconfigures stdout to UTF-8 as the FIRST statement of the function the block calls (or of
    the block); a docstring may come before it.
(b) a subprocess call in text mode declares encoding="utf-8"; subprocess is imported only as `import subprocess`; the calls read are
    run, check_output, Popen, call, check_call, getoutput, getstatusoutput; os.popen is a miss by name.
A reader built another way (a wrapper in another module) is not seen.
"""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORM_A = ast.dump(ast.parse(
    'if hasattr(sys.stdout, "reconfigure"):\n'
    '    sys.stdout.reconfigure(encoding="utf-8", errors="replace")\n').body[0])
CALLS = {"run", "check_output", "Popen", "call", "check_call", "getoutput", "getstatusoutput"}
ALWAYS_TEXT = {"getoutput", "getstatusoutput"}
# Closed exemptions, each with its reason. The runner is a pinned byte copy of another skill (its sha256 is in checks.json):
# its reader of a check's output is that skill's to change; SPEC.md declares it. The entry must still be a real miss.
EXEMPT = {"scripts/run_checks.py:75 (b) text mode without encoding utf-8"}


def is_main_block(node):
    t = node.test if isinstance(node, ast.If) else None
    return (isinstance(t, ast.Compare) and isinstance(t.left, ast.Name) and t.left.id == "__name__"
            and len(t.comparators) == 1 and isinstance(t.comparators[0], ast.Constant)
            and t.comparators[0].value == "__main__")


def only_unittest_main(block):
    if len(block.body) != 1 or not isinstance(block.body[0], ast.Expr):
        return False
    f = getattr(block.body[0].value, "func", None)
    return ast.dump(f) == ast.dump(ast.parse("unittest.main").body[0].value)


def prints(tree):
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            if isinstance(n.func, ast.Name) and n.func.id == "print":
                return True
            if ast.dump(n.func) == ast.dump(ast.parse("sys.stdout.write").body[0].value):
                return True
    return False


def first_is_form(body):
    """True when the first statement of `body` (after a docstring) is the two-line reconfigure."""
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
        body = body[1:]
    return bool(body) and ast.dump(body[0]) == FORM_A


def miss_a(src):
    tree = ast.parse(src)
    blocks = [n for n in tree.body if is_main_block(n)]
    if not blocks or not prints(tree) or only_unittest_main(blocks[0]):
        return []
    if first_is_form(blocks[0].body):
        return []
    called = {n.func.id for n in ast.walk(blocks[0]) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in called]
    if any(first_is_form(f.body) for f in funcs):
        return []
    return [blocks[0].lineno]


def kw_const(call, name):
    for k in call.keywords:
        if k.arg == name:
            return k.value
    return None


def on_name(f, owner):
    return isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == owner


def miss_b(src):
    out = []
    for n in ast.walk(ast.parse(src)):
        if not isinstance(n, ast.Call) or not on_name(n.func, "subprocess") or n.func.attr not in CALLS:
            continue
        if n.func.attr in ALWAYS_TEXT or any(k.arg is None for k in n.keywords):
            out.append(n.lineno)
            continue
        text = [kw_const(n, k) for k in ("text", "universal_newlines")]
        enc = kw_const(n, "encoding")
        text_on = any(t is not None and not (isinstance(t, ast.Constant) and t.value is False) for t in text)
        readable = all(t is None or isinstance(t, ast.Constant) for t in text)
        enc_ok = enc is None or (isinstance(enc, ast.Constant) and enc.value == "utf-8")
        if not readable or not enc_ok or (text_on and enc is None):
            out.append(n.lineno)
    return out


def miss_import(src):
    """Lines that import subprocess other than as the plain `import subprocess`."""
    out = []
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[0] == "subprocess":
            out.append(n.lineno)
        elif isinstance(n, ast.Import) and any(a.name.split(".")[0] == "subprocess" and (a.asname or a.name != "subprocess") for a in n.names):
            out.append(n.lineno)
    return out


def miss_popen(src):
    return [n.lineno for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call) and on_name(n.func, "os") and n.func.attr == "popen"]


def scan():
    misses = []
    for d in ("scripts", "tests"):
        for p in sorted((ROOT / d).glob("*.py")):
            src = p.read_text(encoding="utf-8")
            for fn, tag in ((miss_a, "(a) no UTF-8 stdout reconfigure"), (miss_b, "(b) text mode without encoding utf-8"),
                            (miss_import, "(b) subprocess is imported under another name"), (miss_popen, "(b) os.popen reads in the locale encoding")):
                misses += [f"{d}/{p.name}:{ln} {tag}" for ln in fn(src)]
    return misses


class EncodingForm(unittest.TestCase):
    def test_no_misses_in_tree(self):
        self.assertEqual([m for m in scan() if m not in EXEMPT], [])

    def test_each_exemption_is_still_a_miss(self):
        self.assertEqual(EXEMPT - set(scan()), set())

    def test_control_a_misses(self):
        src = 'import sys\ndef main():\n    print("x")\nif __name__ == "__main__":\n    main()\n'
        self.assertEqual(miss_a(src), [4])

    def test_control_b_misses(self):
        src = 'import subprocess\nsubprocess.run(["x"], text=True)\nsubprocess.run(["x"], text=True, encoding="cp1252")\n'
        self.assertEqual(miss_b(src), [2, 3])

    def test_control_hidden_kwargs_misses(self):
        self.assertEqual(miss_b('import subprocess\nsubprocess.run(["x"], **kw)\n'), [2])

    def test_control_both_forms_clean(self):
        src = ('import subprocess, sys\n'
               'def main():\n'
               '    if hasattr(sys.stdout, "reconfigure"):\n'
               '        sys.stdout.reconfigure(encoding="utf-8", errors="replace")\n'
               '    print("x")\n'
               '    subprocess.run(["x"], text=True, encoding="utf-8")\n'
               '    subprocess.run(["x"], capture_output=True)\n'
               'if __name__ == "__main__":\n    main()\n')
        self.assertEqual((miss_a(src), miss_b(src)), ([], []))

    def test_control_subprocess_under_another_name_misses(self):
        self.assertEqual(miss_import('import subprocess as sp\nsp.run(["x"], text=True)\n'), [1])
        self.assertEqual(miss_import('from subprocess import run\nrun(["x"], text=True)\n'), [1])
        self.assertEqual(miss_import('import os, subprocess\n'), [])

    def test_control_the_other_readers_miss(self):
        for call in ("call", "check_call"):
            self.assertEqual(miss_b(f'import subprocess\nsubprocess.{call}(["x"], text=True)\n'), [2], call)
            self.assertEqual(miss_b(f'import subprocess\nsubprocess.{call}(["x"], text=True, encoding="utf-8")\n'), [], call)
        for call in ("getoutput", "getstatusoutput"):
            self.assertEqual(miss_b(f'import subprocess\nsubprocess.{call}("x")\n'), [2], call)
        self.assertEqual(miss_popen('import os\nos.popen("x").read()\n'), [2])

    def test_control_form_a_is_the_first_statement(self):
        form = 'if hasattr(sys.stdout, "reconfigure"):\n    sys.stdout.reconfigure(encoding="utf-8", errors="replace")\n'

        def indent(text, depth):
            return "".join("    " * depth + line + "\n" for line in text.splitlines())

        call = 'if __name__ == "__main__":\n    main()\n'
        bodies = {"if False": indent("if False:", 1) + indent(form, 2) + indent('print("x")', 1),
                  "while False": indent("while False:", 1) + indent(form, 2) + indent('print("x")', 1),
                  "after a print": indent('print("x")', 1) + indent(form, 1),
                  "never-called def": indent("def later():", 1) + indent(form, 2) + indent('print("x")', 1)}
        for name, body in bodies.items():
            with self.subTest(name=name):
                src = "import sys\ndef main():\n" + body + call
                self.assertEqual(miss_a(src), [len(src.splitlines()) - 1])
        good = "import sys\ndef main():\n" + indent('"""doc"""', 1) + indent(form, 1) + indent('print("x")', 1) + call
        self.assertEqual(miss_a(good), [])

    def test_control_unittest_main_exempt(self):
        src = 'import unittest\nprint("x")\nif __name__ == "__main__":\n    unittest.main()\n'
        self.assertEqual(miss_a(src), [])


if __name__ == "__main__":
    unittest.main()
