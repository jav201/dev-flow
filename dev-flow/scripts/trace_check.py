"""trace_check.py: checks the Records section of dev-flow v3 (SKILL.md). Run it from the repository root.

  US     every user story is named by an active requirement
  CASE   one or more 02-test-cases*.md (one per group allowed) sit beside each requirement file and hold a case `<id>/<n>` per active requirement
  TEST   every active requirement, or a TC/AT id it lists, is named by a file under --tests
  SLICE  every source file changed since --base is named in a requirement file or a --fixes record
  EVID   a 04-validation.md sits beside each requirement file, and every evidence path it cites is committed
  CANON  every active requirement is in --canon (batch end)
Requirement ids are HLR-, LLR- or R-<AREA>-NNN, defined by a heading, bold lead or table row; "— Withdrawn" there makes one inactive.
Exit 0: no gap. 1: gaps, one line each. 2: nothing to check or a usage error. With --ids PATTERN ... (fnmatch) only CASE and TEST run, for the
matching active requirements; no match exits 2. An empty --req or --ids pattern exits 2. --stage E1 runs US only; E4 runs US, CASE, TEST, SLICE;
E5 adds EVID; END adds EVID and CANON (E4, E5, END: --base, --src required; END: --canon too, and it alone takes it). A stage takes no --ids (E1: no --base, --src, --fixes, --tests). E4, E5, END: --tests (links followed) lies inside the project, is not `.`, holds no requirement file or --src root, has no path component starting with `.`. Under a stage --src roots are normalised
(`./pkg`, `pkg/` = `pkg`), `.` means every file outside --tests; no user story is a US gap, no changed file under --src a SLICE gap. TEST and CASE match names, not meanings. --counts adds `COUNTS {"links": <checks run>, "gaps": <gaps>}`. A bad --base, --req file or git command: stderr, exit 2.
  stage:     trace_check.py --req .dev-flow/<inc>/01-requirements.md --stage E5 --base <inc base> --src <pkg> --counts
  batch end: trace_check.py --req <each 01-requirements.md> --stage END --base <base> --src <pkg> --fixes <record> --canon REQUIREMENTS.md
  tester:    trace_check.py --req .dev-flow/<inc>/01-requirements.md --ids "LLR-3.*" "R-LOAD-*"
  increment: trace_check.py --req .dev-flow/<inc>/01-requirements.md --base <inc base> --src <pkg>   (no --stage: legacy; --canon turns CANON on)
"""
import argparse
import fnmatch
import glob
import json
import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

ID = r"(?:US|HLR|LLR|R|TC|AT)-[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*"
ID_RE = re.compile(r"(?<![A-Za-z0-9])" + ID)
DEF_RE = re.compile(r"^\s*(#{1,6}\s+|[-*]\s+\*\*|\*\*|\|\s*)(" + ID + ")")
HEAD_RE = re.compile(r"^#{1,6}\s")
GONE_RE = re.compile(r"(?:—|–|\s-)\s*\**\s*withdrawn\b", re.I)
REQ = ("HLR-", "LLR-", "R-")
EVID_RE = re.compile(r"`([^`\s]*evidence/[^`\s]*)`")
# Tests name ids in any spelling (`TC-B100-43`, `tc_b100_43`, `test_e4_llr_171_1m_...`): compare normalised forms.
TOKEN_RE = re.compile(r"(?<![a-z0-9])(?=((?:us|hlr|llr|r|tc|at)(?:_[a-z0-9]+){1,6}))")


def norm(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower())


class Fail(Exception):
    """A reason to stop with `trace_check: <reason>` on stderr and exit 2."""


class Nothing(Fail):
    """Nothing to check (no tests folder, no requirement): the legacy message stays on stdout, exit 2."""


def git(*args):
    try:
        run = subprocess.run(("git", "-c", "core.quotepath=off") + args, capture_output=True, text=True,
                             encoding="utf-8", errors="replace")
    except OSError as e:
        raise Fail(f"cannot run git: {e}") from e
    if run.returncode:
        reason = (run.stderr.strip().splitlines() or ["no message"])[0]
        raise Fail(f"git {args[0]} failed: {reason}")
    return [line for line in run.stdout.splitlines() if line]


def parse(paths):
    """-> {id: ids named in its block}, withdrawn ids, all text. A block runs from its definition to the next
    definition or heading; a table row defines only itself."""
    blocks, gone, text = {}, set(), []
    for path in paths:
        cur = None
        with open(path, encoding="utf-8") as f:
            for line in f:
                text.append(line)
                m = DEF_RE.match(line)
                if m:
                    cur = m.group(2)
                    blocks.setdefault(cur, set())
                    if GONE_RE.search(line):
                        gone.add(cur)
                elif HEAD_RE.match(line):
                    cur = None
                if cur:
                    blocks[cur].update(ID_RE.findall(line))
                if m and m.group(1).startswith("|"):
                    cur = None
    return blocks, gone, "".join(text)


def named_tokens(root):
    found = set()
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != "__pycache__" and not d.startswith(".")]
        for name in files:
            try:
                text = norm(Path(dirpath, name).read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError):
                continue
            for run in TOKEN_RE.findall(text):
                parts = run.split("_")
                found.update("_".join(parts[:k]) for k in range(2, len(parts) + 1))
    return found


def slice_gaps(base, src, tests, req_text, strict=False):
    roots = [s.replace("\\", "/").strip("/") for s in src]
    tests = tests.replace("\\", "/").strip("/") + "/"
    changed = set(git("diff", "--name-only", base, "--")) | set(git("ls-files", "--others", "--exclude-standard"))
    gaps = []
    seen = [f for f in sorted(changed) if not f.startswith(tests) and any((strict and r == ".") or f == r or f.startswith(r + "/") for r in roots)]
    if strict and not seen:
        gaps.append(("SLICE", f"no file under {' '.join(src)} changed since {base}"))
    for f in seen:
        if not any(re.search(r"(?<![\w.-])" + re.escape(n) + r"(?![\w-])", req_text) for n in (f, posixpath.basename(f))):
            gaps.append(("SLICE", f"{f} changed since {base} and no requirement file names it"))
    return gaps


def case_gaps(paths, active):
    gaps, text = [], ""
    for p in paths:
        files = sorted(glob.glob(posixpath.join(glob.escape(posixpath.dirname(p) or "."), "02-test-cases*.md")))
        if not files:
            gaps.append(("CASE", f"no 02-test-cases*.md beside {p}"))
            continue
        for cases in files:
            with open(cases, encoding="utf-8") as f:
                text += f.read() + "\n"
    if text:
        gaps += [("CASE", f"{r} has no test case {r}/<n>") for r in active
                 if not re.search(r"(?<![A-Za-z0-9.-])" + re.escape(r) + r"/\d", text)]
    return gaps


def committed(path, tracked):
    if any(c in path for c in "*?["):
        return any(fnmatch.fnmatchcase(t, path) for t in tracked)
    return path in tracked or any(t.startswith(path + "/") for t in tracked)


def evid_gaps(paths, tracked):
    gaps = []
    for p in paths:
        folder = posixpath.dirname(p)
        record = posixpath.join(folder, "04-validation.md")
        if not os.path.isfile(record):
            gaps.append(("EVID", f"no 04-validation.md beside {p}"))
            continue
        cited = sorted(set(EVID_RE.findall(Path(record).read_text(encoding="utf-8"))))
        if not cited:
            gaps.append(("EVID", f"{record} cites no evidence path"))
        for c in cited:
            where = (posixpath.normpath(posixpath.join(folder, c)), posixpath.normpath(c))
            if not any(committed(w, tracked) for w in where):
                gaps.append(("EVID", f"{record} cites {c}, which is not committed"))
    return gaps


def build_parser():
    head, rest = __doc__.split("\n", 1)
    ap = argparse.ArgumentParser(description=head, epilog=rest, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--req", nargs="+", required=True, help="the requirement files (globs allowed)")
    ap.add_argument("--tests", help="the tests folder (default: tests; not allowed with --stage E1)")
    ap.add_argument("--base", help="the commit the change started from; turns SLICE on")
    ap.add_argument("--src", nargs="+", default=[], help="the source folders SLICE looks at")
    ap.add_argument("--fixes", nargs="+", default=[], help="batch-end correction records; the files they name count for SLICE")
    ap.add_argument("--canon", help="the requirements canon; turns CANON on")
    ap.add_argument("--ids", nargs="+", metavar="PATTERN",
                    help="requirement id patterns (fnmatch); run only CASE and TEST, only for the matching requirements")
    ap.add_argument("--stage", choices=tuple(STAGES), help="a closed selection: E1 = US; E4 = US CASE TEST SLICE; E5 = E4 + EVID; END = E5 + CANON")
    ap.add_argument("--counts", action="store_true", help='last line: COUNTS {"links": <checks run>, "gaps": <gaps>}')
    return ap


def check_usage(ap, a):
    if a.base and not a.src:
        ap.error("--base needs --src")
    if a.stage and (a.ids or (a.canon and a.stage != "END")):
        ap.error("--stage takes no --ids, and --canon only at END")
    if a.stage in ("E4", "E5", "END") and not (a.base and a.src):
        ap.error(f"--stage {a.stage} needs --base and --src")
    if a.stage == "END" and not a.canon:
        ap.error("--stage END needs --canon")
    if a.stage == "E1" and (a.base or a.src or a.fixes):
        ap.error("--stage E1 reads none of --base, --src, --fixes")
    if a.stage == "E1" and a.tests is not None:
        ap.error("--stage E1 reads no tests folder")
    a.tests = "tests" if a.tests is None else a.tests
    if a.stage:
        a.src = [posixpath.normpath(s.replace("\\", "/")).strip("/") for s in a.src]
        a.tests = posixpath.normpath(a.tests.replace("\\", "/"))


def selected(a):
    if a.stage or a.ids:
        return STAGES.get(a.stage) or ["CASE", "TEST"]
    return ["US", "CASE", "TEST"] + (["SLICE"] if a.base else []) + ["EVID"] + (["CANON"] if a.canon else [])


def step_us(a, c):
    gaps = []
    if a.stage and not c.stories:
        gaps.append(("US", "no user story is defined in " + ", ".join(c.paths)))
    return gaps + [("US", f"{us} is named by no active requirement") for us in c.stories
                   if not any(us in c.blocks[r] for r in c.active)]


def step_test(a, c):
    found = named_tokens(a.tests)
    ids = {r: {r} | {i for i in c.blocks[r] if i.startswith(("TC-", "AT-")) or (r.startswith("HLR-") and i.startswith("LLR-"))}
           for r in c.active}
    return [("TEST", f"{r} is named by no file under {a.tests}, and neither is a TC/AT id it lists")
            for r in c.active if not any(norm(i) in found for i in ids[r])]


def step_slice(a, c):
    return slice_gaps(a.base, a.src, a.tests, c.text + "".join(Path(f).read_text(encoding="utf-8") for f in a.fixes), bool(a.stage))


def step_canon(a, c):
    have = set(ID_RE.findall(Path(a.canon).read_text(encoding="utf-8")))
    return [("CANON", f"{r} is not in {a.canon}") for r in c.active if r not in have]


STAGES = {"E1": ["US"], "E4": ["US", "CASE", "TEST", "SLICE"]}
STAGES.update(E5=STAGES["E4"] + ["EVID"], END=STAGES["E4"] + ["EVID", "CANON"])
STEPS = {"US": step_us, "CASE": lambda a, c: case_gaps(c.paths, c.active), "TEST": step_test, "SLICE": step_slice,
         "EVID": lambda a, c: evid_gaps(c.paths, set(git("ls-files"))), "CANON": step_canon}


def report(a, c, ran, gaps):
    for check, msg in gaps:
        print(f"{check:<6} {msg}")
    scope = (f"{len(c.active)} active requirements match --ids" if a.ids else
             f"{len(c.stories)} US, {len(c.active)} active requirements ({c.withdrawn} withdrawn)")
    print(f"trace_check: {scope}, checks run: {', '.join(ran)}, {len(gaps)} gap(s)")
    if a.counts:
        print("COUNTS " + json.dumps({"links": len(ran), "gaps": len(gaps)}))
    return 1 if gaps else 0


def check_tests_scope(tests, paths, src):
    """Fail when a --tests folder cannot be read as tests (E5: TEST must not read requirements or source)."""
    folder, root = Path(tests.replace("\\", "/")).resolve(), Path.cwd().resolve()
    if not folder.is_relative_to(root):
        raise Fail(f"--tests {tests} is outside the project")
    if any(part.startswith(".") for part in folder.relative_to(root).parts):
        raise Fail(f"--tests {tests} has a path component starting with '.': the tests folder must be a visible folder")
    for what, p in [("requirement file", p) for p in paths] + [("source root", s) for s in src]:
        target = Path(p).resolve()
        if target == folder or folder in target.parents:
            raise Fail(f"--tests {tests} holds the {what} {p}: the tests folder must hold tests only")


def load(a):
    """-> the namespace of what the checks read; raises Fail when a file cannot be read, ends the run with 2 on empty input."""
    if not all(a.req) or not all(a.ids or []):
        raise Fail("an empty --req or --ids pattern names no file")
    paths = sorted({os.path.relpath(p).replace("\\", "/") for g in a.req for p in (glob.glob(g) or [g])})
    if a.stage in ("E4", "E5", "END"):
        check_tests_scope(a.tests, paths, a.src)
    if a.stage != "E1" and not os.path.isdir(a.tests):
        raise Nothing(f"no tests folder {a.tests}")
    blocks, gone, text = parse(paths)
    reqs = sorted(i for i in blocks if i.startswith(REQ))
    if not reqs:
        raise Nothing("no requirement (HLR, LLR or R-) defined in " + ", ".join(paths))
    active = [r for r in reqs if r not in gone]
    if a.ids:
        active = [r for r in active if any(fnmatch.fnmatchcase(r, p) for p in a.ids)]
        if not active:
            raise Nothing("no active requirement matches --ids " + " ".join(a.ids))
    return SimpleNamespace(paths=paths, blocks=blocks, text=text, active=active, withdrawn=len(reqs) - len(active),
                           stories=sorted(i for i in blocks if i.startswith("US-")))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = build_parser()
    a = ap.parse_args(argv)
    check_usage(ap, a)
    try:
        c = load(a)
        ran = selected(a)
        return report(a, c, ran, [g for name in ran for g in STEPS[name](a, c)])
    except Nothing as e:
        print(f"trace_check: {e}")
    except Fail as e:
        print(f"trace_check: {e}", file=sys.stderr)
    except OSError as e:
        print(f"trace_check: cannot read {str(e.filename).replace(os.sep, '/')}: {e.strerror}", file=sys.stderr)
    except UnicodeDecodeError as e:
        print(f"trace_check: not valid UTF-8: {e.reason}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
