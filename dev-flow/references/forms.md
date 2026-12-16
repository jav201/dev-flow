# Record forms

One good example per file, for an invented gauge kit. Each stage check reads its file in a closed form: a line, a column or a word it cannot place is a gap, never skipped. The format reference of each file is the docstring of the script named beside it. Markdown files are plain text: no tag, comment, link or backslash outside a code span.

## `<batch>/00-increments.md` · E0 · `scripts/plan_check.py`

One table, exactly these five columns. Orders are 1..N, each once. `none` is an answer for the shared interfaces; an empty cell is not. Successive batches nest under `.dev-flow/<name>/` (`.dev-flow` for a single batch); sibling root folders named `.dev-flow-*` are refused (`REC-6`).

```markdown
# Increment plan

| Increment | Stories | Scope | Order | Shared interfaces |
|---|---|---|---|---|
| inc-1 | US-1, US-2 | The dial follows the reading and marks a bad one | 1 | none |
```

## `<batch>/<increment>/01-requirements.md` · E1 · `scripts/req_lint.py`

Stories first, each `**US-n.** As a …, I want …`, a blank line between them. A requirement is a table row or a block; both carry a statement, the story it serves, a pass threshold and a negative control. A withdrawn requirement keeps its id with `— Withdrawn` directly after it. The slice table maps each function to change to its requirements.

The five EARS forms, one `shall` each, "the system" as subject:

- Ubiquitous: `The system shall …` (always true)
- Event: `When <trigger>, the system shall …` (something happens; a command option is an event)
- State: `While <state>, the system shall …` (a lasting state of the system, never a property of the input)
- Unwanted: `If <condition>, then the system shall …` (a defect, a missing file, a bad argument)
- Optional: `Where <feature>, the system shall …` (a feature a build or configuration may leave out)

The ISO/IEC/IEEE 29148 criteria a reviewer reads each requirement against: necessary, appropriate, unambiguous, complete, singular, feasible, verifiable, correct, conforming.

```markdown
# Requirements, gauge kit, increment 1

## User stories

**US-1.** As an operator, I want the dial to follow the reading, so that I see the pipeline state.

**US-2.** As an operator, I want a bad reading marked, so that I do not trust it.

## Requirements

| Id | Requirement | Pass threshold | Negative control |
|---|---|---|---|
| R-GAUGE-001 | The system shall render the needle at the reading angle. [US-1] | >= 1 | a mutant that fixes the angle at zero |
| R-GAUGE-002 | When a reading arrives, the system shall update the dial. [US-1] | >= 1 | a mutant that skips the update |

### R-GAUGE-004 Invalid marks

- **Story:** US-2
- **Statement:** If a reading is out of range, then the system shall mark the gauge invalid.
- **Pass threshold:** 3/3 ranges
- **Negative control:** a mutant that accepts any range

## Slice

| Function | File | Requirements |
|---|---|---|
| render_needle | gaugekit/dial.py | R-GAUGE-001, R-GAUGE-002 |
| mark_invalid | gaugekit/marks.py | R-GAUGE-004 |
```

## `<batch>/<increment>/graph.md` · E2 · `scripts/graph_check.py`

The Code-Wire notation (its repository documents it). Every active requirement is named in `req:` by a node that has an `examples:` line; the Code-Wire lint must read every line.

```markdown
# Gauge kit graph

## Nodes

render_needle
req: R-GAUGE-001, R-GAUGE-002
in: float angle
out: float needle
func: turns the reading into a needle angle
examples: (T-1) angle `90` -> needle `90`
module: gaugekit/dial.py

mark_invalid
req: R-GAUGE-004
in: float value
out: bool invalid
func: marks a reading that is out of range
examples: (T-4) value `-1` -> invalid True
module: gaugekit/marks.py
```

When an earlier increment has a `graph.md`, the extractor's output sits in `<batch>/<increment>/extract/extract.json`, as the tool wrote it.

## `<batch>/<increment>/03-rulings.md` · E3, E4 · `scripts/rulings_check.py`

At most one table, exactly these five columns; free text around it. `Id`: `F-<n>` for a review finding, the requirement id (with `/<n>` when it has several) for a negative control. `Stage`: E1, E3, E4 or E5. `Severity`: BLOCKER, MAJOR or MINOR. `Ruling`: fixed, removed, rejected, deferred, or equivalent (a negative control only); empty means not ruled yet. `Where` may be empty only for MINOR. A review with no finding writes the line `E3: no findings.` and no E3 row.

```markdown
# Rulings, increment 1

| Id | Stage | Severity | Ruling | Where |
|---|---|---|---|---|
| F-1 | E3 | MAJOR | fixed | `gaugekit/dial.py` render_needle |
| F-2 | E3 | MINOR | rejected |  |
| R-GAUGE-004/1 | E4 | MINOR | equivalent | `gaugekit/marks.py` mark_invalid |
```

## `<batch>/<increment>/02-test-cases-<group>.md` · E4, E5 · `scripts/case_check.py`

Every table is a case table. Its header is exactly `Case | Example | Test | Full or partial`, in this order. No other column: a result comes from the test run and lives in its transcript. A requirement id is written only inside a table: a line outside the tables that names one (a heading too) is a gap.

```markdown
# Cases, core

| Case | Example | Test | Full or partial |
|---|---|---|---|
| R-GAUGE-001/1 | angle 90 | test_needle_angle | full |
| R-GAUGE-002/1 | reading 5 | test_dial_update | partial |
```

## `<batch>/<increment>/suite.json` · E4 · `scripts/suite_check.py`

The command that runs the increment's touched suites, as an argument list (no shell), with the project's interpreter. The stage runs it and needs exit 0 and a count of tests run. The file declares the form the count is read from and the one output stream the runner writes its result to (`stream`: unittest's default runner writes stderr, pytest stdout), and nothing else decides either; the other stream is not read for the count: `unittest` reads the status line that follows the last `Ran <n> tests in` line, `pytest` reads pytest's summary line (the last line of stdout), `line` reads one line `TESTS <n>`. A runner with another output is wrapped to print one line `TESTS <n>`, n = the tests that passed, and declared `line`; a line the suite itself prints is never read as the count of another form.

```json
{"argv": ["<project interpreter>", "-m", "unittest", "discover", "-s", "tests"], "form": "unittest", "stream": "stderr"}
```

## `<batch>/<increment>/evidence/mutants.txt` · E4 · `scripts/mutant_check.py`

Written by `scripts/mutant_runner_template.py`, never by hand: any other line is a gap. One name per negative control, the requirement id with `/<n>` when it has several; every active requirement has one. A survivor is closed by a later `KILLED` line for the same name (a re-run after the fix, appended) or by its row in `03-rulings.md` with stage E4.

```text
mutant-run: 3 mutant(s)
R-GAUGE-001: KILLED
    FAILED (failures=1)
R-GAUGE-002: KILLED
    FAILED (failures=1)
R-GAUGE-004/1: SURVIVED
    OK
```

## `<batch>/<increment>/04-validation.md` · E5 · `scripts/valid_check.py`

One optional title, then exactly these five sections, each title exactly its name, nothing else at heading level and nothing between the title and the first section. `Verdict` and `Review verdicts` start with `PASS`; `Mutant score` starts with `N/M`; `Runs` cites each evidence path in a code span; `Not run` says what was not run (`None.` is an answer). The record and every cited path are committed before the stage line runs. The trace output is not pasted here: to keep it, save it under `evidence/` and cite it in `Runs`.

```markdown
# Validation, increment 1

## Verdict

PASS

## Runs

Gauge suite green, transcript in `evidence/green.txt`.

## Mutant score

5/5 killed.

## Review verdicts

PASS, no open finding.

## Not run

The hardware panel was not exercised.
```

## `<batch>/05-corrections.md` · batch end · `scripts/end_check.py`

One entry per failure of the full suite: its cause, its requirement and the files changed (the trace reads the file names). A batch with no failure writes `No failures.`

## `<batch>/stages/` and `<batch>/steps.log`

Written by `scripts/run_checks.py` at every stage run: one sealed record per stage and increment (`E1-inc-1.json`) and one log line per run. Never written or edited by hand; commit them with the stage's work.

## `REQUIREMENTS.md` (the canon) · E1, END · `scripts/canon_check.py`

One repository-wide requirements document organized by subsystem or module (never by batch, increment, release or date). Every user story (`US-`) and requirement (`HLR-`, `LLR-`, `R-`) is defined once. At E1, new requirement ids must not collide with sibling increments or with existing formal definitions in `REQUIREMENTS.md` unless intentionally revised with an `E1` `fixed`/`removed` row in `03-rulings.md` (`E1-13`). At Batch end, fold every new story and active requirement into its subsystem section and rewrite any legacy chronological headings (`END-3`).

```markdown
# Gauge Kit — Canonical Requirements

## User stories

**US-1.** As an operator, I want the dial to follow the reading, so that I see the pipeline state.

**US-2.** As an operator, I want a bad reading marked, so that I do not trust it.

## Dial & Display

| Id | Requirement | Pass threshold | Negative control |
|---|---|---|---|
| R-GAUGE-001 | The system shall render the needle at the reading angle. [US-1] | >= 1 | a mutant that fixes the angle at zero |
| R-GAUGE-002 | When a reading arrives, the system shall update the dial. [US-1] | >= 1 | a mutant that skips the update |

## Validation Marks

### R-GAUGE-004 Invalid marks

- **Story:** US-2
- **Statement:** If a reading is out of range, then the system shall mark the gauge invalid.
- **Pass threshold:** 3/3 ranges
- **Negative control:** a mutant that accepts any range
```
