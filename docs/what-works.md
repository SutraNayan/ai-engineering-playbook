# What works

What is approved and must keep working. Read this before changing anything.

- A line is added only after the owner has seen the feature work and said so. It goes in the same pull request as the feature.
- One short line each. Decisions go in `docs/adr/`, not here.
- A feature with no tests yet says `none yet`. It is not protected until it has some.

| Feature | What must not change | Tests that protect it | Approved |
|---|---|---|---|
| `playbook init` | It makes a complete new project, and changes nothing in a folder that already holds files | `tests/test_init.py` | 2026-12-29, by the owner, after seeing the test results |
| `playbook audit` | It lists every gap with its fix, and never changes the repo it reads | `tests/test_audit.py` | 2026-12-29, by the owner, after seeing the test results |
| The lanes | The checker, not the AI, puts every change in the quick, normal or careful lane, judged by the list on `main` | `tests/test_lane.py` | 2026-12-29, by the owner, after seeing the test results |
| The merge helper | It merges only when every check on GitHub has passed, or after a "backup merge" when GitHub never started them (not yet used for real) | `tests/test_merge.py` | 2026-12-29, by the owner, after seeing the test results |
| The sample projects | Real projects built from the templates pass all their own checks | `tests/test_samples.py` | 2026-12-29, by the owner, after seeing the test results |
