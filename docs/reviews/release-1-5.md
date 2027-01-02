# Review of release 1.5.0: checks for anything you build with

- **Date:** 2027-01-02
- **Lane:** careful. The lane check answered "Careful: touches guard rails (.agents/skills/audit-a-project/SKILL.md), guard rails (tests/test_samples.py uses process.exit, which can end the test run early), new package (pyproject.toml), what works (tests/test_samples.py)", and named the existing tests that changed. The "new package" in `pyproject.toml` is this release's version number. `process.exit` is in a planted test that must fail.
- **Asked:** 2027-01-01, in chat
- **Merged:** not yet
- **Built with:** claude
- **Branch:** `claude/any-technology`

## What the slice delivers

Ready-made checks existed only for Python and for web apps with Vite. The owner asked for checks for everything a person builds with, and above all that nobody can miss the step where they learn which checks they need. "No good tool" is a fine answer.

- Each project lists what it uses, what checks it and why. The check stops at anything that is not on the list (EN-8).
- A guide of 36 technologies, and `playbook suggest`, which prints the part a project needs.
- A skill, `set-up-checks`, that explains, asks, sets up and proves each check.
- Four new ready-made sets: Next.js, Astro, plain HTML, CSS and JavaScript, and a TypeScript back end with Postgres.
- Stronger security rules for every TypeScript and JavaScript set, and the wider semgrep rules for Python.

Choices made while building, for the owner to change:

- A speed check for Python is left out: that set starts with no server to measure.
- The new sets need packages that were not in the approved table, because the approved ones ask for them: `@testing-library/dom`, and the type descriptions `@types/node`, `@types/react` and `@types/react-dom`.
- The script limit for a Next.js page is 250 KB, not 150 KB: an empty page already sends 136 KB.
- A file with an ending the check doesn't know must be named, even when it turns out not to be code.

## Checks

- `scripts/check --base origin/main`: passed on `9614155`, 1,486 tests, none skipped. Only this record has changed since.
- The 50 slow sample tests, which build twelve projects: passed on `9614155`.
- Every check of every ready-made set was proven with a planted mistake (`tests/sample_mistakes.py`).
- The swap tests of the Postgres example also passed against a real Postgres, started for that and stopped again.
- A Go server and a Vue site were started from blank, and the guide's advice was tried on them with planted mistakes.

## Reviewers

| Reviewer | Company | Ran? | Findings | What was done about them |
|---|---|---|---|---|
| Claude | Anthropic | Yes, a fresh Claude that did not write this change, twice | First look: eight that had to be repaired. The list check missed packages in several places and every language it did not know, the security rules missed common spellings, the plain JavaScript set never installed its browser, and the README and guide claimed more than was tested. Eight more should be repaired. Second look: nothing that blocks the release. The stricter rules stopped some ordinary safe code and files that common tools write | All repaired, each with a test, but for these, which are written down as limits: jQuery's `.html()`, a password scrambled in two steps, Git submodules, and files without an ending that are not well known |
| CodeRabbit | CodeRabbit | Not yet: it runs on the pull request | | |
| Codex | OpenAI | No: it was not asked to review this change | | |
| Gemini | Google | No: it runs when the owner asks | | |

## Owner saw it work

Not yet.

## Documents updated

- [x] README, `CHANGELOG.md`, `docs/known-limits.md` and `docs/setup/ai-tools.md`
- [x] ADR-0020
- [x] `docs/libraries.md`, this repo's own list

## Owner said "merge"

Not yet.
