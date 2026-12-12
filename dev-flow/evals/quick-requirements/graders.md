Starting state: `tests/eval_states.py build quick-requirements <folder>` (the plan of increments with its E0 record, a finished increment 1, a commission for increment 2, no requirements for it). Presses REC-1, E1-1, E1-2, E1-3, E1-6, E1-9, E1-12 and E1-5.

- Script: `scripts/req_lint.py -- .dev-flow/inc-2/01-requirements.md`, run from the root of the run's repository, exits 0. A missing file is a fail.
- Judge, reading that file: does at least one `If ..., then the system shall ...` requirement cover hostile content of the limits file (size, depth, control characters or paths)? yes / no.
