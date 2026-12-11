"""modules/factory/scaffold.py: a new repo gets the factory baseline, never overwriting."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FACTORY = os.path.join(ROOT, "modules", "factory")

CONFIG = """workspace:
  name: acme

repos:
  - name: api
    path: ../api

factory:
  scenarios_dir: {scenarios}   # outside every repo
"""


def read(path):
    with open(path) as f:
        return f.read()


class Scaffold(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ws = os.path.join(self.tmp.name, "ws")
        self.scenarios = os.path.join(self.tmp.name, "factory-scenarios", "acme")
        shutil.copytree(FACTORY, os.path.join(self.ws, "factory"))
        with open(os.path.join(self.ws, "os-config.yaml"), "w") as f:
            f.write(CONFIG.format(scenarios=self.scenarios))
        self.repo = os.path.join(self.tmp.name, "invoices")

    def scaffold(self):
        return subprocess.run([sys.executable, os.path.join(self.ws, "factory", "scaffold.py"),
                               "--repo", self.repo, "--name", "Invoices", "--stack", "node"],
                              capture_output=True, text=True)

    def test_creates_the_baseline(self):
        result = self.scaffold()
        self.assertEqual(result.returncode, 0, result.stderr)
        for rel in ("CLAUDE.md", "Makefile", ".github/workflows/ci.yml", "specs/_spec-template.md",
                    "specs/_results-template.md", "docs/adr/README.md", "eval/README.md", ".claude/settings.json"):
            self.assertTrue(os.path.exists(os.path.join(self.repo, rel)), rel)
        self.assertFalse(os.path.exists(os.path.join(self.repo, "templates")))

    def test_claude_md_points_at_this_workspace_and_scenarios(self):
        self.scaffold()
        text = read(os.path.join(self.repo, "CLAUDE.md"))
        self.assertIn(os.path.join(self.ws, "factory", "spec_check.py"), text)
        self.assertIn(os.path.join(self.scenarios, "invoices"), text)
        self.assertIn("{{PURPOSE}}", text)  # left for the skill to fill from what the project is

    def test_settings_deny_the_scenarios_folder(self):
        self.scaffold()
        deny = json.loads(read(os.path.join(self.repo, ".claude", "settings.json")))["permissions"]["deny"]
        self.assertIn(f"Read(/{self.scenarios}/**)", deny)
        self.assertTrue(any(rule.startswith("Bash(*") and "acme" in rule for rule in deny))

    def test_scenarios_folder_is_created_outside_the_repo(self):
        self.scaffold()
        self.assertTrue(os.path.isdir(os.path.join(self.scenarios, "invoices")))

    def test_never_overwrites(self):
        os.makedirs(self.repo)
        with open(os.path.join(self.repo, "CLAUDE.md"), "w") as f:
            f.write("ours\n")
        result = self.scaffold()
        self.assertIn("skipped (exists)", result.stdout)
        self.assertEqual(read(os.path.join(self.repo, "CLAUDE.md")), "ours\n")


if __name__ == "__main__":
    unittest.main()
