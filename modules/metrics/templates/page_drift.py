#!/usr/bin/env python3
"""Is a wiki page still true? Read-only.

A feature, repo or seam page describes production. For every code file it cites in backticks, list
the commits by other tickets since the page was last edited, each with where it is now:
  PROD       on releases.prod: the page is out of date, update it
  PRE-PROD   on releases.pre_prod only: going out with the next release
  TESTING    on the repo's default branch only: may still be reworked, leave the page as it is
  MERGED     no release branch configured for this repo, so no stage is known
Stages come from git on every run and are never stored, so they cannot go stale.

Reads os-config.yaml (repos, conventions.ticket_pattern, releases), found next to the metrics/
folder or given with --config <path>. A cited name is resolved only when exactly one file in the
configured repos ends with it.

Usage:
  page_drift.py <page.md> [<page.md> ...]    every change, per page
  page_drift.py --all                        one line per wiki page that changed under production
"""
import collections, datetime, os, re, subprocess, sys

CODE = r'`([A-Za-z0-9_./-]+\.(?:cs|ts|tsx|js|jsx|py|go|java|kt|rb|php|swift|sql|ps1))(?::[0-9-]+)?`'
STAGES = ['PROD', 'PRE-PROD', 'TESTING', 'MERGED']
PAGE_DIRS = ['features', 'repos', 'seams']


def read_config(path):
    """repos, conventions and releases from os-config.yaml, as far as this script needs them."""
    repos, settings, section = [], {'conventions': {}, 'releases': {}}, None
    for line in open(path, encoding='utf-8'):
        item = line.split(' #')[0].strip()
        if not item or item.startswith('#'):
            continue
        if not line[0].isspace():
            section = item.split(':')[0]
            continue
        key, _, rest = item.removeprefix('- ').partition(':')
        rest = rest.strip().strip('"\'')
        if section == 'repos':
            if item.startswith('- '):
                repos.append({})
            repos[-1][key.strip()] = rest
        elif section in settings:
            settings[section][key.strip()] = rest
    return repos, settings['conventions'], settings['releases']


def git(repo, *args):
    return subprocess.run(['git', '-C', repo, *args], capture_output=True, text=True).stdout.strip()


def has_ref(repo, ref):
    return subprocess.run(['git', '-C', repo, 'rev-parse', '--verify', '--quiet', ref], capture_output=True).returncode == 0


def contains(repo, ref, sha):
    return subprocess.run(['git', '-C', repo, 'merge-base', '--is-ancestor', sha, ref]).returncode == 0


class Workspace:
    def __init__(self, config):
        self.root = os.path.dirname(os.path.abspath(config))
        repos, conventions, self.releases = read_config(config)
        self.ticket = conventions.get('ticket_pattern') or '[A-Z]+-[0-9]+'
        self.repos = [os.path.normpath(os.path.join(self.root, r['path'])) for r in repos if r.get('path')]
        self.files = collections.defaultdict(list)
        for repo in self.repos:
            for path in git(repo, 'ls-tree', '-r', '--name-only', 'origin/HEAD').splitlines():
                self.files[os.path.basename(path)].append((repo, path))

    def resolve(self, cited):
        matches = [m for m in self.files.get(os.path.basename(cited), []) if m[1].endswith(cited)]
        return matches[0] if len(matches) == 1 else None

    def stage(self, repo, sha):
        prod, pre_prod = self.releases.get('prod'), self.releases.get('pre_prod')
        has_prod = bool(prod) and has_ref(repo, prod)
        if has_prod and contains(repo, prod, sha):
            return 'PROD'
        if pre_prod and has_ref(repo, pre_prod) and contains(repo, pre_prod, sha):
            return 'PRE-PROD'
        return 'TESTING' if has_prod else 'MERGED'

    def drift(self, page):
        """(last edit date, [(stage, file, ticket, date, subject)]) for commits by other tickets."""
        txt = open(page, encoding='utf-8', errors='ignore').read()
        own = set(re.findall(self.ticket, os.path.basename(page)))
        edited = datetime.datetime.fromtimestamp(os.path.getmtime(page)).isoformat(timespec='seconds')
        hits = {self.resolve(c) for c in re.findall(CODE, txt)} - {None}
        changes = []
        for repo, path in sorted(hits):
            log = git(repo, 'log', '--no-merges', f'--since={edited}', '--format=%h %cs %s', 'origin/HEAD', '--', path)
            for line in log.splitlines():
                sha, date, subject = line.split(' ', 2)
                found = re.search(self.ticket, subject)
                ticket = found.group(0) if found else 'no-ticket'
                if ticket in own:
                    continue
                changes.append((self.stage(repo, sha), os.path.basename(path), ticket, date, subject))
        return edited[:10], changes


def summary(changes):
    """'PROD ABC-2 | TESTING ABC-3'"""
    by_stage = collections.defaultdict(list)
    for stage, _, ticket, _, _ in changes:
        if ticket not in by_stage[stage]:
            by_stage[stage].append(ticket)
    return ' | '.join(f'{s} {", ".join(by_stage[s])}' for s in STAGES if by_stage[s])


def main(argv):
    config = argv[argv.index('--config') + 1] if '--config' in argv else \
        os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'os-config.yaml')
    ws = Workspace(config)
    if '--all' in argv:
        for folder in PAGE_DIRS:
            base = os.path.join(ws.root, 'wiki', folder)
            for name in sorted(os.listdir(base)) if os.path.isdir(base) else []:
                page = os.path.join(base, name)
                if not name.endswith('.md') or re.search(r'^status:\s*stale', open(page, encoding='utf-8').read(), re.M):
                    continue
                edited, changes = ws.drift(page)
                if any(c[0] in ('PROD', 'MERGED') for c in changes):
                    print(f'{os.path.relpath(page, ws.root)}: edited {edited}; {summary(changes)}')
        return
    for page in [a for a in argv if a.endswith('.md')]:
        edited, changes = ws.drift(page)
        if not changes:
            print(f'{page}: current (no other ticket changed its cited code since {edited})')
            continue
        print(f'{page}: edited {edited}; {summary(changes)}')
        for stage in STAGES:
            for _, name, ticket, date, subject in (c for c in changes if c[0] == stage):
                print(f'  {stage:9s}{date} {name}: {subject[:90]}')


if __name__ == '__main__':
    main(sys.argv[1:])
