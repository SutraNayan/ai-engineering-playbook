# ADR-0014: The common and Python service profiles

- **Status:** Accepted
- **Date:** 2026-12-08
- **Decided by:** Owner, from the two one-page profile summaries Claude proposed

## Context
ADR-0013 says the owner approves each profile before its first use, from a one-page plain-words summary. Release 1's first two profiles are `profiles/base/common` (every project gets it) and `profiles/language/python-service`. Each tool in them had its publisher checked on 2026-12-08 (publisher, source repo, age, usage), and the records are in each `profile.toml`. Two tools were new to the owner: import-linter and mutmut. The other Python tools (ruff, pyright, pytest, pytest-cov, pip-audit, semgrep), gitleaks and pre-commit were already used in Maya. The summaries are `profiles/base/common/README.md` and `profiles/language/python-service/README.md`.

## Options considered
1. **Approve both summaries as written.** Good: the profiles can be used at once. Bad: small projects would get the four layers, which the spec keeps for full projects.
2. **Approve them with one change: small projects get one package with one rules module.** Good: follows the spec (section 6.7: "Small tools keep their rules in their own module with no framework imports"). Bad: the Python profile carries two file sets, one for each size.

## Decision table
| | import-linter (CQ-6) | mutmut (RE-3) | Without them |
|---|---|---|---|
| Solves which requirements | CQ-6: the core imports nothing from outer layers | RE-3: mutation testing proves the tests catch bugs | Both questions stay open, recorded as gaps |
| Pros | One small rule in `pyproject.toml`; fails with the exact import that broke it | Shows whether the tests would notice a changed rule, not just whether code ran | Nothing to install |
| Cons | One more development package | Slow, so it runs only nightly and before releases; it has no pass mark of its own, so the check reads its counts | Layer rules and test strength are checked only by review |
| Cost per month | $0 | $0, plus nightly CI minutes | $0 |
| Setup and learning effort | Low | Low; it stops with an error when there is nothing to change, so the check skips until the core has a function | None |
| How hard to swap out later | Easy: one command and one settings table | Easy: one command and one settings table | Not applicable |
| Who publishes it, how mature | David Seddon, since 2019; about 41 million downloads a month | Anders Hovmöller, since 2016; about 9.8 million downloads a month | Not applicable |
| Risks | Low | Survivors may need tests written in a new way | Broken layers or weak tests go unnoticed |
| **Recommended** | Yes | Yes | No |
| **Owner picked, and why** (the owner's words) | Approved | Approved, pass mark 60% | Not picked |

## Decision
Both profiles are approved, with one change: small projects get one package with one rules module, the four layers are for full projects.

1. **import-linter and mutmut** are approved as new tools.
2. **The RE-3 mutation pass mark is 60%** of changes caught. It is reviewed after the first new project shows real scores.
3. **semgrep is pinned at 1.188.0, and its `p/python` rules are fetched live from semgrep.dev** on each run. This is accepted: a surprise finding is rare and points at real unsafe code, and freezing the rules would cost upkeep.
4. **Dependabot update requests for Python packages stay off in Release 1.** pip-audit fails the check when an installed package has a known security hole. To revisit in Release 2, as one grouped monthly request.
5. **Small projects get one package with one rules module (`rules.py`) plus tests.** The four layers (core, actions, adapters, api) are for full projects.
6. **base/common is approved as written:** gitleaks, and pre-commit pinned at 4.7.0, a pin updated by hand.

## Why
The owner approved the summaries on 2026-12-08 with the one change above, which follows the spec's rule for small tools. Each tool's publisher was checked and recorded before the owner saw the summaries. The 60% pass mark has no record of real scores behind it yet, so it is reviewed once the first new project shows some. Python package updates stay manual for now because pip-audit already fails the check on known holes, and one more source of pull requests is not needed in Release 1.

## Consequences
- `playbook init --language python-service` gives a small project `server/<package>/rules.py` and a first test, and a full project the four layers, the import-linter rule and mutmut on the core.
- Profiles can now carry `[[files]]` sets and `[[folder]]` tables with `min_size` and `max_size`, so a profile's files and map entries can differ by project size.
- The semgrep and pre-commit pins are changed by hand. Nothing proposes updates for them.
- The semgrep check needs semgrep.dev to be reachable.

## Revisit if
- The first new project shows mutation scores far from 60%.
- A semgrep rule change breaks the check without a real problem in the code.
- Release 2 starts: Dependabot for Python packages, as one grouped monthly request.

## Updates
None yet.
