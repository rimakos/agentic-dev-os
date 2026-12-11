# Spec traps

Lessons from failed gate passes. Read this before writing or grading a spec: each line is
something a past feature only found on a second or later pass. A new spec states every trap that
applies, or says why it does not.

How a line gets here and leaves (run `python3 metrics/spec_traps.py` at /wrap):
- Every gate run is a row in `metrics/gate-passes.tsv`. A FAIL names a `cause_key`; reuse a key
  from this page when it is the same cause, so repeats are counted.
- A cause that failed on two features becomes a line here: what the spec must say, the date added,
  and `Check: none` or the script that checks it.
- A rule that still fails after it was added did not work as text: write a check script and name
  it on the line. Prose rules do not stop repeats, scripts do.
- A line quiet for 90 days is reviewed: keep it if the rule is why it is quiet, archive it if the
  area is gone.

## Traps

<!-- - `cause-key`: What the spec must state. Added YYYY-MM-DD. Check: none. -->
