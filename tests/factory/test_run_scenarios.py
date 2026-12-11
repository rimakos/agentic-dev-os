"""modules/factory/run_scenarios.py: hidden scenarios are written and run by locked separate sessions,
and only symptoms come back. A fake claude stands in, so no tokens are spent."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FACTORY = os.path.join(ROOT, "modules", "factory")

# Records its argv and cwd, then acts as the writer or the runner from the prompt's first word.
FAKE_CLAUDE = textwrap.dedent('''\
    #!/usr/bin/env python3
    import json, os, re, sys
    prompt = sys.argv[sys.argv.index("-p") + 1]
    with open(os.environ["FAKE_LOG"], "a") as f:
        f.write(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd()}) + "\\n")
    if prompt.startswith("SCENARIO-WRITER"):
        out = re.search(r"Write (\\S+) in your current folder", prompt).group(1)
        open(out, "w").write("### S1: empty\\nThen: the SECRET expected value\\n### S2: admin only\\n## Spec gaps\\n- max length not stated\\n")
        print("wrote it")
    else:
        report = re.search(r"full report to (\\S+?):", prompt).group(1)
        open(report, "w").write("S1 FAIL, expected the SECRET expected value\\n")
        print("chatter that quotes the SECRET expected value")
        print(os.environ.get("FAKE_TAIL", ""))
''')

SPEC = "# ABC-7: Export invoices\n\n## Behaviour\n1. Export\n\n## Approval\n{approval}\n"


class RunScenarios(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        t = self.tmp.name
        self.ws = os.path.join(t, "ws")
        self.hidden = os.path.join(t, "hidden", "acme")
        self.repo = os.path.join(t, "invoices")
        shutil.copytree(FACTORY, os.path.join(self.ws, "factory"))
        for d in ("metrics", "wiki/known-issues", "../invoices/specs"):
            os.makedirs(os.path.normpath(os.path.join(self.ws, d)), exist_ok=True)
        self.put(os.path.join(self.ws, "os-config.yaml"),
                 f"repos:\n  - name: invoices\n    path: ../invoices\n\nfactory:\n  scenarios_dir: {self.hidden}\n")
        self.put(os.path.join(self.ws, "wiki", "known-issues", "spec-traps.md"), "# Spec traps\n")
        self.put(os.path.join(self.ws, "metrics", "gate-passes.tsv"),
                 "date\tfeature\tgate\tpass\tverdict\tcause_key\tnote\n")
        self.fake = os.path.join(t, "claude")
        self.put(self.fake, FAKE_CLAUDE)
        os.chmod(self.fake, 0o755)
        self.log = os.path.join(t, "fake.log")
        self.approve("Perparim, 2026-12-11")

    def put(self, path, text):
        with open(path, "w") as f:
            f.write(text)

    def approve(self, line):
        self.put(os.path.join(self.repo, "specs", "ABC-7-export.md"), SPEC.format(approval=line))

    def run_cli(self, *args, tail=""):
        env = dict(os.environ, FACTORY_CLAUDE=self.fake, FAKE_LOG=self.log, FAKE_TAIL=tail)
        return subprocess.run([sys.executable, os.path.join(self.ws, "factory", "run_scenarios.py"), *args],
                              capture_output=True, text=True, env=env)

    def calls(self):
        with open(self.log) as f:
            return [json.loads(line) for line in f]

    def rows(self):
        with open(os.path.join(self.ws, "metrics", "gate-passes.tsv")) as f:
            return [line.rstrip("\n").split("\t") for line in f][1:]

    def test_write_needs_an_approved_spec(self):
        self.approve("pending")
        result = self.run_cli("write", "invoices", "ABC-7")
        self.assertEqual(result.returncode, 1)
        self.assertIn("not approved", result.stdout)

    def test_write_puts_scenarios_outside_the_repo_and_shows_no_content(self):
        result = self.run_cli("write", "invoices", "ABC-7")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertTrue(os.path.exists(os.path.join(self.hidden, "invoices", "ABC-7.md")))
        self.assertIn("2 scenarios", result.stdout)
        self.assertIn("max length not stated", result.stdout)
        self.assertNotIn("SECRET", result.stdout)
        self.assertEqual(self.calls()[0]["cwd"], os.path.realpath(os.path.join(self.hidden, "invoices")))

    def test_write_again_needs_a_changed_spec_and_keeps_the_old_set(self):
        self.run_cli("write", "invoices", "ABC-7")
        result = self.run_cli("write", "invoices", "ABC-7")
        self.assertEqual(result.returncode, 1)
        self.assertIn("has not changed", result.stdout)
        spec = os.path.join(self.repo, "specs", "ABC-7-export.md")
        later = os.path.getmtime(os.path.join(self.hidden, "invoices", "ABC-7.md")) + 5
        os.utime(spec, (later, later))
        result = self.run_cli("write", "invoices", "ABC-7")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue(os.path.exists(os.path.join(self.hidden, "invoices", "ABC-7.v1.md")))
        self.assertTrue(os.path.exists(os.path.join(self.hidden, "invoices", "ABC-7.md")))

    def test_sessions_are_locked_to_their_tools(self):
        self.run_cli("write", "invoices", "ABC-7")
        self.run_cli("run", "invoices", "ABC-7", "http://localhost:9", tail="VERDICT: PASS\nRAN: 2\nNOT RUN: 0")
        writer, runner = [c["argv"] for c in self.calls()]
        for argv in (writer, runner):
            self.assertIn("--strict-mcp-config", argv)
            self.assertEqual(argv[argv.index("--permission-mode") + 1], "dontAsk")
        self.assertNotIn("Bash", writer[writer.index("--allowedTools") + 1])
        self.assertIn("Bash(curl *)", runner[runner.index("--allowedTools") + 1])

    def test_failed_run_shows_symptoms_only_and_logs_each_cause(self):
        self.run_cli("write", "invoices", "ABC-7")
        tail = ("VERDICT: FAIL\nSYMPTOM: POST /export with no invoices returned 500\n"
                "SYMPTOM: a viewer could export\nCAUSE: no-empty-state\nCAUSE: roles-unstated\nRAN: 1\nNOT RUN: 1, needs a browser")
        result = self.run_cli("run", "invoices", "ABC-7", "http://localhost:9", tail=tail)
        self.assertEqual(result.returncode, 1)
        self.assertIn("returned 500", result.stdout)
        self.assertIn("NOT RUN: 1", result.stdout)
        self.assertNotIn("SECRET", result.stdout)
        self.assertEqual([r[1:6] for r in self.rows()],
                         [["ABC-7", "scenarios", "1", "FAIL", "no-empty-state"],
                          ["ABC-7", "scenarios", "1", "FAIL", "roles-unstated"]])
        self.assertTrue(os.path.exists(os.path.join(self.hidden, "invoices", "ABC-7.run-1.md")))

    def test_second_run_is_pass_two(self):
        self.run_cli("write", "invoices", "ABC-7")
        self.run_cli("run", "invoices", "ABC-7", "http://localhost:9", tail="VERDICT: FAIL\nSYMPTOM: x\nCAUSE: a\nRAN: 2\nNOT RUN: 0")
        result = self.run_cli("run", "invoices", "ABC-7", "http://localhost:9", tail="VERDICT: PASS\nRAN: 2\nNOT RUN: 0")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(self.rows()[-1][3:5], ["2", "PASS"])

    def test_nothing_ran_is_never_a_pass(self):
        self.run_cli("write", "invoices", "ABC-7")
        result = self.run_cli("run", "invoices", "ABC-7", "http://localhost:9",
                              tail="VERDICT: PASS\nSYMPTOM: none\nRAN: 0\nNOT RUN: 2, shell blocked")
        self.assertEqual(result.returncode, 2)
        self.assertIn("NOTHING RAN", result.stdout)
        self.assertEqual(self.rows(), [])

    def test_runner_is_given_the_cause_keys_already_logged(self):
        self.run_cli("write", "invoices", "ABC-7")
        self.run_cli("run", "invoices", "ABC-7", "http://localhost:9", tail="VERDICT: FAIL\nSYMPTOM: x\nCAUSE: no-input-validation\nRAN: 1")
        self.run_cli("run", "invoices", "ABC-7", "http://localhost:9", tail="VERDICT: PASS\nRAN: 1")
        prompt = self.calls()[-1]["argv"][1]
        self.assertIn("no-input-validation", prompt)

    def test_sessions_skip_the_users_own_settings(self):
        self.run_cli("write", "invoices", "ABC-7")
        argv = self.calls()[0]["argv"]
        self.assertEqual(argv[argv.index("--setting-sources") + 1], "project")

    def test_no_verdict_is_an_error_and_logs_nothing(self):
        self.run_cli("write", "invoices", "ABC-7")
        result = self.run_cli("run", "invoices", "ABC-7", "http://localhost:9", tail="I got confused")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.rows(), [])


if __name__ == "__main__":
    unittest.main()
