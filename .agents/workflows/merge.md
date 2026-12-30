---
name: merge
description: Merges one or several pull requests through scripts/merge after the owner has said "merge" in this conversation.
---

# Merge

1. Follow the `merge` skill in `.agents/skills/merge/SKILL.md`, step by step. If the owner said "emergency", do §5 of the skill instead of §4.
2. Before running `scripts/merge`, switch to an up-to-date `main`: `git switch main && git pull --ff-only`. Never run it from a pull request's branch.
3. Give it every number the owner named, so several can merge in one go. Show each lane sentence from the top of its description first; `scripts/merge` decides the lane again with the base commit's checker and prints the final lane for each.
4. Only when the owner has said both "emergency" and "merge" for a pull request, add the `emergency` label before merging.
5. Only when the owner has said "backup merge" in this conversation, in their own words, follow §6 of the skill and run `scripts/merge --backup` with that one number. A plain "merge" is not enough.
6. Never merge any other way.
