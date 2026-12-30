# Changelog

## 1.1.1 - 2026-12-30

The project's needs choose the technology. The decision is in `docs/adr/ADR-0019-needs-choose-the-technology.md`.

- The rule "stop and build the missing profile first" is gone. Whether the playbook has a profile for a technology never counts for or against it.
- When no profile fits, the project sets up its own checks in its first slice. They answer the same questions, and the owner approves them the same way. Step 5 in `playbook/02-process.md` says how.
- The web-app profile still builds its screens with Vite. Its summary says so in the first line.
- Fixed in this repo's own tests: a sample project's check could start while the web server of the test before it was still closing.

To upgrade a project made with 1.1.0: copy `.agents/skills/` and `scripts/playbook_check.py` from a new 1.1.1 project, and write `1.1.1` in `.playbook-version`. Nothing else has to change.

## 1.1.0 - 2026-12-14

Change lanes and three reviewers. Small, safe changes now go from request to merged in minutes, while risky changes keep the full process. The decision is in `docs/adr/ADR-0016-change-lanes.md`.

### Change lanes

- A new `lane` command in the project checker (`scripts/playbook_check.py`) sorts every change into Quick, Normal or Careful and says why in one plain sentence. The careful list always wins, the AI can only move a change up, and the owner can move a normal change down to quick.
- Quick: up to 50 changed lines, not counting tests. Quick changes in one area add up; above 150 lines since that area's last review, the next change there is Normal. The checker looks back 500 merges; an area with no review in that window counts as needing one.
- Every project's map (`.playbook/map.toml`) gains a careful list, filled in at project start and confirmed by the owner.
- The lane is always decided by the checker and map from the base commit, so a change cannot edit the rules that judge it. A base with no careful list counts as Careful.
- The guard rails include the settings files a check reads before, or instead of, the project's own, in any folder: `ruff.toml`, `.ruff.toml`, `pyrightconfig.json`, `pytest.ini`, `conftest.py`, `.coveragerc`, `setup.cfg`, `tox.ini`, and the ESLint, Vitest, Playwright, TypeScript, Stylelint and Lighthouse settings files. Files that say where packages come from (`uv.toml`, `.npmrc`, `.yarnrc*`, `pip.conf`, `.gitmodules`) count as a new package.
- The guard rails also include the other settings and ignore files the kit's checks read, in any folder: `pytest.toml`, `.pytest.toml`, `.pytest.ini`, `.importlinter`, `.coveragerc.toml`, `.lighthouserc*`, `stryker.conf.*`, `stryker.config.*`, `.stryker.*`, `.prettierrc*`, `prettier.config.*`, `.prettierignore`, `.stylelintignore`, `.editorconfig`, `package.yaml`, `vite.config.*`, `.gitleaks.toml`, `.gitleaksignore`, `.semgrepignore`, `.ignore`, any `.config/` folder, and `.gitignore` in any folder. A new copy of most of these could switch a check off. A new `.editorconfig`, `package.yaml` or `vite.config.*` changes what a check measures instead. Either way, a change that adds or edits one is careful.
- Lines added to tests do not count toward the lane. Lines deleted from a test file do, and so does every line of a test file that is deleted. A file moved into a test folder from outside one counts every line the file had before the move, as deleting it would. A file moved out of a test folder counts only the lines changed in the move.
- `scripts/check --base REF` prints the lane, runs only the checks for the part that changed, and checks every commit's message in the pull request.
- `scripts/merge` asks for a review record only on normal and careful changes, reads the lane labels (`lane:normal`, `lane:careful`, `lane:quick`, `emergency`), writes a `Lane:` line into the merge commit, and can merge several quick pull requests at once. An emergency lets a normal or careful change merge before its review record exists and opens an issue for the review, due within a day. It never turns a check off.
- `scripts/merge` works the lane out with the checker, `scripts/py` and the map from the base branch's latest commit, so quick changes merged together in one batch add up. It stops if its own copy differs from the base branch's, so it runs from an up-to-date `main`, never from a pull request's branch. When GitHub has not yet worked out whether a pull request can merge (an empty `mergeable` answer, right after another one lands), it asks again up to five more times, three seconds apart.
- The rules are in every project's `AGENTS.md`, `playbook/02-process.md` and the `start-a-project` and `merge` skills, in plain words.

### Reviewers

- Codex reviews every pull request (already connected to GitHub; nothing built).
- Claude reviews normal and careful pull requests through the Claude Code Action (Anthropic, pinned by full commit SHA), using a Claude token the owner saves as the GitHub secret `CLAUDE_CODE_OAUTH_TOKEN`. It has no shell, reads only inside the checkout, and leaves comments only. It skips with a notice when the secret is missing or the pull request comes from a fork, and it never blocks a merge.
- Gemini reviews on request, through the new `review` skill and `/playbook:review` command.
- All three read one shared checklist (`docs/reviews/checklist.md`) and one `docs/review-notes.md` per project, taken from the base commit so a pull request cannot rewrite them. The checklist asks them to flag new or loosened check settings, inline suppressions and skipped or deleted tests.
- A push that only adds or edits review records, such as the owner's "merge" sign-off, does not start a second Claude review when the change was already normal or careful. No review run cancels another, and a failed checkout never fails the review jobs.
- Every project size now gets the review record template.

### Fixed

- A test file could switch a project's tests off by ending the test run early or bending how it ends: `os._exit(0)` or `pytest.exit("…", returncode=0)` in Python, an `atexit` hook that turns a failure into exit code 0, `process.exit(0)` at the top of a Playwright test file, or one that stops Playwright with SIGINT and sets the exit code to 0. Test files do not count toward the lane, so such a change could even be quick. Now (rulings R39 and R40) the lane check makes a change careful when a line it adds to a test file uses `os._exit`, `sys.exit`, `pytest.exit`, `atexit`, `pytest_plugins`, `pluginmanager`, `hookimpl`, `add_marker`, `session.items`, `signal.`, `process.exit`, `process.kill`, `process.on(`, `process.exitCode`, `process.abort` or `process.reallyExit`. Its sentence names the file and the word and says what the word can do: end the test run early, change how it ends, or change how tests run or are reported (a plugin, a hook, or a marker put on every test). The Python tests (RE-2) count the tests first, ask pytest for a results file it writes only when the run finishes, fail unless every counted test is in it and none failed, and judge the coverage pass mark with coverage.py in a step of its own. The Playwright tests (RE-4 and AC-1) read Playwright's JSON results file and fail when a test was stopped or never started. The playbook repo's own `scripts/check` runs its tests the same way. Both ask pytest for its count with `--color=no`, and the checker takes out any colour codes, so `FORCE_COLOR=1` or `PY_COLORS=1` cannot hide it. Each message says what is wrong and how to fix it, for example: "RE-2: the test run stopped before it finished (no test results were written) → find the test that ends the run early (for example one that calls os._exit, sys.exit, pytest.exit or process.exit) and take that call out". Vitest (RE-2) and the mutation checks (RE-3) were tried the same way and cannot be switched off like this, so they are unchanged.
- Checks run on Python 3.11 or later through `scripts/py` (uv fetches one when the computer has none), instead of the Mac's built-in 3.9. It passes `--no-config` to uv, so a `uv.toml` in the current folder cannot change how it runs.
- CI checks the commit-message rule on every commit in a pull request, not just the last one.
- The web-app profile pins `playwright-core` 1.65.2. `@axe-core/playwright` 4.14.1 asks for `playwright-core` `>= 1.0.0`, so npm installed 1.66.0 next to Playwright's own 1.65.2 and the type check failed on two different `Page` types. This also fixes the nightly samples of 1.0.0 once this release is merged.

### Known limits

- The Claude reviewer has had no live GitHub run. Whether the Claude Code Action supports private repos is to be confirmed by the first real run, and parts of its docs still call it beta.
- Its read restriction was tested locally on Claude Code 2.1.346; the Action installs 2.1.345.
- An AI could add the `lane:quick` or `emergency` label without the owner's word. The merge helper prints the lane, the merge commit records it and an emergency opens an issue, so the owner sees it.
- The careful list is only as good as the map filled in at start.
- A pull request runs its own copy of the review workflow, so a change to it can skip its own Claude review. Such a change is careful and needs a review record.
- Editing any old review record counts as a record, code placed under a test path counts as test, and the lane sentence the owner first sees is the AI's; the one `scripts/merge` prints is the one that counts.
- Test files are code that runs with full power. The checker makes a change careful when a test file uses the words above, and checks that every test ran. A test deliberately written to cheat in a disguised way, for example one that writes a fake results file or reaches these calls under other names, can still get through. So can a helper module outside the test folders that a test imports, because the lane check does not look for these words there. Only reviewers would catch these. The same goes for tests written to game the mutation score, such as tests that run code without checking what it does. The review checklist asks reviewers to flag tests that are skipped, deleted, stop the run early or change how it ends.
- The limits of 1.0.0 below still apply.

## 1.0.0 - 2026-12-08

The first release.

### What the playbook gives a new project

- The twelve principles and the fixed places every project has, with a `playbook init` command that makes a new project folder (it refuses a folder that already has files).
- Every project starts with `scripts/check` (all the quality checks in one command), `scripts/setup`, `scripts/doctor`, `scripts/merge`, a CI workflow, pre-commit hooks and a threat-model document.
- A small size and a full size, so a small tool is not buried in paperwork.
- `playbook audit` compares any existing repo with the playbook and writes a plain catch-up plan, enforcement first and security next. It only reads the repo.

### Profiles

- A common base, language profiles and product profiles. Each tool in a profile has its publisher checked and recorded.

### AI tool commands

- Three commands, `start-a-project`, `audit-a-project` and `merge`, written once and used by Claude Code (a plugin), Gemini CLI (an extension with `/playbook:start`, `/playbook:audit` and `/playbook:merge`), Codex and Antigravity (skills inside each project).
- All four tools read one instruction file, `AGENTS.md`; a check fails if a tool's pointer file (`CLAUDE.md`, `.gemini/settings.json` or the Antigravity rule) stops pointing at `AGENTS.md`.

### Checks and CI

- The checks cover secrets, commit messages, the folder map, pinned CI actions, formatting, types, tests and test coverage (at least 80%).
- A CI workflow that builds sample projects from the templates (`samples.yml`).
- The merge helper refuses to merge when there are no checks, checks are pending or the GitHub answer fails. It always makes a merge commit, so every commit keeps the message CI checked.
- A pre-push hook refuses a push to `main`. `scripts/setup` notes in `docs/QUALITY.md` whether GitHub allows branch protection.
- Dependabot's update requests pass the commit message check: their first line is `build(deps): ...`, and in CI a commit GitHub verifies as Dependabot's own needs no `Built-with:` trailer.

### Known limits

- The generated scripts have not been run on macOS's bash 3.2, and the AI tools' own validators have not been run; tests check the file shapes against each tool's documentation instead.
- `samples.yml` has not had its first real CI run; that comes after the merge.
- Antigravity workflows are deprecated by Google but still work.
- Update requests for npm and Python packages are switched off.
- A new project's CI workflow (`ci.yml`) has not yet run on GitHub; its first real run is the first pull request of the first project.
- The pre-push hook catches the usual mistake, not a deliberate way round it: `--no-verify` skips it, and when one push names several branches pre-commit checks only one of them. The first push of a new repo uses `--no-verify` once.
