# What hasn't been proven yet (1.5.0)

These are the gaps I know about. If you find another, please open an issue.

- No test, no protection: an approved feature that breaks in a way no test covers is not noticed. Lines added around an old test can also switch it off unseen; only a reviewer catches that.
- With several projects open in one cloud session, the checks do not switch on by themselves. Run `scripts/setup` in each. With one project open, they have not yet been seen switching on in a real new cloud session.
- Where branch protection is on, GitHub refuses a backup merge: wait until GitHub can run its checks.
- Don't switch branches in a folder while its check runs. The check notices what is different at the end, but not a branch that was opened and closed again in between. GitHub's own check still catches it.
- If `main` moves in the few seconds between a backup's last look and its merge, the result holds a change the backup did not check. The re-check issue it opens covers that.
- After a backup merge, no independent computer has checked `main` until GitHub does. No backup merge has been made for real yet. The other limits of a backup are in ADR-0018.
- The shape checks do not see an import whose name is worked out while the program runs, or a database, file store or network service reached through the standard library or a global (such as `sqlite3`, `urllib`, `fetch` or `open`), and no machine checks that a module never reads another module's database tables. Reviewers look for all three.
- The checker reads tests in Python, TypeScript and JavaScript only, so in another language it can't protect an approved feature yet.
- The approved helper and screen-library lists are only as good as the owner's approvals. The other limits of the new checks are in ADR-0017.
- The Claude reviewer (the Claude Code Action) has not had a live GitHub run. Private-repo support is to be confirmed by the first real run, and its read restriction was tested on Claude Code 2.1.346 while the Action installs 2.1.345.
- An AI could add the `lane:quick` or `emergency` label without the owner's word; the merge helper prints the lane, the merge commit records it, and an emergency opens a review issue.
- The careful list is only as good as the map filled in at project start.
- A pull request runs its own copy of the review workflow, so a change to it can skip its own Claude review. Such a change is careful and needs a review record.
- **On a Mac,** one small Python project was made with 1.3.0, set up and checked by hand on December 30, 2026 (macOS 27, Apple chip, bash 3.2). A push with a broken test and a push to `main` were both refused. A full-size project, a web project, `scripts/merge` and the audit have not been tried on a Mac.
- **Windows** has not been tried at all.
- **`update-playbook`** was run on Linux, with Claude Code 2.1.358. On a Mac, only an earlier form of it was tried, a function with the same commands.
- **In the AI tools,** `start-a-project` was tried on a Mac on December 30, 2026, with 1.3.0: in Claude Code (2.1.358, as a plugin) up to its first questions, and, from the shared folder, in Codex (0.180.0) and Gemini CLI (0.42.0), where the owner reported that it started. Nobody has gone through all seven steps with it yet. The audit skill, the Gemini extension, Antigravity and GitHub Copilot have not been tried. Tests check the file shapes against each tool's documentation.
- `samples.yml` builds twelve sample projects weekly and when a `v` tag is pushed, which publishing a release with a new tag does too. The eight for the sets of 1.5.0 have run on Linux only, not on GitHub yet.
- **Nobody has built a real project with the four new sets yet.** They were proven in sample projects, with a planted mistake for each check.
- **The guide:** most of its entries were looked up on the makers' pages on January 1, 2027, and not tried. Each entry says which. Go and Vue were tried in small projects.
- **The list of what a project uses** is compared by name. The check makes sure there is an answer, not that it is a good one. It can't see a service that is called without a package, such as a payment page reached with `fetch`: the skill asks the owner about those. Nor does it look in hidden folders, other than for GitHub Actions, in settings files such as `.yaml`, at files without an ending and without a `#!` line, other than the best known, inside Git submodules, or at libraries that a program loads by a name it works out while it runs.
- Antigravity workflows are deprecated by Google but still work. Skills are the lasting route.
- Update requests for npm and Python packages (Dependabot) are switched off.
- A new project's CI workflow (`ci.yml`) has never run on GitHub: `samples.yml` builds sample projects with pytest, not through their own workflow. Its first real run is the first pull request of the first project.
- The pre-push hook that refuses a push to `main` catches the usual mistake, not a deliberate way round it: `git push --no-verify` skips it, and when one push names several branches, pre-commit checks only one of them. The same goes for the full check before a push: `git push origin v1 my-branch`, a tag named before a branch, pushes the branch unchecked, so push tags on their own. The first push of a new repo uses `--no-verify` once, as each project's setup guide says.
- Dependabot's commits pass the commit message check only in CI, where GitHub confirms they are Dependabot's own.
