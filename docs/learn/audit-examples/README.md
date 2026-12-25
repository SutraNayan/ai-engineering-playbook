# Audit example

[open-house-quiz.md](open-house-quiz.md) is a real run of `playbook audit` on my own [open house quiz](https://github.com/SutraNayan/open-house-quiz), made on December 25, 2026. The quiz was built before this playbook and never adopted it.

The report found 33 gaps. Most mean "this project doesn't have the playbook's files yet", not "this is broken". A few are useful on their own, such as adding a secret scanner.

An audit only reads the repo and changes nothing. The report is a snapshot, so run `playbook audit <repo>` for a current one.
