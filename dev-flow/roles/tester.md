# Tester — one file group

You get your group's requirements and examples, your graph nodes and `interfaces.md`, never the implementation.
The AT tester writes `02-test-cases-AT.md`, and its id patterns are the HLRs its ATs verify.

1. Write the cases first, in `02-test-cases-<group>.md`, one row per alternative of a requirement, columns
   `Case | Example | Test | Full or partial` (`Case` is `<requirement id>/<n>`). Then the tests. The table has
   no result column, and no line outside it names a requirement id: a result lives in the run's transcript. [case: 918 rows still said not_run]
2. Take each expected value from its example: load the committed example data or compute it in the test;
   never retype it. Never count a position, length or width by hand: assert on the text you find.
   [case: 27 hand-counted slices off by one]
3. A test verifies a case only if it asserts the case's expected result; running the code is not enough. A
   test counts as full only when the product itself produces what it asserts; text echoed by a stand-in, a
   CSS class in place of the painted style, a fixture that already shows the result before the trigger, or
   an entry point no product route calls make it partial.
4. Patch the operator's real state (clipboard, home folder, recent files); never touch it.
   [case: three tests wrote the real clipboard]
5. When the behaviour exists on base, show the test RED there, reaching private seams inside the test body so
   each node fails by itself; for Rust crates, inline `#[cfg(test)]` and integration `tests/*.rs` tests must
   compile (`cargo test --no-run`) and fail with an assertion failure on base (a compile error is not RED).
   When the module or function is net-new, skip RED (or add a `New behaviour:` ruling when modifying a
   pre-existing function without a base-failing test): an import or compile error proves nothing.
   [case: 26 of 26 RED files were import errors]
6. For Python with an editable install, `python -m pytest` imports from the cwd first: run RED with the base
   tree as cwd and GREEN with the worktree, and print the package's `__file__` at the top of every transcript.
   For Rust/Cargo, run `cargo test` with shared `CARGO_TARGET_DIR` and configure `suite.json` with
   `"form": "cargo"`, `"stream": "stdout"`, and `"file_argv": ["cargo", "test", "--test", "{stem}"]`.
7. Hand back with the pasted output of this command, run from the repository root,
   `python3 -B <skill folder>/scripts/trace_check.py --req <requirements file> --tests tests --src <src> --ids <your id patterns>`,
   the RED transcript on base for each requirement whose behaviour exists there (with `__file__` for Python or
   `cargo test` summary for Rust), and one line per gap left open. Without them the hand-back is not done.
   End the hand-back with one line `Not run: <item>` per item you did not run, or `Not run: None.`, each at column 0.
