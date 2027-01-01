---
name: start-a-project
description: Starts a new software project the engineering playbook's way. Walks the owner through the playbook's seven steps in plain questions, then makes the project folder with `playbook init` at Slice 0. Use when the owner wants to start a new app, site, tool or service. Don't use for a repo that already has files (use audit-a-project).
---

# Start a project

You guide the owner from an idea to a project folder that follows the playbook. The playbook's own documents hold the rules; this skill only says where to find them and in what order. Don't repeat their text to the owner; read it and ask about it.

## 1. Get the playbook

Run this in a terminal.

```bash
tmp="$(mktemp -d)" && git clone --quiet --depth 1 --branch v1.4.0 https://github.com/SutraNayan/ai-engineering-playbook.git "$tmp" && echo "$tmp"
```

It prints the folder it cloned into. Below, `<playbook>` means that folder. If the clone fails, show the owner git's message and stop.

## 2. Walk the steps

Read `<playbook>/playbook/02-process.md`. It describes the sizes and steps 1 to 7, and ends each step with an owner checklist. Also read `<playbook>/playbook/00-principles.md` and `<playbook>/playbook/01-questions.md`.

- Take one step at a time. Ask the owner short, plain questions; propose answers when you can, and let the owner decide.
- Don't move to the next step until the owner has ticked that step's checklist.
- In step 1, also ask who might use it later, and when.
- In step 3, fill "Overall shape" before the parts: show the owner a decision table and write down the split triggers, and record the choice as a decision record. Recommend one program of clean modules unless a requirement needs something else.
- Step 1 settles the size. A small tool skips the full steps and answers the five questions the process names for it.
- Keep what is agreed in this conversation, or in notes outside the new project's folder. `playbook init` only fills an empty folder, so write nothing into it yet.
- Step 5 picks the technology from what the project needs, and only then the checks for it. A profile is a ready-made set of checks; the ones this release has are the folders in `<playbook>/profiles/language/` and `<playbook>/profiles/product/`. Whether one exists never counts for or against an option, so don't bring it up while the owner is choosing. Then follow the `set-up-checks` skill, sections 1 to 3, for everything that was chosen: the owner should hear in plain words what each thing can go wrong with and what catches it, and decide. When no profile fits, don't stop: the project brings its own checks.

## 3. Collect the answers for `playbook init`

Ask these in plain words and confirm the full list with the owner before running anything:

| Ask the owner | Becomes |
|---|---|
| Where should the new project folder be? It must be empty or not exist yet (a `.git` folder, a Mac's `.DS_Store` and Claude Code's `.claude/settings.local.json` are fine). | the folder |
| What is the project called? | `--name` |
| Who owns it? | `--owner` |
| Is it a small tool or a full project? | `--size small` or `--size full` |
| Which language profiles fit the technology? (none is fine) | one `--language <name>` each |
| Which product profiles, if any? | one `--product <name>` each |
| Does it have screens people use? | `--screens` |
| Does it include an AI agent? | `--ai-agent` |
| Will it run live for others (deployed, with data to keep)? | `--runs-live` |

## 4. Slice 0: make the project

When the steps are done (a full project: the owner has approved the build plan in step 7; a small tool: the owner has agreed the five answers), run this with the answers filled in:

```bash
uv run --no-dev --project "<playbook>" playbook init "<project folder>" --name "<name>" --owner "<owner>" --size <small|full>
```

Add `--language <profile>` and `--product <profile>` once for each profile that was picked (none is fine), and `--screens`, `--ai-agent` and `--runs-live` as the answers say. If it refuses, show the owner its message; never empty a folder to make it work.

Then:

1. Fill in the careful list first, before anything else (a small tool fills the list too, even if every item ends up empty). Open `.playbook/map.toml` and ask the owner, one item at a time and in plain words, which folders or files hold each of these. Use the example in brackets only to explain the item:
   - `money` (prices, commission, offers);
   - `private-data` (client records, private remarks);
   - `deleting-data` (anything that deletes, and database structure changes);
   - `logins` (passwords, keys, sign-in);
   - `messages` (emails, texts, the bot's replies, consent and unsubscribe);
   - `ai-instructions` (a bot's prompt and the tools it may use);
   - `fair-housing` (listing and lead-reply wording);
   - `paid-services` (anything that costs money to run, AI usage included);
   - `hosting` (where and how the app runs, deploy settings);
   - `core` (the business rules; a change there is at least normal).

   Write each answer in the `[lanes]` table (`core`, and the nine keys under `[lanes.careful]`) as a list of patterns: `folder/` for everything in a folder, a bare file name for that file in any folder, anything else for the whole path (`*` also crosses folders). If the owner says the project has none of that item, leave the list empty. Don't guess: ask again when an answer is unclear. `guard-rails` and `new-package` are found automatically, so don't ask about them (when no profile fits, step 5 of the process says which files to list yourself). Then set `confirmed_by_owner` to today's date in quotes, for example `"2026-12-14"`, once the owner has gone through every item. Until then `scripts/check` fails and points back here, and the next steps below depend on it passing.
2. Follow the "Next steps" that `playbook init` prints, in order.
3. Set up what was decided in step 5 and no profile brought: the `set-up-checks` skill, sections 4 and 5. `scripts/check` stops at anything that is used and not yet in `docs/libraries.md`.
4. Write what was agreed in steps 1 to 7 into the documents it made under `docs/` (a small tool: the five questions in `README.md`).
5. From here on, `AGENTS.md` in the new project holds the rules. Work on a branch, run `scripts/check`, and merge only after the owner says "merge".

The clone in `<playbook>` is no longer needed. You can delete it afterwards.
