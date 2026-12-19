"""kept_rules.py: the rules of the guards, tests and hand-back checks that need no git and no file system (no CLI). Standard library only.

Holds the guards-file form, the parse of a Python source into import keys, strings and test names, the module names a file answers
to, the importer closure, the shadowing of test names, and the Removed and Removed-guard lines of a rulings record.
guards_check.py and tests_check.py read git and files (through kept_io.py) and call these.
"""
import ast
import json
import os
import re
import sys
import warnings

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostile  # noqa: E402
import md_lines as M  # noqa: E402
import suite_check  # noqa: E402

GUARD_KEYS = {"name", "argv", "form", "stream"}
NAME_RE = re.compile(r"[a-z0-9-]{1,40}")
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
SLASH_RE = re.compile(r"[/\\]")
WHOLE = 'must be a JSON object with exactly the key "guards", a list'
ARGV_FAULT = '"argv" must be a list of one or more non-empty strings with no control character'
FORMS = {
    "test": (re.compile(r"^Removed: `([^`]+)` \u2014 (.+)\.$"), re.compile(r"^removed\s*:", re.I)),
    "guard": (re.compile(r"^Removed guard: `([^`]+)` \u2014 (.+)\.$"), re.compile(r"^removed\s+guard\s*:", re.I)),
}
LINE_KINDS = ("text", "field", "cont", "quote", "bad")


def guard_fault(i, g, seen):
    """-> the first reason guard number i (from 1) of the file is out of form, or the empty string."""
    at = f"guard {i}: "
    if not isinstance(g, dict) or set(g) != GUARD_KEYS:
        return at + 'must be an object with exactly the keys "name", "argv", "form" and "stream"'
    name, argv, form, stream = g["name"], g["argv"], g["form"], g["stream"]
    if not isinstance(name, str) or not NAME_RE.fullmatch(name):
        return at + '"name" must match [a-z0-9-]{1,40}'
    if name in seen:
        return at + f"the name {name} is used by an earlier guard"
    if not isinstance(argv, list) or not argv or not all(isinstance(x, str) and x and not CONTROL_RE.search(x) for x in argv):
        return at + ARGV_FAULT
    if not isinstance(form, str) or form not in suite_check.FORMS:
        return at + '"form" must be one of the strings "unittest", "pytest", "line"'
    if not isinstance(stream, str) or (form, stream) not in suite_check.PAIRS:
        return at + '"stream" must be "stdout" or "stderr" ("stdout" for the pytest form)'
    return ""


def parse_guards(data):
    """-> (guards, reason): the guards of a guards file in file order, or ([], the first reason from `is not UTF-8 JSON` on)."""
    try:
        doc = json.loads(data.decode("utf-8"), object_pairs_hook=suite_check.no_twice)
    except suite_check.TwiceError as e:
        return [], f'writes the key "{e}" twice'
    except RecursionError:
        return [], "is nested too deep to be read"
    except ValueError:
        return [], "is not UTF-8 JSON"
    if not isinstance(doc, dict) or set(doc) != {"guards"} or not isinstance(doc["guards"], list):
        return [], WHOLE
    seen = set()
    for i, g in enumerate(doc["guards"], 1):
        reason = guard_fault(i, g, seen)
        if reason:
            return [], reason
        seen.add(g["name"])
    return list(doc["guards"]), ""


def import_keys(node, base):
    """-> the import keys of one Import or ImportFrom node of a file whose folder is the dotted name base."""
    keys = set()
    if isinstance(node, ast.Import):
        mods = [a.name for a in node.names]
    else:
        up = base.split(".") if base else []
        up = up[:max(len(up) - (node.level - 1), 0)] if node.level else []
        mod = ".".join(up + ([node.module] if node.module else []))
        mods = [mod] + [f"{mod}.{a.name}" if mod else a.name for a in node.names if a.name != "*"]
    for m in mods:
        parts = m.split(".") if m else []
        keys.update(".".join(parts[:k]) for k in range(1, len(parts) + 1))
    return keys


def parse_source(data, path):
    """-> (imports, strings, tree, fault): import keys, last parts of the string constants, the tree, `does not parse` or
    `nests too deep to be parsed` (then empty sets and no tree)."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(data, filename=path)
    except (SyntaxError, ValueError):
        return set(), set(), None, "does not parse"
    except (RecursionError, MemoryError):
        return set(), set(), None, "nests too deep to be parsed"
    base = ".".join(path.split("/")[:-1])
    imports, strings = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            imports |= import_keys(node, base)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            strings.add(SLASH_RE.split(node.value)[-1])
    return imports, strings, tree, ""


def module_names(path):
    """-> the dotted names under which an import can name the Python file at path."""
    parts = path[:-3].split("/") if path.endswith(".py") else path.split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return {".".join(parts[k:]) for k in range(len(parts))}


def importers(changed, facts, tests):
    """-> the sorted test files of facts reached from the changed modules by imports and by strings, to a fixed point."""
    reached, names, bases = set(changed), set(), set()
    pending = list(reached)
    while pending:
        for p in pending:
            names |= module_names(p)
            bases.add(p.split("/")[-1])
        bases.discard("__init__.py")
        pending = [p for p, (imports, strings, _, _) in facts.items()
                   if p not in reached and (imports & names or strings & (names | bases))]
        reached.update(pending)
    folder = tests.rstrip("/") + "/"
    return sorted(p for p in reached if p in facts and p.startswith(folder) and p.split("/")[-1].startswith("test"))


def target_names(target):
    """-> the names an assignment, loop or with target binds, through tuples, lists and starred parts."""
    found, todo = [], [target]
    while todo:
        t = todo.pop()
        if isinstance(t, ast.Name):
            found.append(t.id)
        elif isinstance(t, (ast.Tuple, ast.List)):
            todo.extend(t.elts)
        elif isinstance(t, ast.Starred):
            todo.append(t.value)
    return found


def bound_names(stmt):
    """-> the names one statement of a body binds or unbinds by itself (nothing nested is entered)."""
    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return [stmt.name]
    if isinstance(stmt, (ast.Import, ast.ImportFrom)):
        return [a.asname or a.name.split(".")[0] for a in stmt.names if a.name != "*"]
    if isinstance(stmt, ast.Assign):
        targets = stmt.targets
    elif isinstance(stmt, (ast.AnnAssign, ast.AugAssign, ast.For, ast.AsyncFor)):
        targets = [stmt.target]
    elif isinstance(stmt, (ast.With, ast.AsyncWith)):
        targets = [i.optional_vars for i in stmt.items if i.optional_vars is not None]
    elif isinstance(stmt, ast.Delete):
        targets = stmt.targets
    else:
        return []
    return [n for t in targets for n in target_names(t)]


def is_test(stmt):
    return isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and stmt.name.startswith("test")


def body_names(body, prefix):
    """-> (test names of one body, qualified names bound more than once with a test binding among them and their counts)."""
    count, tested = {}, set()
    for s in body:
        for n in bound_names(s):
            count[n] = count.get(n, 0) + 1
        if is_test(s):
            tested.add(s.name)
        if isinstance(s, ast.ClassDef) and any(is_test(x) for x in s.body):
            tested.add(s.name)
    names = {prefix + s.name for s in body if is_test(s)}
    return names, {prefix + n: c for n, c in count.items() if c > 1 and n in tested}


def test_names(tree, path):
    """-> (names, shadowed): `<path>::<name>` and `<path>::<Class>.<name>` of the tests of a file, and the qualified names
    bound more than once in one body where one binding is a test."""
    names, shadowed = body_names(tree.body, f"{path}::")
    for s in tree.body:
        if isinstance(s, ast.ClassDef):
            more, again = body_names(s.body, f"{path}::{s.name}.")
            names |= more
            shadowed.update(again)
    return names, shadowed


def reason_ok(reason):
    """-> True when the reason of a Removed line holds three words and no placeholder in both markup readings."""
    return all(M.placeholder(r) is None and hostile.alpha_words(r) >= 3 for r in M.readings(reason))


def removed_lines(lines, finds, kind):
    """-> (ruled, bad): the name of each Removed line (kind `test`) or Removed-guard line (kind `guard`) in form with its line
    number, and the line numbers of the attempts of that kind not in form."""
    form, attempt = FORMS[kind]
    refused, ruled, bad = {n for n, _ in finds}, {}, []
    for ln in lines:
        if ln.kind not in LINE_KINDS or not M.forbids(attempt, M.content(ln.text)):
            continue
        m = form.match(ln.text) if ln.kind == "text" and ln.n not in refused else None
        if m and reason_ok(m.group(2)):
            ruled.setdefault(m.group(1), ln.n)
        else:
            bad.append(ln.n)
    return ruled, bad
