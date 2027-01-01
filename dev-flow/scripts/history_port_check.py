"""history_port_check.py: batch git history HOME/DENY leak scan (R-15) and Python Windows portability probe (F-6).

Standard library only (no CLI). Word rules go through md_lines.forbids / md_lines.needs (O-1).
"""
import ast
import os
import posixpath
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostile as H  # noqa: E402
import kept_io  # noqa: E402
import md_lines as M  # noqa: E402
import scan_rules  # noqa: E402

PORT_ATTEMPT_RE = re.compile(r"^portability\s*:", re.I)
PORT_RULING_RE = re.compile(r"^Portability:\s*`([^`]+)`\s*\u2014\s*(.+)\.$")
WIN_BAD_CHARS = frozenset('<>:"|?*')
POSIX_MODS = frozenset(("fcntl", "pwd", "grp", "termios"))
POSIX_OS_ATTRS = frozenset(("geteuid", "getegid", "getuid", "getgid", "mkfifo"))


def _reason_ok(text):
    return all(M.placeholder(r) is None and H.alpha_words(r) >= 3 for r in M.readings(text))


def history_gaps(top, base, patterns, current_findings, waivers, git_bytes_fn):
    """R-15: scan added patch lines across base..HEAD (or HEAD when base is empty tree) for deleted/overwritten HOME/DENY leaks."""
    obj_type = git_bytes_fn(top, ["cat-file", "-t", base]).strip()
    rev_spec = "HEAD" if obj_type == b"tree" else f"{base}..HEAD"
    patch = git_bytes_fn(top, ["log", "--no-show-signature", "-p", "--no-renames", "--no-ext-diff", "--no-color", rev_spec])
    current = {(f[0], f[2]) for f in current_findings}
    home_waived = {w["path"] for w in waivers if w["rule"] == "HOME"}
    commit, path, seen, out = "", "", set(), []
    for raw in patch.split(b"\n"):
        if raw.startswith(b"commit "):
            parts = raw.split(b" ", 2)
            if len(parts) >= 2 and len(parts[1]) >= 12:
                commit = parts[1].decode("ascii", "replace")[:12]
        elif raw.startswith(b"+++ "):
            name = raw[4:].decode("utf-8", "surrogateescape").rstrip("\r")
            path = "" if name == "/dev/null" else (name[2:] if name.startswith("b/") else name)
        elif path and raw.startswith(b"+") and not raw.startswith(b"+++ ") and not scan_rules.is_binary(path):
            text = raw[1:].decode("utf-8", "replace")
            if scan_rules.home_spans(text) and (path, "HOME") not in current and path not in home_waived and (path, "HOME") not in seen:
                seen.add((path, "HOME"))
                out.append((path, 0, "HOME", f"account home path in batch git history (commit {commit})"))
            if patterns and (path, "DENY") not in current and (path, "DENY") not in seen:
                hits = scan_rules.deny_hits(text, patterns)
                if hits:
                    seen.add((path, "DENY"))
                    out.append((path, 0, "DENY", f"deny-list line {hits[0]} in batch git history (commit {commit})"))
    return out


def _portability_waivers(top, inc):
    lines, finds, fault = kept_io.rulings(top, inc)
    if fault:
        return set(), []
    bad, ruled, gaps = {n for n, _ in finds}, set(), []
    record = posixpath.join(inc, "03-rulings.md")
    for ln in lines:
        if ln.kind not in ("text", "field", "cont", "quote", "bad") or not M.forbids(PORT_ATTEMPT_RE, M.content(ln.text)):
            continue
        m = PORT_RULING_RE.match(ln.text) if ln.kind == "text" and ln.n not in bad else None
        if m and _reason_ok(m.group(2)):
            ruled.add(m.group(1).strip().replace("\\", "/"))
        else:
            gaps.append(f"{record}:{ln.n}: Portability ruling is not in the form 'Portability: `<path>` \u2014 <reason>.'")
    return ruled, gaps


def _is_guarded_try(node):
    if not isinstance(node, ast.Try):
        return False
    for h in node.handlers:
        if h.type is None:
            return True
        txt = ast.unparse(h.type)
        if any(k in txt for k in ("ImportError", "ModuleNotFoundError", "AttributeError", "OSError", "NotImplementedError")):
            return True
    return False


def _is_platform_if(node):
    return isinstance(node, ast.If) and any(k in ast.unparse(node.test) for k in ("sys.platform", "os.name", "hasattr"))


def _walk_portable(node, path, guarded, out):
    if _is_guarded_try(node):
        for child in node.body:
            _walk_portable(child, path, True, out)
        for child in node.handlers + node.orelse + node.finalbody:
            _walk_portable(child, path, guarded, out)
        return
    if _is_platform_if(node):
        for child in node.body + node.orelse:
            _walk_portable(child, path, True, out)
        return
    if not guarded:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in POSIX_MODS:
                    out.append(f"{path}:{node.lineno}: unguarded POSIX-only import '{alias.name}' (F-6)")
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in POSIX_MODS:
            out.append(f"{path}:{node.lineno}: unguarded POSIX-only import '{node.module}' (F-6)")
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "os" and node.attr in POSIX_OS_ATTRS:
            out.append(f"{path}:{node.lineno}: unguarded POSIX-only call 'os.{node.attr}' (F-6)")
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "join"
            and ast.unparse(node.func.value) == "os.sep" and node.args and isinstance(node.args[0], (ast.List, ast.Tuple))
            and node.args[0].elts and isinstance(node.args[0].elts[0], ast.Constant) and node.args[0].elts[0].value == ""):
        out.append(f"{path}:{node.lineno}: os.sep.join(['', ...]) is not portable to Windows drive paths (F-6)")
    for child in ast.iter_child_nodes(node):
        _walk_portable(child, path, guarded, out)


def _changed_non_test_py(top, base, batch_rel, git_bytes_fn):
    diff = git_bytes_fn(top, ["diff", "-z", "--name-status", "--no-renames", "--no-relative", base, "--"]).split(b"\0")
    found = {kept_io.decode(n): c[:1] for c, n in zip(diff[0::2], diff[1::2]) if n and not c.startswith(b"D")}
    for n in git_bytes_fn(top, ["ls-files", "-z", "--others", "--exclude-standard", "--full-name"]).split(b"\0"):
        if n:
            found[kept_io.decode(n)] = b"?"
    prefix = batch_rel.rstrip("/") + "/" if batch_rel else ""
    out = []
    for p in sorted(found):
        base_name = posixpath.basename(p).lower()
        if not p.endswith(".py") or (prefix and p.startswith(prefix)) or p.startswith("tests/") or "/tests/" in p:
            continue
        if base_name.startswith("test_") or base_name.endswith("_test.py"):
            continue
        out.append(p)
    return out


def portability_gaps(top, base, inc, git_bytes_fn):
    """F-6: check changed non-test Python files outside the batch folder for unguarded POSIX-only APIs and Windows-illegal names."""
    batch_rel = posixpath.dirname(inc)
    waived, gaps = _portability_waivers(top, inc)
    for path in _changed_non_test_py(top, base, batch_rel, git_bytes_fn):
        if path in waived:
            continue
        if any(c in WIN_BAD_CHARS for part in path.split("/") for c in part):
            gaps.append(f"{path}: filename holds a Windows-illegal character (F-6)")
            continue
        data, fault = kept_io.read_file(top, path, None)
        if fault:
            continue
        try:
            tree = ast.parse(data.decode("utf-8"))
        except (UnicodeDecodeError, SyntaxError):
            continue
        _walk_portable(tree, path, False, gaps)
    return gaps
