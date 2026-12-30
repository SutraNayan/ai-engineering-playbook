# Connect your AI tools

You only need this if you want to start or audit projects from inside an AI tool. The commands in the [README](../../README.md#try-it) work without it.

## Once per machine

Do these once on each computer. Details, sources and the reasons are in `docs/learn/ai-tool-adapters.md`.

You need `uv`, `gitleaks`, `jq`, Node.js with npm (version 22.22.2 or later, 24.15.0 or later, or 26) and an internet connection. Install `jq` with `brew install jq` on macOS, or `sudo apt-get install jq` on Debian and Ubuntu.

### Claude Code

1. Install Claude Code and sign in (run `claude` and follow the prompts).
2. In a terminal, run this (Claude Code 2.1.292 or later):

   ```sh
   claude plugin install playbook --marketplace SutraNayan/ai-engineering-playbook
   ```

### Codex, Gemini CLI, Antigravity and GitHub Copilot

These tools read one shared folder of skills, `~/.agents/skills`, so one install covers them all.

1. Install the tool and sign in.
2. In a terminal, run this. It puts two skills in the folder, `start-a-project` and `audit-a-project`, and replaces older copies of those two:

   ```sh
   tmp="$(mktemp -d)" && git clone --quiet --depth 1 https://github.com/SutraNayan/ai-engineering-playbook.git "$tmp" && mkdir -p ~/.agents/skills && cp -R "$tmp/skills/start-a-project" "$tmp/skills/audit-a-project" ~/.agents/skills/
   ```

The other two skills, `review` and `merge`, come inside every project the playbook makes.

If Gemini CLI will not sign in, see "Gemini CLI sign-in" below.

## Then use it

| Tool | Start a project | Audit a project | Tried for real? |
|---|---|---|---|
| Claude Code | `/playbook:start-a-project` | `/playbook:audit-a-project` | Start: yes |
| Codex | `$start-a-project` | `$audit-a-project` | Start: yes |
| Gemini CLI | "Use the start-a-project skill" | "Use the audit-a-project skill" | Start: yes |
| Antigravity | `/start-a-project` | `/audit-a-project` | Not yet |
| GitHub Copilot | "Use the start-a-project skill" | "Use the audit-a-project skill" | Not yet |

The start command asks you about the project in plain words, one step at a time.

## Update it

Nothing updates by itself.

- **Claude Code:** in a terminal, run these two, then restart Claude Code. The first one matters: without it, the second says you already have the latest version.

  ```sh
  claude plugin marketplace update engineering-playbook
  claude plugin update playbook@engineering-playbook
  ```

  To let Claude Code do it, open `/plugin`, go to **Marketplaces**, pick `engineering-playbook` and turn auto-update on.
- **If you installed 1.3.0 or older with a `#v` at the end,** the plugin is locked to that version. Run `claude plugin marketplace remove engineering-playbook`, then install it again as above.
- **The shared folder:** run the same install line again.
- **Projects you have already made** stay on the version they started with, so an update can't break them. The [changelog](../../CHANGELOG.md) says how to upgrade one.

## Gemini CLI sign-in

If Gemini CLI will not sign in (a 403 "no valid license" refusal), the fix is recorded in the "Gemini CLI sign-in" section of `docs/learn/ai-tool-adapters.md`.
