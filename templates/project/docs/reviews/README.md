# Reviews

Reviewers read `docs/review-notes.md` first, then [the checklist](checklist.md).

## The review record

A review record is any `.md` file added or changed under `docs/reviews/`, except `README.md`, `slice-review-template.md` and `checklist.md`. The merge helper (`scripts/merge`) needs one for every normal and careful change. A quick change needs none.

To write one, copy [the slice review template](slice-review-template.md) and name the copy `YYYY-MM-DD-slice-N.md`. Fill in the Lane line with the lane and the sentence from `scripts/py scripts/playbook_check.py lane --base origin/main`.

- A normal change needs only the Lane, Checks, Reviewers and Owner said "merge" sections.
- A careful change fills in the whole record.
- An emergency change may merge before its record exists. The record is due within one day.

Every change that is reviewed gets a second reviewer from a different company than the tool that built it: Anthropic (Claude Code), OpenAI (Codex), Google (Gemini CLI, Antigravity). The record says which reviewers ran and which couldn't.

| Slice | Date | Record |
|---|---|---|
| None yet. | | |
