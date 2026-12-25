# ADR-0003: Free enforcement first; branch protection when Pro is present; the owner says "merge"

- **Status:** Accepted
- **Date:** 2026-12-07
- **Decided by:** Owner

## Context
The repos are private and on the GitHub Free plan, which doesn't offer branch protection on private repos. Rules still have to stop a failing change from merging.

## Options considered
1. **Require GitHub Pro.** Rejected as a dependency: about $4 a month (third-party figure; GitHub's own pricing page shows no Pro price), and the kit should work on any plan.
2. **Free enforcement first; switch on branch protection automatically when Pro is present.** Chosen.

## Decision
Enforce the rules with free means first, and switch on branch protection with the checks required when the account has GitHub Pro. The free means are:
1. AI agents never push to `main`; every change goes through a pull request.
2. Failing checks show on the pull request.
3. A merge helper merges only when every check has passed. AI agents merge only through it, and only after the owner says "merge" in the conversation. The review record notes the owner's sign-off.
4. CI runs again on `main` after every merge and opens an issue if anything fails.
5. Pre-commit hooks catch most problems before a change leaves the machine.

## Why
The kit has to work on any plan, so it can't depend on Pro.

## Consequences
- Every `AGENTS.md` carries the rule that agents never push to `main`.
- The merge helper must refuse when checks are missing, pending or failed.

## Revisit if
Reason not recorded.
