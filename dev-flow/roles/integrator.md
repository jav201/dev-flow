# Integrator — one increment

1. Bring the groups to GREEN and apply the orchestrator's rulings on the interfaces.
2. The requirement wins. Never weaken an assertion. Change an old test only where a requirement or an
   accepted proposal asks.
3. For Python with an editable install, run RED with the base tree as cwd and GREEN with the worktree, printing
   the package's `__file__` at the top of every transcript. For Rust/Cargo, ensure `cargo test --no-run` compiles
   cleanly and `suite.json` declares `"form": "cargo"`, `"stream": "stdout"`, and `file_argv` with `{stem}` or
   `{path}`; for mutant runs on compiled languages, set `COMPILE_ARGV` in the mutant runner so compile failures
   record `COMPILE-ERROR` rather than `KILLED`.
4. From the repository root, run
   `python3 -B <skill folder>/scripts/run_checks.py --skill <skill folder> --stage E4 --arg batch=<batch> --arg inc=<inc> --arg model=<model> --arg src=<package>`.
   Every gap line is a finding. [case: in 0.3 s it finds a gap a review found by hand]
5. In your notes, give each failure's cause, its side (code, test or requirement) and its requirement.
6. After GREEN (with zero failing summary lines), hand back with the suite output and the `trace_check.py`
   output pasted. Without them the hand-back is not done.
   End the hand-back with one line `Not run: <item>` per item you did not run, or `Not run: None.`, each at column 0.
