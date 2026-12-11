"""modules/metrics/templates/spec_traps.py: turns repeated gate failures into spec rules, and checks they work."""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SPEC_TRAPS = os.path.join(ROOT, "modules", "metrics", "templates", "spec_traps.py")

PASSES = """date\tfeature\tgate\tpass\tverdict\tcause_key\tnote
2026-10-01\tABC-1\tspec\t1\tFAIL\tno-empty-state\tlist screen had no empty case
2026-10-01\tABC-1\tspec\t2\tPASS\t\t
2026-10-03\tABC-1\tscenarios\t1\tFAIL\tno-empty-state\tempty list crashed
2026-10-03\tABC-1\tscenarios\t1\tFAIL\tslow-list\tsame run, second cause
2026-10-04\tABC-1\tscenarios\t2\tPASS\t\t
2026-10-10\tABC-2\tspec\t1\tFAIL\tno-empty-state\tsame again
2026-10-10\tABC-2\tspec\t2\tPASS\t\t
2026-10-12\tABC-3\tspec\t1\tFAIL\tone-off-typo\tonly once
2026-10-12\tABC-3\tspec\t2\tPASS\t\t
2026-11-20\tABC-4\tspec\t1\tFAIL\troles-unstated\tthe rule was written and it still happened
2026-11-20\tABC-4\tspec\t2\tPASS\t\t
2026-12-01\tABC-5\tspec\t1\tPASS\t\t
2026-12-01\tABC-5\tscenarios\t1\tPASS\t\t
"""

TRAPS = """# Spec traps

## Traps
- `roles-unstated`: The spec names which roles may do each action. Added 2026-11-01. Check: none.
- `tz-dates`: Dates in the spec say which time zone they are in. Added 2026-06-01. Check: none.
- `missing-migration`: A schema change names its migration. Added 2026-11-01. Check: `scripts/check_migration.py`.
"""


class SpecTraps(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        ws = self.tmp.name
        os.makedirs(os.path.join(ws, "metrics"))
        os.makedirs(os.path.join(ws, "wiki", "known-issues"))
        with open(os.path.join(ws, "metrics", "gate-passes.tsv"), "w") as f:
            f.write(PASSES)
        with open(os.path.join(ws, "wiki", "known-issues", "spec-traps.md"), "w") as f:
            f.write(TRAPS)
        result = subprocess.run([sys.executable, SPEC_TRAPS, "--today", "2026-12-11"], cwd=ws,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.out = result.stdout

    def section(self, name):
        part = self.out.split(name, 1)[1]
        return part.split("\n\n", 1)[0]

    def test_cause_in_two_features_is_promoted(self):
        self.assertIn("no-empty-state", self.section("ADD A RULE"))
        self.assertIn("ABC-1, ABC-2", self.section("ADD A RULE"))

    def test_cause_in_one_feature_is_not_promoted(self):
        self.assertNotIn("one-off-typo", self.section("ADD A RULE"))

    def test_rule_that_still_fails_needs_a_script(self):
        self.assertIn("roles-unstated", self.section("RULE DID NOT STOP IT"))

    def test_quiet_trap_is_listed_for_review(self):
        self.assertIn("tz-dates", self.section("QUIET 90+ DAYS"))
        self.assertNotIn("roles-unstated", self.section("QUIET 90+ DAYS"))

    def test_failed_passes_per_feature_by_month(self):
        trend = self.section("FAILED PASSES PER FEATURE")
        self.assertIn("2026-10  3 features  1.3", trend)  # ABC-1 failed twice, ABC-2 and ABC-3 once each
        self.assertIn("2026-12  1 features  0.0", trend)


if __name__ == "__main__":
    unittest.main()
