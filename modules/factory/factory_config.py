"""The two things the factory scripts need from os-config.yaml: where each repo is, and where the
hidden scenarios live. The scripts sit in <workspace>/factory/, so the workspace is their parent."""
import os

WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_config():
    repos, scenarios, section, name = {}, None, None, None
    for line in open(os.path.join(WORKSPACE, 'os-config.yaml'), encoding='utf-8'):
        item = line.split(' #')[0].strip()
        if not item or item.startswith('#'):
            continue
        if not line[0].isspace():
            section = item.split(':')[0]
            continue
        key, _, value = item.removeprefix('- ').partition(':')
        value = value.strip().strip('"\'')
        if section == 'repos' and key == 'name':
            name = value
        elif section == 'repos' and key == 'path' and name:
            repos[name] = os.path.normpath(os.path.join(WORKSPACE, value))
        elif section == 'factory' and key == 'scenarios_dir' and value:
            scenarios = os.path.expanduser(value)
    default = os.path.join(os.path.expanduser('~'), 'factory-scenarios', os.path.basename(WORKSPACE))
    return repos, scenarios or default
