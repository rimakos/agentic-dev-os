# metrics

## What it does

Self-measurement layer: TSVs tracking session health (corrections vs
self-caught issues), PR cycle time and how often each skill fires, plus a wiki
workflow page explaining the columns and the trend to watch. The wrap skill
appends one health row per session and a fire-rate snapshot once a day when
this module is installed. A skill with zero fires in 90 days is a candidate to
archive. `page_drift.py` tells whether a wiki page is still true: for each code
file the page cites, the commits by other tickets since its last edit, each
marked PROD, PRE-PROD, TESTING or MERGED from git on every run
(`os-config.yaml` `releases`). `ticket-impact` runs it on the pages it loads and
`wiki-lint` runs `--all`. `spec_traps.py` makes specs learn from failed passes: each gate run is a
row in `gate-passes.tsv`, a cause that fails on two features becomes a rule in
`wiki/known-issues/spec-traps.md` (which every spec reads first), a rule that still fails needs a
check script, and failed passes per feature by month show whether the loop works.

## Prerequisites

- The workspace has a `wiki/workflows/` directory (created by the base
  install).

## Install

1. `mkdir -p <workspace>/metrics`
2. Copy `modules/metrics/templates/system-health.tsv`,
   `pr-metrics.tsv`, `skill-fire-rate.tsv`, `gate-passes.tsv`, `skill-fire-rate.py`,
   `page_drift.py` and `spec_traps.py` to
   `<workspace>/metrics/`. If a target TSV already exists, leave it (it holds
   accumulated data).
3. Copy `modules/metrics/templates/system-health.md` to
   `<workspace>/wiki/workflows/system-health.md` and set `date:` in its
   frontmatter to today's date.

## Verify

```
head -1 <workspace>/metrics/system-health.tsv
head -1 <workspace>/metrics/pr-metrics.tsv
cd <workspace> && python3 metrics/skill-fire-rate.py 7 | head -1
cd <workspace> && python3 metrics/page_drift.py --all
cd <workspace> && python3 metrics/spec_traps.py
```
Each prints its tab-separated header row, and
`<workspace>/wiki/workflows/system-health.md` exists.

## Remove

1. Delete `<workspace>/wiki/workflows/system-health.md`,
   `<workspace>/metrics/skill-fire-rate.py`, `<workspace>/metrics/page_drift.py` and
   `<workspace>/metrics/spec_traps.py`.
2. The TSVs contain accumulated data: ASK the user before deleting
   `<workspace>/metrics/system-health.tsv`, `pr-metrics.tsv`, `skill-fire-rate.tsv` and
   `gate-passes.tsv`. If they decline, leave them; wrap keys off each
   file's existence, so keeping a TSV keeps its appends.
