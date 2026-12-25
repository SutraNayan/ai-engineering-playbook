# Threat model

What is sensitive in this project, what could go wrong, and what protects it.

## What is sensitive

Data, keys and accounts that would cause harm if they leaked or changed. Not written yet.

## What could go wrong

| Threat | What it would harm | What protects against it | How we know it works |
|---|---|---|---|
| A secret is committed to the repo | Every account that secret opens | Secret scanning in `scripts/check` and CI | The check fails on a planted fake secret |

## Where secrets live

Never in any file in this repo. Write here where each one is kept and who can see it. Not written yet.
