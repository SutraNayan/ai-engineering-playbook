# Review of release 1.3.1: easier first steps

- **Date:** 2026-12-30
- **Lane:** careful. The lane check answered "Careful: touches guard rails (.agents/skills/audit-a-project/SKILL.md), new package (pyproject.toml). Changes tests that already existed: tests/test_skills.py." The "new package" part is this release's version number; no package is added. The changed test counts the install lines that name a version, and there are fewer now.
- **Asked:** 2026-12-30, in chat
- **Merged:** as pull request #6, after the owner's words below
- **Built with:** claude
- **Branch:** `claude/release-1-3-1`

## What the slice delivers

The owner tried 1.3.0 on a Mac, step by step, as a newcomer would. It worked, and these came out of it:

- The "Next steps" that `playbook init` prints are eight short lines, in the order that works. The first check fails until the careful list is confirmed, and the old text did not say so.
- A one-line install for Claude Code in the README that does not lock the version, one install for the tools that share a skills folder, and how to update each.
- `docs/known-limits.md` says what was tried on a Mac and in Claude Code, and what was not.
- EN-1's title no longer promises a check when a tag is pushed.

## Checks

All run on 2026-12-30.

- On the first version of this change: `scripts/check --base origin/main` passed (1,264 tests, none skipped), and the 25 slow sample tests passed.
- On `d7ea74a`, after the review below and the trials in Codex and Gemini CLI: all checks passed (1,265 tests, none skipped), and the 25 slow sample tests passed.
- After that only the seven points from CodeRabbit's two reviews changed. The full check ran again before each push, and the 25 slow sample tests passed again on `e6401cc`.
- The install and update commands in `docs/setup/ai-tools.md` were run on Linux: Claude Code's in empty settings folders, the shared one in an empty home folder and over an old copy.

## Reviewers

| Reviewer | Company | Ran? | Findings | What was done about them |
|---|---|---|---|---|
| Claude | Anthropic | Yes, a fresh Claude that did not write this change followed the new steps for a small and a full project | Six minor: Git basics a newcomer lacks, and five texts that said too much or too little. On a second look, one important (a wrong minimum version of Claude Code) and two minor texts | All fixed |
| CodeRabbit | CodeRabbit | Yes, on pull request #6 | Four minor: the date needs quotes and the steps did not show it, the help with Git was printed too and made the steps long again, and two texts were imprecise. On a second look, three more minor texts: the example date could be copied as it was, the upgrade note left out EN-1's row, and this table was out of date | All fixed |
| Codex | OpenAI | No: it was not asked to review this change | | |
| Gemini | Google | Not yet: it runs when the owner asks | | |

## Owner saw it work

2026-12-30, on 1.3.0: the owner made, checked, saved and pushed a small project on a Mac, saw a broken push and a push to `main` refused, installed the plugin, and used the start command as far as its first questions in Claude Code. The owner then tried it in Codex and Gemini CLI and reported that it worked. The new texts of 1.3.1: not yet.

## Documents updated

- [x] The setup guide new projects get
- [x] Decision records: ADR-0018 has a dated update
- [x] `docs/known-limits.md`

## Owner said "merge"

2026-12-30: "merge it", to the question whether to merge pull request #6 (version 1.3.1) into this repo once the last checks pass.
