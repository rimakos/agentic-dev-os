#!/usr/bin/env python3
"""Hidden scenarios for a feature, written and run by separate Claude sessions the engineer never sees.

  write <repo> <ticket>          after the spec is approved: a session reads the spec and the spec
                                 traps and writes <scenarios_dir>/<repo>/<ticket>.md. Prints the count
                                 and the spec gaps it found, never a scenario. Writes a new set
                                 only when the spec changed since the last one (the old is kept).
  run <repo> <ticket> <app url>  a session runs the http scenarios against the running app with curl,
                                 writes its full report next to them, and returns symptoms only.
                                 Each failure's cause goes to metrics/gate-passes.tsv for spec_traps.py.

Both sessions start in the scenarios folder, outside every repo, with no connectors and a fixed tool
list. The repo's own sessions are denied that folder by its .claude/settings.json.
Exit: 0 pass, 1 fail or refused, 2 the runner gave no verdict or ran nothing (never logged as a pass).
"""
import datetime, glob, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from factory_config import WORKSPACE, read_config  # noqa: E402

CLAUDE = os.environ.get('FACTORY_CLAUDE', 'claude')
TRAPS = os.path.join(WORKSPACE, 'wiki', 'known-issues', 'spec-traps.md')
PASSES = os.path.join(WORKSPACE, 'metrics', 'gate-passes.tsv')


def claude(folder, prompt, tools, allowed, extra_dirs):
    """A headless session that has only `tools`, may use only `allowed`, and sees no connectors.
    Only project settings load: the scenarios folder has none, so the user's own hooks and allow
    rules stay out (a hook that rewrites `curl` would otherwise get every request denied)."""
    args = [CLAUDE, '-p', prompt, '--strict-mcp-config', '--setting-sources', 'project',
            '--permission-mode', 'dontAsk', '--tools', tools, '--allowedTools', allowed]
    for d in extra_dirs:
        args += ['--add-dir', d]
    return subprocess.run(args, cwd=folder, capture_output=True, text=True)


def known_causes():
    """Cause keys already logged, so the runner names a repeat mistake the same way and it gets counted."""
    if not os.path.exists(PASSES):
        return []
    with open(PASSES, encoding='utf-8') as f:
        rows = [line.split('\t') for line in f.read().splitlines()[1:]]
    return sorted({row[5] for row in rows if len(row) > 5 and row[5]})


def spec_for(repo_path, ticket):
    found = [p for p in glob.glob(os.path.join(repo_path, 'specs', f'{ticket}-*.md')) if not p.endswith('.results.md')]
    return found[0] if found else None


def write(repo, ticket, repo_path, folder):
    spec = spec_for(repo_path, ticket)
    if not spec:
        print(f'no spec at {repo_path}/specs/{ticket}-*.md')
        return 1
    approval = open(spec, encoding='utf-8').read().partition('## Approval')[2].strip().splitlines()
    if not approval or approval[0].strip().lower() in ('', 'pending'):
        print(f'{os.path.basename(spec)} is not approved yet: a person puts their name and date under ## Approval')
        return 1
    out = f'{ticket}.md'
    existing = os.path.join(folder, out)
    if os.path.exists(existing):
        if os.path.getmtime(spec) <= os.path.getmtime(existing):
            print(f'{out} exists and the spec has not changed since; nothing written')
            return 1
        version = 1 + len(glob.glob(os.path.join(folder, f'{ticket}.v*.md')))
        os.rename(existing, os.path.join(folder, f'{ticket}.v{version}.md'))
        print(f'the spec changed: the old set is kept as {ticket}.v{version}.md, writing a new one')
    prompt = open(os.path.join(HERE, 'scenario-writer.md'), encoding='utf-8').read().format(
        spec=spec, traps=TRAPS, out=out)
    tools = 'Read,Glob,Grep,Write'
    result = claude(folder, prompt, tools, tools, [os.path.dirname(spec), os.path.dirname(TRAPS)])
    path = os.path.join(folder, out)
    if not os.path.exists(path):
        print(f'the writer session wrote nothing (exit {result.returncode}): {result.stderr.strip()[:300]}')
        return 1
    text = open(path, encoding='utf-8').read()
    count = sum(1 for line in text.splitlines() if line.startswith('### '))
    print(f'{count} scenarios written to the hidden folder for {ticket}; their content stays there')
    # The gaps are what the spec leaves open, not what is checked, so they go back to its author.
    gaps = text.partition('## Spec gaps')[2].strip()
    if gaps:
        print(f'\nSpec gaps (answer them in the spec, or accept them):\n{gaps}')
    return 0


def run(repo, ticket, url, folder):
    if not os.path.exists(os.path.join(folder, f'{ticket}.md')):
        print(f'no hidden scenarios for {ticket}; run: run_scenarios.py write {repo} {ticket}')
        return 1
    attempt = 1 + len(glob.glob(os.path.join(folder, f'{ticket}.run-*.md')))
    report = f'{ticket}.run-{attempt}.md'
    prompt = open(os.path.join(HERE, 'scenario-runner.md'), encoding='utf-8').read().format(
        scenarios=f'{ticket}.md', url=url, report=report, traps=TRAPS, keys=', '.join(known_causes()) or 'none yet')
    result = claude(folder, prompt, 'Read,Write,Bash', 'Read,Write,Bash(curl *)', [os.path.dirname(TRAPS)])

    tail = [line.strip() for line in result.stdout.splitlines()]
    verdict = next((line.split(':', 1)[1].strip() for line in tail if line.startswith('VERDICT:')), None)
    if verdict not in ('PASS', 'FAIL'):
        print(f'the runner gave no verdict (exit {result.returncode}); nothing logged. Report, if any: {report}')
        return 2
    ran = next((line.split(':', 1)[1].strip() for line in tail if line.startswith('RAN:')), '0')
    if not ran.split()[0].isdigit() or int(ran.split()[0]) == 0:
        print(f'NOTHING RAN (run {attempt}): no scenario was checked, so this is not a pass; nothing logged. '
              f'Report: {report}')
        for line in tail:
            if line.startswith('NOT RUN:'):
                print(line)
        return 2
    symptoms = [line for line in tail if line.startswith('SYMPTOM:')]
    causes = [line.split(':', 1)[1].strip() for line in tail if line.startswith('CAUSE:')]
    not_run = next((line for line in tail if line.startswith('NOT RUN:')), 'NOT RUN: not reported')
    print(f'VERDICT: {verdict} (run {attempt}, {ran} scenarios run)')
    for line in symptoms + [not_run]:
        print(line)

    if os.path.exists(PASSES):
        today = datetime.date.today()
        with open(PASSES, 'a', encoding='utf-8') as f:
            if verdict == 'PASS':
                f.write(f'{today}\t{ticket}\tscenarios\t{attempt}\tPASS\t\t{not_run}\n')
            for i, cause in enumerate(causes or ['']):
                if verdict == 'FAIL':
                    note = symptoms[i].split(':', 1)[1].strip() if i < len(symptoms) else ''
                    f.write(f'{today}\t{ticket}\tscenarios\t{attempt}\tFAIL\t{cause}\t{note}\n')
    return 0 if verdict == 'PASS' else 1


def main():
    if len(sys.argv) < 4 or sys.argv[1] not in ('write', 'run') or (sys.argv[1] == 'run' and len(sys.argv) < 5):
        sys.exit(__doc__)
    mode, repo, ticket = sys.argv[1:4]
    repos, scenarios = read_config()
    if repo not in repos:
        sys.exit(f'{repo} is not a repo in os-config.yaml')
    folder = os.path.join(scenarios, repo)
    os.makedirs(folder, exist_ok=True)
    code = write(repo, ticket, repos[repo], folder) if mode == 'write' else run(repo, ticket, sys.argv[4], folder)
    sys.exit(code)


if __name__ == '__main__':
    main()
