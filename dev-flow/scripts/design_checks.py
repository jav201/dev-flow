"""design_checks.py: pre-code (E2-1/E2-2), example data (E1-10), interfaces/owners (E2-4/E2-6), extract rulings (E2-3/END-2), and UI prototype (E0-2).

Standard library only (no CLI). Word rules go through md_lines.forbids / md_lines.needs (O-1).
"""
import json
import os
import posixpath
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hostile as H  # noqa: E402
import md_lines as M  # noqa: E402

CODE_EXTS = (".py", ".rs", ".js", ".ts", ".tsx", ".jsx", ".go", ".c", ".cc", ".cpp", ".h", ".hpp")
MANIFESTS = frozenset(("Cargo.toml", "pyproject.toml", "package.json", "go.mod"))
EXAMPLE_REF_RE = re.compile(r"(?:^|[\s`(|])(?:data|script):\s*([^\s`|),;]+)")
EXTRACT_ATTEMPT_RE = re.compile(r"^extract\s*:", re.I)
EXTRACT_RE = re.compile(r"^Extract:\s*`?([^`\u2014\n]+?)`?\s*\u2014\s*(.+)\.$")
UI_ATTEMPT_RE = re.compile(r"^ui\s+prototype\s*:", re.I)
UI_FILE_RE = re.compile(r"^UI prototype:\s*`([^`]+)`\s*\u2014\s*(.+)\.$")
UI_WAIVE_RE = re.compile(r"^UI prototype:\s*waived\s*\u2014\s*(.+)\.$", re.I)
UI_SCOPE_RE = re.compile(r"\b(?:html\s+page|web\s+ui|tui|dashboard|screen\s+layout|modal\s+dialog|css\s+stylesheet)\b", re.I)


def _reason_ok(text):
    return all(M.placeholder(r) is None and H.alpha_words(r) >= 3 for r in M.readings(text))


def _is_code_or_manifest(path):
    base = posixpath.basename(path.replace("\\", "/"))
    return base in MANIFESTS or base.lower().endswith(CODE_EXTS)


def _git_out(*args):
    try:
        r = subprocess.run(["git", "-c", "core.quotepath=off", *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def plan_row(batch, inc):
    """-> (row dict {'scope', 'shared'} or None, plan lines) from <batch>/00-increments.md."""
    plan = os.path.join(batch, "00-increments.md")
    if not os.path.isfile(plan) or H.record_fault(plan):
        return None, []
    try:
        lines, _ = M.load(plan)
    except (OSError, UnicodeDecodeError):
        return None, []
    tables = M.tables(lines)
    if not tables:
        return None, lines
    for ln in (x for x in tables[0][1:] if x.role == "data" and x.kind == "row"):
        cs = M.cells(ln.text)
        if len(cs) >= 5 and M.readings(cs[0])[0].strip() == inc:
            return {"scope": cs[2], "shared": M.readings(cs[4])[0].strip()}, lines
    return None, lines


def stub_gaps(batch, inc):
    """E2-1/E2-2: no code/manifest stubs in <batch>/<inc>/, and before E4 no code edits outside <batch>/ after E1."""
    gaps, inc_dir = [], os.path.join(batch, inc)
    if os.path.isdir(inc_dir):
        for dp, dirs, files in os.walk(inc_dir):
            rel_sub = os.path.relpath(dp, inc_dir).replace("\\", "/")
            if rel_sub == ".":
                dirs[:] = [d for d in dirs if d not in ("examples", "data", ".git")]
            for f in sorted(files):
                if _is_code_or_manifest(f):
                    rel = os.path.relpath(os.path.join(dp, f), ".").replace("\\", "/")
                    gaps.append(f"{rel}: code or manifest stub inside increment design folder (E2-1/E2-2)")
    if os.path.isfile(os.path.join(batch, "stages", f"E4-{inc}.json")):
        return gaps
    top = _git_out("rev-parse", "--show-toplevel")
    if not top:
        return gaps
    top = os.path.realpath(top.strip())
    batch_rel = os.path.relpath(os.path.realpath(batch), top).replace("\\", "/").strip("/")
    status = _git_out("-C", top, "status", "--porcelain", "-z")
    if status:
        for entry in status.split("\0"):
            if len(entry) < 4:
                continue
            p = entry[3:].replace("\\", "/")
            if not (p == batch_rel or p.startswith(batch_rel + "/")) and _is_code_or_manifest(p):
                gaps.append(f"{p}: uncommitted source/manifest change at pre-code stage E2 (E2-1/E2-2)")
    e1_rel = posixpath.join(batch_rel, "stages", f"E1-{inc}.json")
    e1_sha = (_git_out("-C", top, "log", "-n", "1", "--format=%H", "--", e1_rel) or "").strip()
    if e1_sha:
        diff = _git_out("-C", top, "diff", "--name-only", f"{e1_sha}..HEAD") or ""
        for p in sorted({x.replace("\\", "/") for x in diff.splitlines() if x.strip()}):
            if not (p == batch_rel or p.startswith(batch_rel + "/")) and _is_code_or_manifest(p):
                gaps.append(f"{p}: source/manifest modified after E1 before E4 (E2-1/E2-2)")
    return gaps


def example_data_gaps(batch, inc, graph_path):
    """E1-10: every data:/script: example reference in graph.md resolves to an existing non-empty regular file."""
    if not os.path.isfile(graph_path) or H.record_fault(graph_path):
        return []
    try:
        with open(graph_path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return []
    gaps, seen = [], set()
    for m in EXAMPLE_REF_RE.finditer(text):
        ref = m.group(1).strip().strip("`'\"").rstrip(".,;:")
        if not ref or ref in seen:
            continue
        seen.add(ref)
        norm = ref.replace("\\", "/")
        if norm.startswith("/") or ".." in norm.split("/"):
            gaps.append(f"{graph_path}: example reference '{ref}' must be a relative path without '..' (E1-10)")
            continue
        cand = next((c for c in (os.path.join(batch, inc, norm), norm) if os.path.exists(c)), None)
        if cand is None:
            gaps.append(f"{graph_path}: example reference '{ref}' does not exist (E1-10)")
        elif (fault := H.record_fault(cand)) or os.path.getsize(cand) == 0:
            gaps.append(f"{graph_path}: example reference '{ref}' {fault or 'is empty'} (E1-10)")
    return gaps


def interface_owner_gaps(batch, inc, parse, row):
    """E2-4 (interfaces.md when Shared interfaces != none) and E2-6 (unique (module, name) owners)."""
    gaps = []
    if row and row["shared"].lower() not in ("", "none"):
        iface = os.path.join(batch, inc, "interfaces.md")
        shown = f"{batch}/{inc}/interfaces.md"
        if not os.path.isfile(iface):
            gaps.append(f"{shown}: is missing, required when Shared interfaces is '{row['shared']}' (E2-4)")
        elif fault := H.record_fault(iface):
            gaps.append(f"{shown}: {fault} (E2-4)")
        else:
            try:
                with open(iface, encoding="utf-8", errors="replace") as f:
                    if H.alpha_words(f.read()) < 3:
                        gaps.append(f"{shown}: holds fewer than 3 alphabetic words (E2-4)")
            except OSError:
                gaps.append(f"{shown}: cannot be read (E2-4)")
    if parse and isinstance(parse.get("nodes"), list):
        seen = set()
        for node in parse["nodes"]:
            mod, name = node.get("module"), node.get("name")
            if isinstance(mod, str) and mod.strip() and isinstance(name, str):
                key = (mod.strip(), name)
                if key in seen:
                    gaps.append(f"{batch}/{inc}/graph.md: duplicate node owner {key[0]}::{key[1]} (E2-6)")
                seen.add(key)
    return gaps


def _ruling_extract_keys(paths):
    keys = set()
    for p in paths:
        if not os.path.isfile(p) or H.record_fault(p):
            continue
        try:
            lines, finds = M.load(p)
        except (OSError, UnicodeDecodeError):
            continue
        bad = {n for n, _ in finds}
        for ln in lines:
            if ln.kind == "text" and ln.n not in bad and M.forbids(EXTRACT_ATTEMPT_RE, M.content(ln.text)):
                if (m := EXTRACT_RE.match(ln.text)) and _reason_ok(m.group(2)):
                    keys.add(m.group(1).strip().lower())
    return keys


def _finding_tokens(item):
    if isinstance(item, str):
        tok = item.strip()
        return ([tok.lower(), tok.split()[0].lower()] if tok else [])
    if isinstance(item, dict):
        return [str(item[k]).strip().lower() for k in ("id", "node", "name", "symbol", "kind", "code") if isinstance(item.get(k), str) and item[k].strip()]
    return []


def _is_blocking_finding(item):
    if isinstance(item, str):
        return bool(item.strip()) and not item.strip().lower().startswith("info_")
    if isinstance(item, dict):
        kind = str(item.get("kind") or item.get("code") or item.get("type") or "").strip().lower()
        if kind:
            return not kind.startswith("info_")
        sev = str(item.get("severity") or "").strip().lower()
        return bool(sev) and sev not in ("info", "note")
    return False


def extract_ruling_gaps(extract_path, batch, inc=None, names=()):
    """E2-3/END-2: every non-info_ finding in extract.json must be ruled in RULING.md or 03-rulings.md."""
    if not os.path.isfile(extract_path):
        return []
    try:
        with open(extract_path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    blocking = [x for x in data.get("findings", []) if _is_blocking_finding(x)]
    if not blocking:
        return []
    ruling_md, rtext = os.path.join(os.path.dirname(extract_path), "RULING.md"), ""
    if os.path.isfile(ruling_md) and not H.record_fault(ruling_md):
        try:
            with open(ruling_md, encoding="utf-8", errors="replace") as f:
                raw = f.read()
                rtext = raw.lower() if H.alpha_words(raw) >= 3 else ""
        except OSError:
            rtext = ""
    targets = [os.path.join(batch, inc, "03-rulings.md")] if inc else [os.path.join(batch, n, "03-rulings.md") for n in names]
    keys = _ruling_extract_keys(targets)
    gaps = []
    for idx, item in enumerate(blocking, 1):
        toks = _finding_tokens(item)
        if not any(t in keys or (rtext and t in rtext) for t in toks):
            label = toks[0] if toks else f"finding #{idx}"
            gaps.append(f"{extract_path}: unruled extract drift finding '{label}' (add extract/RULING.md or Extract: line in 03-rulings.md)")
    return gaps


def ui_prototype_gaps(batch, inc, row, plan_lines):
    """E0-2: validate UI prototype witness lines, and require one when Scope names explicit UI surfaces."""
    gaps, sources, valid = [], [(f"{batch}/00-increments.md", plan_lines)], False
    rul = os.path.join(batch, inc, "03-rulings.md")
    if os.path.isfile(rul) and not H.record_fault(rul):
        try:
            sources.append((f"{batch}/{inc}/03-rulings.md", M.load(rul)[0]))
        except (OSError, UnicodeDecodeError):
            pass
    for where, lines in sources:
        for ln in lines:
            if ln.kind not in ("text", "field") or not M.forbids(UI_ATTEMPT_RE, M.content(ln.text)):
                continue
            if ln.kind == "text" and (mw := UI_WAIVE_RE.match(ln.text)) and _reason_ok(mw.group(1)):
                valid = True
            elif ln.kind == "text" and (mf := UI_FILE_RE.match(ln.text)) and _reason_ok(mf.group(2)):
                p = mf.group(1).strip().replace("\\", "/")
                if p.startswith("/") or ".." in p.split("/") or not os.path.isfile(p) or H.record_fault(p) or os.path.getsize(p) == 0:
                    gaps.append(f"{where}:{ln.n}: UI prototype path '{p}' is missing, empty, or invalid (E0-2)")
                else:
                    valid = True
            else:
                gaps.append(f"{where}:{ln.n}: UI prototype line is not in the form 'UI prototype: `<path>` — <direction>.' (E0-2)")
    if not valid and not gaps and row and M.forbids(UI_SCOPE_RE, row["scope"]):
        gaps.append(f"{batch}/{inc}: UI scope requires 'UI prototype: `<path>` — <direction>.' or 'UI prototype: waived — <reason>.' (E0-2)")
    return gaps


def check_design(batch, inc, graph_path, parse):
    """-> combined pre-code, example-data, interface/owner, and UI-prototype gaps for graph_check."""
    row, plan_lines = plan_row(batch, inc)
    return (stub_gaps(batch, inc) + example_data_gaps(batch, inc, graph_path)
            + interface_owner_gaps(batch, inc, parse, row) + ui_prototype_gaps(batch, inc, row, plan_lines))
