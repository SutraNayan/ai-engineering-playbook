# ADR-0004: `AGENTS.md` is the single source; thin adapters for each tool

- **Status:** Accepted
- **Date:** 2026-12-07
- **Decided by:** Claude's proposal, accepted by the owner

## Context
Several AI tools read instruction files, and the owner builds in Claude Code, Codex and Google Antigravity and also uses Gemini CLI. The earlier projects' instruction files had already drifted apart (one was 21 KB, the other 8 lines).

## Options considered
1. **Full copies of `CLAUDE.md`, `GEMINI.md` and `AGENTS.md`.** Rejected: they drift (they already have).
2. **`AGENTS.md` holds everything; `CLAUDE.md` and `GEMINI.md` only load it; a check fails if they stop pointing at it.** Chosen.

## Decision
`AGENTS.md` holds everything an AI agent needs: what the project is, its status, the rules, the map and the commands. Each tool gets a thin adapter that points at it:
- `CLAUDE.md` loads `AGENTS.md`.
- Codex reads `AGENTS.md` natively.
- Gemini CLI's project settings (`.gemini/settings.json`) name it as the context file. A `GEMINI.md` is written only if a tool needs one.
- Antigravity has a rule in `.agents/rules/` that points to it.

A check fails when a pointer stops pointing at `AGENTS.md` or starts holding rules of its own.

## Why
Full copies drift. One source with pointers can't, and the check catches a pointer that goes wrong. The playbook treats each AI tool the way code treats an outside service: one tool-neutral core, a thin adapter per tool. The adapter paths and settings come from third-party guides as of 2026-12-07 and are confirmed against each tool's current documentation when built.

## Consequences
- The playbook is not locked to one AI tool.
- Skills and AI files point to the playbook's text and don't repeat it.
- An AI tool that writes its own rules into its own file instead of `AGENTS.md` makes the adapter check fail.

## Revisit if
Reason not recorded.
