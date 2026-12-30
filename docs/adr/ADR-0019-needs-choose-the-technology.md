# ADR-0019: The project's needs choose the technology, not the playbook's profiles

- **Status:** Accepted
- **Date:** 2026-12-30
- **Decided by:** Owner

## Context
An AI that read this playbook said that the web profiles are built around Vite, that there is none for Next.js or for a TypeScript server with a database, and that a missing profile had to be built before a project could go on. It had read the start-a-project skill correctly: that was the rule.

The rule made any technology without a profile look like extra work, so the playbook was steering a choice that belongs to the project. The rules in `playbook/` name no framework. Only the profiles do, because they hold the tools of the first projects.

## Options considered
1. **Change the rule: technology first, checks after (chosen).** The project brings its own checks when no profile fits.
2. **Build more profiles** (Next.js, a TypeScript server and others). There would always be a missing one, and each needs upkeep.
3. **Take the profiles out.** The rules would stay, but every project would set up its checks from nothing, and machines would enforce less at the start.

## Decision
Option 1.
- The project's needs choose the technology.
- Whether a profile exists never counts for or against an option, and is not in the decision table.
- When none fits, the project sets up its own checks in its first slice. They answer the same questions, and the owner approves them the same way.

## Why
- Principle 1: what before how.
- The questions are what keeps quality the same across projects. The tools that answer them may differ.
- The kit mostly allows it already. `playbook init` works with no language profile and lists the open questions as gaps, and `scripts/check` runs a check added to `.playbook/checks.tsv`. A test proves both.

## Consequences
- The first slice of a project with a new technology is bigger, because its checks are set up there.
- Until they are, `docs/QUALITY.md` shows the open questions as gaps.
- New packages are found by themselves in Python and JavaScript projects. For another technology, the project lists its package files as guard rails.
- The web-app profile still builds and serves its screens with Vite, and its summary now says so in its first line.

## Revisit if
Two projects use the same technology and each keeps its own checks: then make them a profile.

## Updates
**2026-12-30, Claude's call, release 1.3.0:** this release adds a list of approved features and a check that their tests exist (RE-7, [ADR-0018](ADR-0018-local-first-and-protect-what-works.md)). The checker reads tests in Python, TypeScript and JavaScript only. In another language it can't protect an approved feature until it learns that language, so that is work for the project's first slice, not a point against the technology.
