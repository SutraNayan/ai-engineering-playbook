# ADR-0007: A setup guide that works without AI, proven in CI

- **Status:** Accepted
- **Date:** 2026-12-07
- **Decided by:** Owner (the decision); Claude's call (the mechanism)

## Context
A human developer who joins, reviews or takes over has to be able to follow any project without AI.

## Options considered
The spec records no lost options: reason not recorded.

## Decision
`docs/setup/README.md` takes a person from an empty computer to a running app, in numbered steps. Each step says who does it (owner, AI, or either), why, the exact command, how to check it worked, and what to do if it fails. Whenever an AI installs or configures anything, the guide changes in the same change.

The mechanism, Claude's call: the automatable steps live in one script, `scripts/setup`, which the guide explains step by step. CI runs that script on a fresh Linux machine and then runs `check`, so a wrong guide fails the build. Steps only a person can do (creating accounts, entering keys) are listed as manual; CI uses dummy values for them, and `QUALITY.md` says exactly which steps are proven automatically and which are manual.

## Why
A guide that CI runs can't quietly go wrong. Reason not recorded beyond that.

## Consequences
- Setup guides cover macOS (the owner's machine) and Linux (CI and cloud sessions); only the install lines differ, and each is marked (see ADR-0013).
- `QUALITY.md` states which setup steps are proven and which are manual.

## Revisit if
Reason not recorded.
