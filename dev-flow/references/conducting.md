# Conducting workers

Read before launching a worker.

## Briefs

- Brief each worker with its card verbatim (text, or path when it reads files) plus only the increment's pointers: its files, requirement ids, graph nodes, `interfaces.md`, the skill folder, the requirements file, the group name and its id patterns, the base commit, the package and tests folders, and the test interpreter as an absolute path. [case: with an editable install, tests run in a worktree imported the main checkout]
- A worker with no card gets its stage's lines from `SKILL.md` verbatim.
- Refuse a hand-back without the pasted output its card asks for. [case: a check skipped "because it was not in the brief"]
- Workers never commit; the conductor commits each stage.
- Save each worker's final message as it came as `handback-<role>.md` in the increment folder and commit it with the increment; a conductor who builds alone writes `handback-conductor.md`. The hand-back check (E5) reads them.
- Never amend, rebase or reset a commit that holds a hand-back: it erases the versions the check reads. Correct a hand-back with a new commit.
- Paste the integrator's lines "for the next workers" into the next briefs (experimental).

## Parallel agents

- Parallel agents own disjoint files. Before launching an agent, stop whatever still writes in its worktree.
- Judge an agent finished by its process or the harness notice, never by its log.
- Every headless agent gets a timeout and a closed stdin; watch every long job for stalls.
- Change no source or scope during a long run.

## Models

- The strongest model class designs E1–E3, reviews, integrates and corrects.
- E4 implementation from the approved graph and mechanical work (mutant runs, records, captures) go one class down, always behind an independent tester or reviewer.
- When a model's work costs an extra pass or loses content, move that task up a class.
- Names, as of 2026-12 (they age; check before use): the strongest class is Opus; one class down is Sonnet, DeepSeek v4 Pro, Kimi K2.7 or K2.8.
