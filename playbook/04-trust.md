# Trust

How the owner can rely on code they didn't read line by line, and say so to anyone who asks.

## Enforcement without GitHub Pro

GitHub Free doesn't offer branch protection on private repos, so the rules are enforced another way:

1. AI agents never push to `main`; every change goes through a pull request (a rule in every `AGENTS.md`, and a pre-push hook that refuses a push to `main`).
2. Failing checks show on the pull request.
3. A merge helper (script and skill) merges only when every check has passed. AI agents merge only through it, and only after the owner says "merge" in the conversation. The one exception is a backup merge, when GitHub has no minutes and the owner says "backup merge" ([ADR-0018](../docs/adr/ADR-0018-local-first-and-protect-what-works.md)). The review record notes the owner's sign-off.
4. CI runs again on `main` after every merge and opens an issue if anything fails.
5. Pre-commit hooks catch most problems before a change leaves the machine.

When the account has GitHub Pro, setup also switches on branch protection with the checks required.

## The trust statement

`docs/QUALITY.md` states, in plain words, how the project's code is checked: which questions apply, which tool answers each, the thresholds, what isn't covered and why, and the latest results from `check`. Its first lines are a short statement the owner can say out loud; every sentence points to something a person can verify.

### A sample statement

This is the shape of the first lines. Each sentence points at the question that backs it (see [the questions](01-questions.md)). A real project fills in its own tools and numbers, and drops any sentence it cannot back.

> - Every change runs one command, `scripts/check`, before it is committed and again in CI (EN-1, EN-2). It checks style, types, tests with a coverage floor, and secrets (CQ-1, CQ-3, RE-2, SE-1).
> - Tests are written first and are proven to catch bugs (RE-1, RE-3).
> - AI agents never push to `main`, and merges go only through a helper that refuses failing checks, after the owner says "merge" (EN-3, EN-4).
> - What is not covered, and why, is listed in this file.
> - The setup guide has been run from an empty machine (EX-1).

`QUALITY.md` never claims a reviewer from another company that didn't run.

## Reviewers

Every change gets an independent second reviewer, and the owner settles disagreements (principle 8). Reviews come from companies other than the one that built the change.

- Every commit carries a trailer naming the tool that wrote it (for example `Built-with: codex`).
- `scripts/review` (Release 2; until then the reviews are run by hand and recorded in `docs/reviews/`) will group tools by company: Anthropic (Claude Code), OpenAI (Codex), Google (Gemini CLI, Antigravity). It will run the reviewers from the other companies that `scripts/doctor` finds installed and signed in. Each runs read-only, without interaction and with the same brief.
- It will save every report under `docs/reviews/` and write in the review record which reviewers ran and which couldn't.

### Rotation

| Built in | Reviewed by |
|---|---|
| Claude Code | Codex and Gemini CLI |
| Codex | Claude Code and Gemini CLI |
| Antigravity | Claude Code and Codex |

With Claude as builder, Codex is the default second reviewer. It works on the owner's Mac through Claude Code's Codex plugin. Gemini CLI is the third reviewer for high-risk slices once its sign-in is fixed.

Cloud sessions don't have Codex or Gemini. There a fresh Claude reviewer with a different brief stands in, and the review record says so.
