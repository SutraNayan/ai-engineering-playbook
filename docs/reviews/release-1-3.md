# Review of release 1.3.0: swappable parts, local checks first, protect what works

- **Date:** 2026-12-30
- **Lane:** careful. The lane check answered "Careful: touches guard rails (.agents/skills/audit-a-project/SKILL.md), new package (pyproject.toml). Changes tests that already existed: tests/fixtures/profiles/language/fake-lang/profile.toml, tests/fixtures/profiles/language/fake-strict/profile.toml, tests/test_ci_template.py and 12 more." The "new package" part is this release's version number; no package is added.
- **Asked:** 2026-12-30, in chat
- **Merged:** (empty until the owner says merge)
- **Built with:** claude
- **Branch:** `claude/release-1-3`

## What the slice delivers

This work was built and reviewed step by step in a private copy of this playbook. This change brings it here without private project details. ADR-0017 and ADR-0018 hold the decisions.

- A full project chooses its overall shape on purpose, and each outside library or service sits behind its own adapter (ADR-0017).
- The full check runs before every push. A Claude Code cloud session with one project open switches the checks on by itself. Slow checks run weekly.
- `docs/what-works.md` lists the approved features. A change to a test that protects one is careful.
- `scripts/merge --backup`, for when GitHub has no minutes.
- The `review` skill can review a branch before it has a pull request.

## Checks

All run on 2026-12-30.

- `scripts/check --base origin/main`: all checks passed on `7f0b3c5` (1,246 tests) and on `d177eb6` (1,258 tests), none skipped. After `d177eb6` only the three points from CodeRabbit's second look changed; the check ran again before they were pushed.
- On `8bf9dcc`: all checks passed (1,260 tests, none skipped), and the 25 slow sample tests passed. Only this record changed after that.
- The slow tests: 41 passed on `d177eb6`. They build the three sample projects and plant mistakes that each new check must catch.

**Not tried:** a real backup merge, a real new cloud session switching the checks on by itself, and any of the scripts on a Mac.

## Reviewers

| Reviewer | Company | Ran? | Findings | What was done about them |
|---|---|---|---|---|
| Claude | Anthropic | Yes, a fresh Claude that did not write this change | None critical, five important, five minor. The important ones: two texts needed tighter wording, the upgrade steps left files out, this record was unfinished, and the guide for the AI tools did not say how to use the commands | All fixed |
| CodeRabbit | CodeRabbit | Yes, three times, on pull request #5 | 22, all minor: 19, then 3 in the fixes. The third look found nothing more. The ones that mattered: a protected folder that is a submodule could change unnoticed, a read of a setting could hide in a second settings file or behind another name, the push check did not look again at the end, and an audit could miss a check that crashed | 17 fixed, almost every code fix with a test. Two are partly fixed: EN-1's title still says "every push" though a tag push runs no check (the text below it says so), and the local review works the lane out with the branch's own checker (the merge helper uses main's). Two are rare and written in `docs/known-limits.md` (switching branches during a check, and `main` moving in the seconds before a backup merge). One was left: principle 4 stays short, and its exceptions are in `playbook/03-structure.md` |
| Codex | OpenAI | Not yet: there is no pull request | | |
| Gemini | Google | Not yet: it runs when the owner asks | | |

## Owner saw it work

Partly. On 2026-12-29 the owner was shown the results of running the five features in `docs/what-works.md`, in the private copy, and approved listing them. The other parts: not yet.

## Documents updated

- [x] The setup guide: this repo's and the one new projects get
- [x] Decision records: ADR-0017, ADR-0018 and their index rows
- [x] `docs/QUALITY.md` and `docs/known-limits.md`

## Owner said "merge"

2026-12-30: "Yes", to the question whether to merge pull request #5 (version 1.3.0) into this repo.
