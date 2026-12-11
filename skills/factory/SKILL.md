---
name: factory
description: Build one feature in a factory repo - spec checked by script against the learned spec traps, human approval, hidden scenarios written and run by separate locked sessions, symptoms-only feedback, results file - with every failed pass logged so repeats become spec rules. Triggers on /factory, "build this feature", "spec this", "start the feature", "run the scenarios", in a repo made by /new-repo.
---

# factory

One feature, from spec to results. The point is not more passes, it is fewer: every failed pass is
logged with its cause, and `/wrap` turns a cause seen twice into a line in
`wiki/known-issues/spec-traps.md`, which the next spec must answer up front.

Hard rules: no implementation file before the spec passes `spec_check.py` and a person has approved it;
never read the hidden scenarios folder (the repo denies it; do not work around the deny); no git
actions.

## 1. Spec
1. Read `wiki/known-issues/spec-traps.md`, the repo's `CLAUDE.md` and the architecture files the
   feature builds on. Read the ticket and any meeting notes the wiki has for it.
2. Copy `specs/_spec-template.md` to `specs/<ticket>-<slug>.md` and fill every section. Every trap
   gets a line: where the spec covers it, or n/a and why.
3. `python3 factory/spec_check.py <repo>/specs/<ticket>-<slug>.md` from the workspace root. It logs
   each run as a spec pass. Fix what it prints; when the fix teaches something a later spec could get
   wrong too, note the cause for step 5.
4. Show the spec to the person. They write their name and date under `## Approval`. Nothing else
   starts before that.

## 2. Hidden scenarios
`python3 factory/run_scenarios.py write <repo> <ticket>`. A separate session reads the approved spec
and writes the scenarios outside the repo. You see a count, never a scenario, plus the spec gaps it
found: what the spec leaves open. Answer each in the spec (re-run `spec_check.py`, get the change
approved, then run `write` again: it writes a new set only because the spec changed, and keeps the
old one) or accept it as open. A gap answered
now is a failed pass that never happens.

## 3. Build
Failing test first, then the code, then the repo's `verify_cmd` (`make lint test`). A failed verify is
a pass too: when its cause is a spec mistake rather than a typo, add a row to
`metrics/gate-passes.tsv` (gate `tests`) with a cause key.

## 4. Scenarios
Start the app, then `python3 factory/run_scenarios.py run <repo> <ticket> <app url>`. It prints the
verdict, symptoms and what was not run, and logs each cause. On FAIL decide where the cause is:
- the spec did not say it: change the spec, re-run `spec_check.py`, get the change approved, fix the
  code;
- the code is wrong: fix the code.
Then run again. Never change the code to match a guess about the hidden check. NOT RUN scenarios
(browser, setup the API cannot do) go to the results file as not verified, or run them yourself the
way `ticket-testing` does and say so.

## 5. Results
`specs/<ticket>-<slug>.results.md` from `specs/_results-template.md`: passes per gate, the causes, what
was not verified. A choice a future reader would not guess becomes an ADR (`/goal`). Then `/wrap`:
it runs `metrics/spec_traps.py`, and a cause now seen on two features becomes a spec trap.

## Output
Per step one line: what passed, on which pass, what was logged. End with the results file path and
"Ready to commit: <files>".
