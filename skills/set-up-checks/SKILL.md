---
name: set-up-checks
description: Finds what should check each language, framework, library or service a project uses, explains it in plain words, and sets it up after the owner says yes. Use when scripts/check says nobody has decided what checks something, before adding anything new to a project, when a technology has just been chosen, or when the owner asks what checks or tests their project needs. Works in any project, also one not made with the playbook.
---

# Set up the checks

The owner may not write code. For everything their project uses, they should be able to say what can go wrong, what catches it, and why it is there. You find that out, explain it, and they decide.

- **Leave nothing out.** Every language, framework, library and service gets an answer.
- **"No good tool" is a fine answer,** with what you do instead. So is "it needs no check of its own", with the reason. Silence is not.
- **Never answer from memory.** Tools change. Use the guide, or the makers' own pages.
- **Install nothing before the owner says yes.**

## 1. See what needs a decision

Get the playbook:

```bash
tmp="$(mktemp -d)" && git clone --quiet --depth 1 --branch v1.5.0 https://github.com/SutraNayan/ai-engineering-playbook.git "$tmp" && echo "$tmp"
```

Below, `<playbook>` is the folder it prints. If the clone fails, show the owner git's message and stop.

- **The project has files:** go to its top folder and run `uv run --no-dev --project "<playbook>" playbook suggest .`. It only reads. It prints what nobody has decided yet: what the guide suggests, and what the guide does not know.
- **The technology was only just chosen, and there is no project yet:** read the parts of `<playbook>/guide/README.md` for it. If a set in `<playbook>/profiles/` fits, its checks are ready-made: show the owner that set's `README.md`, and look up only what it does not cover.

Services the project calls, such as payments or email, may not show in its files. Ask the owner which ones it uses.

## 2. Look up what the guide does not know

For each one, in this order:

1. What does it do here, and what can go wrong with it? Think of what it touches: money, private data, logins, messages to people, what visitors see.
2. Does a check the project already has catch that? Then name that check. Most small helpers end here, and can share one line.
3. If not, what do its makers say? Read their own pages on testing and safety, and give the link.
4. Before you suggest a tool, look up who makes it, since when, how many people use it, and whether it is still looked after. Say so if any of that worries you.
5. Nothing good? Say that, and agree what to do instead: a person tries it before each release, or a reviewer looks at it.

## 3. Explain it, and let the owner decide

Show one page. Short, plain words, no codes:

| What we use | What can go wrong | What catches it | Who makes that tool | Why it is worth it |
|---|---|---|---|---|

Under it, say what has no good tool and what you would do instead. Say which tools are new to the project, and what they cost if they cost anything.

End with one question: should I set these up? Wait for a clear yes. When the owner says no to one, that is an answer too: write down their reason.

## 4. Set them up

Work on a branch. Adding a package is a careful change.

- **A project made with the playbook:** `<playbook>/playbook/02-process.md`, step 5, says where each part goes. Use exact versions.
- **Any other project:** add each check to the command the project already uses for its tests, and to its workflow on GitHub if it has one.
- **Both:** add a line for each one to `docs/libraries.md`, with today's date. Names go in backticks, written as in the package file. If the file is missing, start from `<playbook>/templates/project/docs/libraries.md.tmpl` and take out the `$library_rows` at the end.
- **No `scripts/check` in the project?** Then nothing stops when somebody adds a library and forgets the list. Take the sentence about `scripts/check` out of the list, and offer the owner the reminder: copy `<playbook>/templates/project/scripts/playbook_check.py` to `scripts/`, and add `python3 scripts/playbook_check.py libraries` (Python 3.11 or later) to the command the project uses for its tests. If they say no, tell them that the list is only as good as their memory.

## 5. Prove that each one works

A check that never fails proves nothing. For each new check: plant the mistake it should catch, run it, see it fail, and take the mistake out again. If it does not catch it, it is not set up: fix it, or tell the owner.

Then run `scripts/check` if the project has it, or the project's own tests. Tell the owner, one line each: what was planted, and that it was caught. Merge only after they say "merge".

The folder `<playbook>` is no longer needed. You can delete it.
