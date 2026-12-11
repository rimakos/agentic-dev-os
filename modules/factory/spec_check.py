#!/usr/bin/env python3
"""The spec gate, as a script. Read-only except for one row in metrics/gate-passes.tsv.

A spec passes when every section of specs/_spec-template.md is there and filled in, every
architecture file it cites exists in its repo, and every trap in wiki/known-issues/spec-traps.md is
answered (covered where, or why not). That last check is what makes specs learn: a lesson from an
earlier feature cannot be skipped silently.

Approval is reported, never graded: no implementation starts until a person has put their name and
the date under ## Approval.

Installed in <workspace>/factory/, which is how it finds the workspace.
Usage: spec_check.py <repo>/specs/<ticket>-<slug>.md
"""
import datetime, os, re, subprocess, sys

WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRAPS = os.path.join(WORKSPACE, 'wiki', 'known-issues', 'spec-traps.md')
PASSES = os.path.join(WORKSPACE, 'metrics', 'gate-passes.tsv')
SECTIONS = ['Problem', 'Behaviour', 'Not doing', 'Architecture references', 'Traps', 'Open questions', 'Approval']
PLACEHOLDER = re.compile(r'^(\.\.\.|TODO|TBD|\d+\.\s*\.\.\.)$', re.I)
TRAP_KEY = re.compile(r'^- `([a-z0-9-]+)`:')


def sections(text):
    """Body of each ## section, with <!-- guidance --> removed so an untouched template is empty."""
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
    found, name = {}, None
    for line in text.splitlines():
        if line.startswith('## '):
            name = line[3:].strip()
            found[name] = []
        elif name:
            found[name].append(line)
    return {k: '\n'.join(v).strip() for k, v in found.items()}


def repo_root(path):
    result = subprocess.run(['git', '-C', os.path.dirname(path), 'rev-parse', '--show-toplevel'],
                            capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else os.path.dirname(os.path.dirname(path))


def problems(spec_path, text):
    found = sections(text)
    out = []
    for name in SECTIONS:
        body = found.get(name)
        if body is None:
            out.append(f'section missing: {name}')
        elif not body or all(PLACEHOLDER.match(line.strip()) for line in body.splitlines() if line.strip()):
            out.append(f'section empty: {name}')

    if not re.search(r'^\s*1\.\s+\S', found.get('Behaviour', ''), re.M):
        out.append('Behaviour has no numbered result')

    refs = found.get('Architecture references', '')
    if not refs.lower().startswith('none:'):
        root = repo_root(os.path.abspath(spec_path))
        for path in re.findall(r'`([^`\s]+)`', refs):
            if not os.path.exists(os.path.join(root, path)):
                out.append(f'architecture file not found in the repo: {path}')

    answered = set(re.findall(r'`([a-z0-9-]+)`:\s*\S', found.get('Traps', '')))
    if os.path.exists(TRAPS):
        for line in open(TRAPS, encoding='utf-8'):
            m = TRAP_KEY.match(line.strip())
            if m and m.group(1) not in answered:
                out.append(f'trap not answered: {m.group(1)} (say where it is covered, or n/a and why)')
    return out


def log(feature, verdict, note):
    if not os.path.exists(PASSES):
        return
    with open(PASSES, encoding='utf-8') as f:
        earlier = [row.split('\t') for row in f.read().splitlines()[1:]]
    attempt = 1 + sum(1 for row in earlier if row[1:3] == [feature, 'spec'])
    with open(PASSES, 'a', encoding='utf-8') as f:
        f.write(f'{datetime.date.today()}\t{feature}\tspec\t{attempt}\t{verdict}\t\t{note}\n')


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    spec = sys.argv[1]
    text = open(spec, encoding='utf-8').read()
    title = re.search(r'^# (.+?):', text, re.M)
    feature = title.group(1).strip() if title else os.path.basename(spec).removesuffix('.md')

    found = problems(spec, text)
    for p in found:
        print(f'FAIL  {p}')
    print('PASS' if not found else f'{len(found)} to fix')
    approval = sections(text).get('Approval', '').splitlines()
    print(f'approval: {approval[0] if approval else "pending"}')
    log(feature, 'FAIL' if found else 'PASS', found[0] if found else '')
    sys.exit(1 if found else 0)


if __name__ == '__main__':
    main()
