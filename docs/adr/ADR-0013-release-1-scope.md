# ADR-0013: Release 1 scope, stacked profiles, approval for each profile, macOS and Linux, CI-minute schedule

- **Status:** Accepted
- **Date:** 2026-12-07
- **Decided by:** Claude's calls, accepted with the design

## Context
The playbook has to be small enough to ship and still give the first new project everything it needs to start. The repos are private, so CI minutes are limited (GitHub Free includes about $12 of CI compute a month).

## Options considered
The spec records no lost options for these calls: reason not recorded.

## Decision
1. **Release 1** is everything the first new project needs to start: the principles, questions, process, structure and trust documents; every template; the start-a-project and audit-a-project skills; the merge helper and the alarm on `main`; the Python service, TypeScript web and web app profiles; and the playbook's own checks. **Release 2** adds review-a-slice and the API, AI agent and website profiles, ahead of bringing Maya and the portfolio in line. Changes to the Maya repo happen only in that catch-up, with the owner's approval.
2. **Profiles stack.** A project picks one or more language profiles and one or more product types. Each profile adds its steps to the one `check` command and the one CI file, under its own heading, and everything lands in one report. Where two profiles answer the same question, the stricter threshold wins.
3. **The owner approves each profile** before its first use, from a one-page plain-words summary: what each tool checks, who publishes it, and its threshold. The build plan stops at each of these approvals.
4. **Two operating systems:** setup guides cover macOS (the owner's machine) and Linux (CI and cloud sessions). Only install lines differ, and each is marked.
5. **CI minutes are limited:** fast checks run on every pull request; slow ones (mutation testing, the playbook's sample-project builds) run nightly and before releases.

## Why
The spec gives the scope as what the first new project needs to start. For the rest it gives these as Claude's calls with no further reasons: reason not recorded. The CI-minute schedule follows from the stated limit on CI minutes.

## Consequences
- The profile's tools are verified (publisher, source repo, age, usage) before they go in, and the result is recorded in the profile.
- Maya and the portfolio stay as they are until Release 2.

## Revisit if
Reason not recorded.
