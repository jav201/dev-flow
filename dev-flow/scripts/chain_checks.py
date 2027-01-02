"""chain_checks.py: E3-1 required gate, END F-22 rulings re-check, END-1/4/6 corrections/guards/review-page, RUN-10/R-12 steps.log, canon hardening, and valid_check cross-checks.

Standard library only (no CLI). Word checks go through md_lines.forbids / md_lines.needs (O-1).
"""
import json
import os
import posixpath
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design_checks  # noqa: E402
import hostile as H  # noqa: E402
import md_lines as M  # noqa: E402
import mutant_check  # noqa: E402
import rulings_check  # noqa: E402
import trace_check as T  # noqa: E402

E3_CUE_RE = re.compile(
    r"\b(?:cli\s+flags?|exit\s+codes?|https?|webhooks?|sockets?|sql|databases?|schemas?|migrations?|"
    r"subprocesses|subprocess|threads?|async|locks?|mutex(?:es)?|untrusted|deserializ\w*)\b",
    re.I,
)
E1_5_LINE_RE = re.compile(r"^e1-5\s*:", re.I)
REVIEW_ATTEMPT_RE = re.compile(r"^review\s+page\s*:", re.I)
REVIEW_PAGE_RE = re.compile(r"^Review page:\s*`([^`]+)`")
RETRY_ATTEMPT_RE = re.compile(r"^retry\s*:", re.I)
RETRY_RE = re.compile(r"^Retry:\s*(E[0-5]|END)(?:\s+([a-z0-9][a-z0-9._-]*))?\s*\u2014\s*(.+)\.$")
REMOVED_GUARD_RE = re.compile(r"^removed\s+guard\s*:", re.I)
RATIO_RE = re.compile(r"^([0-9]+)/([0-9]+)(?![0-9/])")
PASS_START_RE = re.compile(r"^PASS(?![A-Za-z0-9_])")
US_ID_RE = re.compile(r"(?<![A-Za-z0-9])US-[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*")
MAX_HTML = 5 * 1024 * 1024


def _git_out(*args):
    try:
        r = subprocess.run(["git", "-c", "core.quotepath=off", *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def _reason_ok(text):
    return all(M.placeholder(r) is None and H.alpha_words(r) >= 3 for r in M.readings(text))


def _load_lines(path):
    if not os.path.isfile(path) or H.record_fault(path):
        return [], []
    try:
        return M.load(path)
    except (OSError, UnicodeDecodeError):
        return [], []


def e3_required_gaps(batch, inc):
    """E3-1: E3 stage record is mandatory when Shared interfaces != none or unwaived external/contract cues appear in requirements."""
    if os.path.isfile(os.path.join(batch, "stages", f"E3-{inc}.json")):
        return []
    row, _ = design_checks.plan_row(batch, inc)
    if row and row["shared"].lower() not in ("", "none"):
        return [f"{batch}/stages/E3-{inc}.json: missing required E3 record (Shared interfaces is '{row['shared']}', E3-1)"]
    req = os.path.join(batch, inc, "01-requirements.md")
    if not os.path.isfile(req) or H.record_fault(req):
        return []
    rlines, _ = _load_lines(os.path.join(batch, inc, "03-rulings.md"))
    if any(ln.kind == "text" and M.forbids(E1_5_LINE_RE, M.content(ln.text)) for ln in rlines):
        return []
    qlines, _ = _load_lines(req)
    for ln in qlines:
        if ln.kind in ("text", "row", "field") and (m := M.forbids(E3_CUE_RE, ln.text)):
            return [f"{batch}/stages/E3-{inc}.json: missing required E3 record (requirements name '{m[0].group(0)}' with no E1-5 waiver, E3-1)"]
    return []


def end_rulings_gaps(batch, names):
    """F-22 + E3-1: re-verify 03-rulings.md on HEAD at END so post-E5 edits cannot corrupt rulings."""
    gaps = []
    for inc in names:
        gaps += e3_required_gaps(batch, inc)
        folder = os.path.join(batch, inc)
        has_e3 = os.path.isfile(os.path.join(batch, "stages", f"E3-{inc}.json"))
        has_e5 = os.path.isfile(os.path.join(batch, "stages", f"E5-{inc}.json"))
        if not (has_e3 or has_e5):
            continue
        rows, rgaps, lines = rulings_check.read(folder)
        gaps += rgaps
        if lines or not rgaps:
            where = f"{batch}/{inc}/03-rulings.md"
            for stg in (("E3",) if has_e3 else ()) + (("E5",) if has_e5 else ()):
                gaps += rulings_check.stage_gaps(where, stg, rows, lines, folder=folder)[0]
    return gaps


def _has_removed_guard_ruling(batch, names):
    for inc in names:
        lines, _ = _load_lines(os.path.join(batch, inc, "03-rulings.md"))
        if any(ln.kind == "text" and M.forbids(REMOVED_GUARD_RE, M.content(ln.text)) for ln in lines):
            return True
    return False


def _guard_continuity_gaps(batch, names):
    gpath = ".dev-flow/guards.json"
    hist = (_git_out("log", "--format=%H", "--", gpath) or "").split()
    if len(hist) < 2 or _has_removed_guard_ruling(batch, names):
        return []
    cur_count = 0
    if os.path.isfile(gpath):
        try:
            with open(gpath, encoding="utf-8") as f:
                cur_count = len(json.load(f).get("guards", []))
        except (OSError, ValueError, AttributeError):
            return []
    for sha in hist[1:4]:
        raw = _git_out("show", f"{sha}:{gpath}")
        if not raw:
            continue
        try:
            prev = len(json.loads(raw).get("guards", []))
        except (ValueError, AttributeError):
            continue
        if prev > cur_count:
            return [f"{gpath}: guard count dropped from {prev} to {cur_count} with no Removed guard ruling (END-4)"]
    return []


def corrections_and_review_gaps(batch, names, src, tests):
    """END-1/END-4/END-6: refuse 'No failures.' if src/tests changed after latest E5, check Review page witness and guard continuity."""
    gaps, corr = _guard_continuity_gaps(batch, names), os.path.join(batch, "05-corrections.md")
    if not os.path.isfile(corr) or H.record_fault(corr):
        return gaps
    try:
        with open(corr, encoding="utf-8", errors="replace") as f:
            raw = f.read()
    except OSError:
        return gaps
    if raw.strip().lower() == "no failures.":
        e5_files = [posixpath.join(batch, "stages", f"E5-{n}.json") for n in names]
        sha = (_git_out("log", "-n", "1", "--format=%H", "--", *e5_files) or "").strip() if e5_files else ""
        if sha:
            diff = [p for p in (_git_out("diff", "--name-only", f"{sha}..HEAD", "--", src, tests) or "").splitlines() if p.strip()]
            if diff:
                gaps.append(f"{batch}/05-corrections.md: claims 'No failures.' but {len(diff)} file(s) under {src}/{tests} changed after E5 (END-1)")
    lines, finds = _load_lines(corr)
    bad = {n for n, _ in finds}
    for ln in lines:
        if ln.kind not in ("text", "field") or not M.forbids(REVIEW_ATTEMPT_RE, M.content(ln.text)):
            continue
        m = REVIEW_PAGE_RE.match(ln.text) if ln.kind == "text" and ln.n not in bad else None
        if not m:
            gaps.append(f"{batch}/05-corrections.md:{ln.n}: Review page line must be 'Review page: `<path.html>`' (END-6)")
            continue
        p = m.group(1).strip().replace("\\", "/")
        if p.startswith("/") or ".." in p.split("/") or not p.lower().endswith(".html"):
            gaps.append(f"{batch}/05-corrections.md:{ln.n}: Review page '{p}' must be a relative .html path without '..' (END-6)")
        elif not os.path.isfile(p) or os.path.getsize(p) == 0 or os.path.getsize(p) > MAX_HTML:
            gaps.append(f"{batch}/05-corrections.md:{ln.n}: Review page '{p}' is missing, empty, or over 5 MiB (END-6)")
        elif not (_git_out("ls-files", "--error-unmatch", "--", p)):
            gaps.append(f"{batch}/05-corrections.md:{ln.n}: Review page '{p}' is not committed in git (END-6)")
    return gaps


def _retry_keys(batch, names):
    keys, files = set(), [os.path.join(batch, "05-corrections.md")] + [os.path.join(batch, n, "03-rulings.md") for n in names]
    for p in files:
        lines, finds = _load_lines(p)
        bad = {n for n, _ in finds}
        for ln in lines:
            if ln.kind == "text" and ln.n not in bad and M.forbids(RETRY_ATTEMPT_RE, M.content(ln.text)):
                if (m := RETRY_RE.match(ln.text)) and _reason_ok(m.group(3)):
                    keys.add((m.group(1), m.group(2) or ""))
    return keys


def steps_log_gaps(batch, names):
    """RUN-10/R-12: invisible chars in steps.log model names, and >= 3 consecutive FAILs without Retry: ruling."""
    gaps, streaks, tripped = [], {}, set()
    candidates = [p for p in (os.path.join(batch, "steps.log"), os.path.join(batch, "stages", "steps.log")) if os.path.isfile(p)]
    retries = _retry_keys(batch, names) if candidates else set()
    for log_path in candidates:
        if H.record_fault(log_path):
            gaps.append(f"{log_path}: {H.record_fault(log_path)}")
            continue
        try:
            with open(log_path, encoding="utf-8") as f:
                raw_lines = f.read().splitlines()
        except (OSError, UnicodeDecodeError):
            gaps.append(f"{log_path}: cannot be read as UTF-8")
            continue
        for idx, line in enumerate(raw_lines, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if not isinstance(obj, dict):
                continue
            model = str(obj.get("model") or (obj.get("args", {}).get("model") if isinstance(obj.get("args"), dict) else "") or "")
            if any(M.invisible(c) for c in model):
                gaps.append(f"{log_path}:{idx}: model field contains invisible/Cf character (RUN-10)")
            key = (str(obj.get("stage") or ""), str(obj.get("unit") or obj.get("inc") or ""))
            verdict = str(obj.get("result") or obj.get("verdict") or "").upper()
            if verdict == "FAIL":
                streaks[key] = streaks.get(key, 0) + 1
                if streaks[key] >= 3 and key not in tripped and key not in retries and (key[0], "") not in retries:
                    tripped.add(key)
                    label = f"{key[0]} {key[1]}".strip()
                    gaps.append(f"{log_path}:{idx}: {streaks[key]} consecutive FAILs on {label} without Retry: ruling (R-12)")
            elif verdict == "PASS":
                streaks[key] = 0
    return gaps


def canon_extra_gaps(batch, names, canon):
    """END-3/E1-13: formal canon folds all batch US- stories; Stage=E1 fixed/removed rulings carry non-empty Where."""
    gaps = []
    for inc in names:
        rows, _ = rulings_check.rulings(os.path.join(batch, inc))
        for r in rows:
            if r["stage"] == "E1" and r["ruling"] in ("fixed", "removed") and not r["where"].strip():
                gaps.append(f"{batch}/{inc}/03-rulings.md:{r['n']}: E1 {r['ruling']} row '{r['id']}' requires non-empty Where")
    shown = canon.replace("\\", "/")
    if not (os.path.exists(canon) or os.path.islink(canon)):
        return gaps
    if fault := H.record_fault(canon, H.MAX_CANON_BYTES):
        return gaps + [f"{shown}: {fault}"]
    try:
        with open(canon, encoding="utf-8") as f:
            ctext = f.read()
    except UnicodeDecodeError:
        return gaps + [f"{shown}: is not valid UTF-8"]
    except OSError as e:
        return gaps + [f"{shown}: cannot be read ({e.strerror})"]
    if "### " not in ctext and "|---" not in ctext:
        return gaps
    have = set(US_ID_RE.findall(ctext))
    for inc in names:
        req = os.path.join(batch, inc, "01-requirements.md")
        if not os.path.isfile(req) or H.record_fault(req):
            continue
        try:
            blocks, _, _ = T.parse([req])
        except (OSError, UnicodeDecodeError, T.Fail):
            continue
        for us in sorted(i for i in blocks if i.startswith("US-")):
            if us not in have:
                gaps.append(f"{shown}: formal canon is missing batch story {us} from {batch}/{inc} (END-3)")
    return gaps


def valid_crosscheck_gaps(record, found):
    """E5-3: cross-check 04-validation.md Mutant score against evidence/mutants.txt and Review verdicts against 03-rulings.md."""
    gaps, inc_dir = [], os.path.dirname(record) or "."
    mut_path = os.path.join(inc_dir, "evidence", "mutants.txt")
    m_bodies = found.get("Mutant score", [])
    if os.path.isfile(mut_path) and len(m_bodies) == 1 and m_bodies[0]:
        line = M.content(m_bodies[0][0].text)
        ms = M.needs(RATIO_RE, line)
        if ms:
            k_decl, m_decl = int(ms[0].group(1)), int(ms[0].group(2))
            _, verdicts, mgaps = mutant_check.read_transcript(mut_path)
            if verdicts and not mgaps:
                killed = sum(vs[-1] == "KILLED" for vs in verdicts.values())
                rows, _ = rulings_check.rulings(inc_dir) if os.path.isfile(os.path.join(inc_dir, "03-rulings.md")) else ([], [])
                equiv = sum(1 for r in rows if r["stage"] == "E4" and r["ruling"] == "equivalent"
                            and r["id"] in verdicts and verdicts[r["id"]][-1] != "KILLED")
                if m_decl != len(verdicts) or k_decl != killed + equiv:
                    gaps.append(f"{record}: Mutant score {k_decl}/{m_decl} disagrees with evidence/mutants.txt ({killed + equiv}/{len(verdicts)})")
    r_bodies = found.get("Review verdicts", [])
    rul_path = os.path.join(inc_dir, "03-rulings.md")
    if len(r_bodies) == 1 and r_bodies[0] and M.needs(PASS_START_RE, M.content(r_bodies[0][0].text)):
        if os.path.isfile(rul_path):
            rows, _ = rulings_check.rulings(inc_dir)
            for r in rows:
                if r["stage"] in ("E3", "E5") and r["severity"] in ("BLOCKER", "MAJOR") and r["ruling"] in ("", "deferred"):
                    gaps.append(f"{record}: Review verdicts claims PASS while {r['stage']} {r['severity']} '{r['id']}' is still open in 03-rulings.md")
        batch = os.path.dirname(inc_dir)
        inc = os.path.basename(inc_dir)
        if batch and inc and os.path.isfile(os.path.join(batch, "00-increments.md")) and os.path.isdir(os.path.join(batch, "stages")):
            gaps += e3_required_gaps(batch, inc)
    return gaps


def check_end_extra(batch, names, canon, src, tests):
    """-> combined END extra gaps for end_check."""
    extract = posixpath.join(batch, "extract", "extract.json")
    return (end_rulings_gaps(batch, names) + design_checks.extract_ruling_gaps(extract, batch, None, names)
            + corrections_and_review_gaps(batch, names, src, tests) + steps_log_gaps(batch, names)
            + canon_extra_gaps(batch, names, canon))
