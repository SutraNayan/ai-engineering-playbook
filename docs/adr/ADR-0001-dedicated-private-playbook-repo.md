# ADR-0001: A dedicated private playbook repo

- **Status:** Accepted
- **Date:** 2026-12-07
- **Decided by:** Owner

## Context
The engineering rules lived inside one project, Maya, so every new project meant pointing an AI at other repos. The rules needed a home of their own.

## Options considered
1. **Keep them in Maya's own notes.** Rejected: an AI has to be pointed at the Maya repo, and the notes are mixed with Maya's own decisions.
2. **Add them to an existing skills library.** Rejected: that repo mixes many subjects, such as video production, so an agent building software would load all of it.
3. **A new dedicated private repo, `engineering-playbook`.** Chosen.

## Decision
Create a dedicated private repo, `engineering-playbook`, to hold the principles, checks, structure rules, templates and AI skills.

## Why
The two other homes mix the rules with unrelated material: Maya's own decisions in one case, a mixed library of skills in the other. A repo of its own keeps the rules findable and keeps agents from loading things they don't need.

## Consequences
- Projects follow the rules from this repo, not from Maya's notes.
- Maya's notes are folded in later.

## Revisit if
Reason not recorded.

## Updates
- **2026-12-25, the owner:** the original repo stays private. This public copy leaves out internal planning notes and private project details, so other people can read it and use it.
