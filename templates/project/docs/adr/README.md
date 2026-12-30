# Decision records

Every decision that shapes this project gets a short record here, one record per topic: what we chose, what else we considered, and why. Months later, anyone can understand a choice without having to remember it.

Each record has an ID like **ADR-0001**. Use that ID wherever the decision is mentioned: in other records, commits, `AGENTS.md` and conversation.

## Rules

1. **One topic per file**, numbered in order: `ADR-NNNN-short-title.md`. Copy [the template](template.md). Record decisions that matter later: scope, safety rules, technology, services, cost and process. Small calls go in the slice's review record instead.
2. **A connected decision is an update, not a new file.** Add it to the record's **Updates** section with its date, who decided, the decision and why.
3. **Record it the moment it's made**, while the reasons are fresh.
4. **Say who decided:** the owner, or the AI's call that the owner accepted.
5. **Write down the options that lost** and why they lost.
6. **Never rewrite an accepted decision's text.** A change on the same topic is a dated update. When the whole approach is replaced, write a new record that supersedes the old one, and mark the old one `Superseded by ADR-NNNN`.
7. **If the reason is unknown, say so** ("reason not recorded"). Don't make one up later.
8. **Every technology choice gets a decision table**, shown to the owner before a pick is made.
9. **Update the index below** whenever a record is added, updated or changes status.

## Statuses

- `Proposed`: being discussed, not yet agreed
- `Accepted`: agreed and in force
- `Superseded by ADR-NNNN`: replaced by a later decision
- `Rejected`: considered and turned down (kept so nobody re-argues it)

## Index

| # | Decision | Status | Date |
|---|----------|--------|------|
