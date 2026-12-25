# ADR-0012: Reviewers rotate by the builder's company, with an honest fallback

- **Status:** Accepted
- **Date:** 2026-12-07
- **Decided by:** Owner and Claude

## Context
Every change needs an independent second reviewer (principle 8). The owner builds in Claude Code, Codex and Google Antigravity and also uses Gemini CLI. Cloud sessions have only one tool.

## Options considered
The spec records no lost options: reason not recorded.

## Decision
Reviews come from companies other than the one that built the change.
- Every commit carries a trailer naming the tool that wrote it (for example `Built-with: codex`).
- `scripts/review` groups tools by company: Anthropic (Claude Code), OpenAI (Codex), Google (Gemini CLI, Antigravity). It runs the reviewers from the other companies that `scripts/doctor` finds installed and signed in. Each runs read-only, without interaction and with the same brief (exact flags confirmed per tool).
- It saves every report under `docs/reviews/` and writes in the review record which reviewers ran and which couldn't.
- So building in Claude means Codex and Gemini review; building in Codex means Claude and Gemini; building in Antigravity means Claude and Codex.
- With Claude as builder, Codex is the default second reviewer. It works on the owner's Mac through Claude Code's Codex plugin, as it did on Maya. Gemini CLI is the third reviewer for high-risk slices once its sign-in works (see `docs/learn/ai-tool-adapters.md`).
- **Honest fallback:** cloud sessions don't have Codex or Gemini, so there a fresh Claude reviewer with a different brief stands in, and the review record says so. `QUALITY.md` never claims a reviewer from another company that didn't run.

## Why
Principle 8: every change gets an independent second reviewer, and the owner settles disagreements. The spec gives no further reason for choosing reviewers from other companies: reason not recorded. The fallback is recorded so that `QUALITY.md` never claims a review that did not run.

## Consequences
- The review-a-slice skill (Release 2) runs the checks, then these reviews, and writes the review record.
- A third reviewer is used for high-risk slices.

## Revisit if
Gemini CLI's sign-in is fixed (the third reviewer then becomes available).
