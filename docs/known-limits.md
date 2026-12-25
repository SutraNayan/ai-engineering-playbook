# What hasn't been proven yet (1.1.0)

These are the gaps I know about. If you find another, please open an issue.

- The Claude reviewer (the Claude Code Action) has not had a live GitHub run. Private-repo support is to be confirmed by the first real run, and its read restriction was tested on Claude Code 2.1.346 while the Action installs 2.1.345.
- An AI could add the `lane:quick` or `emergency` label without the owner's word; the merge helper prints the lane, the merge commit records it, and an emergency opens a review issue.
- The careful list is only as good as the map filled in at project start.
- A pull request runs its own copy of the review workflow, so a change to it can skip its own Claude review. Such a change is careful and needs a review record.
- The generated scripts have never been run on macOS's bash 3.2, and the AI tools' own validators (`claude plugin validate`, `agy plugin validate`) have not been run. Tests check the file shapes against each tool's documentation instead.
- `samples.yml` builds three sample projects. On December 25, 2026 all three built and passed their own checks on Linux, run by hand. The nightly run on GitHub is new in this public repo.
- Antigravity workflows are deprecated by Google but still work. Skills are the lasting route.
- Update requests for npm and Python packages (Dependabot) are switched off.
- A new project's CI workflow (`ci.yml`) has never run on GitHub: `samples.yml` builds sample projects with pytest, not through their own workflow. Its first real run is the first pull request of the first project.
- The pre-push hook that refuses a push to `main` catches the usual mistake, not a deliberate way round it: `git push --no-verify` skips it, and when one push names several branches, pre-commit checks only one of them. The first push of a new repo uses `--no-verify` once, as each project's setup guide says.
- Dependabot's commits pass the commit message check only in CI, where GitHub confirms they are Dependabot's own.
