# What we use, and what checks it

Every language and library this playbook uses, in plain words. A project made with it has its own list.

- **Before you use something new, decide what checks it.** `scripts/check` stops until its line is here.
- **Sometimes there is no good tool.** Then write `No good tool:` and what is done instead.

| What we use | What it does here | What checks it | Why | Decided |
|---|---|---|---|---|
| `Python` | The `playbook` command, the project checker and the tests | ruff, pyright and pytest | To catch messy code, mixed-up values and a feature that stops working | 2027-01-01 |
| `ruff`, `pyright`, `pytest`, `pytest-cov`, `pre-commit` | The tools that do the checking | Nothing more | They run on a computer that works on the playbook and on GitHub, never in a project made with it | 2027-01-01 |
| `pyyaml` | Reads GitHub's workflow files in the tests | pytest, which uses it in every run | The `playbook` command itself needs no package at all | 2027-01-01 |
| `Shell` | The scripts that set up, check and merge | pytest, which runs each script | To notice when one stops working | 2027-01-01 |
| `GitHub Actions` | Runs the checks on GitHub | The playbook's own workflow check | To catch a workflow that could be given someone else's code, or may do more than it needs | 2027-01-01 |
