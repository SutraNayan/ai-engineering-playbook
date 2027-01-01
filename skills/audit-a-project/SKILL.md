---
name: audit-a-project
description: Compares an existing repo with the engineering playbook using `playbook audit`, and saves the gap table and catch-up plan as docs/reviews/audit-YYYY-MM-DD.md. Use when the owner wants to know how far a repo is from the playbook, or before bringing an older project in line. Don't use to start a new project (use start-a-project).
---

# Audit a project

`playbook audit` reads the repo, changes nothing in it, and writes a report: what it found, a gap table and a catch-up plan. It works on repos that never used the playbook too.

## 1. Run the audit

First go to the top folder of the repo to audit. In a git repo, run `top="$(git rev-parse --show-toplevel)" && cd "$top"`; in a folder that isn't a git repo yet, open the terminal in its top folder yourself.

Then run the command below.

```bash
report="docs/reviews/audit-$(date +%Y-%m-%d).md"; if [ -e "$report" ]; then echo "$report already exists: ask the owner before replacing it"; else tmp="$(mktemp -d)" && echo "Playbook clone: $tmp" && git clone --quiet --depth 1 --branch v1.4.0 https://github.com/SutraNayan/ai-engineering-playbook.git "$tmp" && uv run --no-dev --project "$tmp" playbook audit . --output "$tmp/audit.md" && mkdir -p docs/reviews && cp "$tmp/audit.md" "$report"; fi
```

The audit refuses to write inside the repo it reads, so the report is written into the clone first and then copied to `docs/reviews/audit-$(date +%Y-%m-%d).md`, with today's date in the name. If today's report already exists, the command changes nothing and says so: ask the owner whether to replace it. If any other part fails, show the owner the message and stop.

## 2. Report back

1. Tell the owner in a few lines how many gaps there are and which come first. The report's catch-up plan puts enforcement first, then security.
2. Commit the report on a branch, never on `main`, with a message such as `docs: record the playbook audit`.
3. If the report names languages or libraries whose checks nobody has decided, say which ones, and offer the `set-up-checks` skill: it explains each one and the owner decides.
4. Don't start fixing gaps unless the owner asks. Each fix is its own change, checked and merged like any other.

The command prints the clone's folder first (`Playbook clone: ...`), even when a later part fails. It is no longer needed; you can delete it afterwards.
