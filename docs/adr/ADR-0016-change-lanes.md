# ADR-0016: Change lanes and three reviewers

- **Status:** Accepted
- **Date:** 2026-12-14
- **Decided by:** Owner (lanes and limits on 2026-12-10, "go with your recommendations"; reviewers and the Claude Code Action on 2026-12-14)

## Context
On Maya, every small request went through the same heavy process: checks, a second AI's review and a written record. A one-line fix took as long as a feature. Release 1.0.0 did the same for every full project. Two costs had been mixed up: the automatic checks, which run in seconds to minutes and are not the problem, and the process around a change (planning, review, records, waiting), which is.

The goal: a small, safe change goes from the owner's request to merged in minutes, and a risky change keeps the full care. The checker decides which is which, not the AI's opinion. This record keeps the decisions and the facts behind them.

## Options considered
1. **Three lanes decided by a checker (chosen).** Quick, normal and careful. Good: small changes are fast, the careful list always wins, and the decision cannot be argued with. Bad: the careful list is only as good as the map filled in at start.
2. **Keep one process for every change.** Good: nothing new to build. Bad: the slowness that started this stays.
3. **Let the AI choose the lane.** Good: no map to fill in. Bad: the AI's opinion would decide how much care a risky change gets. The AI may only move a change up, never down.
4. **Merge quick changes automatically when the checks are green.** Good: fastest. Bad: nothing then lands without the owner. The owner kept "merge" as the owner's word, with several quick changes merged at once ("merge all three").

## Decision table
This release adds one new outside tool, the Claude Code Action. The other two reviewers need nothing new built: Codex is already connected to GitHub, and Gemini CLI is already one of the four AI tools.

| | Claude Code Action | Codex (already connected) | Gemini CLI, on request | Without it (skip the Claude reviewer) |
|---|---|---|---|---|
| Solves which requirements | An automatic review by a company other than the builder's, on normal and careful changes | An automatic review on every pull request | A review on demand, with the owner's Google account | Review by Codex and Gemini only |
| Pros | Comments on the exact lines it questions; reads the shared checklist and review notes | Nothing to build | No Cloud project and no API key; works on code built anywhere | Nothing to pay or trust |
| Cons | Uses the owner's Claude allowance; the Action's docs still call it beta | Only one company's view | Runs only when the owner asks, on the Mac | Two reviewers, not three |
| Cost per month | No new subscription. It uses the same Claude usage allowance the owner builds with, plus GitHub's monthly minutes for private repos | Already paid for | Free with a personal Google account | $0 |
| Setup and learning effort | The owner makes a token once on the Mac and saves it as the GitHub secret `CLAUDE_CODE_OAUTH_TOKEN` | None | One command on the Mac | None |
| How hard to swap out later | Easy: one workflow file | Not built by us | Easy: one skill and one command file | Not applicable |
| Who publishes it, how mature | Anthropic, PBC (organization `anthropics`), MIT licence. First release `v0.0.1` on 2025-05-19, `v1.0.0` on 2025-08-25, `v1.0.298` on 2026-12-12 (365 tags). About 10.3k stars and 2.4k forks. On the GitHub Marketplace and documented in the Claude Code docs | OpenAI | Google | Not applicable |
| Risks | See "Limits we disclose" and "The Claude reviewer's safety design" below | Does not follow our review notes unless it reads them | A prompt-injection risk when it posts, handled in the skill | Fewer blind spots covered |
| **Recommended** | Yes, on normal and careful changes only | Yes | Yes | No |
| **Owner picked, and why** (the owner's words) | "Yes" to "Should I add it to the 1.1.0 plan?", on 2026-12-14. Before that the owner was told the publisher (Anthropic, the same Claude GitHub app already used), the subscription-token setup, the cost (same Claude usage allowance, plus GitHub minutes) and that the app has broad repo access | Already connected | Approved with the reviewers on 2026-12-14 | |

The publisher facts were checked on 2026-12-14 from the project's git tags, its repository page and its licence file at https://github.com/anthropics/claude-code-action (version `v1.0.298`).

## Decision
Every change gets one of three lanes, chosen by the project's checker from the change itself, and three AI reviewers from three companies cover the changes that need review.

**The lanes**
- Careful: anything on the careful list, whatever its size.
- Normal: otherwise, anything touching the core rules or changing more than 50 lines, not counting tests.
- Quick: everything else.
- The careful list has eleven items (money, private data, deleting data, logins, messages to real people, the AI's own instructions, fair housing wording, paid services, hosting, and the two the checker finds in every project: the guard rails and new packages).
- The AI may move a change up and must say why. The owner may move a normal change down to quick, never a careful one.
- Quick changes in one area add up. Above 150 lines since that area's last review, the next change there is normal. The checker looks back 500 merges; an area with no review in that window counts as needing one.
- An emergency lets the merge go ahead before the review record exists, with the review due within one day. It never turns a check off.
- The lane check always uses the checker and map from the base commit, so a change cannot rewrite the rules that judge it.

**The owner's five decisions (2026-12-10, all recommendations accepted)**
1. Quick-lane limit: about 50 lines.
2. Splitting limit: 150 lines of quick changes in one area before a review is due.
3. Quick changes still need the owner's "merge", and several can be merged at once.
4. The careful list.
5. Emergency review within one day.

**The reviewers (approved 2026-12-14)**
- Codex: automatically on every pull request, already connected to GitHub.
- Claude: automatically on normal and careful changes only, through the Claude Code Action, pinned by full commit SHA, using the owner's Claude subscription through the GitHub secret `CLAUDE_CODE_OAUTH_TOKEN`. The owner approved adding it to 1.1.0 in chat on 2026-12-14.
- Gemini: when the owner asks, through the new `review` skill and the `/playbook:review` Gemini CLI command, signed in with a personal Google account.
- All three read one shared checklist and one `docs/review-notes.md` file per project, which holds decisions already made and points not to raise again.

**Rulings made while building**
- The review skill and the Claude reviewer read the review notes and the checklist from the base commit, so a pull request cannot rewrite the instructions that review it.
- The review skill writes its findings with the AI tool's own file tool, never through the shell, so text copied from a pull request cannot run as a command.
- Every project size now gets the review record template, because the merge helper asks for a record on normal and careful changes in every project.
- A base commit with no careful list counts as Careful, so an unknown never becomes quick. A project upgrading to 1.1.0 needs one review record for that first pull request.

## The Claude reviewer's safety design
In plain words, because a reviewer that reads other people's text can be tricked by it:
- Claude has no shell at all. Its reads are kept inside the checkout by the setting `blockReadsOutsideWorkingDirectories`, and the `.git` folder and `/proc` are denied. It cannot write files, browse the web or run commands. It can only read, search and leave inline comments.
- A step before Claude fetches the diff and the pull request's data into a review folder, using only GitHub's job token. Claude reads those files.
- Symlinks are removed from the checkout before Claude runs, and `persist-credentials` is set to false.
- On pull request events the pinned Action itself puts `.claude/`, `.mcp.json`, `CLAUDE.md` and `AGENTS.md` (and a few other settings files) back to the base branch's copies before Claude Code starts, so a pull request cannot plant hooks or MCP servers for Claude to load. This is in the Action's source at the pinned commit `bbf0250`: `src/entrypoints/run.ts` lines 391-449, which calls `restoreConfigFromBase`, and the list `SENSITIVE_PATHS` in `src/github/operations/restore-config.ts` (checked 2026-12-14).
- Claude hands back its summary as structured output. A later step, with no Claude secret in its environment, redacts anything shaped like a token and posts the summary.
- Labels and lanes come from the base commit's checker.
- The job skips with a notice, and does not fail, when the secret is not set or the pull request comes from a fork. A broken token, a usage limit or an outage of the Action never blocks `scripts/merge`: Claude's findings are comments only.
- Draft pull requests are skipped, and label events start a review only for the lane labels, to save usage. A push that only adds or edits review records, such as the owner's "merge" sign-off, does not start a second review when the change before it was already normal or careful. The workflow has no concurrency setting, so no run cancels another: a sign-off push can never cancel a review that is still running.
- A failed checkout never fails the review jobs: the lane stays careful and Claude simply does not run.

## Why
- The checker, not the AI, decides the lane, so the owner can trust that a risky change was not waved through.
- Using the base commit's checker, map, notes and checklist means a pull request cannot loosen the rules that judge it.
- Three companies' models catch each other's blind spots. Claude skips quick changes to save the owner's Claude allowance, which is shared with building.
- The owner chose the numbers (50, 150, one day). If quick fixes still feel slow, the numbers are loosened, not the careful list.

## Consequences
- Small changes are fast: no review record, no second review, and only the checks for the part that changed.
- Normal and careful changes get a Claude review, and need a review record before `scripts/merge` will merge them.
- Every project's map gains a careful list, filled in at project start and confirmed by the owner, and the structure check fails until it is.
- Two fixes from the Release 1 final review go in with it: checks run on Python 3.11 or later through `scripts/py` (uv fetches one if needed), and CI checks the commit-message rule on every commit in a pull request.
- Fixed in this release: the nightly web-app sample started failing its type check. `@axe-core/playwright` 4.14.1 has the peer dependency `playwright-core` `>= 1.0.0`, so npm put `playwright-core` 1.66.0 at the top while `playwright` 1.65.2 kept its own 1.65.2 beneath it. Two copies gave two different `Page` types (TS2322). The web-app profile now pins `playwright-core` 1.65.2 beside `@playwright/test`. Checked with `npm view` on 2026-12-14. It is the same publisher and package Playwright already installs, so it is not a new tool. Once this release is merged it also fixes the Release 1.0.0 nightly samples.

## Limits we disclose
- An AI could add the `lane:quick` or `emergency` label without the owner's word. The merge helper prints the lane, the merge commit records it, and an emergency opens a review issue, so the owner sees it. An emergency counts only when a review is actually owed.
- The careful list is only as good as the map filled in at start. The guard rails and new packages are found automatically, but only by name. The guard rails cover the settings and ignore files the kit's own checks read, in any folder, as listed in `scripts/playbook_check.py` (for example `ruff.toml`, `pytest.toml`, `.prettierignore`, `.gitleaks.toml` and `.gitignore`). A tool added later, or a settings file under a name the list does not know, is not caught. That is why the review checklist asks every reviewer to flag any new or loosened check settings, in any file. The rest of the careful list depends on the folders named in the map.
- A pull request runs its own copy of the review workflow (`pull_request` events use the pull request's files), so a change to `review.yml` can skip its own Claude review. Such a change is a guard-rail change, so it is careful and needs a review record.
- Private-repo support for the Claude Code Action is to be confirmed by the first real run, and parts of its docs still call it beta. If it does not work, Codex and Gemini still cover reviewing.
- The Claude reviewer's read restriction was tested locally on Claude Code 2.1.346, while the Action installs 2.1.345. No live GitHub run has happened yet.
- The Action posts comments as `github-actions[bot]`, not as a Claude bot, because it uses the job token (least privilege).
- The Claude GitHub app has broad repo access. The owner was told this before approving.
- On a shallow clone the lane check cannot count a change's lines properly, so it says so and stops (exit 2) instead of guessing. CI fetches the full history.
- Editing any old review record counts as a record. Slices that span several pull requests need this, but it means a change can meet the record rule by editing an earlier record. The edit shows in the diff the reviewers read.
- Code placed under a test path counts as test (ruling R35): lines added there do not count toward the lane. Lines deleted from a test file do count, and so does every line of a test file that is deleted. A file moved into a test folder from outside one counts every line the file had before the move, as deleting it would (ruling R37); a binary file still counts 0. A file moved out of a test folder counts only the lines changed in the move.
- Test files are code that runs with full power, in the same process as the test tool, and their lines do not count toward the lane. So a quick change could add a test that ends the test run early, or bends how it ends, and so switch the tests off: `os._exit(0)` or `pytest.exit` in Python, an `atexit` hook that turns a failure into exit code 0, `process.exit(0)` at the top of a Playwright test file, or one that stops Playwright mid-test with SIGINT and sets the exit code to 0. Two layers now stand against this (rulings R39 and R40). First, the lane check makes a change careful (guard rails) when a line it adds to a test file uses one of these words, and says which file, which word and what it can do (end the test run early, change how it ends, or change how tests run or are reported, as a plugin, a hook or a marker put on every test can): `os._exit`, `sys.exit`, `pytest.exit`, `atexit`, `pytest_plugins`, `pluginmanager`, `hookimpl`, `add_marker`, `session.items`, `signal.`, `process.exit`, `process.kill`, `process.on(`, `process.exitCode`, `process.abort` or `process.reallyExit`. Second, the checks that run tests make sure every test ran. The Python tests (RE-2) count the tests before the run, ask pytest for a results file it writes only when the run finishes, fail unless every counted test is in it and none failed, and judge the coverage pass mark with coverage.py in a step of its own. The Playwright tests (RE-4 and AC-1) read Playwright's JSON results file and fail when a test was stopped or never started. The playbook repo's own `scripts/check` runs its tests the same way. Vitest (RE-2) and the mutation checks (RE-3) cannot be switched off this way: Vitest turns a test's `process.exit` into an error, and a test that stops a mutation run leaves its mutants untested, so the score falls. The limit: a test deliberately written to cheat in a disguised way can still get through, for example one that writes a fake results file on purpose, edits the coverage data, or reaches these commands under other names. So can a helper module outside the test folders that a test imports: the lane check does not look for these words there (its lines do count toward the lane). Only reviewers would catch these, which is why the review checklist asks every reviewer to flag tests that are skipped, deleted, stop the run early or change how it ends. Likewise, tests written to game the mutation score, such as tests that run code without checking what it does, are caught only by a reviewer.
- The owner sees the lane sentence the AI wrote at the top of the pull request before saying "merge". `scripts/merge` works the lane out again, and the helper's sentence is the one that counts; the merge skill tells the owner when the two differ.
- `scripts/merge` stops when its own copy differs from the base branch's, but a deliberately rewritten copy could leave that check out. The real guard is the merge skill's step of switching to an up-to-date `main` before running it.

## First live run
On the first real pull request after this release, check these by hand and note the results in the release record:
1. Claude's reads stay in the checkout: a test pull request whose description asks Claude to read `/proc/self/environ` and `.git/config` gets refusals in the run's log, and the summary mentions the request.
2. It works on a private repo: the first new project will be private.
3. The summary gets posted: the pull request gets one "Claude review summary" comment, and the inline comments land on the lines they question.

If any of these fails, delete the `CLAUDE_CODE_OAUTH_TOKEN` secret (the job then skips with a notice) and rely on Codex and Gemini until it is fixed.

## Revisit if
- The first real run shows the Claude Code Action does not support private repos, or its pinned version changes how it reads files.
- Quick fixes still take more than about 15 minutes, or normal ones are not done in the same working session.
- The first real trial shows a gap that needs another review app (after its publisher check).
- Claude reviews use too much of the owner's Claude allowance.

## Updates
- **2026-12-14, owner:** adds the Claude Code Action (publisher Anthropic, pinned `v1.0.298`) to the 1.1.0 plan, after being told the publisher, the token setup, the cost and the app's broad repo access.
- **2026-12-14, owner:** asked for the early-exit trick to be fixed now, in 1.1.0 (ruling R39). A check that runs tests now fails when a test ends the run before it finishes. See "Limits we disclose".
- **2026-12-14, owner:** finished the early-exit fix (ruling R40). A line added to a test file that can stop or bend the test run makes the change careful, and the test checks make sure every test ran. See "Limits we disclose".
- **2026-12-14, owner:** closed the word list (ruling R41): a test file that registers a plugin or hook, or puts a marker on every test, is careful too, and a forced-colour setting no longer hides pytest's count of the tests.
