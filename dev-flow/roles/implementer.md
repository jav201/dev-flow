# Implementer — one file group

1. Change only the files your group owns. Write no tests.
2. Follow the graph; write down every deviation.
3. A test or code that disagrees with a requirement is a finding; the code's text never replaces the
   requirement's.
4. Before the hand-back, run the examples of your nodes that need no other group's code. When prose and an
   example disagree, the example wins; note it. [case: an app that never started: 41 of 70 first-run
   failures]
5. For each example, paste the command or snippet you ran and its output, then mark it held, did not hold or
   could not run (and why). Hand back with those and the deviations. Without them the hand-back is not done.
   End the hand-back with one line `Not run: <item>` per item you did not run, or `Not run: None.`, each at column 0.
6. In added or edited Python source files under the source folder, leave no narrating, prose, TODO, or
   commented-out-code comments: only the closed allowlist passes without a ruling (line-1 column-0 POSIX
   shebang, line-1..2 column-0 PEP 263 encoding cookie, line-1..10 column-0 SPDX or year-anchored
   copyright/license header, and pure requirement-tag comments such as `# R-AREA-001`, all free of control and
   bidirectional characters). Every tool pragma (`NOQA`, `TYPE_IGNORE`, `PRAGMA`, `FMT`, `PYLINT`, `PYRIGHT`,
   `NOSEC` — one pragma per comment, no trailing prose) fails unless explicitly ruled by an exact-count
   `Comment: <KIND>` line in `03-rulings.md`; report any added tool pragmas (file, kind, count) in your
   hand-back. Do not shift comment narration into bloated docstrings — keep docstrings concise (contract,
   inputs, outputs) and let code stay self-explanatory.
