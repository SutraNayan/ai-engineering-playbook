# Setup guide for engineering-playbook

This guide takes a person from an empty computer to a working copy of this repo. It works without any AI tool.

1. Get the code: `git clone https://github.com/SutraNayan/ai-engineering-playbook.git`, then `cd` into it.
2. Run `scripts/doctor` to list the tools this computer has and whether each AI tool and `gh` is signed in.
3. Install what is missing: `uv`, `gitleaks`, `jq`, and Node.js with npm. `AGENTS.md` lists the versions, and how to install `jq`. For `gitleaks`, see "Install gitleaks" below.
4. Run `scripts/setup`. It runs `uv sync`, installs the pre-commit hooks and tries to switch on branch protection for `main`. In a Claude Code cloud session with only this repo open, the hooks switch on by themselves (`scripts/cloud-start`).
5. Run `scripts/check`. It should end with "All checks passed". It also runs before a branch is pushed; the push prints nothing until the check ends. That can take minutes; let it finish.
6. To merge a pull request, the owner says "merge", then run `scripts/merge <number>`. It merges only when every check on the pull request has passed. When GitHub has no minutes, the owner can say "backup merge" instead ([merge skill](../../skills/merge/SKILL.md), section 6).
7. To switch on the Claude reviewer (`.github/workflows/review.yml`), the owner runs `claude setup-token` on their Mac and saves the token it prints only as the repository secret `CLAUDE_CODE_OAUTH_TOKEN` (GitHub, then Settings, Secrets and variables, Actions). Running `/install-github-app` in Claude Code also saves it. Never paste the token in a chat or a file. Without it, the review job passes with a notice and Codex and Gemini still review.

## Install gitleaks

`gitleaks` looks for passwords and keys. `scripts/check` needs it, so without it every push is stopped.

- **On a Mac:** `brew install gitleaks`.
- **On Linux, or in a cloud session** (an Intel or AMD machine): paste all of this. It installs the version CI uses, and stops if the download is not the right file.

```
(
  set -e
  version=8.30.1
  sha256=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
  file="gitleaks_${version}_linux_x64.tar.gz"
  folder=$(mktemp -d)
  cd "$folder"
  curl -sSfL -O "https://github.com/gitleaks/gitleaks/releases/download/v${version}/${file}"
  printf '%s  %s\n' "$sha256" "$file" | sha256sum --check --strict
  mkdir -p "$HOME/.local/bin"
  tar -xzf "$file" -C "$HOME/.local/bin" gitleaks
)
```

**Check it worked:** `scripts/doctor` shows `gitleaks: installed`. If it still says missing, add the folder `~/.local/bin` to your `PATH`.

## What CI proves

CI runs `scripts/check` on a fresh Linux machine for every pull request, so steps 3 and 5 are proven there. Installing and signing in to the AI tools is not.
