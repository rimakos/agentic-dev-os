# Eval: is the output right?

Tests check the code against what we meant. This folder checks the system's real output against
answers we know are correct, because what we meant can be wrong.

## What must be right
{{EVAL_TARGET}}

## Where the answers come from
{{EVAL_SOURCE}}

## Files
- `answers.*`: 20 to 50 known-correct cases to start, each with where its answer came from.
  Grow it from every real mistake found: the mistake becomes a case.
- `check.*`: runs the system's logic (or reads its output) on each case and prints wrong, missing
  and right, with the count of each. Exit code is non-zero on any wrong answer.
- `make eval` runs it. Run it before a change that touches the output, and on a schedule
  against fresh production data once there is any.

Never check against the system's own past output: that only proves it agrees with itself.
