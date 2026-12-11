#!/usr/bin/env python3
"""Give a new repo the factory baseline, never overwriting a file that exists.

Writes CLAUDE.md (spec first, hidden scenarios, results), the Makefile and CI for the stack,
specs/ with the spec and results templates, docs/adr/, eval/, and .claude/settings.json denying
the repo's sessions any read of the hidden scenarios folder. Creates that folder outside the repo.

Usage: scaffold.py --repo <path> --name "<Name>" --stack node|python
"""
import argparse, os, re, shutil, sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from factory_config import WORKSPACE, read_config  # noqa: E402

TEMPLATES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'templates')
STACK = {
    'node': {'Makefile': 'Makefile.node', '.github/workflows/ci.yml': 'ci.node.yml'},
    'python': {'Makefile': 'Makefile.python', '.github/workflows/ci.yml': 'ci.python.yml'},
}
PLACEHOLDER = re.compile(r'\{\{[A-Z_]+\}\}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True)
    ap.add_argument('--name', required=True)
    ap.add_argument('--stack', required=True, choices=sorted(STACK))
    a = ap.parse_args()
    repo = os.path.abspath(os.path.expanduser(a.repo))
    scenarios = os.path.join(read_config()[1], os.path.basename(repo))

    pairs = []
    base = os.path.join(TEMPLATES, 'repo')
    for folder, _, files in os.walk(base):
        for name in files:
            src = os.path.join(folder, name)
            pairs.append((os.path.join(repo, os.path.relpath(src, base)), src))
    for dest, src in STACK[a.stack].items():
        pairs.append((os.path.join(repo, dest), os.path.join(TEMPLATES, 'stack', src)))

    # Claude Code reads an absolute path in a permission rule as //path; ~ stays as it is.
    home = os.path.expanduser('~')
    deny_path = '~' + scenarios[len(home):] if scenarios.startswith(home + os.sep) else '/' + scenarios
    fill = {'{{NAME}}': a.name, '{{TODAY}}': date.today().isoformat(), '{{WORKSPACE}}': WORKSPACE,
            '{{SCENARIOS_DIR}}': scenarios, '{{DENY_PATH}}': os.path.dirname(deny_path),
            '{{DENY_BASH}}': os.path.join(*scenarios.split(os.sep)[-3:-1])}

    left = {}
    for dest, src in sorted(pairs):
        if os.path.exists(dest):
            print(f'skipped (exists)  {dest}')
            continue
        text = open(src, encoding='utf-8').read()
        for key, value in fill.items():
            text = text.replace(key, value)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, 'w', encoding='utf-8') as f:
            f.write(text)
        print(f'created           {dest}')
        if PLACEHOLDER.search(text):
            left[dest] = sorted(set(PLACEHOLDER.findall(text)))

    os.makedirs(scenarios, exist_ok=True)
    print(f'scenarios folder  {scenarios}  (outside the repo, denied to its sessions)')
    if left:
        print('\nplaceholders to fill:')
        for dest, keys in left.items():
            print(f'  {dest}: {" ".join(keys)}')


if __name__ == '__main__':
    main()
