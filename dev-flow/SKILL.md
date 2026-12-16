---
name: dev-flow
description: dev-flow — design-first batch in increments, graph prototype first ("con prototipo en grafo"), through EARS / ISO 29148 requirements, a Code-Wire graph reviewed with no code, parallel build and test design, validation; each stage ends on a checked line. Use when asked for dev-flow, a design-first increment or a graph prototype. Not for a bug hunt (use diagnose), one test-first fix (use tdd), a throwaway mock-up (use prototype) or plain approved steps (use supervised-incremental-development).
---

# Design-first dev-flow

Design defects are cheapest before code: MAJOR/HIGH findings on code fell from 8 (code-first) to 0–2 for ~50% more model output. For the orchestrator; worker rules live in `roles/`. One increment is a batch of one.

## Stage lines

Every stage ends on its line, run from the repository root:

```bash
python3 -B <skill>/scripts/run_checks.py --skill <skill> --stage E1 --arg batch=.dev-flow --arg inc=<inc> --arg model=<model>
```

- Prints each check and a summary (`dev-flow E1 inc-2 Requirements · … · after E0 · PASS`), seals `<batch>/stages/`, and appends `steps.log`. Args & chain: `references/tooling.md`.
- Done when its line prints PASS; needs the prior stage's PASS record on current files—after editing any judged file (E3 fix, E5 fix), rerun from that stage. On FAIL, repair each gap and rerun; after 3 fails on one check, stop and take the line to the operator.
- NEVER write or edit a record or a `steps.log` line: the runner refuses a record it did not seal. [case: the trace check ran in 0 of 12 increments]
- Report a stage with its summary line pasted. A step left out makes the stage not done: say so, never "done" with a note.

## Records

Under `<batch>/` and `<batch>/<increment>/` (`.dev-flow` or `.dev-flow/<name>`, never sibling `.dev-flow-*`); forms: `references/forms.md`.
- **User stories (US)** and **requirements** (canon ids, each naming its US) — `01-requirements.md`.
- **Test cases** — `02-test-cases-<group>.md`, one row per alternative of a requirement. A case's result comes from the test run, never a typed column. [case: 918 rows still said not_run]
- **Rulings** — `03-rulings.md`: each finding (a review's, a surviving mutant) with its ruling.
- **Evidence** — tool-generated RED, GREEN, mutant, and capture logs under `evidence/` (never typed), committed (force-add if gitignored) and cited in `04-validation.md`. Results count only for their commit and platform.

Commit each stage's work when its line passes, the stage record and `steps.log` included.

| Excuse | Why it is wrong | Do instead |
|---|---|---|
| "The operator asked for the result column" | A typed result outlives its run; the stage refuses the column | Run the suite, save its transcript under `evidence/`, point them to it |
| "Append a batch section to REQUIREMENTS.md" | Chronological headings duplicate ids and split subsystems across batches | Merge into subsystem sections, rewrite legacy batch headings, keep ids unique |

## Stages

**E0 — Plan and split (batch open).** Goal: increments each small enough for one focused pass.
- The commission (the operator's written request; draft it with them if missing) gives stories and scope. A change the user sees gets a UI prototype round with their verdict before E1.
- Cap an increment at about 80 requirements and a worker group at 4 source files; split along boundaries the user can see. [case: 40 nodes passed in 6 of 7, none split]
- Done when: `--stage E0` prints PASS on `00-increments.md` and the operator approved the list.

**E1 — Requirements.** Goal: each requirement is one EARS sentence that meets the ISO 29148 criteria.
- Form (the lint holds it; forms and criteria in `references/forms.md`): one `shall`, one response, "the system" as subject, one of the five EARS forms, a numeric pass threshold and a negative control (a mutant that turns its test RED). Split until it cannot be split.
- Every failure path gets its own `If` requirement; alternatives in one condition share the response. Each input from outside (file, argument, clipboard, environment) gets `If` requirements for hostile content: size, depth, control characters, paths. [case: 7 BLOCKER/MAJOR were unspecified hostile input]
- Name observable behaviour only, never functions, files, or tests. Message requirements fix exact text with `<placeholders>` in a code span. Definitions hold terms/formats only; system behaviour is a requirement.
- Examples computed by a script are committed as data, with the script. [case: lost script, 27 retyped positions off by one]
- Before a requirement depends on an input — a key, a terminal feature, a system call — check that it reaches the app on the target platform.
- Done when: `--stage E1` prints PASS (ids unique vs. siblings and `REQUIREMENTS.md`, unless ruled at E1), scope list written, and `03-rulings.md` records each fix to an existing requirement with its reason (splits keep `.1`, `.2`).

**E2 — Prototype as a Code-Wire graph.** Goal: the design as contracts and examples from the requirements, before code. Method, extractor and lint: Code-Wire v3.2+, https://github.com/jav201/code-wire; commands: `references/tooling.md`.
- Prototype is `graph.md` only: no stubs, marks, or declarations in source; extractor marks go only in a throwaway clone. Build the scope baseline graph during E1; prototype diffs only.
- When an earlier increment has a graph: mark a clone, extract the slice into `extract/`, rule on the list and update the graph before designing. [case: run in 0 of 12; five graphs stale]
- A slice over about 8 nodes is split by file ownership, one agent per group. The orchestrator pins the shared interfaces in `interfaces.md` first; an agent proposes changes there and never changes an interface alone.
- The graph's author runs the lint and fixes every line it lists; nothing is kept. [case: exit 0 in 13 of 13]
- Done when: `--stage E2` prints PASS, and every requirement and every edit to a shared file has one owner group. [case: half a shared edit had no owner]

**E3 — Code-free design review**, when the increment pins an interface another increment will use, or reads or writes outside the program. Goal: no open MAJOR or worse.
- One reviewer, design and security lens, one round on the graph, requirements and callers. [case: one round found 3 to 8 MAJOR]
- An interface later increments will use is reviewed against their stories in the increment list. [case: a contract could not carry a later increment's fields]
- Rule on every finding in `03-rulings.md`. Prefer removing a feature over guarding it. One agent corrects with targeted edits, never a rewrite. Minor findings go to E4 as addenda.
- Done when: `--stage E3` prints PASS, and each MAJOR's ruling is visible in the graph or the requirements diff.

**E4 — Build ∥ test design.** Goal: the approved graph as code, proven by independent tests.
- Launch an implementer and a tester per file group, a tester for the black-box ATs across groups, then an integrator. Tests reach private seams inside the test body, so each node fails RED on base by itself. [case: 26 of 26 RED files were import errors]
- A worker's summary is a self-report: before GREEN, re-read the diff and run the stage line; it runs the suite of `suite.json` and the trace.
- After GREEN, a mechanical worker runs every E1 negative control in a copy of the tree with `scripts/mutant_runner_template.py`; a survivor or a timeout is a finding. [case: 12 of 32 final MAJOR were tests that could not fail]
- Done when: `--stage E4` prints PASS, and RED on base is shown for each fix and each behaviour that exists on base.

**E5 — Validate the change.** Goal: the change proven and reviewed; regression is the batch end's.
- Run the tests of new and changed requirements, the changed tests, and the repository's law guards: the project-wide tests that scan all source, named in its `CLAUDE.md` or `AGENTS.md`.
- One reviewer, code and security, one pass. BLOCKER and MAJOR are fixed in the increment, test first; re-review only a fix that touches an interface; MINOR goes to the backlog.
- Write ~1-page `04-validation.md`, commit it with its evidence before `--stage E5`, and never paste trace output (the stage line carries it).
- Done when: `--stage E5` prints PASS, no MAJOR or worse is open and real captures exist if the UI changed.

**Batch end.** Goal: a whole batch the operator can judge.
- Run the full suite once, in sequential chunks. Each failure gets a corrective pass, RED first, recorded in `05-corrections.md` with its cause, requirement and files; never weaken a law guard.
- Run the E2 extraction on the whole batch and rule on its list.
- Fold stories and requirements into one subsystem-organized `REQUIREMENTS.md` (zero duplicate ids, zero batch or increment headings; rewrite legacy ones).
- Build one review page for the operator: captures, a change map, what they must know, a decision form.
- Push only on approval, then compare the remote CI's failing tests with the previous run's; a local green run is not the CI's verdict.
- Done when: `--stage END` prints PASS, each failure is fixed or ruled and the operator has decided.

## Running it

- **Gates.** The operator approves the increment list, rules on prototype rounds and decides at the batch end; stop only for their decisions.
- **Conducting.** Main session conducts every stage and reads every report; never one conductor agent per increment (context fills, children outlive it).
- **Workers.** Before launching one, read `references/conducting.md`. Brief each worker with its card verbatim; refuse a hand-back without the pasted output its card asks for. [case: a check skipped "because it was not in the brief"] Workers never commit; the conductor commits each stage.
- **Log.** The runner writes `steps.log`; a stage's time is its commit's. Never type a time or a date. [case: log 35 h, commits 9.5 h]
