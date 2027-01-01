"""red_base_check.py: mechanical RED-on-base verification for modified pre-existing functions (E4-1, E4-5, F11) and E3-1 gate.

  red_base_check.py --batch <batch> --inc <inc> --src <src> --tests <tests> [--timeout <seconds>]

When an increment modifies pre-existing Python or Rust functions under <src> since the increment base (and they are not waived by
`New behaviour: `<path>::<fn>` — <reason>.` in 03-rulings.md), this check extracts the increment base tree into a temp directory
via `git archive --format=tar`, overlays the current <tests> folder (and inline Rust #[cfg(test)] blocks), and runs the increment's
suite.json command against the base code: Cargo must compile (`cargo test --no-run`) and fail RED at runtime; Python must fail RED
with a behavioural assertion failure (not only ImportError/SyntaxError). Emits `COUNTS {}` and `red_base_check: ... · PASS|FAIL`.
"""
import ast
import io
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chain_checks  # noqa: E402
import hostile as H  # noqa: E402
import kept_io  # noqa: E402
import md_lines as M  # noqa: E402
import rust_rules  # noqa: E402
import scan_check  # noqa: E402
import scan_rules  # noqa: E402
import suite_check  # noqa: E402
from stage_trace import Gap  # noqa: E402

USAGE = "usage: red_base_check.py --batch <batch> --inc <inc> --src <src> --tests <tests> [--timeout <seconds, 1 to 86400>]"
PREFIX = "RED  "
NEW_BEH_ATTEMPT_RE = re.compile(r"^new\s+behaviou?r\s*:", re.I)
NEW_BEH_RE = re.compile(r"^New behaviou?r:\s*`([^`]+)`\s*\u2014\s*(.+)\.$")
PY_IMPORT_ONLY_RE = re.compile(r"\b(?:ImportError|ModuleNotFoundError|SyntaxError)\b")
PY_ASSERT_RE = re.compile(r"\b(?:AssertionError|FAILED\s*\(failures=[1-9]|failed\b)")


def _reason_ok(text):
    return all(M.placeholder(r) is None and H.alpha_words(r) >= 3 for r in M.readings(text))


def _py_fn_bodies(data):
    try:
        tree = ast.parse(data.decode("utf-8"))
    except (UnicodeDecodeError, SyntaxError):
        return {}
    out = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[node.name] = ast.dump(node, include_attributes=False)
        elif isinstance(node, ast.ClassDef):
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out[f"{node.name}.{child.name}"] = ast.dump(child, include_attributes=False)
    return out


def _rs_fn_bodies(data):
    text, fault = rust_rules.decode_rust(data)
    code, _, _, sfault = ("", [], [], fault) if fault else rust_rules.scan_rust(text)
    if sfault:
        return {}
    masked = list(code)
    for a, b in rust_rules.cfg_test_spans(code):
        for k in range(a, b):
            if masked[k] != "\n":
                masked[k] = " "
    prod, out = "".join(masked), {}
    for m in rust_rules.FN_HEAD_RE.finditer(prod):
        brace, semi = prod.find("{", m.end()), prod.find(";", m.end())
        if brace != -1 and (semi == -1 or brace < semi) and (end := rust_rules.matching_brace(prod, brace)) != -1:
            out[m.group(1)] = out.get(m.group(1), "") + "\n" + " ".join(prod[m.start():end + 1].split())
    return out


def _modified_existing_fns(top, base, src_rel):
    spec = f":(top,literal){src_rel}"
    diff = scan_check.git_bytes(top, ["diff", "-z", "--name-status", "--no-renames", "--no-relative", base, "--", spec]).split(b"\0")
    mod_files = sorted(kept_io.decode(n) for c, n in zip(diff[0::2], diff[1::2]) if n and c[:1] == b"M" and kept_io.decode(n).endswith((".py", ".rs")))
    modified, mod_rs = [], []
    for path in mod_files:
        b_data, bf = kept_io.read_file(top, path, base)
        w_data, wf = kept_io.read_file(top, path, None)
        if bf or wf:
            continue
        fn_map = _rs_fn_bodies if path.endswith(".rs") else _py_fn_bodies
        base_fns, work_fns = fn_map(b_data), fn_map(w_data)
        if path.endswith(".rs"):
            mod_rs.append((path, b_data, w_data))
        for name in sorted(set(base_fns) & set(work_fns)):
            if base_fns[name] != work_fns[name]:
                modified.append(f"{path}::{name}")
    return modified, mod_rs


def _new_behaviour_waivers(top, inc):
    lines, finds, fault = kept_io.rulings(top, inc)
    if fault:
        return set(), []
    bad, waived, gaps = {n for n, _ in finds}, set(), []
    record = posixpath.join(inc, "03-rulings.md")
    for ln in lines:
        if ln.kind not in ("text", "field", "cont", "quote", "bad") or not M.forbids(NEW_BEH_ATTEMPT_RE, M.content(ln.text)):
            continue
        m = NEW_BEH_RE.match(ln.text) if ln.kind == "text" and ln.n not in bad else None
        if m and _reason_ok(m.group(2)):
            waived.add(m.group(1).strip().replace("\\", "/"))
        else:
            gaps.append(f"{PREFIX}{record}:{ln.n}: New behaviour ruling is not in the form 'New behaviour: `<path>::<fn>` \u2014 <reason>.'")
    return waived, gaps


def _splice_rust_cfg_tests(base_bytes, work_bytes):
    """Keep base production Rust code while replacing its #[cfg(test)] spans with work tree's #[cfg(test)] blocks."""
    work_tests = rust_rules.cfg_test_text(work_bytes)
    if not work_tests:
        return base_bytes
    b_text, bf = rust_rules.decode_rust(base_bytes)
    b_code, _, _, sf = ("", [], [], bf) if bf else rust_rules.scan_rust(b_text)
    if sf:
        return base_bytes
    out, pos = [], 0
    for a, b in sorted(rust_rules.cfg_test_spans(b_code)):
        out.append(b_text[pos:a])
        pos = b
    out.append(b_text[pos:])
    return ("".join(out).rstrip() + "\n\n" + work_tests + "\n").encode("utf-8")


def _extract_and_overlay(top, base, tests_rel, mod_rs, tmp):
    raw = scan_check.git_bytes(top, ["archive", "--format=tar", base])
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tf:
        for member in tf.getmembers():
            norm = posixpath.normpath(member.name)
            if norm.startswith("/") or norm.startswith("..") or member.issym() or member.islnk():
                continue
            tf.extract(member, path=tmp)
    src_tests, dst_tests = os.path.join(top, tests_rel), os.path.join(tmp, tests_rel)
    if os.path.isdir(src_tests):
        if os.path.isdir(dst_tests):
            shutil.rmtree(dst_tests)
        shutil.copytree(src_tests, dst_tests, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".git", "target"))
    for path, b_data, w_data in mod_rs:
        spliced = _splice_rust_cfg_tests(b_data, w_data)
        target = os.path.join(tmp, path)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as f:
            f.write(spliced)
    lock = os.path.join(top, "Cargo.lock")
    if os.path.isfile(lock):
        shutil.copy2(lock, os.path.join(tmp, "Cargo.lock"))


def _run_cmd(argv, cwd, timeout, env):
    try:
        r = subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, "", f"timed out after {timeout}s"
    except OSError as e:
        return None, "", f"cannot start command: {e.strerror}"
    return r.returncode, (r.stdout or "") + "\n" + (r.stderr or ""), ""


def judge(top, base, rel, inc_name, rels, timeout):
    """-> (modified_count, gap lines)."""
    src_rel, tests_rel = rels
    inc = posixpath.normpath(posixpath.join(rel, inc_name)) if rel else inc_name
    gaps = [f"{PREFIX}{g}" for g in chain_checks.e3_required_gaps(rel or ".", inc_name)]
    modified, mod_rs = _modified_existing_fns(top, base, src_rel)
    waived, wgaps = _new_behaviour_waivers(top, inc)
    gaps += wgaps
    unwaived = [m for m in modified if m not in waived and m.split("::", 1)[0] not in waived]
    if not unwaived:
        return 0, gaps
    sdata, sfault = kept_io.read_file(top, posixpath.join(inc, "suite.json"), None)
    suite, smsg = (None, sfault) if sfault else suite_check.load_suite(sdata)
    if smsg or not suite:
        return len(unwaived), gaps + [f"{PREFIX}{inc}/suite.json: {smsg or 'unreadable'}"]
    argv, form = suite[0], suite[1]
    env = dict(os.environ)
    if form == "cargo" and "CARGO_TARGET_DIR" not in env:
        env["CARGO_TARGET_DIR"] = os.path.join(top, "target", "devflow-red-base")
    with tempfile.TemporaryDirectory(prefix="df-red-base-") as tmp:
        _extract_and_overlay(top, base, tests_rel, mod_rs, tmp)
        if form == "cargo":
            ccode, _, cerr = _run_cmd(["cargo", "test", "--no-run"], tmp, timeout, env)
            if cerr or ccode != 0:
                return len(unwaived), gaps + [f"{PREFIX}{inc}: tests fail to compile against increment base ({cerr or 'compile error'} — not a RED behavioural test)"]
        code, out, err = _run_cmd(argv, tmp, timeout, env)
    if err:
        return len(unwaived), gaps + [f"{PREFIX}{inc}: base suite run failed to execute: {err}"]
    if code == 0:
        sample = ", ".join(unwaived[:4])
        gaps.append(f"{PREFIX}{inc}: tests pass GREEN on increment base despite modified pre-existing function(s) ({sample}): add a RED-on-base test or New behaviour: ruling")
    elif form in ("pytest", "unittest") and PY_IMPORT_ONLY_RE.search(out) and not PY_ASSERT_RE.search(out):
        gaps.append(f"{PREFIX}{inc}: base run failed only with ImportError/SyntaxError, not a behavioural assertion failure (F11)")
    return len(unwaived), gaps


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    opts = kept_io.options(sys.argv[1:] if argv is None else argv, ["--batch", "--inc", "--src", "--tests"], True)
    if opts is None:
        print(USAGE, file=sys.stderr)
        return 2
    n_mod = 0
    try:
        top, base, rel, rels = kept_io.place(opts["--batch"], opts["--inc"], [opts["--src"], opts["--tests"]])
        n_mod, lines = judge(top, base, rel, opts["--inc"], rels, int(opts["--timeout"]))
    except Gap as e:
        lines = [f"{PREFIX}base: {e}"]
    for line in lines:
        print(scan_rules.mask(line, []))
    print("COUNTS {}")
    print(f"red_base_check: {n_mod} modified pre-existing function(s), {len(lines)} gap(s) · {'FAIL' if lines else 'PASS'}")
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main())
