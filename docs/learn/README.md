# How the playbook works, top to bottom

This is the explainer for the owner. It walks the playbook from the idea down to the checks, in plain words, so you can answer "how do you know this code can be trusted?" and "where is ...?" in any project.

## The problem it solves

AI agents write the code; you don't write syntax. So every project has to answer one question: how can you trust and rely on code you didn't read line by line, and say so confidently to anyone who asks?

This repo holds the answer in one place: the principles, checks, structure rules, templates and AI skills that every project follows from its first commit.

## The four levels

1. **Principles** are what is always true. There are twelve, in [the principles](../../playbook/00-principles.md).
2. **Questions** are the checks every project answers, in [the questions](../../playbook/01-questions.md). Each says when it applies and what evidence it leaves.
3. **Profiles** say how one language, or one product type, answers each question. They change when technology changes.
4. **Project choices** are each project's own technology map, code tree and thresholds.

## How a project runs

[The process](../../playbook/02-process.md) has seven steps. You approve something at the end of each: the problem, the requirements, the architecture, the screens (when there are any), the technology, the roles and rules, then the build plan. Work is then built in small slices, one at a time, and a slice is done only when its checks are green, it has been reviewed, you have seen it work, the documents are updated and it is merged.

How much of this a project needs depends on its size: a spike, a small tool or a full project.

## Where things live

[The structure document](../../playbook/03-structure.md) lists the fixed places: the same files in the same spots in every project. It also covers the code layers, naming, and the AI instruction files. `AGENTS.md` is the single source of rules for every AI tool; the other tools are only pointed at it. How each tool is pointed there is recorded in [AI tool adapters](ai-tool-adapters.md).

## Why you can trust it

[The trust document](../../playbook/04-trust.md) explains how the rules are enforced without GitHub Pro: agents never push to `main`, failing checks show on the pull request, a merge helper refuses failing checks and waits for your "merge", and CI runs again on `main`. It also covers `docs/QUALITY.md`, the statement you can say out loud, and how reviewers from other companies are chosen.

## Which skill for which task

[The skills map](../../playbook/05-skills-map.md) lists, by kind of task, what to use in Claude Code, Codex, Gemini CLI and Antigravity. A cell that says "none found yet" is honest: nobody has checked one yet.

## Decisions

Every decision, with its reason, what lost and who decided, is in [the decision records](../adr/README.md).
