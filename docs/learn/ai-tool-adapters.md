# How each AI tool is pointed at AGENTS.md

This page records what we confirmed about each tool's settings, and where. Never rely on a setting that is not recorded here.

## Gemini CLI

- Setting: `context.fileName` in `.gemini/settings.json`. It names the context file or files Gemini CLI loads. We set it to `["AGENTS.md"]`, so Gemini CLI reads `AGENTS.md` instead of looking for `GEMINI.md`.
- Source: https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/gemini-md.md
- Confirmed on 2026-12-07. The page shows `{"context": {"fileName": ["AGENTS.md", "CONTEXT.md", "GEMINI.md"]}}` and says to use the `context.fileName` property for a different name or a list of names. A list with only `AGENTS.md` is the same form with one entry.

## Gemini CLI sign-in

- Problem seen: Gemini CLI refused with a 403 "no valid license" error while signed in through a Google Cloud project.
- Fix: sign in with a personal Google account, which needs no Cloud project, and unset `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_PROJECT_ID` in the shell first. Recorded in `docs/adr/ADR-0012-reviewers-rotate-by-builder.md`, from the owner's earlier reviews.
- Confirmed in part against https://geminicli.com/docs/get-started/authentication, read on 2026-12-08: "Most individual Google accounts (free and paid) don't require a Google Cloud project for authentication." The same page says a project is needed for "a company, school, or Google Workspace account" and for "a Gemini Code Assist license from the Google Developer Program", and that "Gemini CLI checks for `GOOGLE_CLOUD_PROJECT` first, then falls back to `GOOGLE_CLOUD_PROJECT_ID`" (so a variable left set sends the sign-in through that project). The page does not mention the 403 "no valid license" error itself; that part is from the owner's own reviews.
- So: use a personal account with both variables unset. A Workspace (company) account does need a Cloud project. `scripts/doctor` cannot check Gemini CLI's sign-in (see "Sign-in checks in `scripts/doctor`").

## Claude Code

- Behaviour: `CLAUDE.md` can hold the line `@AGENTS.md`, which loads `AGENTS.md` into Claude Code's context. The adapter check (`playbook_check.py adapters`) requires `CLAUDE.md` to be exactly that one line, so put every rule in `AGENTS.md`.
- Source: https://code.claude.com/docs/en/memory (section "Share one file with other coding tools")
- Confirmed on 2026-12-07.

## Claude Code project settings

- File: `.claude/settings.json` in the project. It is the shared project settings file, meant to be committed so everyone who clones the repo gets it. Its `permissions.allow` rules apply only after the person trusts the folder.
- Source: https://code.claude.com/docs/en/settings (sections "Settings files and who they affect" and "Edit a settings file"). Confirmed on 2026-12-07.
- Settings we write:
  - `$schema` set to `https://json.schemastore.org/claude-code-settings.json`. The page's own example uses this line; it only helps editors check the file.
  - `permissions.allow`, a list of rules that skip the permission prompt. Same page, plus https://code.claude.com/docs/en/permissions.
  - One `Skill(name)` rule for each skill the playbook's skills map lists for the project's flags. Source: https://code.claude.com/docs/en/skills (section "Restrict Claude's skill access"), confirmed on 2026-12-07: "`Skill(name)` for exact match, `Skill(name *)` for prefix match with any arguments", and "When you add allow rules, Claude isn't limited to the skills they name". The same page says the built-in `/security-review` command is available through the Skill tool, so `Skill(security-review)` is allowed too.
- Plugin skills are written with their plugin name, such as `Skill(superpowers:brainstorming)`. The skills page shows namespaced names in Skill rules, such as `Skill(anthropic-skills:pdf)`, and says an allow rule matches "the skill's own name and the name in Claude's invocation"; a plugin skill is invoked as `plugin-name:skill-name`.
- Not confirmed: the page shows no example of an allow rule for a skill from a third-party plugin such as `superpowers`. The rule above follows the same pattern; if Claude Code still asks before one of these skills, the rule is skipped, never harmful (Claude Code reports a malformed rule as a warning and keeps the rest of the file).

## Claude Code start-up hook for cloud sessions

- File: `.claude/settings.json`, key `hooks`. It runs `scripts/cloud-start` when a session starts or resumes, to switch the git hooks on in a cloud session.
- Source: https://code.claude.com/docs/en/hooks, confirmed on 2026-12-29:
  - Shape: `hooks.<event>` is a list of `{ "matcher": ..., "hooks": [ { "type": "command", "command": ..., "timeout": ... } ] }`.
  - Event `SessionStart`, "When a session begins or resumes". Its matcher filters "how the session started": `startup` (new session), `resume`, `clear`, `compact`, `fork`. We set `startup|resume`; `|` separates alternatives.
  - `timeout`: "Seconds before canceling". We set 600, which is also the default for a command hook.
  - `CLAUDE_PROJECT_DIR`: the directory the session started in; the page's shell form quotes it, as we do.
  - `CLAUDE_CODE_REMOTE`: "is `"true"` in remote web environments and not set in the local CLI".
  - A `SessionStart` hook's plain-text stdout is added to Claude's context, so `scripts/cloud-start` prints at most one line.

## Codex project settings

- File: `.codex/config.toml` in the project. Codex reads it only after you trust the project.
- Sources (the developers.openai.com pages now redirect to learn.chatgpt.com, which is OpenAI's documentation site):
  - https://developers.openai.com/codex/config-basic, now https://learn.chatgpt.com/docs/config-file/config-basic: "For security, Codex loads project `.codex/` layers only when you trust the project." Shows `approval_policy = "on-request"` and `sandbox_mode = "workspace-write"`.
  - https://developers.openai.com/codex/config-reference, now https://learn.chatgpt.com/docs/config-file/config-reference: `approval_policy` takes `on-request` or `never` ("use `on-request` for interactive runs"); `sandbox_mode` takes `read-only`, `workspace-write` or `danger-full-access`.
  - https://developers.openai.com/codex/guides/agents-md, now https://learn.chatgpt.com/docs/agent-configuration/agents-md: "Codex reads `AGENTS.md` files before doing any work." So no setting is needed to point Codex at `AGENTS.md`.
- Confirmed on 2026-12-07. The repo's own `docs/config.md` on GitHub (https://github.com/openai/codex) only links to these pages.
- Settings we write: `approval_policy = "on-request"` and `sandbox_mode = "workspace-write"`. Nothing else.

## Antigravity

- File: `.agents/rules/agents-md.md` in the project, a short rule that tells Antigravity to follow `AGENTS.md`.
- Source: https://antigravity.google/docs/rules.md (Google's own Antigravity documentation). Confirmed on 2026-12-07:
  - Workspace rules load from `<dir>/AGENTS.md` or `<dir>/GEMINI.md`, and from `<dir>/.agents/rules/*.md` (and the older `.agent/rules/`).
  - "Every `.md` file inside `rules/` must start with YAML frontmatter declaring a valid `trigger`." A file with no frontmatter, or an unknown trigger, is dropped without a warning. The triggers are `always_on`, `model_decision`, `glob` and `manual`; `always_on` puts the rule into every turn.
- So the rule file starts with `trigger: always_on` frontmatter. The same page says Antigravity also reads `AGENTS.md` on its own; the rule is kept so every tool has the same thin adapter, as the design asks.
- Not relied on: third-party guides found in the same search (for example thepromptshelf.dev and agentpedia.codes) claim the version that added `AGENTS.md` support. We did not use them.

## Git line endings

- File: `.gitattributes` with `* text=auto eol=lf`, so text files, scripts included, keep Unix line endings on every machine.
- Source: https://git-scm.com/docs/gitattributes, confirmed on 2026-12-07. `text=auto` lets Git decide which files are text; `eol` "has effect only if `text` or `text=auto` is set", and `eol=lf` keeps LF line endings in the working folder.

## Sign-in checks in `scripts/doctor`

`scripts/doctor` asks a tool whether it is signed in only where the tool documents a command that answers without asking anything. It uses the exit code only and throws the output away, so no token is ever printed. All confirmed on 2026-12-07.

- Claude Code: `claude auth status`. Source: https://code.claude.com/docs/en/cli-reference: "Show authentication status as JSON ... Exits with code 0 if logged in, 1 if not." The same page lists `--version`, `-v`: "Output the version number".
- Codex: `codex login status`. Source: https://developers.openai.com/codex/cli/reference, now https://learn.chatgpt.com/docs/developer-commands?surface=cli: "Print the active authentication mode and exit with 0 when logged in", and "`codex login status` exits with `0` when credentials are present, which is helpful in automation scripts." That page does not document `--version`; `scripts/doctor` still asks for it and prints "version unknown" if nothing comes back.
- GitHub CLI: `gh auth status`. Source: https://cli.github.com/manual/gh_auth_status: if an account "has authentication issues, the command will exit with 1 and output to stderr". Its output can show a token only with `--show-token`, which `scripts/doctor` never passes. `gh help exit-codes` (gh 2.89.0) adds: 0 for success, 1 for any failure, 4 when a command needs sign-in.
- Gemini CLI: no such command. Source: https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/cli-reference.md lists no sign-in status command (only `-v`, `--version`: "Show CLI version number and exit"). So `scripts/doctor` prints "sign-in not checked" for it.
- `uv`, Node.js and `gitleaks` need no sign-in. Their `--version` output was checked on this machine: `uv 0.11.32`, `v22.23.5`, `gitleaks version 8.30.1`.

## Branch protection in `scripts/setup`

- Request: `gh api -X PUT repos/{owner}/{repo}/branches/main/protection --input -`, with the body on standard input.
- Source for the request: https://docs.github.com/en/rest/branches/branch-protection?apiVersion=2022-11-28 ("Update branch protection"), confirmed on 2026-12-07. Four body fields are required: `required_status_checks` (object or null), `enforce_admins` (boolean or null), `required_pull_request_reviews` (object or null) and `restrictions` (object or null). Inside `required_status_checks`, `strict` and `contexts` (a list of check names) are both marked required; `contexts` also carries a closing-down notice, and the page recommends the optional `checks`, a list of objects each with a required `context` (the check's name). The page lists 403 among the answers, and says branch protection works on private repos only with GitHub Pro, Team or Enterprise.
- Body we send: `{"required_status_checks":{"strict":false,"contexts":["check"]},"enforce_admins":true,"required_pull_request_reviews":null,"restrictions":null}`. `check` is the name of the CI job. `contexts` is used, not `checks`, because the page (read again on 2026-12-07) still marks `contexts` as required; `checks` is optional. `enforce_admins` is true because the AI tools act with the owner's own GitHub sign-in, which is an admin's; without it the protection would not stop them. `strict` is false so a pull request does not have to be rebased each time another one merges; CI runs again on `main` after every merge. Pull request reviews and push restrictions are left off (null): reviews are recorded in `docs/reviews/`, and push restrictions apply only to organisation repos.
- If GitHub rejects the body for any reason other than 403, `scripts/setup` prints GitHub's answer in full and still finishes. Before printing the origin remote's address, it removes any `user:password@` part, so a token kept in the address is never shown.
- `--input -`: https://cli.github.com/manual/gh_api, confirmed on 2026-12-07: "The file to use as body for the HTTP request (use "-" to read from standard input)", and "-X, --method ... The HTTP method for the request."
- How a 403 looks: the manual does not say. With gh 2.89.0, a refused request ends its error with `(HTTP 403)` on standard error and exits 1 (tried on 2026-12-07 with a read-only request). `scripts/setup` looks for `(HTTP 403)` in that output.

## gitleaks in `scripts/check`

- `gitleaks git --redact --no-banner .` scans a git repo's history; `gitleaks dir --redact --no-banner .` scans a folder that is not a git repo yet. Confirmed on 2026-12-07 from `gitleaks --help` and `gitleaks dir --help` for gitleaks 8.30.1 (the version CI installs). In a repo with no commits, `gitleaks git` scans nothing and passes.

## CI in each project (`.github/workflows/ci.yml`)

- Actions, each pinned to the commit its release tag points at, read with `git ls-remote https://github.com/OWNER/REPO refs/tags/TAG` on 2026-12-07 (both tags are lightweight, so no `^{}` line):
  - `actions/checkout`, tag `v7.0.1`: `3d3c42e5aac5ba805825da76410c181273ba90b1`. The same pin as the playbook's own CI.
  - gitleaks is not an action: the `check` job downloads the v8.30.1 release and checks it against the release's published checksums, as the playbook's own CI does.
- A profile's `ci_setup` entries become extra `uses:` steps. `validate_profile` refuses an entry that is not `owner/repo@<40-character commit> # vX`. An entry that needs inputs is a table, `{ uses = "...", with = { node-version = "26" } }`; each input becomes a line under the step's `with:` (workflow syntax `jobs.<job_id>.steps[*].with`, same page as below). The typescript-web profile uses this to give `actions/setup-node` its Node.js version: with no `node-version` input, setup-node v7.2.0 leaves the runner's own Node.js in place (its `src/main.ts`, read on 2026-12-08).
- Workflow syntax: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax, confirmed on 2026-12-07. "If you define only `tags`/`tags-ignore` or only `branches`/`branches-ignore`, the workflow won't run for events affecting the undefined Git ref", so `push` lists both `branches: [main]` and `tags: ['v*']`. Pushes to other branches are left out to save CI minutes; their pull requests run the `check` job through `pull_request`. `schedule` takes POSIX cron in UTC.
- Schedule: https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows, confirmed on 2026-12-07: scheduled runs "can be delayed during periods of high loads", which include "the start of every hour", so the weekly run is at minute 17.
- Contexts: https://docs.github.com/en/actions/reference/workflows-and-actions/contexts, confirmed on 2026-12-07. `github.ref` is `refs/heads/<branch>` for a push, `refs/pull/<n>/merge` for a pull request; `github.ref_type` is `branch` or `tag`; `github.token` is the job's token.
- `failure()`: https://docs.github.com/en/actions/reference/workflows-and-actions/expressions, confirmed on 2026-12-07: "If you have a chain of dependent jobs, `failure()` returns `true` if any ancestor job fails." So the `alarm` job (`needs: check`) runs only when `check` failed, and only on `main`.
- Opening the issue: `POST /repos/{owner}/{repo}/issues` with `title` (required) and `body`. Source: https://docs.github.com/en/rest/issues/issues#create-an-issue, confirmed on 2026-12-07. `gh api` sends POST when given `-f` fields (`gh api --help`, gh 2.89.0: "adding request parameters will automatically switch the request method to `POST`"). The job has only `issues: write`.
- One open issue at a time: before opening one, the alarm lists open issues (`GET /repos/{owner}/{repo}/issues?state=open&per_page=100`; https://docs.github.com/en/rest/issues/issues#list-repository-issues, read on 2026-12-08: it "may return both issues and pull requests", told apart by the `pull_request` key; `state` defaults to `open`; `per_page` is at most 100). If one titled "main is broken:" is open, it adds a comment to it instead (`POST /repos/{owner}/{repo}/issues/{issue_number}/comments` with `body`; https://docs.github.com/en/rest/issues/comments#create-an-issue-comment, read on 2026-12-08). If the list cannot be read, it opens a new issue, so the alarm is never silenced.
- gitleaks download: the CI file keeps the SHA-256 of `gitleaks_8.30.1_linux_x64.tar.gz` (`551f6fc8…70eb`) as a literal and checks the download against it with `sha256sum --check --strict`. The value is the one in the release's own checksums file, and a fresh download hashed the same on 2026-12-08. A literal guards against a replaced release file, which a checksums file from the same release would not. The setup guides' steps for Linux use the same version and checksum (`tests/test_ci_template.py` keeps them equal). `brew install gitleaks` for a Mac is from https://raw.githubusercontent.com/gitleaks/gitleaks/v8.30.1/README.md, read on 2026-12-29.

## The merge helper (`scripts/merge`)

- Tests: `tests/test_merge.py` puts a fake `gh` on `PATH` that runs the script's `--jq` filters with the system `jq`, standing in for the jq built into `gh`. So the playbook repo needs `jq` to run its own `scripts/check`, next to `uv` and `gitleaks`; generated projects do not. Install, from https://jqlang.org/download/ (confirmed on 2026-12-08): "Use Homebrew to install jq with `brew install jq`" on macOS, and "jq is in the official Debian and Ubuntu repositories. Install using `sudo apt-get install jq`." macOS 15 and later already has `/usr/bin/jq`; GitHub's ubuntu-latest runners have it too. Without it the tests fail and print those two commands; they are never skipped, because they guard Review Focus 4.
- Merge commits only. The helper has no squash or rebase (dropped before 1.0.0, after the final review). A squash commit's message is written by GitHub: https://docs.github.com/en/rest/pulls/pulls#merge-a-pull-request (read again on 2026-12-08) lists `commit_title` and `commit_message` ("Extra detail to append to automatic commit message"), so without both the last paragraph may not hold the `Built-with:` trailer, and CI on `main` would then fail. A merge commit keeps each commit's own message, as CI checked it on the pull request. GitHub allows merge commits unless the repo's settings switch them off ("Allow merge commits" under General, Pull Requests); the setup guide says to leave it on.
- Field reading: each `--jq` filter prints one value per line, and the check-run verdict (how many runs are unfinished or did not pass) is worked out inside the filter, so an empty or odd field cannot shift the others. `mergeable` must be the JSON value `true` exactly; `null` (or a missing field) means "try again in a minute".

A normal merge of one pull request makes five `gh api` requests: the open issues first (see below), then these four. It reads each answer with `--jq`, the jq filter built into `gh` (`gh api --help`, gh 2.89.0: "-q, --jq string Query to select values from the response using jq syntax").

1. `GET repos/{owner}/{repo}/pulls/{n}`. Source: https://docs.github.com/en/rest/pulls/pulls#get-a-pull-request, confirmed on 2026-12-07: "The value of the mergeable attribute can be true, false, or null. If the value is null, then GitHub has started a background job to compute the mergeability. After giving the job time to complete, resubmit the request." So `null` means "try again in a minute".
2. `GET repos/{owner}/{repo}/commits/{sha}/check-runs?per_page=100`. Source: https://docs.github.com/en/rest/checks/runs#list-check-runs-for-a-git-reference, confirmed on 2026-12-07. `per_page` is at most 100; the answer has `total_count` and `check_runs`; `status` is one of `queued`, `in_progress`, `completed`, `waiting`, `requested`, `pending`; `conclusion` is one of `success`, `failure`, `neutral`, `cancelled`, `skipped`, `timed_out`, `action_required` or null. The default `filter` is `latest`, so a re-run replaces the earlier result. The helper refuses when `total_count` is more than it read.
3. `GET repos/{owner}/{repo}/commits/{sha}/status`. Source: https://docs.github.com/en/rest/commits/statuses#get-the-combined-status-for-a-specific-reference, confirmed on 2026-12-07: the combined state is "pending if there are no statuses or a context is pending", so the helper looks at it only when `total_count` is more than 0, and then requires `success`.
4. `PUT repos/{owner}/{repo}/pulls/{n}/merge` with `merge_method` and `sha`. Source: https://docs.github.com/en/rest/pulls/pulls#merge-a-pull-request, confirmed on 2026-12-07: `sha` is the "SHA that pull request head must match to allow merge", and the answer is "409 - Conflict if sha was provided and pull request head did not match". `merge_method` can be `merge`, `squash` or `rebase`; the helper always sends `merge`.

Before them, every run looks for open re-check issues: `GET repos/{owner}/{repo}/issues?state=open&per_page=100`, with `gh api --paginate`. Source: https://docs.github.com/en/rest/issues/issues#list-repository-issues, read again on 2026-12-29: the answer "may return both issues and pull requests", told apart by the `pull_request` key.

`--backup` asks request 2 a second time with `filter=all`. Source: https://docs.github.com/en/rest/checks/runs#list-check-runs-for-a-git-reference, read on 2026-12-29: `filter` is `latest` (the default, "the most recent check runs") or `all`. So an earlier attempt that really failed still counts after a re-run. It asks requests 2 and 3 again after the local check, just before the merge.

It also asks about each check that did not pass, in any attempt:

- `GET repos/{owner}/{repo}/actions/jobs/{job_id}`. Source: https://docs.github.com/en/rest/actions/workflow-jobs#get-a-job-for-a-workflow-run, read on 2026-12-29. A job that never started has an empty `steps` list. The docs do not say that a GitHub Actions check's id is its job's id. It was so when tried in December 2026, and the helper refuses if the job's `id` is not the one it asked for.
- `GET repos/{owner}/{repo}/check-runs/{check_run_id}/annotations`. Source: https://docs.github.com/en/rest/checks/runs#list-check-run-annotations, read on 2026-12-29. GitHub's message about payments or the spending limit is an annotation here. The docs do not give its wording. The helper compares it with GitHub's wording as of December 2026, and refuses if it differs.

If one of these two fails, or the list of issues does, the helper does not take that for a yes: `--backup` refuses, and a missing list is only reported. Any other non-zero exit from `gh` before the merge means it refuses. It never prints the remote address with its `user:password@` part, and never asks `gh` for a token.

## Pre-commit hooks (`.pre-commit-config.yaml`)

- Source: https://pre-commit.com, confirmed on 2026-12-07 (the page documents pre-commit 4.7.0):
  - `default_install_hook_types`: "(optional: default [pre-commit]) a list of --hook-types which will be used by default when running pre-commit install". We set `[pre-commit, commit-msg, pre-push]`, so one `pre-commit install` installs all three. Read again on 2026-12-08.
  - `default_stages`: "(optional: default (all stages))". We set `[pre-commit]`, so gitleaks and the profile hooks, which set no stages of their own, do not run a second time on the commit message. The commit message hook sets `stages: [commit-msg]`. Stage names match the hook names since pre-commit 3.2.0.
  - commit-msg hooks "will be passed a single filename", the message file, which `python3 scripts/playbook_check.py commit-msg` reads.
  - pre-push hooks: "`pre-push` is triggered on `git push`", and pre-commit sets `PRE_COMMIT_REMOTE_BRANCH`, "the name of the remote branch to which we are pushing (for example `refs/heads/target-branch`)" (read on 2026-12-08). `python3 scripts/playbook_check.py pre-push` refuses when it is `refs/heads/main` (EN-3). The hook sets `pass_filenames: false` and `always_run: true`, so it runs on every push.
  - Limits of the pre-push hook, from pre-commit 4.7.0's own code (`commands/hook_impl.py`, read on 2026-12-08): when one `git push` names several branches, pre-commit runs the hooks for one of them only (the first with something to push), so `git push origin v1 my-branch`, a tag named before a branch, pushes the branch without the full check, because `scripts/push-check` sees only the tag (we cannot close this from inside the hook); and when the branch pushed to does not exist on the remote yet and every commit pushed is already there under another branch name, it runs no hook at all. So the hook stops the usual mistake (`git push` on `main`, or `git push origin main`), not a deliberate way round it, and `git push --no-verify` skips it. The rule in `AGENTS.md`, the merge helper and the alarm on `main` stay the main guards; the first push of a new repo uses `--no-verify` once, as the setup guide says.
  - What `scripts/push-check` reads, on the same page (read on 2026-12-29): `PRE_COMMIT_TO_REF`, "the local revision that is being pushed to the remote". It is not set when pre-commit takes the push for the whole tree, because it finds none of the commits on that remote: a first push, or a push to an address instead of a remote's name (`commands/hook_impl.py`). Then `scripts/push-check` reads `PRE_COMMIT_LOCAL_BRANCH`, "the name of the local branch that is being pushed to the remote (for example HEAD)", and stops the push if that is missing too. The hook before it sets `fail_fast: true`, "if true pre-commit will stop running hooks if this hook fails", so a refused push to `main` does not wait for the full check; `verbose: true` prints the check's output even when it passes.
  - pre-commit sets unstaged edits aside before it runs any hook, for a push too, so `git status` inside the hook does not show them (4.7.0, `commands/run.py` and `staged_files_only.py`, read and tried on 2026-12-29). It saves them in its cache folder (`PRE_COMMIT_HOME`, else `~/.cache/pre-commit`) as `patch<time>-<process number>`. `scripts/push-check` looks for that file to stop the push. The name is not documented: `tests/test_push_check.py` fails if it changes. Without it the check still runs on exactly the files being pushed.
  - `pass_filenames: false` passes no file names; `always_run: true` runs the hook even when no staged file matches.
  - `language: system` runs a program already on the computer. The page says: "new in 4.4.0: previously language: system. the alias will be removed in a future version": the new name is `unsupported`. We keep `system` for now, because it still works and pre-commit before 4.4.0 does not know `unsupported`; when `system` stops working, rename it in the template.
  - `rev` may be a commit, with the tag in a `# frozen: vX` comment, as `pre-commit autoupdate --freeze` writes it.
- gitleaks hook: `https://github.com/gitleaks/gitleaks`, `rev: 83d9cd684c87d95d656c1458ef04895a7f1cbd8e  # frozen: v8.30.1` (tag `v8.30.1`, from `git ls-remote` on 2026-12-07). Its `.pre-commit-hooks.yaml` at that commit defines `id: gitleaks` with `entry: gitleaks git --pre-commit --redact --staged --verbose`, `language: golang` and `pass_filenames: false`, so it scans only what is staged. pre-commit builds it with Go, and downloads Go if the computer lacks it ("new in 3.0.0: pre-commit will bootstrap go if it is not present").
- Tried on 2026-12-07 with pre-commit 4.7.0 on a generated project: `pre-commit install` installed both hooks; a commit with the message "added stuff" was stopped by the commit message hook; a commit holding a fake key was stopped by gitleaks; a good commit passed. `language: system` printed no warning.
- A profile's `precommit` list names question IDs that the profile answers with a tool and a command; each becomes a `repo: local` hook that runs that check's command with `bash -c`, in its folder if it has one.

## Dependabot (`.github/dependabot.yml`)

- Source: https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference, confirmed on 2026-12-07. `version: 2`; each entry under `updates` needs `package-ecosystem`, `directory` (or `directories`) and `schedule.interval`. `github-actions` and `pre-commit` are both listed as supported ecosystems; for pre-commit, "SHA-pinned hooks are also supported".
- We update both weekly from the root folder (`/`). A language profile's own package ecosystem is not added yet.
- Commit messages: `commit-message` with `prefix: "build"` and `include: "scope"`. Same page, read on 2026-12-08 (now at https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference): `prefix` is "Used for all commit messages", and "Dependabot inserts a colon after the prefix" when it ends with a letter; `include` "Supports only the value `scope`", and then "any prefix is followed by the type of dependencies updated in the commit: `deps` or `deps-dev`". So the first line reads `build(deps): ...`, a Conventional Commit.
- Dependabot's commits cannot carry the `Built-with:` trailer. In CI, `scripts/check` lets one off the trailer (the first line is still checked) only when GitHub's answer to `GET repos/{owner}/{repo}/commits/{sha}` says all three: `commit.author.email` is Dependabot's address, `commit.committer.email` is `noreply@github.com`, and `commit.verification.verified` is `true`. Source for those fields: https://docs.github.com/en/rest/commits/commits#get-a-commit (read on 2026-12-08: `verification` has `verified` (boolean) and `reason`; the endpoint needs read access to the repo). The CI step passes `GH_TOKEN` from `github.token` for this; the job's token can only read.
- Dependabot's address: GitHub's documentation does not state it. We read it from Dependabot's own commits in a public repo on 2026-12-08 (`git log` of the `dependabot/...` branches of https://github.com/actions/checkout): author `dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>`, committer `GitHub <noreply@github.com>`, each commit signed by GitHub. A name or address alone proves nothing, as anyone can type them into a commit, and a person's own signing key makes a commit "verified" with themselves as committer; that is why the committer and GitHub's verification are checked too. Without a token (on a person's computer), no commit is let off.

## The playbook's skills in each tool

The playbook has five skills: `start-a-project`, `audit-a-project`, `set-up-checks`, `review` and `merge`. Each is written once, in `skills/<name>/SKILL.md`. Every project also gets byte-for-byte copies in `.agents/skills/` (a test checks the copies). Everything in this section was confirmed on 2026-12-08.

### One skill format for every tool

- A skill is a folder holding a `SKILL.md` file. The file starts with YAML frontmatter holding `name` and `description`, then the instructions in Markdown.
- Source: the Agent Skills specification, https://agentskills.io/specification. `name` is required: 1 to 64 characters, only lowercase letters, digits and hyphens, no hyphen at either end, no `--`, and it "Must match the parent directory name". `description` is required: 1 to 1024 characters, saying what the skill does and when to use it. The only other fields are `license`, `compatibility`, `metadata` and `allowed-tools`.
- Claude Code, Gemini CLI, Codex and Antigravity all say they follow this standard (sources below). Our skills use only `name` and `description`, so every tool reads them the same way. Claude Code's own extra fields (such as `disable-model-invocation`) are left out: outside Claude Code they are errors, for example on claude.ai ("Unexpected key(s) in SKILL.md frontmatter"), per https://code.claude.com/docs/en/skills.

### Claude Code: the plugin and its marketplace

- Files: `.claude-plugin/plugin.json` (the plugin) and `.claude-plugin/marketplace.json` (the catalogue that lists it), both at the top of this repo. The skills sit in the default place, `skills/<name>/SKILL.md`, so `plugin.json` needs no `skills` field.
- Sources:
  - https://code.claude.com/docs/en/plugins-reference: the manifest goes in `.claude-plugin/plugin.json`; "`name` is the only required key"; `version` "keeps users on that version until you change it"; the standard layout puts "One `<name>/SKILL.md` per skill" under `skills/`; "Every component is namespaced under" the plugin name, so the skills run as `/playbook:start-a-project`, `/playbook:audit-a-project` and `/playbook:merge`. The same page says "A `CLAUDE.md` at the plugin root isn't loaded as context, and `claude plugin validate` warns when it finds one", and lists commands as "Flat Markdown command files". So this repo's own `CLAUDE.md` gives only a warning, and the Gemini CLI `.toml` files in `commands/` are not Claude Code commands.
  - https://code.claude.com/docs/en/plugins/marketplace-reference.md: the catalogue goes in `.claude-plugin/marketplace.json`; "`name`, `owner`, and `plugins` are required"; `owner` needs `name`; each plugin entry needs `name` and `source`; a relative `source` "Must start with `./`" and resolves from the folder that holds `.claude-plugin/`. A plugin at the top of the repo is written `"source": "./"` on that page.
  - https://code.claude.com/docs/en/plugins/host-marketplace.md: users run `/plugin marketplace add your-org/your-marketplace`, may append `#<ref>` to pin a tag, then `/plugin install <plugin>@<marketplace>`. Set `version` in `plugin.json` or in the catalogue entry, not both.
- What we wrote: a plugin named `playbook` with `version` `1.5.0` (kept equal to `VERSION` without `-dev` by a test), in a catalogue named `engineering-playbook` whose one entry has `"source": "./"`.
- Once per machine, in a terminal: `claude plugin install playbook --marketplace SutraNayan/ai-engineering-playbook`. In a terminal it "Requires Claude Code v2.1.292 or later"; typed inside Claude Code, as `/plugin install ... --marketplace ...`, v2.1.275 (https://code.claude.com/docs/en/discover-plugins, read on 2026-12-30). The terminal form was tried that day with 2.1.358.
- No `#<tag>` after the repo's name. With one, the plugin is locked: tried on 2026-12-30 with 2.1.358, a plugin installed with a tag stayed on it after `claude plugin marketplace update` and `claude plugin update`, and adding the marketplace again with a newer tag was refused. Without one, those two commands moved it from 1.1.1 to 1.3.0; `claude plugin update` alone did not.
- `scripts/update-playbook` reads the text of `claude plugin marketplace list` (the `Source:` line, such as `GitHub (owner/repo)`, with `@<tag>` when it is locked) and `claude plugin list` (`Version:` and `Scope:`). Seen on 2026-12-30 with 2.1.358. If a later version words them differently, the script reports a problem instead of success.
- Automatic updates: https://code.claude.com/docs/en/discover-plugins, read on 2026-12-30: "Off by default" for third-party marketplaces, switched on per marketplace in `/plugin`. Not tried.
- Private repo: the same page says Claude Code "runs `git` on their machine with interactive prompts turned off and relies on whatever credentials that machine already holds". Over HTTPS, "On GitHub, `gh auth login` followed by `gh auth setup-git` stores one". Over SSH the key must work without a passphrase prompt. Without a GitHub SSH key, set `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1`. No token goes in any file.

### Gemini CLI: the extension, its skills and its commands

- Files: `gemini-extension.json` at the top of this repo, the same `skills/` folder, and `commands/playbook/start.toml`, `audit.toml`, `review.toml` and `merge.toml`.
- Sources (the documentation pages in the Gemini CLI repo):
  - https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/extensions/reference.md: "Each extension must have a `gemini-extension.json` file in its root directory." `name` "should be lowercase or numbers and use dashes instead of underscores or spaces", and "we expect this name to match the extension directory name"; `version` is "The version of the extension". Without `contextFileName`, only a `GEMINI.md` in the extension is loaded as context; this repo has none, so the playbook's own `AGENTS.md` is not loaded into the owner's sessions. Agent skills: "Place skill definitions in a `skills/` directory." Commands: "placing TOML files in a `commands/` subdirectory"; "`commands/gcs/sync.toml` becomes `/gcs:sync`". Install: `gemini extensions install <source> [--ref <ref>]`, where `<source>` is "The GitHub URL or local path of the extension"; "To install from GitHub, you must have `git` installed".
  - https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/custom-commands.md: a command file needs `prompt` (string) and may have `description` (string). If `prompt` has no `{{args}}`, whatever the user typed after the command is added to the end of the prompt.
  - https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/skills.md: skills follow https://agentskills.io; extension skills are one discovery tier; workspace skills are read from `.gemini/skills/` "or the `.agents/skills/` alias". So inside a project, Gemini CLI also finds the copies in `.agents/skills/`, and those win over the extension's copy of the same name.
- What we wrote: an extension named `engineering-playbook`, `version` `1.5.0`, with five commands, `/playbook:start`, `/playbook:audit`, `/playbook:checks`, `/playbook:review` and `/playbook:merge`. Each command's prompt only says to use the matching skill; the skill holds the steps.
- Once per machine, in a terminal: `gemini extensions install https://github.com/SutraNayan/ai-engineering-playbook --ref v1.5.0`.

### Codex: skills

- Location: `.agents/skills/<name>/SKILL.md` in the project. Codex reads the same folder Antigravity and Gemini CLI read, so the copies every project gets serve Codex too, and no Codex-only copy is needed.
- Source: https://developers.openai.com/codex/skills, now https://learn.chatgpt.com/docs/build-skills (confirmed on 2026-12-08). "Codex reads skills from repository, user, admin, and system locations." In a repository it reads `$CWD/.agents/skills`, `$CWD/../.agents/skills` and `$REPO_ROOT/.agents/skills`; for the person it reads `$HOME/.agents/skills`. "The `SKILL.md` file must include `name` and `description`." Skills are picked by their description, or named with `/skills` or `$`.
- Codex still reads `AGENTS.md` on its own (recorded above), so it needs no setting.
- Projects set `sandbox_mode = "workspace-write"` (recorded above), so Codex will most likely ask before the skills' `git clone`, which uses the network and writes outside the project folder. Not tried: no real Codex was run.

### Antigravity: skills and workflows

- Skills: `.agents/skills/<name>/SKILL.md` in the project. Source: https://antigravity.google/docs/skills.md, confirmed on 2026-12-08: "Antigravity defaults to `.agents/skills`"; the frontmatter has `name` (optional; "Defaults to the folder name") and `description` (required). Skills can also be run as `/<skill-name>`.
- Workflows: `.agents/workflows/check.md` and `.agents/workflows/merge.md` in the project, each a Markdown file with YAML frontmatter (`name`, `description`) and numbered steps. Sources, confirmed on 2026-12-08:
  - https://antigravity.google/docs/ide/workflows.md: "Workflows are deprecated, and a new workflows system is on the way. Your current workflows keep working for now." Workflows exist only in the Antigravity IDE. They "are saved as Markdown files and contain a title, a description, and a series of steps", run as `/workflow-name`, and are "limited to 12,000 characters each".
  - https://antigravity.google/docs/migration/workflows-to-skills.md: the workspace path is `.agents/workflows/<name>.md`; its example workflow starts with `name` and `description` frontmatter. "Skills take precedence over legacy workflows": with both `.agents/skills/merge/` and `.agents/workflows/merge.md`, `/merge` runs the skill. So the `merge` workflow only points to the `merge` skill, and the skill is what runs.
- So the workflows are kept because the design asks for them and they still work in the IDE, but skills are the lasting route in Antigravity.

### How the skills run the playbook command

Each skill that needs the `playbook` command first clones the release it ships with into a new temporary folder, then runs the command from that clone:

```
tmp="$(mktemp -d)" && git clone --quiet --depth 1 --branch v1.5.0 https://github.com/SutraNayan/ai-engineering-playbook.git "$tmp" && uv run --no-dev --project "$tmp" playbook <init|audit> ...
```

- The tag `v1.5.0` is written out in each skill; a test keeps it equal to `VERSION` without `-dev`.
- `uv run --project <folder>` installs the clone's own project and runs the command from it. `--no-dev` skips the development tools (`uv run --help`, uv 0.11.32: "--no-dev  Disable the development dependency group"; "--project <PROJECT>  Discover a project in the given directory").
- Tried on 2026-12-08 (Linux, uv 0.11.32, git 2.43.0): a clone from a local copy of this repo at a temporary tag, then `playbook --version`, `playbook init` into a relative folder and `playbook audit` on it, all run from a different folder. Then the two skills' own commands, word for word except for the clone address, against a copy of this repo tagged `v1.0.0`: `init` made a full project in a folder whose name has a space, and the audit command, run inside it, saved `docs/reviews/audit-2026-12-08.md` with no gaps. uv installs the clone in editable mode, so the command finds `VERSION`, `templates/`, `profiles/` and `playbook/` inside the clone, and relative paths are read from the folder the person is in.
- The start skill splits the line in two: it clones first and prints the clone's folder, because the owner reads the process from the clone, and runs `init` later, at Slice 0.
- `playbook audit` refuses to write its report inside the repo it audits, so the audit skill writes the report into the clone first and then copies it to `docs/reviews/audit-YYYY-MM-DD.md`.
- The clone is left in the temporary folder. It can be deleted afterwards; the skills don't delete it, so a wrong path can never be removed.

Why not `uvx --from "git+https://github.com/SutraNayan/ai-engineering-playbook@v1.0.0" playbook ...`: the package built from this repo holds only the Python code. `playbook` reads `VERSION`, `templates/`, `profiles/` and `playbook/` from the repo's top folder, and those are not in the package, so even `playbook --version` fails (tried on 2026-12-08: `FileNotFoundError` for `VERSION`). uv's build backend cannot add them: https://docs.astral.sh/uv/concepts/build-backend/, read on 2026-12-08, says "There are no specific wheel includes" and "all data files must either be under the module root or in the appropriate data directory". Switching to another build backend would be a new tool, needing a publisher check and the owner's approval, so it waits for Release 2.

### One shared folder for several tools

`~/.agents/skills/` in the person's home folder. Read on 2026-12-30:

- Codex: https://learn.chatgpt.com/docs/build-skills. A skill is named with `$`.
- Gemini CLI: https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/skills.md: `~/.gemini/skills/` "or the `~/.agents/skills/` alias". A skill here wins over an extension's skill of the same name.
- Antigravity: https://antigravity.google/docs/skills.md. A skill runs as `/<skill-name>`.
- GitHub Copilot: https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills: "create a `~/.copilot/skills` or `~/.agents/skills` directory in your local home directory". Copilot picks a skill by its description.
- Cursor: its page could not be read that day, so the setup guide leaves it out.

Only `start-a-project`, `audit-a-project` and `set-up-checks` go there. `review` and `merge` belong to one project and have common names, so they stay inside it. Tried on a Mac on 2026-12-30, with the 1.3.0 skills: Codex 0.180.0 and Gemini CLI 0.42.0 both ran `start-a-project`.

### Not supported yet

- **A Codex plugin or Codex-only skill folder.** Not needed: Codex reads `.agents/skills/` in each project, and `$HOME/.agents/skills` before a project exists. `docs/setup/ai-tools.md` puts the start and audit skills there.
- **An Antigravity plugin.** https://antigravity.google/docs/build-plugins.md (2026-12-08) documents one: a `plugin.json` at the top, or `.antigravity-plugin/plugin.json` in a repo that also has `.claude-plugin/plugin.json`, installed with `agy plugin install https://github.com/<owner>/<repo>`. It is not part of this release's plan, so it is not added. It is not needed: Antigravity reads the shared folder above.
- **Checking the files with each tool's own validator** (`agy plugin validate`; Claude Code's passed on 2026-12-30). It needs the tool installed; the playbook's tests check the shape of each file against the pages above instead.

## The review command and skill

- Command file: `commands/playbook/review.toml`, run in Gemini CLI as `/playbook:review 123`. Its `prompt` uses `{{args}}`, which Gemini CLI replaces with the text typed after the command name.
- Source: https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/custom-commands.md. Confirmed on 2026-12-14. The page says arguments reach the prompt through `{{args}}`, inserted exactly as typed outside shell blocks; if the placeholder is absent, the typed command is appended to the end of the prompt.
- Reading a file at a commit: `gh api -H "Accept: application/vnd.github.raw+json" "repos/{owner}/{repo}/contents/<path>?ref=<sha>"`.
- Source: https://docs.github.com/en/rest/repos/contents?apiVersion=2022-11-28. Confirmed on 2026-12-14. The page lists `application/vnd.github.raw+json` as the custom media type that "returns the raw file contents for files and symlinks", and `ref` as the optional name of the commit, branch or tag.
- The `review` skill reads the notes and the checklist at the pull request's base commit (`base.sha` from `gh api repos/{owner}/{repo}/pulls/N`), not its head, so a pull request cannot rewrite the instructions that review it. It posts with `gh api repos/{owner}/{repo}/issues/N/comments`, the same endpoint the Claude workflow uses.

### Each tool's own local review command

The `review` skill names these as an extra and works without them. Confirmed on 2026-12-29.

- Claude Code: `/code-review`, alias `/review`. Source: https://code.claude.com/docs/en/code-review-local. A target can be "a Git revision range"; we pass `origin/main...HEAD`, because with no target it also takes uncommitted changes and may skip commits already pushed. Without `--fix` it is asked "for a report only". `/review` there is this command, not our skill: ours is `/playbook:review` with the plugin, or the file `.agents/skills/review/SKILL.md`.
- Codex: `/review`, then "Review against a base branch", which "finds the merge base and reviews your branch diff", "without changing your working tree". Source: https://learn.chatgpt.com/docs/code-review. The command `codex review --base <branch>` does the same without a conversation, but `--base` and custom instructions "conflict with one another", so it cannot be given our checklist (https://learn.chatgpt.com/docs/developer-commands?surface=cli).
