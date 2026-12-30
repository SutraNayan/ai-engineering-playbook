# Step 6: Roles and rules

Who decides, who builds, and the rules they follow.

## Who decides and who builds

The owner decides what is built and says "merge". AI agents build, in slices, on branches. Every change gets a second reviewer from a different company than the tool that built it.

Not written yet: anyone else involved.

## AI instructions

`AGENTS.md` holds every rule for AI tools. The other tools are only pointed at it: `CLAUDE.md`, `.gemini/settings.json` and `.agents/rules/agents-md.md`.

## Engineering and testing rules

These come from the chosen profiles and the project's own checks. `docs/QUALITY.md` lists each check, its tool and its threshold.

- Tests are written first, from the requirement IDs in step 2.
- Failure cases are tested, not only the happy path.
- Nothing merges while a check is red.

## Owner checklist

- [ ] Who decides and who builds is clear.
- [ ] `AGENTS.md` and its pointers are in place.
- [ ] The engineering and testing rules are the ones you accept.
