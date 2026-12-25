# ADR-0008: Standard naming per language plus project-wide conventions

- **Status:** Accepted
- **Date:** 2026-12-07
- **Decided by:** Owner

## Context
Neither earlier project enforced naming.

## Options considered
The spec records no lost options: reason not recorded.

## Decision
- **Code:** each language's official or community standard, written into its profile and checked by a linter.
- **Project words:** one meaning each, in `docs/glossary.md`, used the same in code, screens and documents.
- **Documents:** `NN-short-name.md` for the steps, `ADR-NNNN-short-title.md` for decisions, `YYYY-MM-DD-topic.md` for plans, designs and research.
- **Branches:** one per slice or change, with a name that says what it is.
- **Commits:** Conventional Commits (`feat:`, `fix:`, `docs:`, and so on), checked before each commit.

## Why
Principle 5 is "same name, same place". Reason not recorded beyond that.

## Consequences
- Every language profile names its naming standard and the linter that checks it.
- Every commit follows Conventional Commits and carries a trailer naming the tool that wrote it (see ADR-0012).

## Revisit if
Reason not recorded.
