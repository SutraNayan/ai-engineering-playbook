# Quality: how engineering-playbook is checked

This is the trust statement for engineering-playbook. Each line can be checked by anyone who opens this repo.

- One command, `scripts/check`, runs every check. It ends with "All checks passed".
- CI runs the same command on every pull request and every push to `main` (`.github/workflows/ci.yml`). Sample projects built from the templates are checked by `.github/workflows/samples.yml`.
- The playbook release this repo follows is in `.playbook-version`.

| Question | How it's checked |
|---|---|
| Style and formatting | ruff check and ruff format |
| Types | pyright, strict mode |
| Tests and a coverage floor | pytest with pytest-cov, at least 80 % |
| Documents and generated blocks | `playbook doccheck` and `playbook generate --check` |
| Secrets | gitleaks, in `scripts/check` and in the pre-commit hooks |
| Commit messages | the `playbook-commit-msg` pre-commit hook, which `scripts/setup` installs |
| No push to `main` | the `playbook-pre-push` pre-commit hook, which `scripts/setup` installs; merges go through `scripts/merge` |
| The full check before a push | the `playbook-push-check` pre-commit hook, which `scripts/setup` installs, runs `scripts/push-check` |
| The folder map, the AI tool files pointing to `AGENTS.md`, pinned CI actions | `scripts/playbook_check.py` structure, adapters and workflows, run by `scripts/check` |
| Every approved feature has its tests | `docs/what-works.md` lists them; `scripts/playbook_check.py` what-works, run by `scripts/check`, checks that each test file exists and has a test in it |
| The repo follows its own playbook | `playbook audit . --strict`, run by `scripts/check` |
| The repo's copies of the kit match the templates | a test (`tests/test_skills.py`) checks they are byte for byte the same |

## Notes from setup

`scripts/setup` writes what it finds out about this repo between the two markers below, such as whether GitHub allows branch protection.

<!-- notes -->
<!-- /notes -->

Known limits for 1.3.0 are in [known-limits.md](known-limits.md).
