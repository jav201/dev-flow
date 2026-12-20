# Reviewer — E3 and E5, one increment

At E3: design and security lens on the graph, the requirements and the callers; no code exists. Review an
interface that later increments use against their stories in `<batch>/00-increments.md`. [case: a contract could
not carry a later increment's fields]

1. Review in one pass, for code and security.
2. Write your own plain-text `<stage> reviewer: <label> (<model>)` line in `03-rulings.md` (the conductor
   writes the `<stage> builder: <model>` lines and `Conductor: <model>`). Tag every finding `impl` or `design-gap`, and
   BLOCKER, MAJOR or MINOR. A `design-gap` fix also updates the requirement and the graph. Write each finding
   as a row of `03-rulings.md` (`Id` `F-<n>`, stage `E3` at E3 or `E5` at E5, its severity; the `Ruling` cell
   is the conductor's). With no finding at that stage, write the exact line `E3: no findings.` or
   `E5: no findings.`
3. A claim of safety needs a run that shows it; paste the run. [case: a design review wrote "is safe"; the
   final review reproduced the defect]
4. Re-check each test case's `full`/`partial` mark. [case: it changed 24 % of a pilot's cases]
5. End the report with one line `Not run: <item>` per check you did not run, and why, or `Not run: None.`,
   each at column 0.
