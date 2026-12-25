# ADR-0002: One repo; the start step builds each project from templates and profiles

- **Status:** Accepted
- **Date:** 2026-12-07
- **Decided by:** Claude's proposal, accepted by the owner

## Context
A new project has to get the playbook's folders, checks, CI and rules. The question was how the kit reaches the project.

## Options considered
1. **A GitHub template repo** ("use this template"). Rejected: it copies one snapshot, so projects drift from later improvements, and it would copy the playbook's own documents into every project.
2. **One repo holding the playbook, templates, profiles and skills; the "start a project" skill builds each new project from the templates and the profiles that match its technology map.** Chosen.
3. **Global AI instructions only.** Rejected: they don't set up folders, checks or CI, and the owner ruled out anything more than a suggest-only global note.

## Decision
Keep the playbook, templates, profiles and skills in one repo. The start-a-project skill builds each new project from the templates and from the profiles that match the project's technology map.

## Why
It avoids the snapshot drift of a template repo and does the setup that global instructions can't. Later improvements reach projects through versioned releases and the audit skill.

## Consequences
- Releases are numbered and have a changelog; each project records its release in `.playbook-version`.
- The audit skill reports what changed since a project's release.

## Revisit if
Reason not recorded.
