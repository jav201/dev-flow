# Record forms

One good example per file, for an invented gauge kit. Each stage check reads its file in a closed form: a line, a column or a word it cannot place is a gap, never skipped. The format reference of each file is the docstring of the script named beside it. Markdown files are plain text: no tag, comment, link or backslash outside a code span.

## `<batch>/00-increments.md` · E0 · `scripts/plan_check.py`

Regular file of at most 1048576 bytes holding exactly two tables (any third table is a gap). Table 1 holds the five closed increment columns (orders 1..N, each once; `none` is an answer for shared interfaces, an empty cell is not). `## Read-back` appears once with no whole-value placeholder line outside code spans and at least one plain-text line of at least 5 alphabetic words. `## Assumptions` appears once with Table 2 directly under it (only blank lines between heading and header `Assumption | Probe | Observed output | Verdict | Ruling`) and at least 3 rows: each Assumption holds at least 3 alphabetic words (not a placeholder); Probe holds a non-placeholder code span of at least 2 visible characters or a relative `path:line` citation; Observed output is non-empty, not a whole-value placeholder or bare rubber-stamp (`ok`, `yes`, `checked`, `verified`, `confirmed`) outside code spans, and holds a digit, code span or relative `path:line`; Verdict is `TRUE`, `FALSE` or `UNDECIDABLE`; on `FALSE` or `UNDECIDABLE`, Ruling is non-empty, not a prefix placeholder (`none` fails) and holds at least 3 alphabetic words (on `TRUE`, empty and `none`/`n/a` are allowed). Successive batches nest under `.dev-flow/<name>/` (`.dev-flow` for a single batch); sibling root folders named `.dev-flow-*` are refused (`REC-6`).

```markdown
# Increment plan

| Increment | Stories | Scope | Order | Shared interfaces |
|---|---|---|---|---|
| inc-1 | US-1, US-2 | The dial follows the reading and marks a bad one | 1 | none |

## Read-back

This increment updates the gauge dial needle to follow each reading and marks out-of-range readings as invalid without changing any external interface.

## Assumptions

| Assumption | Probe | Observed output | Verdict | Ruling |
|---|---|---|---|---|
| The dial helper returns the angle unchanged today | `gaugekit/dial.py:1-2` | `return angle` at line 2 | TRUE | none |
| Out-of-range check lives in marks module | `gaugekit/marks.py:1-2` | `return value < 0` at line 2 | TRUE | none |
| Dial wraps angles over 360 already | `python3 -c "import gaugekit.dial as d; print(d.render_needle(450))"` | `450` (no modulo wrap) | FALSE | Add modulo wrapping in `render_needle` during increment 1. |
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

**Outside-input hostile-content rule (`E1-5`, `scripts/hostile.py`, regular file <= 1048576 bytes):** if any active requirement statement (story bracket stripped) names a word or phrase from the closed surface vocabulary (never the Slice table), the file must hold either at least one active unwanted-event requirement (`If <condition>, then the system shall …`) naming both a surface word and a hostile-content word or phrase in its `If` condition only (never the response clause) in both markup readings, or a plain-text per-id waiver covering each unwaived surface requirement. A statement pairing a surface word with an input verb from the closed input-verb list is never waived, and naming an id that is not an active surface requirement is a failure.

- **Closed surface vocabulary (case-insensitive, whole words/phrases):** `file`, `files`, `path`, `paths`, `argument`, `arguments`, `clipboard`, `clipboards`, `environment`, `environments`, `url`, `urls`, `stdin`, `input`, `inputs`, `standard input`, `folder`, `folders`, `directory`, `directories`, `upload`, `uploads`.
- **Closed hostile-content vocabulary (case-insensitive, whole words/phrases; a word joined by a hyphen to a letter or digit, as in an id token, never counts; everyday words `limit`, `size`, `byte`, `length`, `depth`, `nesting`, `escape`, `ansi`, `encoding`, `UTF-8` and bare comparators count only inside the listed phrases, never on their own):** `oversized`, `limit` and `limits` only directly after `size`, `byte`, `length`, `depth`, or `line` (singular or plural), `too large`, `too long`, `outside the`, `control char`, `control chars`, `control character`, `control characters`, `nul`, `null byte`, `null bytes`, `escape sequence`, `escape sequences`, `escape char`, `escape chars`, `escape character`, `escape characters`, `escape code`, `escape codes`, `ansi escape`, `ansi escapes`, `not`, `not valid`, `invalid`, or `non-` before `UTF-8` or `encoding`, each bound comparator with the units that fit it and a positive ASCII number from 1 (leading digit `1` to `9`, optional `,`, `.`, or `_`, optional space before the unit: `more than`, `greater than`, `larger than`, `exceed`, or `exceeds` with `byte`, `bytes`, `KiB`, `MiB`, `GiB`, `KB`, `MB`, or `GB`; `longer than`, `more than`, or `greater than` with `chars` or `characters`; `deeper than` with `levels`), a comparator (`larger than`, `longer than`, `deeper than`, `greater than`, `more than`, `exceed`, or `exceeds`) before `the`, `its`, or `a`, an optional modifier word (letters or hyphens), and `limit`, `maximum`, or `cap`, `malformed`, `non-printable`, `traversal`, `traversals`, `symlink`, `symlinks`, and parent-directory token `..` only as a whole path segment (never `1..N`, id ranges, or ellipsis `...`). Declared limit: a listed phrase used in its ordinary sense (`outside the`, `too long`, `too large`, `traversal`, `symlinks`, `nul`, `..`) or a byte or character count in a business rule still satisfies E1-5; the E3 review is the backstop.
- **Closed input-verb list (case-insensitive, whole words; blocks waiver):** `read`, `reads`, `reading`, `open`, `opens`, `opened`, `opening`, `load`, `loads`, `loaded`, `loading`, `import`, `imports`, `imported`, `importing`, `parse`, `parses`, `parsed`, `parsing`, `accept`, `accepts`, `accepted`, `accepting`, `receive`, `receives`, `received`, `receiving`, `given`, `take`, `takes`, `took`, `taken`, `taking`.
- **Waiver line form (false positives only, plain text at column 0, closed alphabet, reason non-placeholder of >= 3 alphabetic words with no form of `trust`):** `E1-5: no outside input in <id>[, <id>] — <reason>.`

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

An example computed by a script is committed as data, with the script. [case: lost script, 27 retyped positions off by one]

When an earlier increment has a `graph.md`, the extractor's output sits in `<batch>/<increment>/extract/extract.json`, as the tool wrote it.

## `<batch>/<increment>/03-rulings.md` · E3, E4, E5 · `scripts/rulings_check.py`

Regular file of at most 1048576 bytes; at most one table, exactly these five columns; free text around it. At E3 and E5, plain-text role lines at column 0 (outside fences and tables) name that stage's builders, the conductor and the stage reviewers:

- `<stage> builder: <model>` (`E3 builder: <model>` or `E5 builder: <model>`) — one line per distinct builder model of that stage (a **builder** is each model that wrote files under review at that stage: requirements and graph at E3, source code and tests at E5; each stage reads only its own builder lines, repeating the same model in a stage is a gap, and a bare `Builder:` line without a stage is a gap).
- `Conductor: <model>` — one line naming the conductor model (no stage; more than one is a gap).
- `<stage> reviewer: <label> (<model>)` — one line per reviewer of that stage (`E3` or `E5`); `<label>` is not a placeholder; reviewer lines of the other stage are ignored.

Any text or field line whose prefix before the first `:` consists of one or two tokens and holds a character outside the closed alphabet is a gap (write role lines in plain ASCII). Each `<model>` maps by the lowercased segment after the last `/` against the closed family prefix table (`claude`, `gemini`, `openai`/`gpt`/`o1`/`o3`/`o4`/`o5`, `deepseek`, `kimi`, `qwen`, `llama`/`meta`, `mistral`/`codestral`, `grok`, `cohere`/`command`; alphabetic prefixes allow a following digit; unlisted families fail closed). At least one `<stage> reviewer` must match the conductor's family, and for each `<stage> builder` family at least one `<stage> reviewer` must belong to another family.

Table columns: `Id` (`F-<n>` for a review finding, the requirement id with optional `/<n>` for a negative control), `Stage` (`E1`, `E3`, `E4` or `E5`; `(Id, Stage)` unique), `Severity` (`BLOCKER`, `MAJOR` or `MINOR`), `Ruling` (`fixed`, `removed`, `rejected`, `deferred`, or `equivalent` for a negative control only; empty means not ruled yet), `Where` (empty only for `MINOR`). At E3 or E5, every row of that stage must have a ruling, with no `BLOCKER` or `MAJOR` ruled `deferred` or lacking `Where`; a review with no finding at that stage writes the exact plain-text line `E3: no findings.` or `E5: no findings.` and no row of that stage.

A scan finding that cannot be removed is waived here, in the record of an increment the plan lists (`scripts/scan_check.py`, E4, E5 and END): a plain-text line at column 0, outside fences and tables, ``Scan: <RULE> `<path>` (<n>) — <reason>.`` `<RULE>` is HOME, UTF8, FFFD, CTRL, EOL or SIZE (DENY has no waiver); `<path>` is the exact repository-relative path, no glob; `<n>` is how many findings of that rule the file holds, printed or not (1 for EOL and SIZE), with no leading zero; the reason holds at least 3 alphabetic words, is no placeholder and ends in a period. The scan fails on a `Scan:` line in any other shape (indented, in a list or a quote, any letter case), on a waiver that matches no finding and on a wrong count. `rulings_check.py` passes such a line without judging it.

A tool pragma in a judged Python (`.py`) or Rust (`.rs`) source file under the source folder is ruled here, in the record of an increment the plan lists (`scripts/comments_check.py`, E4, E5 and END): a plain-text line at column 0, outside fences and tables, ``Comment: <KIND> `<path>` (<n>) — <reason>.`` `<KIND>` is one of the eight closed pragma families (`NOQA`, `TYPE_IGNORE`, `PRAGMA`, `FMT`, `PYLINT`, `PYRIGHT`, `NOSEC`, and Rust `ALLOW` for `#[allow(...)]`; Rust doc comments `///`, `//!`, `/**`, `/*!` are allowed without a ruling); `<path>` is the canonical repository-relative forward-slash path (non-empty, no leading `/`, `\`, `..`, `*`, `?`, `[`, `.` or `./`); `<n>` is the exact count of judged tool-pragma findings of `<KIND>` in that file with no leading zero; the reason holds at least 3 alphabetic words in both markup readings, is no placeholder and ends in a period. At most one `Comment:` ruling per `(kind, path)` is allowed across the batch. Disallowed comments (prose, TODO, commented-out code, control or bidirectional characters, chained pragmas) have no ruling route. The check fails on a `Comment:` line in any other shape (indented, in a list or a quote, any letter case), on a duplicate `(kind, path)` ruling, on a ruling matching zero pragmas of `<KIND>` and on a wrong count. `rulings_check.py` passes such a line without judging it.

Additional plain-text column-0 ruling and witness lines accepted in `03-rulings.md` (all reasons non-placeholder with `>= 3` alphabetic words ending in a period):

- `E1-7: <id> — <reason>.` / `E1-11: <id> — <reason>.` — waive message-literal (`E1-7`) or platform-assumption (`E1-11`) checks for one requirement id.
- `Budget: <N> files — <reason>.` — waive the `> 4` distinct source-file slice limit (`E0-3`) when not split by a `Group` column.
- `Extract: <key> — <reason>.` — rule a non-`info_` drift finding in `extract.json` (`E2-3`, `END-2`; alternative to `extract/RULING.md`).
- `UI prototype: `<path>` — <direction>.` or `UI prototype: waived — <reason>.` — witness or waive the pre-code UI prototype (`E0-2`).
- `New behaviour: `<path>::<fn>` — <reason>.` — waive mechanical `RED on base` for a modified pre-existing function (`E4-1`, `E4-5`).
- `Skipped: `<path>` — <reason>.` — waive a host-skipped importer test file (`R-09`).
- `Portability: `<path>` — <reason>.` — waive an intentional platform-only Python module (`F-6`).
- `Retry: <stage> [<inc>] — <hypothesis>.` — document a root-cause hypothesis after `>= 3` consecutive `FAIL`s in `steps.log` (`R-12`).
- `E4 implementer: <id>` / `E4 tester: <id>` — optional role declarations; when both are present they must differ.

```markdown
# Rulings, increment 1

E3 builder: gemini-flash

E5 builder: gemini-flash

Conductor: claude-opus-5-5

E3 reviewer: design-security (claude-opus-5-5)

E5 reviewer: code-security (claude-opus-5-5)

Scan: HOME `docs/routes.md` (2) — the web routes name example folders on purpose.

Comment: NOQA `gaugekit/dial.py` (1) — sibling import follows local path setup.

| Id | Stage | Severity | Ruling | Where |
|---|---|---|---|---|
| F-1 | E3 | MAJOR | fixed | `gaugekit/dial.py` render_needle |
| F-2 | E3 | MINOR | rejected |  |
| R-GAUGE-004/1 | E4 | MINOR | equivalent | `gaugekit/marks.py` mark_invalid |
| F-3 | E5 | MINOR | fixed | `gaugekit/dial.py` render_needle |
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

The command that runs the increment's touched suites, as an argument list (no shell), with the project's interpreter or build runner. The stage runs it and needs exit 0 and a count of tests run. The file declares the form the count is read from and the one output stream the runner writes its result to (`stream`: unittest's default runner writes stderr, pytest stdout, cargo stdout or stderr), and nothing else decides either; the other stream is not read for the count: `unittest` reads the status line that follows the last `Ran <n> tests in` line, `pytest` reads pytest's summary line (the last line of stdout), `cargo` sums every `test result: ok. <n> passed; 0 failed; ...` line across all Cargo test targets (failing if any target fails or fails to compile), `line` reads one line `TESTS <n>`. A runner with another output is wrapped to print one line `TESTS <n>`, n = the tests that passed, and declared `line`; a line the suite itself prints is never read as the count of another form. Write the interpreter as a bare name (`python3`, `cargo`) or a path relative to the repository root, never an absolute path under an account home folder: the scan reads this file and flags such a path.

```json
{"argv": ["<project interpreter>", "-m", "unittest", "discover", "-s", "tests"], "form": "unittest", "stream": "stderr", "file_argv": ["<project interpreter>", "-m", "unittest", "discover", "-s", "tests", "-p", "{file}"]}
```

The key `file_argv` is optional in the suite check and needed by the tests check (E5) when a test file imports a changed module. It is the command that runs one test file: a list of non-empty strings with no control character, and one placeholder written once, `{file}` (the base name of the test file), `{stem}` (the filename without extension, e.g. `["cargo", "test", "--test", "{stem}"]` for Rust integration tests), or `{path}` (its path from the repository top level); write `{path}` when two test files share a base name/stem or a name holds `*`, `?` or `[`. The items of `argv` refuse control characters too, the line break included: code passed with `-c` goes on one line, its statements joined by `;`. A `{path}` command such as `-m unittest {path}` finds the file from the working folder, so it runs without `-I` (isolated mode leaves the working folder off the import path).

## `.dev-flow/guards.json` · E5 · `scripts/guards_check.py`

The repository's law guards, run by the guards check from the top level as argument lists with no shell: a JSON object with exactly the key `guards`, a list of objects with exactly the keys `name` (`[a-z0-9-]{1,40}`, once), `argv` (non-empty strings, no control character), `form` (`unittest`, `pytest` or `line`) and `stream` (`stdout` or `stderr`; `stdout` for `pytest`). A guard passes on exit 0 and a count of at least one test in its form. `{"guards": []}` declares none; a missing file fails the check.

```json
{"guards": [{"name": "word-rules", "argv": ["<project interpreter>", "-m", "unittest", "discover", "-s", "tests", "-p", "test_word_rules.py"], "form": "unittest", "stream": "stderr"}]}
```

A guard of the file at the increment base that is gone or runs another `argv` needs a line in the increment's `03-rulings.md`, plain text at column 0, outside fences and tables, in the form of the scan waiver (the reason holds at least 3 alphabetic words, is no placeholder and ends in a period); the same holds for a test of a test file removed since the base:

```text
Removed guard: `<name>` — <reason>.
Removed: `<path>::<Class>.<test name>` — <reason>.
```

A line of either form that names nothing removed, and a line that starts `Removed:` or `Removed guard:` and is out of form, fails the check.

## `<batch>/<increment>/handback-<role>.md` · E5 · `scripts/handback_check.py`

One file per worker, `<role>` matching `[a-z0-9-]{1,40}`: the worker's final message as it came, committed with the increment. It holds at least one line `Not run: <item>` at column 0 for each item the worker did not run, or the line `Not run: None.`. Each item other than `None.` must occur, as written, in the `Not run` section of `04-validation.md`; so must the lines of every earlier committed version of a hand-back, a deleted one included.

## `<batch>/<increment>/evidence/mutants.txt` · E4 · `scripts/mutant_check.py`

Written by `scripts/mutant_runner_template.py`, never by hand: any other line is a gap. One name per negative control, the requirement id with `/<n>` when it has several; every active requirement has one. A last verdict of `ANCHOR-MISSING` or `COMPILE-ERROR` (emitted when `COMPILE_ARGV` fails on compiled languages such as Rust/Cargo) always fails the check. A survivor is closed by a later `KILLED` line for the same name (a re-run after the fix, appended) or by its row in `03-rulings.md` with stage E4.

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

One optional title, then exactly these five sections, each title exactly its name, nothing else at heading level and nothing between the title and the first section. `Verdict` and `Review verdicts` start with `PASS`; `Mutant score` starts with `N/M`; `Runs` cites each evidence path in a code span; `Not run` says what was not run (`None.` is an answer). The record and every cited path are committed before the stage line runs. The trace output is not pasted here: to keep it, save it under `evidence/` and cite it in `Runs`. A transcript names the repository root as `.`, written so by the command that writes the transcript and never edited by hand afterwards; the scan judges transcripts too.

```markdown
# Validation, increment 1

## Verdict

PASS

## Runs

Gauge suite green, transcript in `evidence/green.txt`.

## Mutant score

3/3 killed.

## Review verdicts

PASS, no open finding.

## Not run

The hardware panel was not exercised.
```

## `<batch>/05-corrections.md` · batch end · `scripts/end_check.py`

One entry per failure of the full suite: its cause, its requirement and the files changed (the trace reads the file names). A batch with no failure writes `No failures.` (refused if source or test files changed after the final `E5` record). Optional HTML review witness: `Review page: `<path.html>`` (must be a committed non-empty `.html` file `<= 5 MiB`).

## `<batch>/stages/` and `<batch>/steps.log`

Written by `scripts/run_checks.py` at every stage run: one sealed record per stage and increment (`E1-inc-1.json`) and one log line per run. Never written or edited by hand; commit them with the stage's work.

## The committed tree · E5, END · `scripts/tree_check.py`

At stage E5 and at the batch end, every path git lists other than the stage's own record fails, the step log included, and so do an ignored file below the batch folder and an index flag (`assume-unchanged`, `skip-worktree`). Commit the evidence and the earlier stage records before E5, and run the stage from the repository top level. A stage record is never removed: commit it, even when its run failed. The step log is listed like any file: commit it with the fix before a rerun, so that the line of a failed run is in history. The check prints the path and a state word, never the way out; one way out per state:

- `untracked`: commit it, or remove it; outside the batch folder, ignore it in a committed `.gitignore`. A stage record: commit it.
- `added` (an intent-to-add file included): commit it, or run `git restore --source=HEAD --staged --worktree <path>`, which removes it.
- `modified`: commit it, or restore it from HEAD with the same command. Do not remove it (a removed tracked file is `deleted`) and do not ignore it (an ignore rule does not hide a tracked file). A stage record changed by a later run: commit it, never restore it over that run. The step log grown by a run: commit it, with the fix after a failed run; never restore it from HEAD, which drops the lines of the runs since the last commit.
- `deleted`: commit the removal, or restore it from HEAD. A deleted stage record or step log: restore it from HEAD, never commit its removal.
- `conflict`: resolve it, then commit it.
- `ignored`: change the ignore rule so that it no longer hides the file, then commit it (`git add` refuses an ignored path without `-f`), or remove it. A stage record or the step log: un-ignore and commit, never remove.
- `hidden`: clear the flag with `git update-index --no-assume-unchanged <path>` or `git update-index --no-skip-worktree <path>`; the file is then listed by its own state.

## Pass-named evidence · E5 · `scripts/evidence_check.py`

A file below the increment folder is named as a pass when its path (folders and base name, letters lowered, cut into runs of letters) holds a word of `green`, `passed`, `passing` and none of `red`, `fail`, `failed`, `failing`. Such a file must hold no failed run: no unittest status line `FAILED (...)`, no pytest summary reporting one failed or error item. The check names the file and the line. Fix: save the passing run alone in the file, or rename the file or its folder so that it no longer claims a pass. A pass-named file that is not UTF-8 text of at most 1048576 bytes with no NUL byte cannot be judged: save the run as such text, or rename it.

## `REQUIREMENTS.md` (the canon) · E1, END · `scripts/canon_check.py`

Regular file of at most 16777216 bytes (16 MiB; single-increment records stay capped at 1048576 bytes / 1 MiB). One repository-wide requirements document organized by subsystem or module (never by batch, increment, release or date). Every user story (`US-`) and requirement (`HLR-`, `LLR-`, `R-`) is defined once. At E1, new requirement ids must not collide with sibling increments or with existing formal definitions in `REQUIREMENTS.md` unless intentionally revised with an `E1` `fixed`/`removed` row in `03-rulings.md` (`E1-13`). At Batch end, fold every new story and active requirement into its subsystem section and rewrite any legacy chronological headings (`END-3`).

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
