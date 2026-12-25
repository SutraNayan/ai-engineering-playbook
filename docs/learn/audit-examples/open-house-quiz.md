# Playbook audit: open-house-quiz

**Summary:** 33 gaps. The repo has never adopted the playbook (no `.playbook-version`); the latest playbook version is 1.1.0.

## What the audit inferred

- Size: small, because there is no `docs/07-build-plan.md` and fewer than three numbered step documents.

## Gaps

| # | Area | Expected | Found |
|---|---|---|---|
| 1 | .github/workflows/ci.yml | a CI workflow (`.github/workflows/ci.yml`) that runs `scripts/check` | workflows exist (`test.yml`) but none runs `scripts/check` |
| 2 | .pre-commit-config.yaml | `.pre-commit-config.yaml` with a gitleaks hook and a commit-msg hook | missing |
| 3 | scripts/merge | `scripts/merge`: Merges a pull request only when every check on it has passed | missing |
| 4 | scripts/check | `scripts/check`: The one command that runs every check and writes the report | missing |
| 5 | scripts/playbook_check.py | `scripts/playbook_check.py`: The checker for the folder map, AI tool files, pinned CI actions and commit messages | missing |
| 6 | scripts/setup | `scripts/setup`: Installs what the project needs and tries to switch on branch protection | missing |
| 7 | scripts/doctor | `scripts/doctor`: Shows which AI tools and other tools are installed and signed in | missing |
| 8 | .github/workflows/review.yml | `.github/workflows/review.yml`: The Claude reviewer: reviews normal and careful pull requests and comments on them | missing |
| 9 | Secret scanning | a secret scanner (gitleaks) that blocks a commit holding a secret | no secret scanner found in the pre-commit config, CI or scripts |
| 10 | AGENTS.md | `AGENTS.md`: Rules, map and commands for every AI tool | missing |
| 11 | CLAUDE.md | `CLAUDE.md`: A pointer that loads AGENTS.md for Claude Code | missing |
| 12 | .gemini/settings.json | `.gemini/settings.json`: Gemini CLI project settings that name AGENTS.md as the context file | missing |
| 13 | docs/setup/README.md | `docs/setup/README.md`: The from-zero setup guide | missing |
| 14 | docs/QUALITY.md | `docs/QUALITY.md`: The trust statement and the latest check results | missing |
| 15 | scripts/py | `scripts/py`: Finds a Python 3.11 or newer (local, else through uv) for the project scripts | missing |
| 16 | .agents/rules/agents-md.md | `.agents/rules/agents-md.md`: The Antigravity rule that tells it to follow AGENTS.md | missing |
| 17 | .codex/config.toml | `.codex/config.toml`: Codex project settings | missing |
| 18 | .claude/settings.json | `.claude/settings.json`: Claude Code project settings: the skills it may use without asking | missing |
| 19 | .playbook/map.toml | `.playbook/map.toml`: The map of top-level folders the structure check reads | missing |
| 20 | .gitattributes | `.gitattributes`: Unix line endings for text files | missing |
| 21 | docs/review-notes.md | `docs/review-notes.md`: What the owner has already decided, which every reviewer reads first | missing |
| 22 | docs/reviews/checklist.md | `docs/reviews/checklist.md`: The shared checklist every reviewer uses | missing |
| 23 | docs/reviews/slice-review-template.md | `docs/reviews/slice-review-template.md`: The template for a slice's review record | missing |
| 24 | .playbook/checks.tsv | `.playbook/checks.tsv`: The checks scripts/check runs, from the chosen profiles | missing |
| 25 | .playbook/setup.txt | `.playbook/setup.txt`: The commands scripts/setup runs, from the chosen profiles | missing |
| 26 | .github/dependabot.yml | `.github/dependabot.yml`: Dependabot settings: weekly update proposals for CI actions and pre-commit hooks | missing |
| 27 | .agents/skills/start-a-project/SKILL.md | `.agents/skills/start-a-project/SKILL.md`: The playbook's start-a-project skill, for Codex, Antigravity and Gemini CLI | missing |
| 28 | .agents/skills/audit-a-project/SKILL.md | `.agents/skills/audit-a-project/SKILL.md`: The playbook's audit-a-project skill, for Codex, Antigravity and Gemini CLI | missing |
| 29 | .agents/skills/merge/SKILL.md | `.agents/skills/merge/SKILL.md`: The playbook's merge skill, for Codex, Antigravity and Gemini CLI | missing |
| 30 | .agents/skills/review/SKILL.md | `.agents/skills/review/SKILL.md`: The playbook's review skill, for Codex, Antigravity and Gemini CLI | missing |
| 31 | .agents/workflows/check.md | `.agents/workflows/check.md`: The Antigravity workflow that runs scripts/check | missing |
| 32 | .agents/workflows/merge.md | `.agents/workflows/merge.md`: The Antigravity workflow that points to the merge skill | missing |
| 33 | .playbook-version | `.playbook-version` holding the playbook version the repo follows | missing: this repo has never adopted the playbook |

## Catch-up plan

Enforcement comes first, then security, then the rest.

1. .github/workflows/ci.yml: run `playbook init` in a scratch folder and copy `.github/workflows/ci.yml` from it, so CI runs the same checks as your computer
2. .pre-commit-config.yaml: run `playbook init` in a scratch folder and copy `.pre-commit-config.yaml` from it, then run `pre-commit install`
3. scripts/merge: run `playbook init` in a scratch folder and copy `scripts/merge` from it
4. scripts/check: run `playbook init` in a scratch folder and copy `scripts/check` from it
5. scripts/playbook_check.py: run `playbook init` in a scratch folder and copy `scripts/playbook_check.py` from it
6. scripts/setup: run `playbook init` in a scratch folder and copy `scripts/setup` from it
7. scripts/doctor: run `playbook init` in a scratch folder and copy `scripts/doctor` from it
8. .github/workflows/review.yml: run `playbook init` in a scratch folder and copy `.github/workflows/review.yml` from it, then edit it for this project
9. Secret scanning: add the gitleaks hook and the gitleaks CI step from a fresh `playbook init` project
10. AGENTS.md: run `playbook init` in a scratch folder and copy `AGENTS.md` from it
11. CLAUDE.md: run `playbook init` in a scratch folder and copy `CLAUDE.md` from it
12. .gemini/settings.json: run `playbook init` in a scratch folder and copy `.gemini/settings.json` from it, then edit it for this project
13. docs/setup/README.md: run `playbook init` in a scratch folder and copy `docs/setup/README.md` from it, then fill it in for this project
14. docs/QUALITY.md: run `playbook init` in a scratch folder and copy `docs/QUALITY.md` from it, then fill it in for this project
15. scripts/py: run `playbook init` in a scratch folder and copy `scripts/py` from it
16. .agents/rules/agents-md.md: run `playbook init` in a scratch folder and copy `.agents/rules/agents-md.md` from it, then edit it for this project
17. .codex/config.toml: run `playbook init` in a scratch folder and copy `.codex/config.toml` from it, then edit it for this project
18. .claude/settings.json: run `playbook init` in a scratch folder and copy `.claude/settings.json` from it, then edit it for this project
19. .playbook/map.toml: run `playbook init` in a scratch folder and copy `.playbook/map.toml` from it, then edit it for this project
20. .gitattributes: run `playbook init` in a scratch folder and copy `.gitattributes` from it, then edit it for this project
21. docs/review-notes.md: run `playbook init` in a scratch folder and copy `docs/review-notes.md` from it, then fill it in for this project
22. docs/reviews/checklist.md: run `playbook init` in a scratch folder and copy `docs/reviews/checklist.md` from it, then fill it in for this project
23. docs/reviews/slice-review-template.md: run `playbook init` in a scratch folder and copy `docs/reviews/slice-review-template.md` from it, then fill it in for this project
24. .playbook/checks.tsv: run `playbook init` in a scratch folder and copy `.playbook/checks.tsv` from it, then edit it for this project
25. .playbook/setup.txt: run `playbook init` in a scratch folder and copy `.playbook/setup.txt` from it, then edit it for this project
26. .github/dependabot.yml: run `playbook init` in a scratch folder and copy `.github/dependabot.yml` from it, then edit it for this project
27. .agents/skills/start-a-project/SKILL.md: run `playbook init` in a scratch folder and copy `.agents/skills/start-a-project/SKILL.md` from it, then edit it for this project
28. .agents/skills/audit-a-project/SKILL.md: run `playbook init` in a scratch folder and copy `.agents/skills/audit-a-project/SKILL.md` from it, then edit it for this project
29. .agents/skills/merge/SKILL.md: run `playbook init` in a scratch folder and copy `.agents/skills/merge/SKILL.md` from it, then edit it for this project
30. .agents/skills/review/SKILL.md: run `playbook init` in a scratch folder and copy `.agents/skills/review/SKILL.md` from it, then edit it for this project
31. .agents/workflows/check.md: run `playbook init` in a scratch folder and copy `.agents/workflows/check.md` from it, then edit it for this project
32. .agents/workflows/merge.md: run `playbook init` in a scratch folder and copy `.agents/workflows/merge.md` from it, then edit it for this project
33. .playbook-version: once the other gaps are closed, create `.playbook-version` holding `1.1.0`
