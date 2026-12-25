# Skills map

For each kind of task, what to use in each AI tool. Agents read this at the start of every task (see the "Before any task" block in [03-structure.md](03-structure.md)).

How to read it:

- Each tool loads its own kind of skill, so one line can't load another tool's plugins.
- The Claude Code column starts from the table used on an earlier project, Maya. The rule there was: use established skills first, and write a project skill only when a test shows the documents aren't enough.
- **none found yet** means nobody has found and checked a skill for that tool and task. It is not a claim that none exists. Do not guess one: search, check who publishes it, and ask the owner before installing anything.
- Searching is free; installing needs the owner's yes.

| Task | Claude Code | Codex | Gemini CLI | Antigravity |
|---|---|---|---|---|
| Design | `superpowers:brainstorming` | none found yet | none found yet | none found yet |
| Planning | `superpowers:writing-plans` | none found yet | none found yet | none found yet |
| Building | `superpowers:executing-plans` (or `superpowers:subagent-driven-development`), always with `superpowers:test-driven-development`; `superpowers:verification-before-completion` before saying something is done | none found yet | none found yet | none found yet |
| Debugging | `superpowers:systematic-debugging` | none found yet | none found yet | none found yet |
| Review | `superpowers:requesting-code-review` and `superpowers:receiving-code-review`, plus the other company's reviewers (see [04-trust.md](04-trust.md)) | none found yet | none found yet | none found yet |
| UI | `frontend-design`, `playwright-best-practices`; the process also allows design critique, accessibility review and UX writing skills, with no names recorded yet | none found yet | none found yet | none found yet |
| Charts | none found yet | none found yet | none found yet | none found yet |
| Security | Built-in `/security-review` for high-risk slices | none found yet | none found yet | none found yet |
| Release | `superpowers:finishing-a-development-branch` to wrap up a branch: choose to push it and open a pull request, never to merge locally (merging goes only through the `merge` skill); `engineering:deploy-checklist` to go live; `engineering:incident-response` after launch | none found yet | none found yet | none found yet |

When a skill is found and checked for a tool, put it in its cell in the same change, with a note in the decision record of who publishes it.
