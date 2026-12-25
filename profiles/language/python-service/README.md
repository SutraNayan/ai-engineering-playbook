# Python service profile: how a Python service is checked

For a service (a program that runs on a server) written in Python. A new project gets a `server/` folder with its settings, a package and a first test. A small project's package holds one rules module, `rules.py`, with no framework imports, and runs only CQ-1, CQ-3 and RE-2. A full project's package has four layers (core, actions, adapters, api) and runs every row below. Every check runs in `server/` with `uv`, the tool that installs Python and the packages.

| Question | The tool, in plain words | Who publishes it | Threshold | Gaps |
|---|---|---|---|---|
| CQ-1 Style and formatting | ruff: checks the layout and common mistakes | Astral, since 2022; about 451 million downloads a month | No problems | None |
| CQ-2 Names follow the standard | ruff's naming rules | Astral | No problems | None |
| CQ-3 Types are checked | pyright, strict: checks every value is the type the code says | Microsoft; installed through a package by Robert Craigie | No errors | None |
| CQ-4 Functions stay simple | ruff's complexity rule: counts the paths through each function | Astral | At most 10 per function | None |
| CQ-6 The core imports nothing from outer layers | import-linter: fails if `core` uses `actions`, `adapters` or `api` | David Seddon, since 2019; about 41 million downloads a month (new) | No broken rule | None |
| RE-2 Tests run, with a coverage floor | pytest runs the tests; pytest-cov measures how much code they run | The pytest team, since 2010 | At least 80% of lines | None |
| RE-3 Mutation testing | mutmut: makes small changes to the core's code and checks a test fails for each | Anders Hovmöller, since 2016; about 9.8 million downloads a month (new) | At least 60% of changes caught (proposed) | Nightly and before releases only, to save CI minutes. Until the core has a function, it passes without a run, because mutmut stops with an error when there is nothing to change |
| SE-2 Code security patterns | semgrep with its Python rules: looks for unsafe code | Semgrep Inc., since 2020 | No finding | Its version (1.188.0) is fixed in the check command, so nothing proposes updates; change it by hand. The Python rules are downloaded from semgrep.dev on every run, so they can change between runs and the check needs that site to be reachable |
| SE-3 Dependency audit | pip-audit: checks every installed package against known security holes | Trail of Bits and Google; kept by the Python Packaging Authority | No known hole | Automatic update requests for Python packages are not switched on yet: Dependabot only watches the CI steps and pre-commit hooks |
| PE-1 Performance budgets | No tool here | Not applicable | Not applicable | Budgets are set per product type |

Before each commit: the style check (CQ-1) and the type check (CQ-3).

Setup: `scripts/setup` installs Python 3.13 and the packages into `server/.venv`. The first setup writes `server/uv.lock`, the list of exact versions. Commit `uv.lock` after that first setup; from then on every computer and CI installs exactly those versions.

ruff, pyright, pytest, pip-audit and semgrep were already used in Maya. import-linter and mutmut are new. Every maker was checked on 2026-12-08; the full records, with sources, are in `profile.toml`.
