---
name: dev-flow
description: dev-flow — design-first batch in increments, graph prototype first ("con prototipo en grafo"), through EARS / ISO 29148 requirements, a Code-Wire graph reviewed with no code, parallel build and test design, validation; each stage ends on a checked line. Use when asked for dev-flow, a design-first increment or a graph prototype. Not for a bug hunt (use diagnose), one test-first fix (use tdd), a throwaway mock-up (use prototype) or plain approved steps (use supervised-incremental-development).
---

# Design-first dev-flow

Design defects are cheapest before code: MAJOR/HIGH code findings fell from 8 (code-first) to 0–2 for ~50 % more output. For the orchestrator; worker rules are in `roles/`. One increment is a batch of one.

## Stage lines

Every stage ends on its line, run from the repository root:

```bash
python3 -B <skill>/scripts/run_checks.py --skill <skill> --stage E1 --arg batch=.dev-flow --arg inc=<inc> --arg model=<model>
```

- Prints check lines and a summary (`dev-flow E1 inc-2 Requirements · … · after E0 · PASS`), seals `<batch>/stages/`, appends `steps.log`; arguments and chain: `references/tooling.md`.
- Done means PASS on current files and the prior stage's PASS record; after editing a judged file (E3/E5 fix), re-run from that stage. On FAIL, fix each gap and re-run; after 3 failed runs of one check, stop and take the line to the operator.
- NEVER write or edit a record or a `steps.log` line: the runner refuses a record it did not seal. [case: the trace check ran in 0 of 12 increments]
- Report a stage with its summary line pasted. A step left out makes the stage not done: say so, never "done" with a note.

## Records

Under `<batch>/` and `<batch>/<increment>/` (`.dev-flow` or `.dev-flow/<name>`, never sibling `.dev-flow-*`); forms: `references/forms.md`.
- **User stories (US)** and **requirements** (canon ids, each naming its US) — `01-requirements.md`.
- **Test cases** — `02-test-cases-<group>.md`, one row per alternative of a requirement. A case's result comes from the test run, never a typed column. [case: 918 rows still said not_run]
- **Rulings** — `03-rulings.md`: each finding (a review's, a surviving mutant) with its ruling.
- **Evidence** — RED, GREEN, mutant and capture transcripts under `evidence/`: tool-generated, never typed, committed (force-add if gitignored), cited in `04-validation.md`, valid only for their commit and platform.

Commit each stage's work when its line passes, the stage record and `steps.log` included.

| Excuse | Why it is wrong | Do instead |
|---|---|---|
| "The operator asked for the result column" | Typed results outlive their run; the stage refuses it | Run the suite, save transcript under `evidence/`, point to it |
| "The input is trusted" | Sources drift and carry hostile bytes; `E1-5` refuses trust waivers | Add an active `If` naming the surface and its hostile content |
| "Append a batch section to REQUIREMENTS.md" | Batch headings duplicate ids and split subsystems | Merge into subsystem sections with unique ids |

## Stages

**E0 — Plan and split (batch open).** Goal: increments each small enough for one focused pass.
- Commission (operator's request; draft it with them if missing) gives stories and scope. User-visible changes get a UI prototype round and verdict before E1.
- Write `## Read-back` and `## Assumptions`: >= 3 rows, each probed, with observed output, a verdict and, unless `TRUE`, a ruling (`references/forms.md`).
- Cap an increment at ~80 requirements and a worker group at 4 source files; split along user-visible boundaries. [case: 40 nodes passed in 6 of 7, none split]
- Done when: `--stage E0` prints PASS on `00-increments.md` and the operator approved the list.

**E1 — Requirements.** Goal: each requirement is one EARS sentence meeting ISO 29148.
- Form (held by lint; forms and 29148 criteria in `references/forms.md`): one `shall`, one response, "the system" subject, one EARS form, numeric pass threshold, negative control (mutant turning its test RED). Split until atomic.
- Every failure path gets its own `If` requirement; alternatives in one condition share the response. Each outside input (file, argument, clipboard, environment) gets `If` requirements for hostile content: size, depth, control characters, paths. `E1-5` holds it; a waiver names ids, for a word naming no input (`references/forms.md`). [case: 7 BLOCKER/MAJOR were unspecified hostile input]
- Statements name observable behaviour, never the function, file or test. Message requirements fix exact text, `<placeholders>` in a code span. Definitions hold terms and formats only; system behaviour is a requirement.
- Examples computed by a script are committed as data, with the script. [case: lost script, 27 retyped positions off by one]
- Before depending on an input (key, terminal feature, system call), check that it reaches the app on the target platform.
- Done when: `--stage E1` prints PASS (ids unique across siblings and canon unless ruled at E1), scope list is written, and `03-rulings.md` records each fix to an existing requirement with its reason (splits keep `<parent>.1`, `.2`).

**E2 — Prototype as a Code-Wire graph.** Goal: the design as contracts and examples, before code. Method, extractor and lint: Code-Wire v3.2+ (https://github.com/jav201/code-wire); commands: `references/tooling.md`.
- Graph only (`graph.md`): no source stubs, marks or declarations; extractor marks only in a throwaway clone. Build the in-scope baseline graph in E1; the prototype writes only differences.
- When an earlier increment has a graph: mark a clone, extract the slice into `extract/`, rule on the list and update the graph before designing. [case: run in 0 of 12; five graphs stale]
- Split slices over ~8 nodes by file ownership, one agent per group. Pin shared interfaces in `interfaces.md` first; agents propose changes there, never solo.
- The graph's author runs the lint and fixes every line it lists; nothing is kept. [case: exit 0 in 13 of 13]
- Done when: `--stage E2` prints PASS, and every requirement and every edit to a shared file has one owner group. [case: half a shared edit had no owner]

**E3 — Code-free design review**, when the increment pins an interface another increment will use, or reads or writes outside the program. Goal: no open MAJOR or worse.
- Design/security review, one round on graph, requirements and callers: a conductor-family reviewer and one outside every builder's family. [case: one round found 3 to 8 MAJOR]
- An interface later increments use is reviewed against their stories in the plan. [case: a contract could not carry a later increment's fields]
- Name builder, conductor and reviewers in `03-rulings.md` and rule on every finding. Prefer removing a feature over guarding it. One agent applies targeted edits, never a rewrite. MINOR goes to E4 as addenda.
- Done when: `--stage E3` prints PASS, and each MAJOR's ruling is visible in the graph or the requirements diff.

**E4 — Build ∥ test design.** Goal: the approved graph as code, proven by independent tests.
- Launch an implementer and a tester per file group, a tester for the black-box ATs across groups, then an integrator. Tests reach private seams inside the test body, so each node fails RED on base by itself. [case: 26 of 26 RED files were import errors]
- A worker's summary is a self-report: before GREEN, re-read the diff and run the stage line (suite and trace).
- After GREEN, a mechanical worker runs all E1 negative controls on a tree copy via `scripts/mutant_runner_template.py`; any survivor or timeout is a finding. [case: 12 of 32 final MAJOR were tests that could not fail]
- Done when: `--stage E4` prints PASS, and RED on base is shown for each fix and each behaviour that exists on base.

**E5 — Validate the change.** Goal: the change proven and reviewed; regression is the batch end's.
- Run new/changed requirement tests, changed tests, and repo law guards (project-wide source scans named in `CLAUDE.md`/`AGENTS.md`).
- Code/security review, one pass, reviewers as at E3; `03-rulings.md` names builder, conductor, reviewers and rulings. Fix BLOCKER/MAJOR in the increment, test first; re-review only interface fixes; MINOR to backlog.
- Write ~1-page `04-validation.md`, committed with its evidence before the stage line; never paste trace output (the line carries it).
- Done when: `--stage E5` prints PASS, no MAJOR or worse is open and real captures exist if the UI changed.

**Batch end.** Goal: a whole batch the operator can judge.
- Run the full suite once in sequential chunks. Each failure gets a RED-first fix logged in `05-corrections.md` (cause, requirement, files); never weaken a law guard.
- Run the E2 extraction on the whole batch and rule on its list.
- Fold stories and requirements into one `REQUIREMENTS.md` by subsystem: unique ids, no batch or increment headings (rewrite legacy ones).
- Build one review page for the operator: captures, a change map, what they must know, a decision form.
- Push only on approval, then compare remote CI failures with the previous run; local green is not CI's verdict.
- Done when: `--stage END` prints PASS, each failure is fixed or ruled and the operator has decided.

## Running it

- **Gates.** The operator approves the increment list, rules on prototype rounds and decides at the batch end; stop only for their decisions.
- **Conducting.** Main session conducts every stage and reads every report; never one conductor agent per increment (context fills, children outlive it).
- **Workers.** Before launching one, read `references/conducting.md`. Brief each worker with its card verbatim; refuse a hand-back without the pasted output its card asks for. [case: a check skipped "because it was not in the brief"] Workers never commit; the conductor commits each stage.
- **Log.** The runner writes `steps.log`; a stage's time is its commit's. Never type a time or a date. [case: log 35 h, commits 9.5 h]
