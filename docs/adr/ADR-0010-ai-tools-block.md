# ADR-0010: The AI tools block; installing needs the owner's yes

- **Status:** Accepted
- **Date:** 2026-12-07
- **Decided by:** Owner

## Context
AI agents have skills, plugins and connectors that could help with a task. Skills and plugins are instructions and code from other people, and a bad one can leak secrets or change things quietly.

## Options considered
The spec records no lost options: reason not recorded.

## Decision
Every `AGENTS.md` starts with this block:

> **Before any task:**
> 1. Check which skills, plugins and connectors your tool has, and use the ones that fit this task. The playbook's skills map lists the usual ones by task.
> 2. If nothing fits, search for one: your tool's directory first, then the web. Before installing anything, check who publishes it, as with any package, and ask the owner. Never install silently.
> 3. Say in one line which ones you're using and why.

- Searching is free; installing needs the owner's yes.
- The playbook keeps a skills map (`playbook/05-skills-map.md`): for each kind of task (design, planning, building, debugging, review, UI, charts, security, release), what to use in Claude Code, Gemini CLI and Codex. Each tool loads its own kind, so one line can't load another tool's plugins. The table the owner used on Maya is the starting point.
- Each project's AI settings allow the usual skills for its work (for example, the design skills on UI work), so agents don't stop to ask every time. Anything new still asks.

## Why
Searching costs nothing, so agents may do it. Installing is the risk: a bad skill or plugin can leak secrets or change things quietly, so it needs the owner's yes. This also follows principle 10: nothing is added without knowing who made it and why.

## Consequences
- The skills map needs one entry per kind of task, per tool.
- Anything new an agent wants still asks the owner.

## Revisit if
Reason not recorded.
