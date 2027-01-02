# Changelog

## 1.5.0 - 2027-01-02

Checks for anything you build with, and nothing gets forgotten. The decision is in `docs/adr/ADR-0020-every-library-gets-an-answer.md`.

- **Every project has a list** (`docs/libraries.md`): what it uses, what checks each thing, and why. `scripts/check` stops when a language, framework or library is used and isn't on it (EN-8). A kind of file it doesn't know counts too, and so does code loaded from a web address. "No good tool" is an answer too, and the check names those each time.
- **A guide of 36 technologies** ([guide](guide/README.md)): what to check, with which tool, who makes it and why. `playbook suggest` reads a project and prints the part it needs.
- **A new skill, `set-up-checks`,** explains all this in plain words, looks up what the guide doesn't know, sets up what you approve, and proves each check with a planted mistake. Starting a project, looking one over and a stopped check all lead to it.
- **Four new ready-made sets:** Next.js, Astro, plain HTML, CSS and JavaScript, and a TypeScript back end with Postgres. Each check was tested by planting a mistake, and so was each one in the Python and Vite sets.
- **Safer TypeScript web apps:** semgrep's rules for TypeScript missed most of the security holes tried on them, such as a visitor's text inside a database question. That set and the new ones now use semgrep's default rules and seven of the playbook's own. They find every one of the 41 unsafe lines in `tests/fixtures/safety`, and stop none of the safe ones. Python now uses the default rules too.
- When semgrep can't download its rules, it fails without a word. `scripts/check` now says what happened.
- `update-playbook` also installs the new skill. It finds Claude Code when your PATH names a folder from where you are.

To get it: run `update-playbook`.

To upgrade a project made with 1.4.0, ask your AI tool to do this on a branch. It is a careful change:

1. From a new 1.5.0 project, copy `.agents/skills/`, `scripts/playbook_check.py`, `scripts/check` and `docs/libraries.md`. Take out the lines at the end of `docs/libraries.md` that aren't about your project.
2. Copy the section "Before you use something new" from its `AGENTS.md`, and the row EN-8 from its `docs/QUALITY.md`.
3. A full TypeScript web project also gets `web/.semgrep/safety.yml` and its line in `guard_rails` in `.playbook/map.toml`. A full TypeScript or Python project gets the new SE-2 line in `.playbook/checks.tsv`, and its SE-2 row in `docs/QUALITY.md`. The new rules may find something: that is what they are for.
4. Write `1.5.0` in `.playbook-version`. Then use the `set-up-checks` skill: the check lists what still needs an answer.

## 1.4.0 - 2026-12-30

One short command, `update-playbook`, sets up your AI tools and updates them.

- `scripts/update-playbook` installs the playbook in Claude Code and in the skills folder that Codex, Gemini CLI, Antigravity and GitHub Copilot share. It then puts itself in `~/.local/bin`, so later you only type `update-playbook`.
- `update-playbook --remove` takes it all away again.
- It leaves a skill, command or link of your own with the same name alone, changes nothing when the download fails, and says so when Claude Code's plugin is locked to one version or comes from somewhere else.
- The README is written for someone new: which checks a project needs and why, with a diagram, then install, use, update and remove. It names no version, so it can't go out of date. The commands for a terminal without an AI tool are in `docs/setup/ai-tools.md` now.
- An old audit example, made with 1.1.0, is gone.

If you installed the playbook in your AI tools before: follow [Install](README.md#install) once. It takes over what is there.

To upgrade a project made with 1.3.1: copy `.agents/skills/` and `scripts/playbook_check.py` from a new 1.4.0 project, and write `1.4.0` in `.playbook-version`. Only the version number changed in them, so there is no hurry.

## 1.3.1 - 2026-12-30

Easier first steps. The rules and the checks are the same as in 1.3.0.

- The "Next steps" that `playbook init` prints are eight short lines now. The details moved to the matching steps in `docs/setup/README.md`.
- They used to say that the first check should pass. It fails on purpose until the owner has confirmed what is risky, and the steps now put that first.
- The README has a one-line install for Claude Code (2.1.292 or later). It no longer locks the plugin to one version.
- One install covers Codex, Gemini CLI, Antigravity and GitHub Copilot, which share a skills folder. `docs/setup/ai-tools.md` has it, and says how to update each tool.
- The setup guide helps people who have never used Git on their computer.
- `docs/known-limits.md` says what has been tried on a Mac and in Claude Code, and what has not.
- EN-1 now says "every push of a branch": pushing a tag runs no check.

To upgrade a project made with 1.3.0: copy `.agents/skills/` and `scripts/playbook_check.py` from a new 1.3.1 project, and write `1.3.1` in `.playbook-version`. In `docs/QUALITY.md`, add "of a branch" to the end of EN-1's question, and leave your own notes as they are. If the project is not set up yet, also copy the "Next steps" part of `docs/setup/README.md`. Nothing else has to change.

## 1.3.0 - 2026-12-30

Swappable parts, local checks first, and protect what works. A full project chooses its overall shape on purpose and keeps every outside library, database and service behind its own adapter. Problems are caught on your computer before they reach GitHub. AI agents are told what is approved and must keep working. The decisions are in `docs/adr/ADR-0017-architecture-shape-and-swappable-parts.md` and `docs/adr/ADR-0018-local-first-and-protect-what-works.md`. There is no 1.2.0 here: its changes are part of this release.

### Overall shape

- Step 3 gains "Overall shape": the owner picks one program, one program of clean modules (the default), separate services or something else from a decision table, and writes down the split triggers that would change it. Step 1 asks who might use it later; if others might, step 3 says whether the core records whose data each thing is.
- Principle 4 changes: it now ends "and every outside library sits behind its own adapter".
- The technology decision table's row "How hard to swap out later" is now "Exit plan: how we'd swap it, and roughly what it costs", and the decision record template gains an "Exit plan" section.

### Swappable parts, checked by machine

- Five new questions: CQ-8 (feature modules meet only through their front doors), CQ-9 (outside libraries are imported only in their adapter), RE-6 (every adapter has a stand-in and swap tests), SE-7 (settings and keys are read in one place) and EX-5 (the shape decision is written down). Small tools get only SE-7.
- Python: import-linter answers CQ-8 and CQ-9 with two contract types in `server/boundaries.py`, and semgrep answers SE-7. CQ-6 now runs `lint-imports --contract core-inward`.
- `playbook init` refuses a project name whose package would be `boundaries`, since that package would hide `server/boundaries.py` and the CQ-8 and CQ-9 checks could not load.
- TypeScript web: dependency-cruiser answers CQ-8 and CQ-9 (`web/depcruise-front-doors.json`, `web/depcruise-outside-packages.json`), and semgrep answers SE-7. The web layout gains `src/adapters/`.
- A new `swap-tests` command in the project checker fails when an adapter has no stand-in or no swap tests, or sits loose in the adapters folder, and when the folder the adapters folder should be in does not exist (a wrong path). The settings adapter is exempt, and so are folders whose names start with `_` and folders left holding only `__pycache__` or hidden entries.
- Python test files may share a name in different test folders, such as `tests/test_geocoder.py` and `tests/swap/test_geocoder.py`: pytest runs with `--import-mode=importlib`. Test files can then no longer import each other; shared fixtures go in `conftest.py`.
- New projects start with ports and a settings adapter (small tools: a settings module). The adapters folder's README walks through a worked adapter example with its stand-in and swap tests; it is README text, not code in the project.
- CQ-9 fails by default: an outside library anywhere it is not allowed fails, including one nobody listed. The list of approved helpers starts empty, and each entry needs the owner's approval.
- The review checklist asks reviewers about shape, front doors, database tables, outside libraries, swap tests, data shapes, settings and exit plans.
- Sample projects prove each new check passes a clean project and fails a planted violation.
- The settings files of the new checks are guard rails in every project, so a change to one is careful.

### Checks on your computer first

- The full check runs before every push (`scripts/push-check`, run by the pre-push hook). If a check fails, or something is not committed, the push stops and says what to do.
- A commit that already passed `scripts/check --base origin/main` is not checked again, unless `main` has moved. A push to `main` is still refused, and pushing a tag runs no check.
- `scripts/check` and `scripts/doctor` say so when the automatic checks are off in this copy of the project, and how to switch them on (`scripts/setup`).
- A Claude Code cloud session with one project open switches the checks on by itself (`scripts/cloud-start`, run from `.claude/settings.json`), and says in one line whether it worked. It changes nothing on GitHub. In any other cloud session, run `scripts/setup` first.
- When `gitleaks` is missing, `scripts/check`, `scripts/doctor` and the start of a cloud session point to "Install gitleaks" in `docs/setup/README.md`, which has the steps for a Mac and for Linux. Without it every push is stopped.
- The push also stops when something in the folder changed while the check ran.
- `scripts/setup --no-protection` sets up everything but branch protection.
- In `scripts/merge` and the lane sentence, a hidden or control character in a name shows as a space, so a name cannot change what your screen shows.
- The `review` skill can review a branch before it has a pull request (in Gemini CLI: `/playbook:review` with no number). Normal and careful changes need this local review; quick ones do not. The reviewer is another company's AI when one is installed. The review record has a line for it.
- `AGENTS.md` says to look whether the checks are on before the first commit, and to open a pull request only when the work is ready. `playbook/02-process.md` lists the seven steps from commit to merge.

### Fewer GitHub minutes

- This repo's own CI now checks each pull request update once instead of twice. New projects were already set up this way.
- In new projects the slow checks run once a week (Mondays, 03:17 UTC), not every night. They still run when a release tag is pushed, and by hand with `scripts/check --all`.
- The weekly run also covers the dependency audit. When nobody is changing the project, a newly found security hole in a package may take up to a week to show, instead of a day.

### A backup merge, for when GitHub has no minutes

- Say "backup merge", and the AI tool runs `scripts/merge --backup <number>`. A plain "merge" never does this.
- It works only if GitHub never started the checks, because of payments or the spending limit. A check that really failed is refused, even if someone ran it again since. So is a pull request from another repo.
- The full check then runs on your computer, in a fresh copy with the change merged into the latest `main`. The lane and the review record count as usual.
- Afterwards it opens an issue, "Re-check main on GitHub", that names the checks GitHub never ran. `scripts/merge` reminds you each time it runs until that issue is closed.

### Protect what works

- Every project, small or full, has `docs/what-works.md`: one line for each feature the owner has approved, the tests that protect it and the date.
- `scripts/check` fails if a test the list names is missing or has no tests in it (new question RE-7). A feature with no tests yet can say `none yet`: that passes, but every run names it.
- `AGENTS.md` has two new short sections, "Read first" and "Protect what works". They tell every AI agent what is approved, to ask before changing how it behaves, and not to fix other things along the way.
- The lane sentence names each test that already existed and was changed, deleted, renamed, swapped for a link or switched off (for example with `pytest.mark.skip` or `test.skip(`). New tests, and other lines added to old ones, are not named. The lane stays the same.
- If the list names that test, the change is careful, and `lane:quick` cannot lower it. Changing or removing a line of the list is careful too; adding one is not.
- The list is read from `main`, and from the point on `main` where the branch started, so a change cannot take a test off the list to get around this. If either list cannot be read, the change is careful.
- The review checklist asks whether an approved feature behaves differently now.

### Upgrading

Nothing changes in an existing project by itself, and `playbook audit` does not show what is new inside the files a project already has. So compare a fresh 1.1.1 project with a fresh 1.3.0 one, and copy over what differs. A project made with 1.1.0 can follow these steps too: use `v1.1.0` in place of `v1.1.1`. Do steps 2 to 4 in one change; it is careful, because it touches the guard rails.

1. **Make the two fresh projects,** in an empty folder outside the project. Give both the project's own name, owner, size and languages, `--product` for each product kind it has (such as `--product web-app`), and `--screens`, `--ai-agent` or `--runs-live` if it was made with them. For example:

   ```
   git clone --branch v1.1.1 https://github.com/SutraNayan/ai-engineering-playbook.git playbook-1.1.1
   git clone --branch v1.3.0 https://github.com/SutraNayan/ai-engineering-playbook.git playbook-1.3.0
   uv run --no-dev --project playbook-1.1.1 playbook init old --name "My project" --owner "Your Name" --size full --language python-service
   uv run --no-dev --project playbook-1.3.0 playbook init new --name "My project" --owner "Your Name" --size full --language python-service
   ```

2. **Copy the two folders nobody fills in:** `cp -R new/scripts new/.agents path/to/project/`. If the project changed one of those files itself, put its own change back.
3. **Copy every other line that differs.** `diff -ruN -x scripts -x .agents old new` shows them: a line starting with `-` goes, a line starting with `+` comes. Make the same change in the project's own file, and keep the lines the project wrote itself.
   - Copy every new file and folder too: `diff` shows them in full, with only `+` lines. A full project gets the most, such as `docs/03-architecture.md`'s new sections, `server/boundaries.py`, the `.semgrep` settings, `core/ports`, the settings adapter and the `tests/swap` folder.
   - `docs/what-works.md` is new, and `scripts/check` fails without it. First write tests for what already works, then list each feature the owner has approved with its tests. Where there are no tests yet, write `none yet`.
   - The "Status" line in `AGENTS.md`: keep the project's own.
4. **Run `scripts/check`.** It must end with "All checks passed".
5. **Run `scripts/setup` in every copy and worktree of the project,** so the new check runs before a push there.

**What a full project has to do for the shape rules.** Step 3 above brings the new checks in. They will fail until these are true:

- **The shape and the review checklist (full projects).** Write the "Overall shape" section in `docs/03-architecture.md`: the decision table, the split triggers and a link to its decision record (EX-5). Add "Who might use it later" to `docs/01-mental-model.md`. In `docs/adr/template.md`, rename the decision table's row "How hard to swap out later" to "Exit plan: how we'd swap it, and roughly what it costs" and add an "## Exit plan" section; `docs/05-technology-map.md` names that row too.
- **New guard rails.** The checker now always treats these five files as guard rails, so a change to one is careful even though an older `.playbook/map.toml` does not list them: `server/boundaries.py`, `server/.semgrep/settings.yml`, `web/depcruise-front-doors.json`, `web/depcruise-outside-packages.json` and `web/.semgrep/settings.yml`. The lane check uses the checker on the base branch, so this starts once the new checker has been merged.
- **Python live swap tests.** Also copy two lines from `[tool.pytest.ini_options]` in the new `server/pyproject.toml`: `addopts = "--import-mode=importlib -m 'not contract_live'"` and the `markers` line for `contract_live`. Without `addopts`, the tests against the real services, which may cost money, run on every check, and a swap test with the same file name as another test stops the run. If a test file imports another test file, move what it shares into `conftest.py` first.
- **Web, the new folder.** `web/src/adapters/` needs its own `[[folder]]` entry in `.playbook/map.toml` (copy it from the scratch project's map), or the structure check fails. A full project also needs a row for it in the "Where things live" table in `docs/03-architecture.md`.
- **Python, CQ-6.** If `.playbook/checks.tsv` is refreshed, CQ-6 runs `lint-imports --contract core-inward`. An older `server/pyproject.toml` has no contract with that id, so add the line `id = "core-inward"` to its existing "core imports nothing from actions, adapters or api" contract.
- **Web, CQ-6 is stricter.** The new `web/.dependency-cruiser.json` also forbids the core from importing `adapters/`, and counts type-only imports. If the core imports a type from `api/`, CQ-6 starts failing: define that shape in `core/` and have `api/` translate to it.
- **Web, CQ-9 and virtual modules.** CQ-9 fails on a bare import it cannot resolve. A build plugin's virtual module (`virtual:…`, `~icons/…`) imported by screen code therefore fails. Either move the import into an adapter in `src/adapters/`, or have the owner approve an exception: widen the third rule's `pathNot` in `web/depcruise-outside-packages.json`, for example from `^[./]` to `^([./]|virtual:|~icons/)`, and record it in a decision record. It is a careful change.
- **Outside libraries already in the code.** Each one outside the allowed places fails CQ-9: move it behind an adapter, or have the owner approve it as a core helper or screen library.
- **Imports past a front door** fail CQ-8: import from the module's `__init__.py` or `index.ts` instead.
- **Adapters** need their own folder, whose name does not start with `_` (the check skips those), a stand-in and swap tests (RE-6).
- **Environment reads** move into the settings adapter, or a small tool's settings module (SE-7).

### Known limits

- No test, no protection: an approved feature that breaks in a way no test covers is not noticed.
- A line added around or below an old test can still switch it off unseen (a second test with the same name, `"""` around the file, an early `return`). The reviewer checks for this.
- With several projects open in one cloud session, the checks do not switch on by themselves.
- With one project open, the checks have not yet been seen switching on by themselves in a real new cloud session. Running the same script by hand worked.
- After a backup merge, no independent computer has checked `main` until GitHub does.
- Where branch protection is on, GitHub refuses a backup merge. Wait until GitHub can run its checks, and never switch protection off.
- A backup of a Dependabot pull request is refused, because only GitHub can vouch for its commits.
- The backup looks for GitHub's own message about payments. If GitHub changes the wording, the backup refuses.
- In a backup, the pull request's code runs on your computer with your own access.
- No backup merge has been made for real yet, and the scripts have not been run on a Mac.
- An import whose name is worked out while the program runs (`importlib.import_module`, `await import(name)`) is not seen.
- A database, file store or network service reached through the standard library or a global (`sqlite3`, `urllib`, `socket`, `fetch`, `localStorage`, `open`) is not seen: the core may import the standard library, and globals need no import. Reviewers check that each sits in an adapter.
- "A module never reads another module's database tables" is checked by reviewers only.
- The approved helper and screen-library lists are only as good as the owner's approvals, and a library is not tied to one particular adapter; reviewers check that.
- The settings check misses a read that renames on the way, such as `const { env: e } = process`.
- The web outside-package check leaves out `.d.ts` files.
- The web live swap tests run by a convention (`vitest --mode contract-live` with `describe.runIf`), not registered in any settings file.
- dependency-cruiser's exit code is its number of errors, so exactly 256 errors (or a multiple) would read as success.
- The limits of 1.1.0 and 1.0.0 below still apply.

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
