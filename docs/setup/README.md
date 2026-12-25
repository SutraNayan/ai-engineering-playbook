# Setup guide for engineering-playbook

This guide takes a person from an empty computer to a working copy of this repo. It works without any AI tool.

1. Get the code: `git clone https://github.com/SutraNayan/ai-engineering-playbook.git`, then `cd` into it.
2. Run `scripts/doctor` to list the tools this computer has and whether each AI tool and `gh` is signed in.
3. Install what is missing: `uv`, `gitleaks`, `jq`, and Node.js with npm. `AGENTS.md` lists the versions and the install commands.
4. Run `scripts/setup`. It runs `uv sync`, installs the pre-commit hooks and tries to switch on branch protection for `main`.
5. Run `scripts/check`. It should end with "All checks passed".
6. To merge a pull request, the owner says "merge", then run `scripts/merge <number>`. It merges only when every check on the pull request has passed.
7. To switch on the Claude reviewer (`.github/workflows/review.yml`), the owner runs `claude setup-token` on their Mac and saves the token it prints only as the repository secret `CLAUDE_CODE_OAUTH_TOKEN` (GitHub, then Settings, Secrets and variables, Actions). Running `/install-github-app` in Claude Code also saves it. Never paste the token in a chat or a file. Without it, the review job passes with a notice and Codex and Gemini still review.

CI runs `scripts/check` on a fresh Linux machine for every pull request, so steps 3 and 5 are proven there. Installing and signing in to the AI tools is not.
