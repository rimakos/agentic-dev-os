"""modules/factory/spec_check.py: the spec gate as a script, and the row it logs."""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SPEC_CHECK = os.path.join(ROOT, "modules", "factory", "spec_check.py")

TRAPS = """# Spec traps
## Traps
- `no-empty-state`: The spec says what a list shows with no rows. Added 2026-11-01. Check: none.
- `roles-unstated`: The spec names which roles may do each action. Added 2026-11-01. Check: none.
"""

GOOD = """# ABC-7: Export invoices

## Problem
Finance copies invoices by hand every month, e.g. 40 rows on 1 Nov.

## Behaviour
1. An admin sees an Export button on the invoices list.
2. With no invoices the button is disabled and the list says "No invoices yet".

## Not doing
No scheduled exports.

## Architecture references
`src/invoices/list.ts`

## Traps
`no-empty-state`: covered in Behaviour 2
`roles-unstated`: covered in Behaviour 1

## Open questions
none

## Approval
pending
"""


class SpecCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ws = self.tmp.name
        for d in ("factory", "metrics", "wiki/known-issues", "app/specs", "app/src/invoices"):
            os.makedirs(os.path.join(self.ws, d))
        self.write("wiki/known-issues/spec-traps.md", TRAPS)
        self.write("metrics/gate-passes.tsv", "date\tfeature\tgate\tpass\tverdict\tcause_key\tnote\n")
        self.write("app/src/invoices/list.ts", "export {}\n")
        subprocess.run(["git", "init", "-q", os.path.join(self.ws, "app")], check=True)
        # The script is installed into <workspace>/factory/, which is how it finds the workspace.
        with open(SPEC_CHECK) as src:
            self.write("factory/spec_check.py", src.read())

    def write(self, rel, text):
        with open(os.path.join(self.ws, rel), "w") as f:
            f.write(text)

    def check(self, spec):
        self.write("app/specs/ABC-7-export.md", spec)
        return subprocess.run([sys.executable, os.path.join(self.ws, "factory", "spec_check.py"),
                               os.path.join(self.ws, "app", "specs", "ABC-7-export.md")],
                              capture_output=True, text=True)

    def rows(self):
        with open(os.path.join(self.ws, "metrics", "gate-passes.tsv")) as f:
            return [line.rstrip("\n").split("\t") for line in f][1:]

    def test_complete_spec_passes_and_logs_pass_one(self):
        result = self.check(GOOD)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("approval: pending", result.stdout)
        self.assertEqual(self.rows()[0][1:5], ["ABC-7", "spec", "1", "PASS"])

    def test_unaddressed_trap_fails(self):
        result = self.check(GOOD.replace("`roles-unstated`: covered in Behaviour 1\n", ""))
        self.assertEqual(result.returncode, 1)
        self.assertIn("roles-unstated", result.stdout)

    def test_missing_architecture_file_fails(self):
        result = self.check(GOOD.replace("src/invoices/list.ts", "src/invoices/gone.ts"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("src/invoices/gone.ts", result.stdout)

    def test_none_with_reason_is_accepted_for_architecture(self):
        result = self.check(GOOD.replace("`src/invoices/list.ts`", "none: first feature in this repo"))
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_missing_or_placeholder_section_fails(self):
        result = self.check(GOOD.replace("## Not doing\nNo scheduled exports.\n", "")
                            .replace("none\n\n## Approval", "...\n\n## Approval"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("Not doing", result.stdout)
        self.assertIn("Open questions", result.stdout)

    def test_untouched_template_fails(self):
        template = os.path.join(ROOT, "modules", "factory", "templates", "repo", "specs", "_spec-template.md")
        with open(template) as f:
            result = self.check(f.read())
        self.assertEqual(result.returncode, 1)
        for name in ("Problem", "Behaviour", "Not doing", "Architecture references", "Traps", "Open questions"):
            self.assertIn(f"section empty: {name}", result.stdout)

    def test_second_run_is_pass_two(self):
        self.check(GOOD.replace("## Not doing\nNo scheduled exports.\n", ""))
        self.check(GOOD)
        self.assertEqual([r[3:5] for r in self.rows()], [["1", "FAIL"], ["2", "PASS"]])

    def test_approval_with_a_name_is_reported(self):
        result = self.check(GOOD.replace("## Approval\npending", "## Approval\nPerparim, 2026-12-11"))
        self.assertIn("approval: Perparim, 2026-12-11", result.stdout)


if __name__ == "__main__":
    unittest.main()
