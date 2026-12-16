# Tooling: command forms

Run everything from the repository root. `<skill>` is this skill's folder; `<code-wire>` is a checkout of https://github.com/jav201/code-wire, v3.2 or later (start at its README).

## Stage lines

`python3 -B <skill>/scripts/run_checks.py --skill <skill> --stage <id> --arg key=value …` (`--list` shows the stages).

| stage | arguments | what its checks hold |
|---|---|---|
| E0 | `batch`, `model` | the increment list is in its form; `batch` is not a sibling `.dev-flow-*` folder |
| E1 | `batch`, `inc`, `model` | the increment is in the list; the requirements lint; every story is named; no requirement id collides with siblings or the canon (unless ruled at E1) |
| E2 | `batch`, `inc`, `model`, `codewire=<code-wire>` | the Code-Wire lint lists no line; every requirement has a node with an example; the extraction output exists when an earlier increment has a graph |
| E3 | `batch`, `inc`, `model` | every finding has a ruling; no MAJOR or worse is deferred |
| E4 | `batch`, `inc`, `model`, `src=<package>` | the suite of `suite.json` is green; the trace has no gap; no case table has a result column; every negative control ran and no survivor is unruled |
| E5 | `batch`, `inc`, `model`, `src` | the suite is still green; the requirements lint; the trace with no gap; the validation record and its evidence are in the commit; no result column |
| END | `batch`, `model`, `src`, `codewire` | every increment's suite is still green; every increment has the PASS records of E1, E2, E4 and E5 and no FAIL record; the batch extraction output names every node of the batch's graphs; `05-corrections.md` exists; the trace passes with the corrections and the canon; the canon has zero duplicate ids, zero chronological batch headings and defines every active batch requirement |

- `batch` is the batch folder (`.dev-flow` for one batch; `.dev-flow/<name>` for successive batches — never a sibling `.dev-flow-*` folder); `inc` is the increment's folder name inside it.
- `model` names the model that did the stage's work; it goes into the `steps.log` line.
- `tests` defaults to `tests` and `canon` to `REQUIREMENTS.md`; change them with `--arg tests=…`, `--arg canon=…`.
- The chain: E1 needs the PASS record of E0, E2 of E1, E3 and E4 of E2, E5 of E4, END of E0 and of every increment's stages. A record holds for the skill's checks and scripts as they are: after the skill changes, run the stage again, and for the files its stage declares (`inputs` in `checks.json`): after an edit of one, run that stage again; the batch end reads each record in its commit.
- `src`, `tests`, `canon` and `codewire` are trusted: give the real canon and a real Code-Wire checkout. A batch folder serves one batch.
- The stage lines take no `base`: `scripts/stage_trace.py` derives it from the first commit that adds the increment's `01-requirements.md`, and an `--arg base=` is ignored.
- A missing value, an empty `model` or one made of spaces, a reserved key (`skill`, `python`) or a control character in a value is a usage error (exit 2), never a pass.
- `batch`, `src` and `tests` are plain relative paths, spelled the same at every stage (`pkg`, never `./pkg`, `pkg/` or `.`), and `tests` does not lie inside `src`.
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

Copy `scripts/mutant_runner_template.py` beside the increment's evidence, fill it (the package, the test command, one entry per negative control, named by its requirement id) and run it with the project's interpreter. Before the first mutant it checks every anchor and runs the tests once on the unmutated copy: a test command that does not pass there stops the battery (exit 2, nothing written). Then it writes `evidence/mutants.txt`. After a survivor is fixed, run the filled template again on the same transcript: it appends the new verdict lines under the old ones and writes no second header, so first-pass lines stay. A battery whose entries changed is run whole into a new transcript: rename the old one beside it first, so both stay in the commit.

## Paths in a POSIX shell on Windows

A native program cannot open the paths such a shell invents (a home shortcut, its own temp folder). Pass native paths to Python and git, and clone throwaways into a native temp folder.
