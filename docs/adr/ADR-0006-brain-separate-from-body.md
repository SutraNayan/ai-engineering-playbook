# ADR-0006: Brain separate from body, enforced by a boundary check

- **Status:** Accepted
- **Date:** 2026-12-07
- **Decided by:** Owner

## Context
Neither earlier project enforced a boundary between business rules and outside services.

## Options considered
The spec records no lost options for this decision: reason not recorded.

## Decision
Full projects use five layers: **core** (business rules, plain code), **actions** (what the app does), **adapters** (outside services, databases, data sources, each behind an interface), **API** (the contract) and **UI** (pages, components, styles). Small tools keep their rules in their own module with no framework imports.
- Dependencies point inward; a boundary check enforces it.
- The UI's view of the data is generated from the API contract, so a contract change breaks the build loudly, not the screen silently.
- One feature name in every layer; tests mirror the tree.
- A structure check fails when a file lands in a folder the map doesn't list.
- The tree is decided in step 3 and written into the "where things live" table; Slice 0 creates it. Changing the tree is allowed: a decision record and a map update in the same change.

## Why
The spec states the rule (dependencies point one way, parts meet only through agreed contracts) and that a check enforces it. Reason not recorded beyond that.

## Consequences
- Each project's tree and its "where things live" table are its own choice, made in its architecture step.
- A boundary check and a structure check join each project's `check` command.

## Revisit if
Reason not recorded.
