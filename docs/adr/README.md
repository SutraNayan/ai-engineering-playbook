# Architecture Decision Records (ADR)

Every decision that shapes the playbook gets a short record here, one record per topic: what we chose, what else we considered, and why. This means you can come back months later and understand a choice without having to remember it.

Each record has an ID like **ADR-0001**. Use that ID wherever a decision is mentioned: in other records, commits, `AGENTS.md` and conversation.

## Rules
1. **One topic per file**, numbered in order: `ADR-NNNN-short-title.md`. Copy `template.md`. Record only decisions that matter later: scope, what other projects or the agent notice, safety rules, technology, services, cost and process. Small calls (wording tweaks, test details, implementation choices) go in the slice's review record instead.
   - **A connected decision is an update, not a new file:** add it to the existing record's **Updates** section with its date, who decided, the decision and why.
2. **Record it the moment it's made**, in the same session, while the reasons are fresh.
3. **Say who decided.** Either the owner decided it, or it was Claude's call that the owner accepted.
4. **Write down the options that lost** and why they lost. That's the part you forget first.
5. **Never rewrite an accepted decision's text.** A change on the same topic is a dated update that says what changed and why. Only when the whole approach is replaced, write a new record that *supersedes* the old one, and mark the old one `Superseded by ADR-NNNN`. The history stays readable.
6. **If the reason is unknown, say so** ("reason not recorded"). Don't make one up later.
7. **Update the index below** whenever a record is added, updated (add "updated YYYY-MM-DD") or its status changes.
8. **Every technology choice gets a decision table** (see `template.md`), shown to the owner before they pick.

## Statuses
- `Proposed`: being discussed, not yet agreed
- `Accepted`: agreed and in force
- `Superseded by ADR-NNNN`: replaced by a later decision
- `Rejected`: considered and turned down (kept so we don't re-argue it)

## Words used in these records
- **The owner** is Nayan, who decides. **Claude** is the AI agent that proposed and built.
- **Maya** is an AI phone assistant Nayan built before this playbook ([case study](https://nayansutradhar.com/projects/maya/)). **The portfolio** is [nayansutradhar.com](https://nayansutradhar.com/).
- **The spec** is the original design document. It is not included here.

## Index
| # | Decision | Status | Date |
|---|----------|--------|------|
| [ADR-0001](ADR-0001-dedicated-private-playbook-repo.md) | A dedicated private playbook repo | Accepted | 2026-12-07 |
| [ADR-0002](ADR-0002-one-repo-start-step-builds-projects.md) | One repo; the start step builds each project from templates and profiles | Accepted | 2026-12-07 |
| [ADR-0003](ADR-0003-free-enforcement-first.md) | Free enforcement first; branch protection when Pro is present; the owner says "merge" | Accepted | 2026-12-07 |
| [ADR-0004](ADR-0004-agents-md-single-source.md) | `AGENTS.md` is the single source; thin adapters for each tool | Accepted | 2026-12-07 |
| [ADR-0005](ADR-0005-design-step-before-build-plan.md) | A visible design step signed off before the build plan; tool-neutral prototype viewing | Accepted | 2026-12-07 |
| [ADR-0006](ADR-0006-brain-separate-from-body.md) | Brain separate from body, enforced by a boundary check | Accepted | 2026-12-07 |
| [ADR-0007](ADR-0007-setup-guide-works-without-ai.md) | A setup guide that works without AI, proven in CI | Accepted | 2026-12-07 |
| [ADR-0008](ADR-0008-standard-naming.md) | Standard naming per language plus project-wide conventions | Accepted | 2026-12-07 |
| [ADR-0009](ADR-0009-decision-tables.md) | Decision tables for every technology choice | Accepted | 2026-12-07 |
| [ADR-0010](ADR-0010-ai-tools-block.md) | The AI tools block; installing needs the owner's yes | Accepted | 2026-12-07 |
| [ADR-0011](ADR-0011-ui-rules-against-generic-ai-output.md) | UI rules against generic AI output | Accepted | 2026-12-07 |
| [ADR-0012](ADR-0012-reviewers-rotate-by-builder.md) | Reviewers rotate by the builder's company, with an honest fallback | Accepted | 2026-12-07 |
| [ADR-0013](ADR-0013-release-1-scope.md) | Release 1 scope, stacked profiles, approval for each profile, macOS and Linux, CI-minute schedule | Accepted | 2026-12-07 |
| [ADR-0014](ADR-0014-profiles-common-and-python.md) | The common and Python service profiles; small projects get one rules module | Accepted | 2026-12-08 |
| [ADR-0015](ADR-0015-profiles-typescript-and-web-app.md) | The TypeScript web and web app profiles; SE-3 strict for shipped code, high or critical for tools | Accepted | 2026-12-08 |
| [ADR-0016](ADR-0016-change-lanes.md) | Change lanes (quick, normal, careful) and three AI reviewers | Accepted | 2026-12-14 |
| [ADR-0017](ADR-0017-architecture-shape-and-swappable-parts.md) | Choose the overall shape on purpose; every outside library behind its own adapter | Accepted | 2026-12-27 |
| [ADR-0018](ADR-0018-local-first-and-protect-what-works.md) | Check locally before every push; a backup merge when GitHub has no minutes; protect approved features | Accepted | 2026-12-29, updated 2026-12-30 |
| [ADR-0019](ADR-0019-needs-choose-the-technology.md) | The project's needs choose the technology; a missing profile never decides it | Accepted | 2026-12-30, updated 2026-12-30 |
| [ADR-0020](ADR-0020-every-library-gets-an-answer.md) | Every language and library gets an answer, and the check stops without one | Accepted | 2027-01-01 |
