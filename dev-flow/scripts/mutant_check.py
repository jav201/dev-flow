"""mutant_check.py: checks the mutant transcript of an increment against its requirements and rulings (E4-2, E4-6, F10). Run it from the
repository root.

  mutant_check.py <batch>/<inc>

It reads <batch>/<inc>/evidence/mutants.txt, the transcript the mutant runner writes (plain text, not Markdown), and
01-requirements.md beside it (md_lines for the reader findings, trace_check for the ids). 03-rulings.md is read, through rulings_check.rulings, only
when a survivor needs it; its own gaps are gaps here. A missing or unreadable file is a gap.

The transcript is a closed line grammar; a line outside it is the gap `a line the mutant runner does not write` with its number (a typed
line such as `5/5 killed` in generated evidence is refused):

  mutant-run: <N> mutant(s)[ <free text>]         the first line, once, as the runner template writes it
  <name>: KILLED|SURVIVED|TIMEOUT|ANCHOR-MISSING|COMPILE-ERROR[ <free text>]
      <detail>                                    four spaces, directly under a verdict line or another detail line
  <blank>                                         an empty line

<name> is a requirement id (HLR-, LLR-, R-) with an optional `/<digits>`. Rules: N >= 1; the distinct names are exactly N; every active
requirement of 01-requirements.md has at least one name (`<id>` or `<id>/<n>`); a name whose id is not an active requirement is a gap.
A name's verdict is its LAST verdict line (a re-run after a fix is appended; first-pass lines stay). Last verdict ANCHOR-MISSING or
COMPILE-ERROR: a gap (a mutant that cannot compile proves no test).
Last verdict SURVIVED or TIMEOUT: a gap unless 03-rulings.md has a row with that Id, Stage E4 and Ruling equivalent, rejected, removed or
deferred (`fixed` needs the appended KILLED line instead); a row of severity BLOCKER or MAJOR ruled `deferred` is still open and is a gap, as at E3.

Output: one line per gap `MUTANT  <where>: <message>`; then `COUNTS {"mutants": N, "killed": <names whose last verdict is KILLED>,
"ruled": <survivors with a ruling>}`; then `mutant_check: <N> mutant(s), <k> killed, <r> ruled, <g> gap(s) · PASS` (or FAIL).
Exit 0: no gap. 1: gaps. 2: usage error (not exactly one folder argument).
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import md_lines  # noqa: E402
import rulings_check  # noqa: E402
import trace_check as T  # noqa: E402

NAME = r"(?:HLR|LLR|R)-" + T.ID.split("-", 1)[1] + r"(?:/[0-9]+)?"
HEAD_RE = re.compile(r"mutant-run: ([0-9]+) mutant\(s\)(?: .*)?")
VERDICT_RE = re.compile(rf"({NAME}): (KILLED|SURVIVED|TIMEOUT|ANCHOR-MISSING|COMPILE-ERROR)(?: .*)?")
DETAIL_RE = re.compile(r" {4}.*\S.*")
RULED = ("equivalent", "rejected", "removed", "deferred")
REFUSED = "a line the mutant runner does not write"


def read_transcript(path):
    """-> (declared N or None, {name: [verdicts in file order]}, [gap lines])."""
    try:
        with open(path, encoding="utf-8") as f:
            texts = f.read().split("\n")
    except UnicodeDecodeError:
        return None, {}, [f"{path}: is not valid UTF-8"]
    except OSError as e:
        return None, {}, [f"{path}: cannot be read ({e.strerror})"]
    texts = texts[:-1] if texts[-1] == "" else texts
    declared, verdicts, gaps, prev = None, {}, [], "blank"
    for n, text in enumerate(texts, 1):
        head, verdict = HEAD_RE.fullmatch(text), VERDICT_RE.fullmatch(text)
        if n == 1 and head:
            declared, kind = int(head.group(1)), "head"
        elif verdict:
            verdicts.setdefault(verdict.group(1), []).append(verdict.group(2))
            kind = "verdict"
        elif DETAIL_RE.fullmatch(text) and prev in ("verdict", "detail"):
            kind = "detail"
        elif text == "" and n > 1:
            kind = "blank"
        else:
            gaps.append(f"{path}:{n}: {REFUSED}")
            kind = "bad"
        prev = kind
    if declared is None:
        gaps.append(f"{path}: has no first line `mutant-run: <N> mutant(s)`")
    return declared, verdicts, gaps


def active_requirements(req):
    """-> (the active requirement ids, [gap lines])."""
    try:
        _, finds = md_lines.load(req)
        blocks, gone, _ = T.parse([req])
    except UnicodeDecodeError:
        return [], [f"{req}: is not valid UTF-8"]
    except OSError as e:
        return [], [f"{req}: cannot be read ({e.strerror})"]
    active = [i for i in blocks if i.startswith(T.REQ) and i not in gone]
    gaps = [f"{req}:{n}: {msg}" for n, msg in finds]
    return active, gaps + ([] if active else [f"{req}: holds no active requirement"])


def name_gaps(where, declared, verdicts, active):
    gaps = []
    if declared is not None and (declared < 1 or declared != len(verdicts)):
        gaps.append(f"{where}: the first line declares {declared} mutant(s), the transcript names {len(verdicts)} distinct")
    known = set(active)
    ids = {name.split("/")[0] for name in verdicts}
    gaps += [f"{where}: mutant '{n}' is not an active requirement" for n in sorted(verdicts) if n.split("/")[0] not in known]
    return gaps + [f"{where}: requirement {r} has no mutant" for r in active if r not in ids]


def verdict_gaps(where, folder, verdicts):
    """-> (gap lines, killed, ruled) from the last verdict of each name."""
    last = {n: v[-1] for n, v in verdicts.items()}
    gaps, ruled, rows = [], 0, None
    for name in sorted(last):
        if last[name] == "ANCHOR-MISSING":
            gaps.append(f"{where}: mutant '{name}' last verdict is ANCHOR-MISSING: the runner could not place it")
        elif last[name] == "COMPILE-ERROR":
            gaps.append(f"{where}: mutant '{name}' last verdict is COMPILE-ERROR: a mutant that does not compile proves no test")
        elif last[name] in ("SURVIVED", "TIMEOUT"):
            if rows is None:
                rows, more = rulings_check.rulings(folder)
                gaps += more
            row = next((r for r in rows if r["id"] == name and r["stage"] == "E4"), None)
            if row and row["ruling"] == "deferred" and row["severity"] in ("BLOCKER", "MAJOR"):
                gaps.append(f"{where}: mutant '{name}' last verdict is {last[name]} and is a {row['severity']} ruled deferred, so it is still open")
            elif row and row["ruling"] in RULED:
                ruled += 1
            else:
                why = f"ruled '{row['ruling']}'" if row and row["ruling"] else "has no 03-rulings.md row with Stage E4"
                gaps.append(f"{where}: mutant '{name}' last verdict is {last[name]} and {why}")
    return gaps, sum(v == "KILLED" for v in last.values()), ruled


def check(folder):
    """-> (gap lines, N, killed, ruled)."""
    where = os.path.join(folder, "evidence", "mutants.txt")
    declared, verdicts, gaps = read_transcript(where)
    active, more = active_requirements(os.path.join(folder, "01-requirements.md"))
    gaps += more
    if not verdicts:
        return gaps + [f"{where}: names no mutant"], declared or 0, 0, 0
    gaps += name_gaps(where, declared, verdicts, active)
    more, killed, ruled = verdict_gaps(where, folder, verdicts)
    return gaps + more, declared or 0, killed, ruled


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1 or args[0].startswith("-"):
        print("usage: mutant_check.py <batch>/<inc>", file=sys.stderr)
        return 2
    gaps, n, killed, ruled = check(args[0])
    for gap in gaps:
        print(f"MUTANT  {gap}")
    print("COUNTS " + json.dumps({"mutants": n, "killed": killed, "ruled": ruled}))
    print(f"mutant_check: {n} mutant(s), {killed} killed, {ruled} ruled, {len(gaps)} gap(s) · " + ("FAIL" if gaps else "PASS"))
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
