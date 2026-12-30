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
- `scripts/check --base origin/main`: passed (852 tests) on `2bcb535`, before the test fix and this record. It runs again on the final commit before anything is pushed.

## Reviewers

| Reviewer | Company | Ran? | Findings | What was done about them |
|---|---|---|---|---|
| Codex | OpenAI | Not yet: there is no pull request | | |
| Claude | Anthropic | Yes, a fresh Claude that did not write the change | One minor: a line in the decision index hinted at unpublished work | Reworded |
| Gemini | Google | Not yet: it runs when the owner asks | | |

Only Claude has reviewed so far, and Claude built it. The wait in the sample tests was added after that review.

## Owner saw it work

Not yet.

## Documents updated

- [ ] The setup guide: only the version number changed
- [x] Decision records: ADR-0019 and its index row
- [x] `docs/QUALITY.md`: only the version number changed

## Owner said "merge"
