"""O-1 (V-1, V-4), P-4: no word rule reads raw text. Every call of a regex method in the modules below goes through
md_lines.forbids / md_lines.needs (the regex is passed to them, never called), or is made on a regex named in STRUCTURAL:
regexes that read form, not words. Anything else fails, a regex this test does not know included (deny by default).
Three forms hold the list shut: (a) an entry is keyed `<module file>:<receiver>` and excuses calls in its own module only;
(b) a regex method that is not called on the spot (`f = SHALL_RE.search`, `map(SHALL_RE.match, xs)`) is an offence,
whatever its receiver; (c) a `split` call is a string's only with no positional argument or a string literal as its first
one (a bytes literal too), every other `split` call needs a STRUCTURAL receiver (so `rx = SHALL_RE; rx.split(t)` fails). Out of reach, and said
so: `getattr(rx, "search")`, a regex built at call time, and values that came from readings(...) (they get no exemption:
every word regex goes through the two helpers). To cover another module, add its file name to MODULES (and the structural
regexes it calls to STRUCTURAL, each with its reason)."""
import ast
import os
import unittest

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
MODULES = ("req_parse.py", "req_lint.py", "valid_check.py", "plan_check.py", "hostile.py", "rulings_check.py", "scan_rules.py",
           "kept_rules.py", "handback_check.py", "handback_lines.py", "evidence_check.py", "comments_rules.py", "rust_rules.py",
           "req_rules_extra.py", "design_checks.py", "chain_checks.py", "history_port_check.py", "red_base_check.py")
METHODS = {"search", "match", "fullmatch", "findall", "finditer", "sub", "split"}
STRUCTURAL = {
    "req_parse.py:T.ID_RE": "the form of a requirement, story or test id, read as trace_check reads it",
    "req_parse.py:T.DEF_RE": "the definition form of a line (heading, bold lead, table row), shared with trace_check",
    "req_parse.py:T.HEAD_RE": "the '#' form of a heading, shared with trace_check",
    "req_parse.py:M.FIELD_RE": "the field form of a placed line, '- **Label:** value'",
    "req_parse.py:NAMED_RE": "an id named in a value (M-6: not glued to a letter, a digit, '_' or '-')",
    "req_parse.py:GONE_RE": "position only: the closing markup and the dash right after the id; the word is read by needs()",
    "req_parse.py:BRACKET_RE": "the shape of the bracket at the end of a statement",
    "req_parse.py:SEP_RE": "the commas and spaces between the ids of a story bracket",
    "req_lint.py:T.ID_RE": "the form of a requirement, story or test id, read as trace_check reads it",
    "req_lint.py:T.DEF_RE": "the definition form of a line (heading, bold lead, table row), shared with trace_check",
    "req_lint.py:M.MARKER_RE": "a list marker at the start of a line",
    "req_lint.py:P.NAMED_RE": "the same regex as NAMED_RE, read from req_parse",
    "req_lint.py:ID_END_RE": "what may follow an id on its definition line (K-9)",
    "valid_check.py:CLOSING_RE": "the closing #s of a heading line, a form",
    "valid_check.py:NUMBER_RE": "the number at the very start of a heading title, a form",
    "valid_check.py:HEAD_BAD_RE": "the characters a heading line may hold (printable ASCII, no markup character), a form",
    "scan_rules.py:HOME_RE": "the shapes of an account home path in the raw bytes of a judged file, which is no markup record; a reading would change what a commit holds",
    "scan_rules.py:CTRL_RE": "the control characters of the closed CTRL set in the raw bytes of a judged file, which is no markup record",
    "scan_rules.py:ESCAPED_RE": "the lone surrogates that stand for the invalid bytes of a judged file after one decode, which is no markup record",
    "scan_rules.py:WAIVER_RE": "the form of the waiver line, whose path is a code span that a reading would erase; the reason words go through readings",
    "kept_rules.py:form": "the form of a Removed or Removed guard line, whose name is a code span a reading would erase; the reason words go through readings",
    "kept_rules.py:NAME_RE": "the form of a guard name, a closed set of characters, no word",
    "kept_rules.py:CONTROL_RE": "the control characters U+0000 to U+001F and U+007F in an argument, a form",
    "kept_rules.py:SLASH_RE": "the path separators in a string that names a file, a form",
    "handback_check.py:NAME_RE": "the form of a hand-back file name, a closed set of characters, no word",
    "handback_check.py:E4_ROLE_RE": "the form of an E4 implementer/tester declaration line in 03-rulings.md",
    "evidence_check.py:WORD_RE": "the letter runs of a file name, which is no markup record; a reading would change the name",
    "scan_rules.py:mask_rx": "the masking spans of one escaped deny pattern in a printed path or reason; it decides no finding",
    "comments_rules.py:scan_rules.CTRL_RE": "the control and bidirectional characters in a Python source COMMENT token, which is no markup record",
    "comments_rules.py:SHEBANG_RE": "the line-1 POSIX interpreter-path shebang form in a Python COMMENT token, no markup record",
    "comments_rules.py:COOKIE_RE": "the PEP 263 encoding-cookie form in a Python COMMENT token, no markup record",
    "comments_rules.py:HEADER_RE": "the SPDX, year-anchored copyright, and license header form in a Python COMMENT token, no markup record",
    "comments_rules.py:REQ_TAG_RE": "the canonical requirement-tag comment form in a Python COMMENT token, no markup record",
    "comments_rules.py:PRAGMA_RE": "the closed seven-family tool-pragma form in a Python COMMENT token, no markup record",
    "comments_rules.py:RULING_RE": "the form of a Comment: pragma ruling line whose path is a code span a reading would erase; the reason words go through readings",
    "rust_rules.py:CFG_TEST_RE": "the #[cfg(test)] Rust attribute form in comment-stripped Rust source, no markup record",
    "rust_rules.py:TEST_ATTR_RE": "the #[test] / #[tokio::test] attribute form in comment-stripped Rust source, no markup record",
    "rust_rules.py:MOD_OPEN_RE": "the Rust inline module header form `mod <ident> {` in comment-stripped Rust source, no markup record",
    "rust_rules.py:FN_HEAD_RE": "the Rust function header form `fn <ident>` in comment-stripped Rust source, no markup record",
    "rust_rules.py:MOD_DECL_RE": "the Rust external module declaration `mod <ident>;` in comment-stripped Rust source, no markup record",
    "rust_rules.py:USE_STMT_RE": "the Rust `use ...;` statement in comment-stripped Rust source, no markup record",
    "rust_rules.py:IDENT_RE": "Rust identifier tokens extracted from a `use` statement, no markup record",
    "rust_rules.py:SLASH_RE": "the path separators in a Rust string literal naming a file, a form",
    "rust_rules.py:PKG_NAME_RE": "the Cargo.toml package name field `name = \"...\"`, a form",
    "rust_rules.py:scan_rules.CTRL_RE": "the control and bidirectional characters in a Rust comment token, no markup record",
    "rust_rules.py:SHEBANG_RE": "the line-1 POSIX interpreter-path shebang form in a Rust comment, no markup record",
    "rust_rules.py:RS_HEADER_RE": "the SPDX, year-anchored copyright, and license header form in a Rust comment, no markup record",
    "rust_rules.py:RS_REQ_TAG_RE": "the canonical requirement-tag comment form in a Rust comment, no markup record",
    "rust_rules.py:RS_FMT_RE": "the rustfmt::skip line-comment form in Rust source, no markup record",
    "rust_rules.py:RS_ALLOW_ATTR_RE": "the #[allow(...)] Rust attribute form in comment-stripped Rust source, no markup record",
    "rust_rules.py:RS_FMT_ATTR_RE": "the #[rustfmt::skip] Rust attribute form in comment-stripped Rust source, no markup record",
    "rust_rules.py:ALLOW_RULING_RE": "the form of a Comment: ALLOW ruling line whose path is a code span; the reason words go through readings",
    "rust_rules.py:SKIPPED_RULING_RE": "the form of a Skipped: ruling line whose path is a code span; the reason words go through readings",
    "req_rules_extra.py:E1_7_RE": "the form of an E1-7 waiver line whose id is fixed and reason goes through readings",
    "req_rules_extra.py:E1_11_RE": "the form of an E1-11 waiver line whose id is fixed and reason goes through readings",
    "req_rules_extra.py:BUDGET_RE": "the form of a Budget waiver line whose count is digits and reason goes through readings",
    "design_checks.py:EXAMPLE_REF_RE": "the data:/script: path-reference form inside a Code-Wire graph file, no word rule",
    "design_checks.py:EXTRACT_RE": "the form of an Extract: drift ruling line whose reason goes through readings",
    "design_checks.py:UI_FILE_RE": "the form of a UI prototype path witness line whose direction goes through readings",
    "design_checks.py:UI_WAIVE_RE": "the form of a UI prototype waiver line whose reason goes through readings",
    "chain_checks.py:REVIEW_PAGE_RE": "the form of a Review page path witness line whose path is a code span",
    "chain_checks.py:RETRY_RE": "the form of a Retry ruling line whose hypothesis goes through readings",
    "chain_checks.py:US_ID_RE": "the form of a US- user-story identifier in a requirements canon",
    "history_port_check.py:PORT_RULING_RE": "the form of a Portability ruling line whose path is a code span and reason goes through readings",
    "red_base_check.py:NEW_BEH_RE": "the form of a New behaviour ruling line whose target is a code span and reason goes through readings",
    "red_base_check.py:rust_rules.FN_HEAD_RE": "the Rust function header form in comment-stripped Rust source, no markup record",
    "red_base_check.py:PY_IMPORT_ONLY_RE": "Python interpreter exception names (ImportError/ModuleNotFoundError/SyntaxError) in raw test runner stdout/stderr",
    "red_base_check.py:PY_ASSERT_RE": "Python unittest/pytest behavioural assertion failure tokens in raw test runner stdout/stderr",
}


def regex_names(tree):
    """The module-level names bound to re.compile(...) in a module."""
    out = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and ast.unparse(node.value.func) == "re.compile":
            out.update(t.id for t in node.targets if isinstance(t, ast.Name))
    return out


def is_string_split(node, known):
    """(c): a `split` of a string or of bytes has no positional argument or a string or bytes literal first, and its receiver is no regex."""
    receiver = ast.unparse(node.func.value)
    if receiver in known or receiver == "re" or receiver.endswith("_RE"):
        return False
    return not node.args or (isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, (str, bytes)))


def regex_calls(source):
    """Each call of a regex method that is not a string's split: (line, receiver, method)."""
    tree = ast.parse(source)
    known = regex_names(tree)
    return [(n.lineno, ast.unparse(n.func.value), n.func.attr) for n in ast.walk(tree)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in METHODS
            and not (n.func.attr == "split" and is_string_split(n, known))]


def offences(source, module):
    """(a) each call whose `<module>:<receiver>` is not STRUCTURAL; (b) each regex method taken as a value, not called."""
    tree = ast.parse(source)
    called = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    found = [(line, f"{rx}.{m}") for line, rx, m in regex_calls(source) if f"{module}:{rx}" not in STRUCTURAL]
    found += [(n.lineno, f"{ast.unparse(n)} taken as a value") for n in ast.walk(tree)
              if isinstance(n, ast.Attribute) and n.attr in METHODS and id(n) not in called]
    return sorted(found)


def read(name):
    with open(os.path.join(SCRIPTS, name), encoding="utf-8") as f:
        return f.read()


class WordRules(unittest.TestCase):
    def test_no_word_regex_is_called_on_raw_text(self):
        """O-1, P-4: in every covered module, a regex method is called only on a regex STRUCTURAL in that module."""
        for name in MODULES:
            with self.subTest(module=name):
                self.assertEqual(offences(read(name), name), [], f"{name}: call these through md_lines.forbids / needs")

    def test_structural_list_is_closed_and_explained(self):
        """O-1, P-4(a): every STRUCTURAL entry is called in ITS module and carries a one-line reason; a stale entry would
        let a word regex of the same name in later, and an entry of another module would excuse a call here."""
        used = {f"{name}:{rx}" for name in MODULES for _, rx, _ in regex_calls(read(name))}
        for key, why in STRUCTURAL.items():
            with self.subTest(regex=key):
                self.assertIn(key, used)
                self.assertTrue(why.strip() and "\n" not in why)

    def test_the_check_catches_each_direct_form(self):
        """The checker itself: a word regex called directly, a regex bound in a loop, the `re` functions and an unknown
        regex attribute are offences; the helpers, a STRUCTURAL regex and `str.split` are not."""
        bad = ("import re\nSHALL_RE = re.compile('shall')\nSHALL_RE.search(t)\n", "for f in FORMS:\n    f.match(t)\n",
               "import re\nre.search('x', t)\n", "import re\nre.sub('x', '', t)\n", "P.SHALL_RE.findall(t)\n", "T.OTHER_RE.split(t)\n")
        for src in bad:
            with self.subTest(src=src):
                self.assertTrue(offences(src, "req_parse.py"))
        good = "M.forbids(SHALL_RE, t)\nM.needs(SYS_RE, t)\nT.ID_RE.findall(t)\nt.split()\n'a b'.split(' ')\ndata.split(b'\\n')\n"
        self.assertEqual(offences(good, "req_parse.py"), [])

    def test_p4a_an_entry_excuses_its_own_module_only(self):
        """P-4(a): `GONE_RE.match` is structural in req_parse.py; the same call in req_lint.py or valid_check.py is an offence."""
        src = "GONE_RE.match(text)\n"
        self.assertEqual(offences(src, "req_parse.py"), [])
        for other in ("req_lint.py", "valid_check.py"):
            with self.subTest(module=other):
                self.assertEqual(offences(src, other), [(1, "GONE_RE.match")])

    def test_p4b_a_regex_method_taken_as_a_value_is_an_offence(self):
        """P-4(b): `f = SHALL_RE.search` and `map(SHALL_RE.match, xs)` reach a regex without a call; a structural receiver is no
        excuse. Neighbours: the same names called on the spot, and an attribute that is no regex method."""
        for src in ("f = SHALL_RE.search\nf(t)\n", "list(map(SHALL_RE.match, xs))\n", "f = T.ID_RE.findall\n"):
            with self.subTest(src=src):
                self.assertTrue([o for o in offences(src, "req_parse.py") if "taken as a value" in o[1]])
        for src in ("T.ID_RE.findall(t)\nM.forbids(SHALL_RE, t)\n", "n = SHALL_RE.pattern\nf = t.strip\n"):
            with self.subTest(src=src):
                self.assertEqual(offences(src, "req_parse.py"), [])

    def test_p4c_split_is_a_strings_only_with_no_argument_or_a_literal(self):
        """P-4(c): `rx = SHALL_RE; rx.split(t)` and `t.split(sep)` need a STRUCTURAL receiver and fail; `t.split()`,
        `t.split(' ')`, `data.split(b'\\n')`, `t.split(maxsplit=1)` and a STRUCTURAL regex's split are not offences."""
        for src in ("rx = SHALL_RE\nrx.split(t)\n", "t.split(sep)\n", "SHALL_RE.split(' ')\n", "t.split(f' {x}')\n"):
            with self.subTest(src=src):
                self.assertTrue(offences(src, "req_parse.py"))
        for src in ("t.split()\n", "t.split(' ')\n", "data.split(b'\\n')\n", "t.split(maxsplit=1)\n", "SEP_RE.split(t)\n"):
            with self.subTest(src=src):
                self.assertEqual(offences(src, "req_parse.py"), [])


if __name__ == "__main__":
    unittest.main()
