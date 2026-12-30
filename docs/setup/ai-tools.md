# Connect your AI tools

You only need this if you want to start or audit projects from inside an AI tool. The commands in the [README](../../README.md#try-it) work without it.

## Once per machine

Do these once on each computer. Details, sources and the reasons are in `docs/learn/ai-tool-adapters.md`.

You need `uv`, `gitleaks`, `jq`, Node.js with npm (version 22.22.2 or later, 24.15.0 or later, or 26) and an internet connection. Install `jq` with `brew install jq` on macOS, or `sudo apt-get install jq` on Debian and Ubuntu.

### Claude Code

1. Install Claude Code and sign in (run `claude` and follow the prompts).
2. Add the playbook plugin, inside Claude Code:
   - `/plugin marketplace add SutraNayan/ai-engineering-playbook#v1.3.0`
   - `/plugin install playbook@engineering-playbook`

### Gemini CLI

1. Install Gemini CLI and sign in (run `gemini` and follow the prompts).
2. Add the playbook extension, in a terminal:
   - `gemini extensions install https://github.com/SutraNayan/ai-engineering-playbook --ref v1.3.0`

If Gemini CLI will not sign in, see "Gemini CLI sign-in" below.

### Codex

1. Install Codex and sign in (run `codex` and follow the prompts).
2. There is no plugin to add. Codex finds the playbook's commands in `.agents/skills/` inside each project the playbook made.

### Antigravity

1. Install Antigravity and sign in.
2. There is no plugin to add in this release. Antigravity finds the playbook's commands in `.agents/skills/` (and the older `.agents/workflows/`) inside each project the playbook made.

## Then use it

| Tool | Start a project | Audit a project |
|---|---|---|
| Claude Code | `/playbook:start-a-project` | `/playbook:audit-a-project` |
| Gemini CLI | `/playbook:start` | `/playbook:audit` |
| Codex, Antigravity | Start it in one of the tools above, or by hand with the commands in the [README](../../README.md#try-it) | In a project the playbook made, ask for the `audit-a-project` skill |

The start command asks you about the project in plain words, one step at a time.

## Gemini CLI sign-in

If Gemini CLI will not sign in (a 403 "no valid license" refusal), the fix is recorded in the "Gemini CLI sign-in" section of `docs/learn/ai-tool-adapters.md`.
