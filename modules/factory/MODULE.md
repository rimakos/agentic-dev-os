# factory

## What it does

A spec-first pipeline for new repos that learns from its own failed passes. `/new-repo` gives a repo
the baseline (CLAUDE.md with the flow, Makefile and CI, `specs/` templates, `docs/adr/`, `eval/`, a
settings deny on the hidden scenarios folder). `/factory` builds one feature: a spec checked by
`spec_check.py` (every section filled, cited architecture files exist, every spec trap answered),
human approval, hidden scenarios written and run by separate locked `claude -p` sessions outside the
repo, symptoms-only feedback, and a results file. Each run is a row in `metrics/gate-passes.tsv`, so
`spec_traps.py` (metrics module) turns a cause seen on two features into a spec trap the next spec
must answer.

Its gates are scripts and hidden behaviour checks, not an AI grading the spec. An AI critic can be
added as an extra gate, labelled unmeasured until it is backtested against real misses.

## Prerequisites

- The `metrics` module (it owns `gate-passes.tsv`, `spec_traps.py` and `wiki/known-issues/spec-traps.md`).
- `claude` on PATH for the scenario sessions, and `curl`.

## Install

1. `mkdir -p <workspace>/factory` and copy `spec_check.py`, `scaffold.py`, `run_scenarios.py`,
   `factory_config.py`, `scenario-writer.md`, `scenario-runner.md` and the `templates/` folder from
   this module into it.
2. In `<workspace>/os-config.yaml`, set `factory: scenarios_dir:` to a folder outside the workspace
   and every repo (default `~/factory-scenarios/<workspace name>`).
3. Add the same deny rules the repo template carries to `<workspace>/.claude/settings.json`
   `permissions.deny`, so sessions started at the workspace root cannot read the scenarios either:
   `Read(<scenarios_dir>/**)`, `Edit(<scenarios_dir>/**)`, `Bash(*<last two parts of scenarios_dir>*)`
   (a path under the home folder starts with `~/`, any other absolute path with `//`). Record them in
   the manifest.

## Verify

```
cd <workspace> && python3 factory/spec_check.py factory/templates/repo/specs/_spec-template.md
```
prints `section empty:` lines and exits 1 (the untouched template must fail). Then, from the workspace
root, `claude -p "Read <scenarios_dir>/x"` is refused.

## Remove

1. Delete `<workspace>/factory/` and the deny rules from `<workspace>/.claude/settings.json`.
2. The scenarios folder holds every feature's hidden set and run reports: ASK before deleting it.
   Repos made by `/new-repo` keep their files; they are the repos' own.
