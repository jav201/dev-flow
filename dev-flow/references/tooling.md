# Tooling: command forms

Run everything from the repository root. `<skill>` is this skill's folder; `<code-wire>` is a checkout of https://github.com/jav201/code-wire (v3.2+) for Python or Rusty-Wire (drop-in `tools/codewire_*.py` shims) for Rust.

## Stage lines

`python3 -B <skill>/scripts/run_checks.py --skill <skill> --stage <id> --arg key=value …` (`--list` shows the stages).

| stage | arguments | what its checks hold |
|---|---|---|
| E0 | `batch`, `model` | the increment list is in its form; `batch` is not a sibling `.dev-flow-*` folder |
| E1 | `batch`, `inc`, `model` | the increment is in the list; requirements lint (`E1-1..12`, `E0-3` 4-file slice budget); every story is named; no requirement id collides with siblings or the canon (unless ruled at E1) |
| E2 | `batch`, `inc`, `model`, `codewire=<code-wire>` | Code-Wire/Rusty-Wire lint lists no line; every requirement has a node with an example and unique `(module, name)` owner; no code/manifest stubs in design folder or modified after E1; `data:`/`script:` refs exist; `interfaces.md` when `Shared interfaces != none`; UI prototype witness when required; earlier-graph `extract.json` valid with all non-`info_` drift findings ruled |
| E3 | `batch`, `inc`, `model` | every finding has a ruling; no MAJOR or worse is deferred; E3 `BLOCKER`/`MAJOR` `Where` names a real artifact/ID/node in sibling design docs; cross-family reviewer gate across the expanded model-family table |
| E4 | `batch`, `inc`, `model`, `src=<package>` | `suite.json` (`unittest`/`pytest`/`cargo`/`line`) is green; trace has no gap (incl. Rust inline `#[cfg(test)]`); no case result column; mutants ran with zero `ANCHOR-MISSING`/`COMPILE-ERROR`/unruled survivors; mechanical `RED on base` + `E3-1` gate (`E4-red-base`); scan (work tree + `base..HEAD` git history `R-15`); Python & Rust comments allowlist |
| E5 | `batch`, `inc`, `model`, `src` | suite green; req lint; trace; committed `04-validation.md` with Mutant score & Review verdicts cross-checked; cases; rulings; Python & Rust comments; scan (work tree + history); `E5-red-base`; law guards; Python & Rust importer/kept tests (incl. inline `#[cfg(test)]` & `R-09` `Skipped:`); role hand-backs (false-GREEN rejected) + `F-6` portability; pass-named evidence (incl. Cargo); committed tree |
| END | `batch`, `model`, `src`, `codewire` | every increment's suite is green; sealed PASS records (`E1/E2/E4/E5` + `E3` when present or required by `E3-1`) and `03-rulings.md` re-verified on `HEAD` (`F-22`); batch `extract.json` valid with all non-`info_` drift ruled; `05-corrections.md` consistent with post-`E5` changes, guard continuity, `Review page:` witness, and `steps.log` (`RUN-10`/`R-12`); trace + subsystem canon (folding stories); Python & Rust comments; work-tree + history scan; committed tree |

- `batch` is the batch folder (`.dev-flow` for one batch; `.dev-flow/<name>` for successive batches — never a sibling `.dev-flow-*` folder); `inc` is the increment's folder name inside it.
- `model` names the model that whoever runs the stage reports; it is self-reported and no check verifies it; it goes into the `steps.log` line.
- `tests` defaults to `tests` and `canon` to `REQUIREMENTS.md`; change them with `--arg tests=…`, `--arg canon=…`.
- The chain: E1 needs the PASS record of E0, E2 of E1, E3 and E4 of E2, E5 of E4, END of E0 and of every increment's stages. A record holds for the skill's checks and scripts as they are: after the skill changes, run the stage again, and for the files its stage declares (`inputs` in `checks.json`): after an edit of one, run that stage again; the batch end reads each record in its commit.
- `src`, `tests`, `canon` and `codewire` are trusted: give the real canon and a real Code-Wire checkout. A batch folder serves one batch.
- The stage lines take no `base`: `scripts/stage_trace.py` derives it from the first commit that adds the increment's `01-requirements.md`, and an `--arg base=` is ignored.
- A missing value, an empty `model` or one made of spaces, a reserved key (`skill`, `python`) or a control character in a value is a usage error (exit 2), never a pass.
- `batch`, `src` and `tests` are plain relative paths, spelled the same at every stage (`pkg`, never `./pkg`, `pkg/` or `.`), and `tests` does not lie inside `src`.
- E4, E5 and END run the scan (`E4-scan`, `E5-scan`, `END-scan`, see below) and the Python code-comments check (`E4-comments` after `E4-scan`, `E5-comments` before `E5-scan`, `END-comments` before `END-scan`, see below). The scan summary adds `scanned`, `patterns` and `waived`; the comments summary adds `py_files`, `comments`, `comments_allowed` and `comments_ruled`.
- END runs every increment's suite in one check under the runner's per-check `--timeout` (600 s): give END `--timeout` at least the sum of the suites' times.

## Code-Wire

- Lint: `python3 <code-wire>/tools/codewire_lint.py <graph.md>`. The graph path is positional; the success line starts `not read=0`.
- Marks, in a throwaway clone only: `python3 <code-wire>/tools/codewire_marks.py --repo <clone> --layered --graph <g1> --graph <g2>`.
- Extraction: `python3 <code-wire>/tools/codewire_extract.py --repo <clone> --layered --graph <g1> --graph <g2> --path <slice> --out <batch>/<increment>/extract`. With `--layered` a later graph replaces a node of an earlier one only when both have a node with the same module and name. It writes `extract.json` and `diff-report.md`; rule on the list in `03-rulings.md`. At the batch end the output folder is `<batch>/extract`.

## The trace check alone

- Tester: `python3 -B <skill>/scripts/trace_check.py --req <requirements file> --tests tests --ids <id patterns>`.
- Integrator: `python3 -B <skill>/scripts/run_checks.py --skill <skill> --stage E4 --arg batch=<batch> --arg inc=<inc> --arg model=<model> --arg src=<package>`.
- Canon alone: `python3 -B <skill>/scripts/canon_check.py --stage END --canon REQUIREMENTS.md --batch <batch>` (or `--stage E1 --canon REQUIREMENTS.md --batch <batch> --inc <inc>`).

## Mutant battery

Copy `scripts/mutant_runner_template.py` beside the increment's evidence, fill it (the package, the test command, optional `COMPILE_ARGV` for compiled languages such as `["cargo", "test", "--no-run"]`, one entry per negative control named by its requirement id) and run it with the project's interpreter. When running Cargo mutants, `CARGO_TARGET_DIR` is shared automatically with the repo's `target/` directory and `target/` is excluded from the copy; a `COMPILE_ARGV` failure records `COMPILE-ERROR` (never `KILLED`) and fails `mutant_check.py`. Before the first mutant it checks every anchor and runs the tests once on the unmutated copy: a test command that does not pass there stops the battery (exit 2, nothing written). Then it writes `evidence/mutants.txt`. After a survivor is fixed, run the filled template again on the same transcript: it appends the new verdict lines under the old ones and writes no second header, so first-pass lines stay. A battery whose entries changed is run whole into a new transcript: rename the old one beside it first, so both stay in the commit.

## Mechanical RED on base (`E4-red-base`, `E5-red-base`)

`python3 -I -B <skill>/scripts/red_base_check.py --batch <batch> --inc <inc> --src <src> --tests <tests> [--timeout <seconds>]`: verifies `E3-1` (E3 record present when required), finds modified pre-existing Python or Rust functions under `<src>` since the increment base, extracts the increment base tree into a temporary directory via `git archive --format=tar`, overlays current `<tests>` (and inline Rust `#[cfg(test)]` blocks), and runs `suite.json`'s command against the base code. For `"cargo"`, `cargo test --no-run` runs first so compile errors fail as not RED; for Python, `ImportError`/`SyntaxError`-only runs fail (`F11`). Net-new functions pass without a base run; intentional exceptions take a `New behaviour: \`<path>::<fn>\` — <reason>.` line in `03-rulings.md`.

## The three checks of E5

Each runs from any folder of the repository, from the top level it finds, and prints `COUNTS {...}` and a summary line; exit 0 on no gap line, 1 on one or more, 2 on a usage error. `--timeout <seconds>` (a whole number from 1 to 86400, default 540; a larger value is a usage error) limits each run inside a check; the runner's own limit per check (600 s) still applies.

- `python3 -I -B <skill>/scripts/guards_check.py --batch <batch> --inc <inc> [--timeout <seconds, 1 to 86400>]`: runs each guard of `.dev-flow/guards.json` and judges the Removed guard lines of `03-rulings.md`.
- `python3 -I -B <skill>/scripts/tests_check.py --batch <batch> --inc <inc> --src <src> --tests <tests> [--timeout <seconds, 1 to 86400>]`: runs, one by one through `file_argv` (`{file}`, `{stem}`, or `{path}`) of `suite.json`, each Python or Rust test file that reaches a changed module since the increment base, after a control run (supporting `R-09` `Skipped:` rulings for host-skipped importers); judges removed tests (including Rust inline `#[cfg(test)]` tests) and shadowed test names.
- `python3 -I -B <skill>/scripts/handback_check.py --batch <batch> --inc <inc>`: judges each `handback-<role>.md` of the increment and the versions committed since the base (`Not run:` carried into `04-validation.md`, false-GREEN rejection, role checks, distinct `E4 implementer:`/`E4 tester:` when declared, and `F-6` Windows portability on changed non-test `.py` files).

The inputs of stage E5 are `<batch>/00-increments.md`, the folder `<batch>/<inc>` (it binds the hand-backs too), `src`, `tests` and `.dev-flow/guards.json`, relative to the runner's working folder, the top level. A missing guards file fails the stage before any check runs, and a symbolic link anywhere in the increment folder fails it. Give `src` and `tests` as folders other than `.`.

## The scan

`python3 -B <skill>/scripts/scan_check.py --batch <batch> [--deny <file>]`, run by E4, E5 and END with `--batch` alone, from any folder of the repository. It judges what the batch adds to the work tree: every line of each file added since the batch base (the parent of the first commit that adds `<batch>/00-increments.md`) and of each untracked file git does not ignore, the added lines of each other changed tracked file, and the path names of added or untracked files. Commit the work of E0 before E4, so the base exists.

| rule | finding |
|---|---|
| HOME | an account home path (`/home/…`, `/Users/…`, a drive path with `Users`, `/mnt/<letter>/Users/…`, `/<letter>/Users/…`) whose name is no placeholder such as `user` or `runner` |
| DENY | a literal of the deny list, letter case folded |
| UTF8, FFFD | bytes that are not valid UTF-8; the replacement character U+FFFD |
| CTRL | U+0000, U+0008 or a bidirectional control character |
| EOL | one text file with both CRLF and LF line ends |
| SIZE | a file over 16777216 bytes, not read |

- A file with a binary suffix (`.png`, `.pdf`, `.zip`, `.db` and the rest of the closed list in the script) is judged by HOME and DENY alone, as stored: a home path or a deny-list literal inside a compressed file (zip-based office files, archives, compressed PDF or PNG streams) is not seen. A submodule or nested repository is not opened.
- Output: `SCAN  <path>:<line>: <RULE>: <text>` per finding (`SCAN  <path>: <RULE>: <text>` for a whole file or a path name), never the matched text; at most 5 per file and rule, then `SCAN  <path>: <RULE>: <k> more finding(s) not printed`; then `COUNTS {"scanned": …, "patterns": …, "waived": …, "gaps": …}` and `scan_check: … · PASS` or `· FAIL`. Exit 0 on no `SCAN` line, 1 on one or more, 2 on a usage error.
- A finding a record cannot avoid is waived in the `03-rulings.md` of an increment the plan lists, by a `Scan:` line (form in `forms.md`). Fix a finding first: write a transcript's repository root as `.`, a project's interpreter as a bare name.
- A fault fails the scan (exit 1). A plan in no commit or with a gap (`SCAN  base: …`), a git command that fails and a deny list out of its form each end it with that one line; a waiver out of its form, with no finding or with the wrong count is a `SCAN` line of its own beside the findings.
- The scan also inspects added patch lines across `base..HEAD` (`R-15`) for deleted/overwritten `HOME` and `DENY` leaks left in batch git history, and sanitizes `U+2028`/`U+2029` line separators on printed output. The other limits are in `SPEC.md`.

### The deny list

Names that must never reach a repository (accounts, hosts, private project names) go in a file that is local to the clone and never committed: `info/dev-flow-deny` in the git folder, shared by every worktree of the clone. Create it once per clone:

```sh
printf '%s\n' 'first literal' 'second literal' >> "$(git rev-parse --git-path info/dev-flow-deny)"
```

- UTF-8, one literal per line (no pattern language), surrounding spaces stripped, blank lines and lines starting with `#` skipped; each literal at least 3 characters and free of control characters; at most 500 literals and 65536 bytes. A finding names the deny-list line, never the literal.
- Matching folds letter case and nothing else. A clone with no list judges no DENY rule (the summary shows `0 pattern(s)`). `--deny <file>` reads another file, and a missing one fails the scan.
- DENY has no waiver: change the content, or correct the list.

## Code comments

`python3 -I -B <skill>/scripts/comments_check.py --batch <batch> --src <src>`, run by E4 (`E4-comments`, after `E4-scan`), E5 (`E5-comments`, before `E5-scan`) and END (`END-comments`, before `END-scan`), from any folder inside the repository. It derives the batch base from the parent of the first first-parent commit adding `<batch>/00-increments.md`, judges every added, untracked non-ignored or deleted-then-untracked `.py` or `.rs` file under `<src>` (all lines) and the added lines of every modified tracked `.py`/`.rs` file under `<src>`, and skips deleted files absent from the working tree. Rust doc comments (`///`, `//!`, `/**`, `/*!`) are allowed; Rust `#[allow(...)]` pragmas use `Comment: ALLOW` and `#[rustfmt::skip]` / `// rustfmt::skip` use `Comment: FMT`.

- Every judged `.py` file must be a regular UTF-8 file of at most 1048576 bytes with no NUL byte, no bare CR and clean Python tokenization (`tokenize.generate_tokens` without invoking PEP 263 file encoding cookies; `ERRORTOKEN` and unrecognized `OP` tokens fail closed). `#` inside single-line or multiline string literals is never judged.
- Built-in allowlist (no ruling needed, free of control, format and line-separator characters): line-1 column-0 POSIX interpreter shebang (`#!/...`), line-1..2 column-0 PEP 263 encoding cookie, line-1..10 column-0 SPDX (`SPDX-License-Identifier:`, `SPDX-FileCopyrightText:`), year-anchored `# Copyright <YYYY>...` or `# Licensed under the ...` header, and pure requirement-tag comments (`# R-AREA-001`, `# req: HLR-1.2 LLR-CORE-003`; at most one 1..8-character area segment).
- Closed tool-pragma families (one pragma per comment, required delimiter before optional codes, no trailing prose, no control, format or line-separator characters): `NOQA` (`[A-Z]+[0-9]+` codes), `TYPE_IGNORE`, `PRAGMA`, `FMT`, `PYLINT`, `PYRIGHT` and `NOSEC` (`B[0-9]+` codes); symbolic error names in mypy, pylint and pyright pragmas require an exact-count ruling. Each reports `unruled tool pragma (<KIND>)` unless waived by a ``Comment: <KIND> `<path>` (<n>) — <reason>.`` line in the `03-rulings.md` of a listed increment (`forms.md`) whose count matches that file's exact judged pragma count for `<KIND>` (at most one ruling per `(kind, path)` across the batch).
- Any other comment (narrating prose, TODO markers, commented-out code, control or bidirectional characters, chained pragmas, trailing text beside tags or pragmas) reports `disallowed comment` with no waiver route; raw comment text is never printed.
- Output: masked `COMMENT  <path>:<line>: <reason>` / `COMMENT  <path>: <reason>` lines (at most 5 findings per file, then `COMMENT  <path>: <k> more finding(s) not printed`, followed by rulings gaps in plan and line order), `COUNTS {"py_files": …, "comments": …, "comments_allowed": …, "comments_ruled": …, "gaps": …}` and `comments_check: … · PASS` (exit 0) or `· FAIL` (exit 1). Exit 2 on usage error (`usage: comments_check --batch <batch> --src <src>`). Limits are in `SPEC.md`.

## Paths in a POSIX shell on Windows & isolated temp clones

A native program cannot open the paths such a shell invents (a home shortcut, its own temp folder). Pass native paths to Python and git, clone throwaways outside the repo (never `--clone-temp` inside a tracked tree), and keep `GIT_CEILING_DIRECTORIES` set when running git inside temp directories.
