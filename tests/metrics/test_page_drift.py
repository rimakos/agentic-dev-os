"""modules/metrics/templates/page_drift.py: which cited code changed under a wiki page, and where it is now."""
import os
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PAGE_DRIFT = os.path.join(ROOT, "modules", "metrics", "templates", "page_drift.py")
HOUR = 3600


class PageDrift(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.remote = os.path.join(self.tmp.name, "remote")
        self.ws = os.path.join(self.tmp.name, "ws")
        os.makedirs(os.path.join(self.ws, "wiki", "features"))
        self.git(self.tmp.name, "init", "-q", "-b", "develop", self.remote)
        self.commit("ABC-1: add the plan rule", age=2 * HOUR)
        self.git(self.remote, "branch", "main")
        self.commit("ABC-2: change the plan rule")
        self.git(self.remote, "branch", "-f", "main", "HEAD")
        self.commit("ABC-3: tweak the plan rule, still in testing")
        self.commit("ABC-9: the page's own ticket")
        self.git(self.tmp.name, "clone", "-q", self.remote, os.path.join(self.ws, "api"))
        self.page = os.path.join(self.ws, "wiki", "features", "ABC-9-plan-rule.md")
        with open(self.page, "w") as f:
            f.write("---\nstatus: active\n---\nThe rule lives in `src/Plan.cs:12`.\n")
        os.utime(self.page, (time.time() - HOUR, time.time() - HOUR))

    def git(self, cwd, *args, age=0):
        stamp = f"@{int(time.time() - age)} +0000"
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@t", GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
        subprocess.run(["git", "-C", cwd, *args], check=True, capture_output=True, env=env)

    def commit(self, subject, age=0):
        path = os.path.join(self.remote, "src", "Plan.cs")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a") as f:
            f.write(subject + "\n")
        self.git(self.remote, "add", "-A")
        self.git(self.remote, "commit", "-q", "-m", subject, age=age)

    def config(self, releases):
        path = os.path.join(self.ws, "os-config.yaml")
        with open(path, "w") as f:
            f.write('repos:\n  - name: api\n    path: ./api   # the backend\n'
                    'conventions:\n  ticket_pattern: "[A-Z]+-[0-9]+"\n' + releases)
        return path

    def run_drift(self, config, *args):
        done = subprocess.run([sys.executable, PAGE_DRIFT, "--config", config, *args], capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return done.stdout

    def test_each_change_since_the_page_carries_its_stage_and_the_own_ticket_is_skipped(self):
        out = self.run_drift(self.config("releases:\n  prod: origin/main\n  pre_prod: \"\"\n"), self.page)
        self.assertIn("PROD ABC-2 | TESTING ABC-3", out.splitlines()[0])
        self.assertNotIn("ABC-9", out.split(";", 1)[1])
        self.assertNotIn("ABC-1", out)

    def test_all_lists_only_pages_that_changed_under_production(self):
        config = self.config("releases:\n  prod: origin/main\n")
        self.assertIn("wiki/features/ABC-9-plan-rule.md", self.run_drift(config, "--all"))
        self.git(self.remote, "branch", "-f", "main", "HEAD~3")
        self.git(os.path.join(self.ws, "api"), "fetch", "-q", "-f", "origin", "main:refs/remotes/origin/main")
        self.assertEqual(self.run_drift(config, "--all"), "")

    def test_without_release_branches_every_change_is_merged(self):
        out = self.run_drift(self.config(""), self.page)
        self.assertIn("MERGED ABC-3, ABC-2", out.splitlines()[0])


if __name__ == "__main__":
    unittest.main()
