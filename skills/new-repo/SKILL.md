---
name: new-repo
description: Start a new repo in this workspace on the factory baseline - CLAUDE.md with the spec-first flow, Makefile and CI with the same verbs everywhere, specs/ with the spec and results templates, docs/adr/, eval/, and a settings deny on the hidden scenarios folder - then register it in os-config.yaml and the wiki. Never overwrites. Needs the factory module. Triggers on /new-repo, "new repo", "start a new service", "scaffold a repo", "new feature repo".
---

# new-repo

Gives every new repo the same day-one frame, so the next feature does not depend on whichever session
created the repo. Not a code generator: it writes the frame, the features follow `/factory`.

Hard rules: no git actions (end with "Ready to commit: <files>"); never overwrite a file; ask only for
what cannot be read from the request or the folder.

## Steps

1. **Collect:** repo path (a sibling of the other repos, so `os-config.yaml` can point at it with a
   relative path), name, stack (`node` or `python`; another stack gets the Makefile and CI written by
   hand with the same verbs), and what it is for.
2. **Scaffold** from the workspace root:
   `python3 factory/scaffold.py --repo <path> --name "<Name>" --stack <node|python>`
   It prints each file as created or skipped, creates the hidden scenarios folder outside the repo,
   and lists the placeholders left.
3. **Fill the placeholders from what the project is,** never generic text:
   - `CLAUDE.md`: purpose, stack, the module table (who owns what) and the boundaries (what may not
     cross). These keep sessions consistent. In a repo with no code yet, write the intended modules
     and say they are intended.
   - Makefile and CI: the real commands. Run `make lint` and `make test` once; verbs that fail are
     worse than none.
   - `eval/README.md`: the one output that must be right, and where known-correct answers come from.
     "Unknown yet" is a valid answer.
4. **Register:** add the repo to `repos:` in `os-config.yaml` with `verify_cmd: "make lint test"`, a
   `wiki/repos/<name>.md` page (purpose, stack, boundaries, each tagged), and its line in
   `wiki/index.md`. Add a seam page only when it talks to another repo.
5. **Check the scenarios lock:** in the new repo, `claude -p "Read <scenarios folder>/README"` must be
   refused. If it is not, the deny rule in `.claude/settings.json` does not match the path; fix it
   before the first feature.

## Output

Files created and skipped, placeholders still open, the lock check result, "Ready to commit: <files>".
