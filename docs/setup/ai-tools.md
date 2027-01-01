# Connect your AI tools

You only need this if you want to start or audit projects from inside an AI tool. Without one, see "Without an AI tool" below.

## Once per machine

Do these once on each computer. Details, sources and the reasons are in `docs/learn/ai-tool-adapters.md`.

To connect your tools you only need Git and an internet connection. To start or check a project you also need `uv`, `gitleaks`, Node.js with npm (version 22.22.2 or later, 24.15.0 or later, or 26) if it has web screens, and a GitHub account.

1. Install the AI tools you use, and sign in to each one.
2. In a terminal, run these two lines:

   ```sh
   git clone https://github.com/SutraNayan/ai-engineering-playbook.git playbook-setup
   playbook-setup/scripts/update-playbook
   ```

It says `OK` for each thing it set up, and `PROBLEM` with the reason when something went wrong. If it shows you a line to paste so the short command works, paste it once and open a new terminal.

[The script](../../scripts/update-playbook) downloads the newest playbook and changes three things in your home folder:

- **`~/.agents/skills`** gets three skills: `start-a-project`, `audit-a-project` and `set-up-checks`. Codex, Gemini CLI, Antigravity and GitHub Copilot all read this folder.
- **Claude Code** gets the playbook plugin, if Claude Code is installed.
- **`~/.local/bin/update-playbook`** is the short command itself.

If you have something of your own with one of these names, it leaves it alone and tells you. Don't change the skills it installs: the next update replaces them.

The other two skills, `review` and `merge`, come inside every project the playbook makes.

If Gemini CLI will not sign in, see "Gemini CLI sign-in" below.

## Then use it

| Tool | Start a project | Audit a project | Decide what checks it | Tried for real? |
|---|---|---|---|---|
| Claude Code | `/playbook:start-a-project` | `/playbook:audit-a-project` | `/playbook:set-up-checks` | Start: yes |
| Codex | `$start-a-project` | `$audit-a-project` | `$set-up-checks` | Start: yes |
| Gemini CLI | "Use the start-a-project skill" | "Use the audit-a-project skill" | "Use the set-up-checks skill" | Start: yes |
| Antigravity | `/start-a-project` | `/audit-a-project` | `/set-up-checks` | Not yet |
| GitHub Copilot | "Use the start-a-project skill" | "Use the audit-a-project skill" | "Use the set-up-checks skill" | Not yet |

The start command asks you about the project in plain words, one step at a time.

## Update it

Nothing updates by itself. When you want the newest playbook, type this in a terminal, then restart Claude Code if it is open:

```sh
update-playbook
```

- **If it says Claude Code is locked to one version,** it was installed with a `#v` at the end, as 1.3.0 and older told you to. Run the line it shows you, then `update-playbook` again.
- **Projects you have already made** stay on the version they started with, so an update can't break them. The [changelog](../../CHANGELOG.md) says how to upgrade one.

## Remove it

```sh
update-playbook --remove
```

This removes the three skills, your copy of the plugin and the command, and nothing of your own. If a project has the plugin too, it stays there. If you pasted a line for the short command, it stays in your shell's settings file and does no harm.

## Without an AI tool

The playbook also works from a terminal. Get a copy as in step 2 above, and run these in the folder that holds `playbook-setup`. To look over a project you already have, without changing it:

```sh
uv run --no-dev --project playbook-setup playbook audit path/to/your-project --output audit.md
```

To start a new project:

```sh
uv run --no-dev --project playbook-setup playbook init my-new-project --name "My new project" --owner "Your Name" --size small --language python-service
```

If no ready-made checks fit your technology, leave `--language` out: the project then sets up its own ([step 5](../../playbook/02-process.md)). The new project's `docs/setup/README.md` says what to do next.

## Without the script

These do the same by hand, for one kind of tool. You don't get the short command this way, so update and remove by hand too, or run the script once: it takes over what is there.

- **Claude Code** (2.1.292 or later):

  ```sh
  claude plugin install playbook --marketplace SutraNayan/ai-engineering-playbook
  ```

  To update: `claude plugin marketplace update engineering-playbook`, then `claude plugin update playbook@engineering-playbook`. If it stays on an old version, it was installed with a `#v` at the end and is locked to it: remove it, then install it again.

  To remove: `claude plugin uninstall --scope user playbook@engineering-playbook`. If no project of yours uses the plugin, also run `claude plugin marketplace remove engineering-playbook --scope user`.

- **The shared folder,** for the other tools. It replaces older copies of the three skills:

  ```sh
  tmp="$(mktemp -d)" && git clone --quiet --depth 1 https://github.com/SutraNayan/ai-engineering-playbook.git "$tmp" && mkdir -p ~/.agents/skills && cp -R "$tmp/skills/start-a-project" "$tmp/skills/audit-a-project" "$tmp/skills/set-up-checks" ~/.agents/skills/
  ```

  To update, run it again. To remove, first run `ls -l ~/.agents/skills`: a name with an arrow after it is a link to somewhere else, not the playbook's, so leave it alone. For the others, delete `SKILL.md` in the folders `start-a-project`, `audit-a-project` and `set-up-checks` in `~/.agents/skills`, then each folder if nothing of yours is left in it.

## Gemini CLI sign-in

If Gemini CLI will not sign in (a 403 "no valid license" refusal), the fix is recorded in the "Gemini CLI sign-in" section of `docs/learn/ai-tool-adapters.md`.
