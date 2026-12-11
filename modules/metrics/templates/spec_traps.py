#!/usr/bin/env python3
"""Do the specs learn from failed gate passes? Read-only.

Every gate run (spec grade, scenarios, QA, review round) is one row in metrics/gate-passes.tsv; a
FAIL carries a cause_key. A cause that fails on two or more features becomes a rule in
wiki/known-issues/spec-traps.md, which every new spec reads first, so the next feature states it
up front instead of finding it on pass 3. This prints:
  ADD A RULE              cause keys failing on 2+ features with no rule yet
  RULE DID NOT STOP IT    a rule exists, no check, and it still failed after the rule was added:
                          prose did not work, write a check script
  CHECK MISSED IT         a rule with a check still failed after it was added: fix the check
  QUIET 90+ DAYS          no failure in 90 days: the rule works or the area is gone; review it
  FAILED PASSES PER FEATURE  by the month a feature started; should go down if the loop works

Usage: spec_traps.py [--today YYYY-MM-DD]   (run from the workspace root)
"""
import collections, csv, datetime, re, sys

PASSES = 'metrics/gate-passes.tsv'
TRAPS = 'wiki/known-issues/spec-traps.md'
TRAP = re.compile(r'^- `([a-z0-9-]+)`:.*?Added (\d{4}-\d{2}-\d{2})\..*?Check: (.+?)\.?\s*$')
QUIET_DAYS = 90


def main():
    today = datetime.date.today()
    if '--today' in sys.argv:
        today = datetime.date.fromisoformat(sys.argv[sys.argv.index('--today') + 1])

    rows = list(csv.DictReader(open(PASSES, encoding='utf-8'), delimiter='\t'))
    traps = {}
    for line in open(TRAPS, encoding='utf-8'):
        m = TRAP.match(line.strip())
        if m:
            traps[m.group(1)] = (datetime.date.fromisoformat(m.group(2)), m.group(3))

    features_by_cause = collections.defaultdict(set)
    last_fail = {}
    fails_after_rule = collections.defaultdict(set)
    for r in rows:
        if r['verdict'] != 'FAIL' or not r['cause_key']:
            continue
        key, day = r['cause_key'], datetime.date.fromisoformat(r['date'])
        features_by_cause[key].add(r['feature'])
        last_fail[key] = max(day, last_fail.get(key, day))
        if key in traps and day > traps[key][0]:
            fails_after_rule[key].add(r['feature'])

    print('ADD A RULE')
    for key, features in sorted(features_by_cause.items(), key=lambda kv: -len(kv[1])):
        if len(features) > 1 and key not in traps:
            print(f'  {key}: {len(features)} features ({", ".join(sorted(features))})')

    print('\nRULE DID NOT STOP IT')
    for key, features in sorted(fails_after_rule.items()):
        if traps[key][1] == 'none':
            print(f'  {key}: failed after the rule on {", ".join(sorted(features))}; write a check')

    print('\nCHECK MISSED IT')
    for key, features in sorted(fails_after_rule.items()):
        if traps[key][1] != 'none':
            print(f'  {key}: failed after {traps[key][1]} on {", ".join(sorted(features))}')

    print(f'\nQUIET {QUIET_DAYS}+ DAYS')
    for key, (added, _) in sorted(traps.items()):
        quiet_since = last_fail.get(key, added)
        if (today - quiet_since).days >= QUIET_DAYS:
            print(f'  {key}: no failure since {quiet_since}')

    # A feature belongs to the month it started. A failed pass is one (gate, pass) that failed: a run
    # with two causes logs two rows but is still one pass.
    started, failed = {}, collections.defaultdict(set)
    for r in rows:
        started[r['feature']] = min(r['date'][:7], started.get(r['feature'], r['date'][:7]))
        if r['verdict'] == 'FAIL':
            failed[r['feature']].add((r['gate'], r['pass']))
    print('\nFAILED PASSES PER FEATURE')
    by_month = collections.defaultdict(list)
    for feature, month in started.items():
        by_month[month].append(len(failed[feature]))
    for month in sorted(by_month):
        counts = by_month[month]
        print(f'  {month}  {len(counts)} features  {sum(counts) / len(counts):.1f}')


if __name__ == '__main__':
    main()
