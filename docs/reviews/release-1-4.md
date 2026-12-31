# Review of release 1.4.0: one short command for the AI tools

- **Date:** 2026-12-30
- **Lane:** careful. The lane check answered "Careful: touches guard rails (.agents/skills/audit-a-project/SKILL.md), new package (pyproject.toml). Changes tests that already existed: tests/test_playbook_docs.py." The "new package" part is this release's version number; no package is added. The changed tests follow the install commands, which moved.
- **Asked:** 2026-12-30, in chat
- **Merged:** as pull request #7, after the owner's words below
- **Built with:** claude
- **Branch:** `claude/update-command`

## What the slice delivers

With 1.3.1, updating the AI tools took two long commands to paste. The owner asked for one short command, and then for a README that only says what a new person needs.

- `scripts/update-playbook` installs or updates Claude Code's plugin and the shared skills folder, and puts itself in `~/.local/bin`, so later `update-playbook` is enough.
- `update-playbook --remove` takes it away again.
- The README is written for someone new: which checks a project needs and why, with a diagram, then install, use, update, remove. It names no version and no decision records.
- An audit example made with 1.1.0 is removed.

Choices made while building, for the owner to change:

- The first run needs a copy of the repo. A shorter line that downloads a script and runs it at once was left out: nobody could read it first.
- It never touches a skill, command or link with the same name that is not from the playbook.
- It does not change the person's shell settings. It shows a line to paste when that is needed.
- It does not unlock a plugin that is locked to an old version. It shows the line that does.

## Checks

All run on 2026-12-30.

- `scripts/check --base origin/main`: passed before every push, with no test skipped.
- The 25 slow sample tests: passed on `ae4d942`. Nothing that a project gets has changed since. A run before it failed in 10 tests, because the cloud computer's list of trusted certificates had become incomplete and semgrep could not download its rules. With a complete list they passed.
- 38 deliberate breakages of the script were each caught by its tests.
- With the real Claude Code 2.1.358 on Linux, in empty home folders, with GitHub replaced by a local copy: a new install, 1.3.1 to 1.4.0, a second run, a locked plugin, its unlock, and a removal.

## Reviewers

| Reviewer | Company | Ran? | Findings | What was done about them |
|---|---|---|---|---|
| Claude | Anthropic | Yes, a fresh Claude that did not write this change ran the script in many odd situations | Four important: people with an older copy could not follow the install, removing by hand could delete a skill of their own, a link was written through, and a plugin from elsewhere counted as ours. Six minor. Nine of 17 deliberate breakages were not caught by the tests | All fixed, except that changes a person makes to an installed skill are still replaced: the guide says so now. A second look found three more important ones, all fixed: the full address of the repo was not recognised, a plugin of one project got in the way, and the README did not say what a project needs. Of four minor ones, three are fixed. A `~/.agents/skills` folder that is itself a link is still followed. A third look found the script ready and the README promising too much in five places, now reworded. A plugin added by its SSH address is reported as somebody else's |
| CodeRabbit | CodeRabbit | Yes, on pull request #7 | Five minor: a changed wording or a missing list in Claude Code was passed over, the line for the fish shell would not work, the guide had no update or removal by hand, and the tests' Git was said to read the person's settings | Four fixed. The fifth was already covered: `tests/conftest.py` keeps those settings out. A second look, after the owner's yes, found three more, all fixed: `--remove`, run inside a project with its own playbook setting, removed that setting too (reproduced with the real Claude Code), and two gaps in the steps by hand |
| Codex | OpenAI | No: it was not asked to review this change | | |
| Gemini | Google | No: it runs when the owner asks | | |

## Owner saw it work

Not yet.

## Documents updated

- [x] README and `docs/setup/ai-tools.md`
- [x] `docs/known-limits.md`
- [x] `AGENTS.md`: the script is this repo's own, not part of the project kit

## Owner said "merge"

2026-12-31: "Yes, do that.", to the question whether to merge pull request #7 (version 1.4.0) into this repo once the last checks pass.
