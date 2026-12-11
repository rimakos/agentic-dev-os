# {{NAME}}: project instructions

These rules are specific to this repo. When they conflict with a global file, this one wins here.
The team's knowledge lives in the workspace wiki at `{{WORKSPACE}}/wiki/`; start from its `index.md`.

## What this is
{{PURPOSE}}

## Stack
{{STACK}}

## Architecture (respect these boundaries)
{{MODULE_TABLE}}

### Boundaries
{{BOUNDARIES}}

## Commands (use the Makefile)
- `make install`, `make lint`, `make test`, `make eval`, `make run`, `make migrate`, `make deploy` (owner only)

After every code change run the relevant tests and `make lint`. Report failures, not passes.

## How a feature is built (the /factory skill runs this)
1. **Spec first.** `specs/<ticket>-<slug>.md` from `specs/_spec-template.md`, after reading
   `{{WORKSPACE}}/wiki/known-issues/spec-traps.md`: every trap there is answered in the spec.
   `python3 {{WORKSPACE}}/factory/spec_check.py <spec>` must print PASS, and a person must put their
   name and date under `## Approval`. No implementation file before both.
2. **Hidden scenarios.** A separate session writes them from the approved spec into
   `{{SCENARIOS_DIR}}/`, outside this repo. This session never reads that folder (denied in
   `.claude/settings.json`), so the code is built to the spec, not to the test.
3. **Build.** The failing test first, then the code, then `make lint test`.
4. **Scenarios.** `python3 {{WORKSPACE}}/factory/run_scenarios.py run <repo> <ticket> <app url>`
   against the running app. It prints symptoms only. Fix the cause in the spec or the code, never
   by guessing the hidden check, and run it again.
5. **Results.** `specs/<ticket>-<slug>.results.md` from `specs/_results-template.md`. A choice a
   future reader would not guess becomes an ADR in `docs/adr/`. Output that must match reality gets
   known answers in `eval/`.
Every failed pass carries a cause, and `/wrap` turns causes that repeat into spec traps, so the next
feature states them up front.

## Never guess silently
A weak or uncertain result goes to a person or fails loudly. A read that returns nothing is a failure
to report, not an empty answer.

## Ask before
New dependencies, new abstractions or flows, changing a public API contract, a major refactor.

## Git
Branch and commit names follow `conventions` in `{{WORKSPACE}}/os-config.yaml`. Commit or push only
when asked. Secrets live in `.env`, never committed, never printed.
