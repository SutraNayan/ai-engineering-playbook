# The questions

These are the quality questions every project must answer. Each one says when it applies, how it is answered, and what evidence a person can look at to check it. "Not applicable" needs a written reason. A question with no tool in a stack is written down as a gap, with what covers it instead.

Small tools (size S) answer only the questions marked **S** next to their ID: the small set. Full projects answer every question that applies.

How to read "how it's answered":

- **profile**: a language or product profile supplies the check, or the project's own check when no profile fits (step 5).
- **kit**: the project kit the playbook installs supplies it.
- **review**: a reviewer confirms it and writes it in the review record.
- **document**: a written document in a fixed place answers it; the path is shown.

The table below is generated from `playbook/questions.toml`. Do not edit it by hand; run `uv run playbook generate`.

<!-- generated:questions -->
### code-quality

| ID | Question | Applies when | How it's answered | Evidence |
|---|---|---|---|---|
| CQ-1 **S** | Style and formatting are checked | always | profile | The check command fails on a badly formatted file, and the formatter's setting is in the project's config. |
| CQ-2 | Names follow the language's standard | always | profile | A naming rule is switched on in the linter config, and the check command fails on a name that breaks it. |
| CQ-3 **S** | Types are checked | always | profile | The check command runs a type checker and fails when a type is wrong. |
| CQ-4 | Functions stay small and simple (complexity limit) | always | profile | The linter config sets a complexity limit, and the check command fails on a function over it. |
| CQ-5 | Files sit where the map says | always | kit | The structure check in the check command fails when a file sits outside the places the map lists. |
| CQ-6 | The core imports nothing from outer layers | always | profile | A boundary check in the check command fails when core code imports from an outer layer. |
| CQ-7 | Commit messages follow Conventional Commits with a `Built-with` trailer | always | kit | The commit-msg hook rejects a message without the right form, and `git log` shows the trailer on each commit, except Dependabot's own commits, which GitHub verifies. |
| CQ-8 | Feature modules meet only through their front doors | always | profile | The boundary check fails when a module imports a file inside another feature module. |
| CQ-9 | Outside libraries are imported only in their adapter | always | profile | The boundary check fails on a planted outside import in the core or a feature module, including a package nobody listed. |

### reliability

| ID | Question | Applies when | How it's answered | Evidence |
|---|---|---|---|---|
| RE-1 | Tests are written first, from requirement IDs | always | review | Each review record shows tests that cite requirement IDs and were committed before the code they test. |
| RE-2 **S** | Tests run, with a coverage floor | always | profile | The check command runs the tests and fails when coverage drops below the floor in the config. |
| RE-3 | Mutation testing proves the tests catch bugs | always | profile | The latest mutation run in the check results shows its score against the pass mark. |
| RE-4 | End-to-end tests click through the approved journeys | screens | profile | The end-to-end run in the check results lists each approved journey as passed. |
| RE-5 | Failure cases are tested | always | review | The review record for each slice names the failure cases tested and where those tests are. |
| RE-6 | Each adapter has a stand-in and swap tests run against both | always | profile | The check command fails when an adapter has no stand-in or no swap tests, and the live swap tests are a separate group run weekly or by hand. |
| RE-7 **S** | Every approved feature is listed with the tests that protect it, and those tests exist | always | kit | `docs/what-works.md` lists each approved feature, and the check command fails when a test it names is missing or empty. A feature may say `none yet`: every run then names it as not protected. |

### security

| ID | Question | Applies when | How it's answered | Evidence |
|---|---|---|---|---|
| SE-1 **S** | Secret scanning | always | kit | The secret scan runs in the check command and in CI, and fails on a planted fake secret. |
| SE-2 | Code security patterns | always | profile | The check command runs a security scanner and fails on a known unsafe pattern. |
| SE-3 | Dependency audit and automatic update requests | always | profile | The check results show a dependency audit, and the update-request settings are in the repo. |
| SE-4 | Every dependency is vetted before it's added | always | review | The review record for each new dependency says who made it, why it was chosen and what it was checked for. |
| SE-5 | Threat model | always | document `docs/security/threat-model.md` | `docs/security/threat-model.md` names what is sensitive and what protects it. |
| SE-6 | CI steps pinned to exact versions | always | kit | Every step in the CI files names an exact version or commit, and a check fails on one that does not. |
| SE-7 **S** | Settings and keys are read in one place | always | profile | The check fails on a planted environment read outside the settings module. |

### performance

| ID | Question | Applies when | How it's answered | Evidence |
|---|---|---|---|---|
| PE-1 | Performance budgets measured | always | profile | The check results show each budget set for the product type and the latest measured number. |

### accessibility

| ID | Question | Applies when | How it's answered | Evidence |
|---|---|---|---|---|
| AC-1 | Accessibility checks and keyboard use | screens | profile | The check results show the automated accessibility run and a keyboard-only pass over each journey. |

### ai-behaviour

| ID | Question | Applies when | How it's answered | Evidence |
|---|---|---|---|---|
| AI-1 | Standing test sets block releases | ai-agent | profile | The release check lists each standing test set with its pass mark and fails the release below it. |

### operations

| ID | Question | Applies when | How it's answered | Evidence |
|---|---|---|---|---|
| OP-1 | Deploy and rollback steps; rollback version recorded each release | runs-live | document `docs/operations.md` | `docs/operations.md` has written deploy and rollback steps and the rollback version for the latest release. |
| OP-2 | Logs | runs-live | document `docs/operations.md` | `docs/operations.md` says where the logs are, what is logged and how to read them. |
| OP-3 | Alerts | runs-live | document `docs/operations.md` | `docs/operations.md` lists each alert, what triggers it and who is told. |
| OP-4 | Backups restored at least once | runs-live | document `docs/operations.md` | `docs/operations.md` records the date of the last test restore and whether it worked. |
| OP-5 | How long data is kept | runs-live | document `docs/operations.md` | `docs/operations.md` states how long each kind of data is kept and how it is removed. |

### outside-rules

| ID | Question | Applies when | How it's answered | Evidence |
|---|---|---|---|---|
| OR-1 | Laws, data licences and platform terms, and what the project does about each | always | document `docs/02-requirements.md` | `docs/02-requirements.md` lists each law, licence and platform term with what the project does about it. |

### cost

| ID | Question | Applies when | How it's answered | Evidence |
|---|---|---|---|---|
| CO-1 | Running cost measured and recorded | runs-live | document `docs/operations.md` | `docs/operations.md` records the running cost, how it was measured and the date. |

### enforcement

| ID | Question | Applies when | How it's answered | Evidence |
|---|---|---|---|---|
| EN-1 **S** | Checks run before every commit and every push of a branch | always | kit | The pre-commit hook blocks a commit while a quick check fails, and the pre-push hook blocks the push of a branch while any check fails, except the slow ones that run weekly. Pushing a tag runs no check. |
| EN-2 **S** | Checks run in CI | always | kit | The CI workflow runs the check command on every pull request, and its latest run is visible on the repo. |
| EN-3 | AI agents never push to `main` | always | kit | A pre-push hook refuses a push to `main`, `AGENTS.md` forbids it, and `main` takes changes only through the merge helper; where GitHub allows branch protection, it blocks pushes too. |
| EN-4 | Merges only through the helper that refuses failing checks | always | kit | The merge helper script refuses to merge while checks are failing, pending or missing. |
| EN-5 | An alarm when `main` breaks | always | kit | A CI workflow runs on `main` and raises an alert when it fails. |
| EN-6 | Branch protection when the plan allows it | always | kit | The repo's branch protection settings require the checks, or the project records that the plan does not allow it. |
| EN-7 **S** | AI tool adapters point to `AGENTS.md` | always | kit | Each AI tool's rules file is a short pointer to `AGENTS.md`, and the adapter check fails if one holds rules of its own. |
| EN-8 **S** | Every language, framework and library has its checks decided, in plain words | always | kit | `docs/libraries.md` says what each one does, what checks it and why. The check command fails when the project uses something the list does not name. "No good tool" is an answer, with what is done instead: every run then names it. |

### explainability

| ID | Question | Applies when | How it's answered | Evidence |
|---|---|---|---|---|
| EX-1 **S** | The setup guide works from an empty machine, proven in CI | always | kit | A CI job follows `docs/setup/README.md` on a clean machine, and its latest run is green. |
| EX-2 | A "where things live" map | always | document `docs/03-architecture.md` | `docs/03-architecture.md` has a table saying where each kind of thing lives. |
| EX-3 | Decision records | always | document `docs/adr/README.md` | `docs/adr/README.md` lists every decision record with its status. |
| EX-4 | A top-to-bottom explainer | always | document `docs/learn/README.md` | `docs/learn/README.md` explains the whole system in plain words, from top to bottom. |
| EX-5 | The overall shape was chosen with a decision table, and its split triggers are written down | always | document `docs/03-architecture.md` | `docs/03-architecture.md` has an "Overall shape" section that links its decision record and lists the split triggers. |
<!-- /generated:questions -->
