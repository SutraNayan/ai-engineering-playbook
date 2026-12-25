# ADR-0009: Decision tables for every technology choice

- **Status:** Accepted
- **Date:** 2026-12-07
- **Decided by:** Owner

## Context
Both earlier projects recorded what lost, but not side by side: Maya in prose inside each decision record, the portfolio in a three-column table with no shared criteria.

## Options considered
1. **Prose inside each record (Maya's way).** Lost options are not side by side.
2. **A table with no shared criteria (the portfolio's way).** Three columns, but each decision picks its own rows.
3. **One shared table for every technology decision.** Chosen.

The spec describes the first two as what the earlier projects did; it gives no further reasons: reason not recorded.

## Decision
Every technology decision gets one table, shown to the owner before they choose, stored in its decision record and linked from the technology map. The rows are: solves which requirements; pros; cons; cost per month; setup and learning effort; how hard to swap out later; who publishes it, how mature; risks; recommended; and the owner's pick and why, in the owner's words. The columns are Option A, Option B, Option C and "Without it (build it ourselves or skip)". The "without it" column is always filled in. The table is in `template.md`.

## Why
The earlier projects' ways put lost options in different shapes, so they couldn't be compared side by side. Larger decisions can also be shown as a private page the owner opens in the Claude app.

## Consequences
- Technology map step (step 5) shows every choice as a table before the owner picks.
- Decision records for technology choices carry the table.

## Revisit if
Reason not recorded.
