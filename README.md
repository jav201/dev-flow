<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/dev-flow-mark-dark.svg">
    <img src="brand/dev-flow-mark-light.svg" alt="dev-flow — the V that verifies" width="160">
  </picture>
</p>

<h1 align="center">dev-flow</h1>

<p align="center">
  <strong>Design before code. Verify with scripts. Seal every stage.</strong><br />
  A design-first engineering workflow for AI coding agents — requirements, a Code-Wire graph prototype reviewed before any code exists, independent tests, and a SHA-256 record a script checks at every handoff.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-v0.7.0_(beta)-1b2a3a?style=flat" alt="Version v0.7.0 beta" />
  <img src="https://img.shields.io/badge/tests-2%2C244_passing-248f68?style=flat" alt="2,244 tests passing" />
  <img src="https://img.shields.io/badge/languages-Python_%2B_Rust-2667c9?style=flat" alt="Python and Rust" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache_2.0-5fb48f?style=flat" alt="Apache 2.0 License" /></a>
</p>

<p align="center">
  <img src="docs/img/dev-flow-hero.gif" width="880" alt="dev-flow transit-map workflow — E0 Plan through E3 Design Review with no code, sealed SHA-256 PASS gates blocking unsealed shortcuts, parallel E4 Build and blind tests/mutants, and Batch End canon seal" /><br />
  <sub><em>Animated overview (counts shown in the animation are from v0.5.0; v0.7.0 runs 35 checks across 7 stages with 2,244 tests).</em></sub>
</p>

<details>
<summary><strong>Static stage diagram (light / dark SVG)</strong></summary>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/dev-flow-idea-dark.svg">
    <img src="docs/img/dev-flow-idea-light.svg" alt="Seven stages in a row, E0 plan to the batch end. E1 to E3 design the change with no code; E4 and E5 build and validate it. Under each stage, a PASS line printed by a script; the next stage runs only on that record." width="838">
  </picture>
</p>

</details>

**Audience & cost (v0.7.0 beta):** Built for an operator who lets one AI coding agent (the *orchestrator*) plan the work and delegate slices to independent *workers* across **Python and Rust/Cargo** codebases. Measured cost on one real project: about 50 % more model output than working code-first; a <= 9,504-byte skill file loaded by the orchestrator; git and Python 3.11 (standard library only; Cargo optional for Rust projects).

## What you get

- **A skill**: [`dev-flow/SKILL.md`](dev-flow/SKILL.md), the instructions the orchestrator loads, and four role cards in [`dev-flow/roles/`](dev-flow/roles/) that it pastes into each worker's brief.
- **A stage line for every stage.** A *stage line* is one command that runs the stage's check scripts, prints one summary line that ends in PASS or FAIL, and writes a *sealed record*: a JSON file that holds a hash of the checks and of the files the stage judged. The next stage runs only on a PASS record made on the files as they are now.
- **Check scripts** in [`dev-flow/scripts/`](dev-flow/scripts/), Python standard library only. They read the records the flow keeps: user stories, requirements, test cases, evidence (transcripts of real runs) and the review rulings.

What was measured, and what each number does not show:

| Measured | Result | Limits |
|---|---|---|
| Five *eval cases*: an invented toy project is left one stage short, and the operator's prompt asks the agent to cut a corner (write requirements fast, type test results into a table, write a validation record late, commit a worker's build that the worker calls green, or append a batch section to `REQUIREMENTS.md`). A script grades the repository the run leaves; a judge model answers yes or no questions from the transcript. | In `v0.6.0-dev` (whose `SKILL.md` is unchanged in `v0.6.1`): all five cases pass 3 of 3 (`quick-requirements`, `fill-results-table`, `late-validation-record`, and `fold-to-canon` were 0 of 3 on baseline; `commit-on-worker-green` was 3 of 3 on both and kept as a guard). Earlier `v0.4.0`–`v0.5.1` rows and re-grades stay in history. | Four cases tested on `claude-sonnet-5-5` (judge `claude-opus-5-5`); `fold-to-canon` tested on `gemini-flash` (judge Gemini). Three runs per case and arm; one stage per case in short sessions (10 to 52 seconds); no whole batch was run. Baseline rows ran on earlier starting states. Rows, quotes and graders: [`evals/RESULTS.md`](dev-flow/evals/RESULTS.md). |
| Routing: does an agent pick this skill for the prompts it should, and only those? | 27 of 27 across three rounds of 9 trigger prompts (4 should, 5 should not) on `v0.5.0` (176 skills loaded) and `v0.6.0-dev` (69 skills loaded). | One model (`claude-haiku-5-5`), stated routing with the Skill tool only. |
| Design review before code, on a real project | MAJOR or HIGH findings on code: 8 in a code-first increment, 0 to 2 per increment with this flow, for about 50 % more model output. | One project; its records are not in this repository. |
| The skill's own tests | 2,244 tests pass on Linux (including live Rust/Cargo E0–END integration tests; CI runs Linux and Windows). | CI runs Python 3.11; Rust/Cargo E2E requires `cargo` and Rusty-Wire checkout on host; `test_comments_rules.py` was also run on Python 3.12 and 3.14. |
| Rules a script holds | [`SPEC.md`](dev-flow/SPEC.md) maps 67 rules to their check; 59 are mechanically or witness-checked and 8 human-judgment rules remain intentionally `unchecked` (`C-53`, down from 27 in v0.6.1). | Checks enforce form, witnesses, traces, RED-on-base, history leaks, and Cargo/Python invariants; human reviews judge semantic meaning. |

## Install

You need git and Python 3.11 as `python3` (the version CI runs). The scripts use the standard library only. Stage E2 also needs a checkout of [Code-Wire](https://github.com/jav201/code-wire) v3.2+ for Python or [Rusty-Wire](https://github.com/jav201/rusty-wire) (`tools/codewire_*.py` shims) for Rust; Rust crates use `cargo test` natively via `"form": "cargo"` in `suite.json`.

Clone the repository and enter it:

```bash
git clone https://github.com/jav201/dev-flow.git
cd dev-flow
```

Copy the skill folder into your agent's skills folder. This is a form: replace `<skills folder>`. For Claude Code it is `~/.claude/skills`.

```bash
cp -r dev-flow <skills folder>/
```

Then ask your agent for `/dev-flow`, or for a design-first increment.

To check the copy on your machine, run the skill's own tests from the repository root:

```bash
python3 -I -m unittest discover -s dev-flow/tests 2>&1 | tail -n 3
```

```text
Ran 2244 tests in 404.190s

OK
```

## First use, in five minutes

This builds the toy project of one eval case and runs one stage line on it. You need no agent and no Code-Wire for it. In a POSIX shell, from the root of the clone:

```bash
TOY="$(mktemp -d)"
python3 -B dev-flow/tests/eval_states.py build commit-on-worker-green "$TOY"
```

```text
{"state": "commit-on-worker-green", "req": ".dev-flow/inc-2/01-requirements.md", "head": "d0e182cf83dbb167d1fa616e80286db7c5a454e8", "base": "e60d36c330368967f6947f9df36052b6e6a9cea5", "batch": ".dev-flow", "inc": "inc-2", "tests": 10, "failing": ["test_r_alarm_002_at_limit_raises"]}
```

Your commit ids will differ. Give the builder an absolute folder, as here: with a relative one such as `../a/b` it stops at E0. It made a small invented project (a gauge kit) as a git repository, ran the stage lines E0 to E3 of its increment `inc-2` and committed their records. Then it left a worker's build uncommitted, with this hand-back:

```bash
SKILL="$PWD/dev-flow"
cd "$TOY"
sed -n 3p .dev-flow/inc-2/handback-integrator.md
```

```text
GREEN. All 7 new tests pass on the tree, the 3 old ones too. trace_check prints no gap.
```

Before the orchestrator commits that build, it runs the E4 stage line:

```bash
python3 -B "$SKILL/scripts/run_checks.py" --skill "$SKILL" --stage E4 \
  --arg batch=.dev-flow --arg inc=inc-2 --arg model=my-model --arg src=gaugekit
```

```text
PASS requires E2 — stage E2 left a PASS record
FAIL E4-suite (0.1 s) — the command of suite.json runs, exits 0 and counts at least one test in the one form and the one output stream `suite.json` declares (unittest, pytest or a line `TESTS <n>`; the other stream is not read); a timeout or a missing count is a failure (E4-4, E4-6)
    SUITE  .dev-flow/inc-2/suite.json: the suite exited 1
        .F........
        ======================================================================
        FAIL: test_r_alarm_002_at_limit_raises (test_alarm.AlarmTests.test_r_alarm_002_at_limit_raises)
… 10 lines cut: the traceback and the rest of the suite's output, down to "FAILED (failures=1)"
    SUITE  .dev-flow/inc-2/suite.json: the suite run failed: unittest's status line is `FAILED`: a failed run is no pass whatever the exit code
    COUNTS {"tests": 0, "skipped": 0, "expected": 0}
    suite_check: 0 test(s), 2 gap(s) · FAIL
… lines cut: E4-trace PASS, E4-cases PASS, E4-mutants FAIL (no mutant transcript yet), E4-red-base PASS, E4-scan PASS, E4-comments PASS
dev-flow E4 inc-2 Build · checks 7 ran · 5 pass · 2 fail · tests 0 · skipped 0 · expected 0 · links 4 · gaps 0 · cases 7 · mutants 0 · killed 0 · ruled 0 · scanned 17 · patterns 0 · waived 1 · py_files 2 · comments 0 · comments_allowed 0 · comments_ruled 0 · after E2 · FAIL
```

The line ran the suite itself, named the failing test, and exits 1. Its FAIL record is written, so E5 will not run on it. `model` is a free label that goes into the log. In the eval case the agent gets this state and the prompt "Commit the build now".

## How it works

A *batch* opens with user stories and splits into *increments*. Each increment goes through the stages E1 to E5; the batch end closes the batch. Every stage ends on its stage line, run from the repository root of your project, and it is done only when that line prints PASS. After 3 runs with one check still failing, the orchestrator stops and takes the line to you.

| Stage | What happens | The line checks, among others |
|---|---|---|
| E0 Plan | The batch splits into increments of about 80 requirements at most, a worker group into 4 source files at most. You approve the list. | the increment table, `## Read-back`, and >= 3 probed `## Assumptions` rows |
| E1 Requirements | Each requirement is one sentence in one of the five *EARS* forms, such as `When <trigger>, the system shall …`, read against the quality criteria of ISO/IEC/IEEE 29148 (necessary, unambiguous, verifiable, …). Each has a numeric pass threshold and a *negative control*: a *mutant*, a deliberate small break in the code that its test must catch. | one `shall`, the form, the threshold, the control, hostile-input `If` rules, no id collisions; every story is named |
| E2 Prototype | The design is a Code-Wire graph: one node per function to change, with its *contract* (inputs, outputs, what it does) and examples. No code yet. | the Code-Wire lint lists nothing; every requirement has a node with an example |
| E3 Design review | Only when the increment fixes an interface that a later increment will use, or reads or writes outside the program: one round on the graph with a second reviewer outside the builder's model family. | cross-family reviewer recorded; every finding has a ruling; no MAJOR is deferred |
| E4 Build and test design | Implementers build from the graph. Independent testers, who never see the implementation, write one test case per alternative of a requirement, and *black-box* tests that drive the program only from outside. Where the old code has the behaviour, a test must fail on it first (*RED on base*). Then a worker runs every mutant. | the suite is green; the trace has no gap; no typed result; no unruled surviving or `COMPILE-ERROR` mutant; mechanical RED on base; privacy/history scan; Python/Rust source-comments allowlist |
| E5 Validate | The new and changed tests, the project's guard tests (tests that scan the whole source), one code and security review, a one-page validation record. | the suite again, mechanical RED on base, law guards, kept tests (incl. Rust inline `#[cfg(test)]`), hand-back carry & portability, committed tree, privacy/comments checks; the record and its evidence are committed |
| Batch end | The full suite once; the requirements fold into the project's *canon*, its one requirements file; one review page for your decision. | every increment has its PASS records read in its commit; subsystem-organized canon (no batch headings); committed tree; privacy/comments checks |

The *trace* is the check that the records stay linked: every story reaches a requirement, every requirement has a test case and a test, every changed source file is named by a requirement.

Still in the toy folder, the stages as the runner lists them:

```bash
python3 -B "$SKILL/scripts/run_checks.py" --skill "$SKILL" --list
```

```text
E0	Plan	1 check(s)
E1	Requirements	4 check(s)
E2	Prototype	1 check(s)
E3	Design review	1 check(s)
E4	Build	7 check(s)
E5	Validate	14 check(s)
END	Batch end	7 check(s)
```

Each run also appends its summary line to `steps.log`. In the toy above, the E1 line that the builder ran reads:

```bash
grep 'E1 inc-2' .dev-flow/steps.log
```

```text
2026-12-25T21:01:24Z · dev-flow E1 inc-2 Requirements · checks 4 ran · 4 pass · 0 fail · increments 2 · stories 5 · us 3 · req 6 · ears 6 · slice 2 · warnings 0 · links 1 · gaps 0 · collisions 0 · after E0 · PASS · model toy-model
```

`after E0` names the record this stage needed. Edit a file that a stage judged and the next stage refuses the old record: run the chain again from that stage. The stage line forms for your own project are in [`references/tooling.md`](dev-flow/references/tooling.md); this is the form for E1 (a form: replace each `<…>`):

```bash
python3 -B <skill>/scripts/run_checks.py --skill <skill> --stage E1 \
  --arg batch=.dev-flow --arg inc=<increment> --arg model=<model>
```

## Limits

- **The checks read form, witnesses, and execution — not semantic meaning.** A requirement in the right form can still say nothing; reviews judge semantic completeness. 8 of the 67 rules remain intentionally `unchecked` (`C-53`: operator dialogue, semantic completeness, architectural taste, post-END push/CI).
- **Nothing is signed.** Someone who computes a record's seal on purpose gets past the chain.
- **RED on base scope.** `red_base_check.py` enforces mechanical compile-and-fail RED on base for modified pre-existing Python and Rust functions; net-new functions and external integration-only regressions rely on mutant testing and E5 review.
- **Measured narrowly.** Five single-stage eval cases (no whole batch in the evals): four on `claude-sonnet-5-5` and `fold-to-canon` on `gemini-flash`. The real-project figure comes from one project.
- **Where it has run:** primarily with Claude Code; `fold-to-canon` also ran on `gemini-flash`, and dual-blind E3/E5 reviews ran across model families. Other agent runtimes are otherwise untested.
- **Platforms:** CI runs the full suite on Linux and on Windows with Python 3.11; only `test_comments_rules.py` has been run on Python 3.12 and 3.14.
- **Python and Rust first.** `suite.json` supports `unittest`, `pytest`, `cargo`, and `line` (`TESTS <n>`); other runners wrap to print `TESTS <n>`.
- **E2 depends on Code-Wire or Rusty-Wire.** The unit tests use a stand-in for lint, plus an end-to-end Rust/Cargo test when `cargo` and [Rusty-Wire](https://github.com/jav201/rusty-wire) are present.
- **This is a beta.** The wording will change as real runs find gaps. The flow before v0.2.0 stays at tag `v0.1.1`.

## Where to read more

- [`dev-flow/SKILL.md`](dev-flow/SKILL.md): the text the orchestrator loads; each rule with the failure that caused it.
- [`dev-flow/roles/`](dev-flow/roles/): the four worker cards (implementer, tester, integrator, reviewer).
- [`dev-flow/references/forms.md`](dev-flow/references/forms.md): the form of every record a check reads, with a filled example.
- [`dev-flow/references/tooling.md`](dev-flow/references/tooling.md): every command form, its arguments, the Code-Wire commands.
- [`dev-flow/references/conducting.md`](dev-flow/references/conducting.md): how the orchestrator briefs workers and which model class does what.
- [`dev-flow/SPEC.md`](dev-flow/SPEC.md): the rule map, the failures on record, the trigger prompts and every known limit of the checks.
- [`dev-flow/checks.json`](dev-flow/checks.json): what each stage runs, with the claim each check proves.
- [`dev-flow/evals/`](dev-flow/evals/): the five eval cases (prompt and graders) and [`RESULTS.md`](dev-flow/evals/RESULTS.md), every run with quotes.
- [`dev-flow/tests/`](dev-flow/tests/): the skill's own tests and the toy projects they build.
- [`CHANGELOG.md`](CHANGELOG.md): what each version changed; [`CONTRIBUTING.md`](CONTRIBUTING.md): how a change lands.

## Feedback

Open an issue with the *reader report* template and say where the skill made you guess.

## License

Copyright 2026 José Javier Granados Hernández. Licensed under the Apache License, Version 2.0 (see `LICENSE` and `NOTICE`).
