# Review of release 1.1.1: the project's needs choose the technology

- **Date:** 2026-12-30
- **Lane:** careful. The lane check answered "Careful: touches guard rails (.agents/skills/audit-a-project/SKILL.md), new package (pyproject.toml)." The "new package" part is this release's version number; no package is added.
- **Asked:** 2026-12-30, in chat
- **Merged:** (empty until the owner says merge)
- **Built with:** claude
- **Branch:** `claude/needs-choose-technology`

## What the slice delivers

- The start-a-project skill no longer stops a project when no profile fits its technology. Step 5 of the process says how a project sets up its own checks (ADR-0019).
- Two tests fail if the old rule comes back or the rules in `playbook/` name Vite, Next.js or React. A third shows that a check the project adds itself runs.
- The sample project tests now wait for an old web server to close before the next check starts.

## Checks

- The three sample projects (`uv run pytest -m slow`): 3 passed. Before the fix to their test, the web sample failed twice, because a stopped web server was still closing when the next check started.
- `scripts/check --base origin/main`: all checks passed on `c483f96` (853 tests, no check skipped). An earlier run, on `2bcb535`, passed before the fix to the sample tests (852 tests). After `c483f96` only the points from CodeRabbit's review below changed; the check ran again before they were pushed.

## Reviewers

| Reviewer | Company | Ran? | Findings | What was done about them |
|---|---|---|---|---|
| CodeRabbit | CodeRabbit | Yes, on pull request #4 | Three minor: the start command could not leave out `--language`; this record lacked the last check's result; the README counted one decision record too few | All fixed |
| Codex | OpenAI | No review on the pull request yet | | |
| Claude | Anthropic | Yes, a fresh Claude that did not write the change | One minor: a line in the decision index hinted at unpublished work | Reworded |
| Gemini | Google | Not yet: it runs when the owner asks | | |

Claude built this release, so CodeRabbit is the independent reviewer. The Claude reviewer on GitHub did not run, because its token is not set in this repo.

## Owner saw it work

2026-12-30: Claude showed the owner a comparison of `main` and this change, made from a fresh download, and a project made with no profile.

## Documents updated

- [ ] The setup guide: only the version number changed
- [x] Decision records: ADR-0019 and its index row
- [x] `docs/QUALITY.md`: only the version number changed

## Owner said "merge"

2026-12-30: the owner said yes to merging pull request #4.
