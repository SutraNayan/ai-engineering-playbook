# ADR-0020: Every language and library gets an answer, and the check stops without one

- **Status:** Accepted
- **Date:** 2027-01-01
- **Decided by:** Owner

## Context
The playbook promises to say which checks a project needs, and why. It did that by itself only for Python and for TypeScript web apps built with Vite. For everything else ([ADR-0019](ADR-0019-needs-choose-the-technology.md)) the AI was told to work out the checks, and nothing noticed when it didn't, or when a library was added later.

Nobody can build a tested set for every technology. But everybody can be told that a check is needed, and which ones exist.

## Options considered
1. **Make the step impossible to skip, add a guide, and build more sets (chosen).**
2. **Only build more sets.** There would always be a missing one, and it would be missing in silence.
3. **Only tell the AI to think of it.** That was the rule before. A rule nobody checks gets forgotten.

## Decision
Option 1.
- Each project lists what it uses, what checks it and why, in `docs/libraries.md`. `scripts/check` compares the list with the project's package files and with how its files end, and stops at a name that isn't there (EN-8, for small projects too). It knows what is *not* code, such as documents and pictures. A file with any other ending must be named, so a new language can't slip by because nobody thought of it.
- "No good tool" is an answer, with what is done instead. So is "it needs no check of its own". Silence is not.
- The guide is data (`guide/*.toml`), with the maker, the official page and the date for each tool. It says what was tested, what was tried and what was only looked up. Nothing is installed from it without the owner's yes.
- Four new sets: Next.js, Astro, plain HTML, CSS and JavaScript, and a TypeScript back end with Postgres. Each check is proven with a planted mistake (`tests/sample_mistakes.py`).

## Why
- A machine can compare two lists. It can't judge an answer, but it can make sure there is one, and the owner reads it.
- The planted mistakes earned their place at once: semgrep's sets for TypeScript, React, Node.js and Go missed most of the holes tried on them, though each check was "passing". The sets now use its default rules and seven of our own (`.semgrep/safety.yml`).

## Consequences
- Adding a library is one line more work. That is the point.
- The check reads npm, Python, Go, Rust, PHP and Ruby package files. For another kind of package list it asks for a line by hand.
- It can stop for a file nobody thinks of as code. One line in the list settles that, or `borrowed` in the map.
- The guide goes out of date. Each entry has its date, and the skill looks things up again when they are old or missing.
- Four more sets to keep up to date. The weekly samples say when one breaks.

## Revisit if
People write empty answers to get past the check, or the guide's entries are wrong more often than they help.
