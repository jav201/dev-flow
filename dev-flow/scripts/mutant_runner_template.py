"""Mutant runner template (E4-5; failure F23). Copy it into the project, fill the three placeholders and ANCHORS, run it.

  python3 mutant_runner_template.py <batch>/<inc>/evidence/mutants.txt

Each mutant swaps one anchor text for another in ONE file of a scratch copy of the tree (never the working tree), runs the optional
compile command and the test command there, and gets a verdict: KILLED (the tests fail at runtime), SURVIVED (they pass),
TIMEOUT (never a kill), or COMPILE-ERROR (the mutated code failed to compile — never counted as KILLED). Every anchor is
validated before the first run: one that is missing or not unique stops the run with exit 2 and writes nothing. Then the test
command runs once on the unmutated scratch copy: it must exit 0 within TIMEOUT, otherwise the run stops with exit 2 (`the tests do
not pass on the unmutated copy: fix the test command`) and writes nothing, so a KILLED always follows a green baseline. The command
is an argv list run without a shell. The transcript is the closed grammar of mutant_check.py:

  mutant-run: <N> mutant(s)
  <requirement id>[/<n>]: KILLED|SURVIVED|TIMEOUT|ANCHOR-MISSING|COMPILE-ERROR[ <free text>]
      <detail>

A transcript path that does not exist or is empty is a first run (the header and one block per anchor). A transcript that holds
lines is a re-run after a fix: after the same validation and baseline, the blocks are APPENDED with no header and nothing already
in the file changes (a name's verdict is its last line). Every name of ANCHORS must already have a verdict line there; if one has
not, the run exits 2 and writes nothing: a changed battery is run whole into a new transcript.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

PACKAGE = "<package>"
TEST_ARGV = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]
COMPILE_ARGV = []  # e.g. ["cargo", "test", "--no-run"] for compiled Rust crates
IGNORE_DIRS = (".git", "__pycache__", "target")
TIMEOUT = 120
COMPILE_ERR_RE = re.compile(r"(?m)^error\[E[0-9]{4}\]: |^error: (?:could not compile|aborting due to)\b")
ANCHORS = [  # (requirement id[/n], file under PACKAGE, text to replace, replacement)
    ("R-<ID>-001", "<module>.py", "<text to replace>", "<replacement>"),
]


def validate(root):
    """-> the anchors that are not exactly once in their file."""
    bad = []
    for name, rel, old, _ in ANCHORS:
        path = os.path.join(root, PACKAGE, rel)
        text = open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
        if text.count(old) != 1:
            bad.append(f"{name}: {rel} does not hold the anchor exactly once")
    return bad


def _run_env(target_dir=None):
    """-> environment for child runs, sharing CARGO_TARGET_DIR across scratch copies when running cargo."""
    if not target_dir:
        return None
    env = dict(os.environ)
    env.setdefault("CARGO_TARGET_DIR", target_dir)
    return env


def _run_cmd(argv, work, env):
    run = subprocess.run(argv, cwd=work, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                         stdin=subprocess.DEVNULL, timeout=TIMEOUT)
    out = run.stdout + run.stderr
    last = out.strip().splitlines()[-1:] or ["no output"]
    return run.returncode, last[0], out


def scratch_run(root, edit=None, target_dir=None):
    """-> (compile_err, exit code, last output line) in a scratch copy of root, after edit(work) if given."""
    env = _run_env(target_dir)
    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.join(tmp, "tree")
        shutil.copytree(root, work, ignore=shutil.ignore_patterns(*IGNORE_DIRS))
        if edit:
            edit(work)
        if COMPILE_ARGV:
            c_code, c_last, _ = _run_cmd(COMPILE_ARGV, work, env)
            if c_code:
                return True, c_code, c_last
        code, last, out = _run_cmd(TEST_ARGV, work, env)
        if code and TEST_ARGV and os.path.basename(TEST_ARGV[0]).startswith("cargo") and COMPILE_ERR_RE.search(out):
            return True, code, last
    return False, code, last


def baseline(root, target_dir=None):
    """-> the reason the test command is not green on the unmutated copy, or ''."""
    try:
        comp_err, code, last = scratch_run(root, target_dir=target_dir)
    except subprocess.TimeoutExpired:
        return f"no verdict within {TIMEOUT} s"
    except OSError as e:
        return f"the test command cannot start: {e.strerror}"
    if comp_err:
        return f"compile error (exit {code}): {last}"
    return f"exit {code}: {last}" if code else ""


def run_one(root, anchor, target_dir=None):
    """-> (verdict, detail) of one mutant, run in a scratch copy of root."""
    name, rel, old, new = anchor

    def mutate(work):
        path = os.path.join(work, PACKAGE, rel)
        text = open(path, encoding="utf-8").read()
        open(path, "w", encoding="utf-8", newline="\n").write(text.replace(old, new, 1))

    try:
        comp_err, code, last = scratch_run(root, mutate, target_dir=target_dir)
    except subprocess.TimeoutExpired:
        return "TIMEOUT", f"no verdict within {TIMEOUT} s"
    if comp_err:
        return "COMPILE-ERROR", last
    return ("KILLED" if code else "SURVIVED"), last


def unknown_names(path):
    """-> one line per name of ANCHORS that the existing transcript has no verdict line for."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    return [f"{a[0]}: the transcript does not hold that name; a changed battery is run whole into a new transcript"
            for a in ANCHORS if not any(x.startswith(f"{a[0]}: ") for x in text.split("\n"))]


def write(path, root, rerun, target_dir=None):
    """Run every anchor; write the blocks (with the header on a first run) to path, appending on a re-run."""
    lines = [] if rerun else [f"mutant-run: {len(ANCHORS)} mutant(s)"]
    for anchor in ANCHORS:
        verdict, detail = run_one(root, anchor, target_dir=target_dir)
        lines += [f"{anchor[0]}: {verdict}", f"    {detail}", ""]
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a" if rerun else "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: mutant_runner_template.py <batch>/<inc>/evidence/mutants.txt", file=sys.stderr)
        return 2
    if PACKAGE == "<package>" or any(a[2] == "<text to replace>" for a in ANCHORS):
        print("mutant_runner_template: fill PACKAGE and ANCHORS first", file=sys.stderr)
        return 2
    rerun = os.path.isfile(args[0]) and os.path.getsize(args[0]) > 0
    bad = validate(os.getcwd()) + (unknown_names(args[0]) if rerun else [])
    if bad:
        print("\n".join(bad), file=sys.stderr)
        return 2
    uses_cargo = bool(TEST_ARGV and os.path.basename(TEST_ARGV[0]).startswith("cargo"))
    if uses_cargo and "CARGO_TARGET_DIR" not in os.environ:
        with tempfile.TemporaryDirectory(prefix="devflow-cargo-target-") as target_dir:
            why = baseline(os.getcwd(), target_dir=target_dir)
            if why:
                print(f"the tests do not pass on the unmutated copy: fix the test command ({why})", file=sys.stderr)
                return 2
            return write(args[0], os.getcwd(), rerun, target_dir=target_dir)
    why = baseline(os.getcwd())
    if why:
        print(f"the tests do not pass on the unmutated copy: fix the test command ({why})", file=sys.stderr)
        return 2
    return write(args[0], os.getcwd(), rerun)


if __name__ == "__main__":
    sys.exit(main())
