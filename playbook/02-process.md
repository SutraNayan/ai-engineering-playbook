# Process

How a project goes from an idea to working code. Every step ends with an owner checklist: what the owner approves or does before the next step.

## Sizing: how much process for what size

The same principles apply at every size; the amount of paperwork doesn't.

| Size | For | What it needs |
|---|---|---|
| **Spike** | A throwaway experiment to learn something | A one-line purpose. Labelled throwaway; never merged into a product. Its lessons go into a decision record or the backlog |
| **Small tool** | A script or small utility | The light version: five questions answered in the README (who is it for, what problem, what does done look like, what's out of scope, what are we assuming); `AGENTS.md` and pointers; the `check` command with style, types, tests and secret scanning; the setup guide |
| **Full project** | An app, site, API or anything others rely on | All seven steps and every question that applies |

Moving up a size is allowed at any time and recorded. The size is decided in step 1.

## Step 1: Mental model

Who has the problem, what goes wrong, what "solved" looks like; who touches it, and through what (this decides whether step 4 runs); who might use it later, and when; the size.

Written in `docs/01-mental-model.md`.

### Owner checklist

- [ ] The problem, who has it and what "solved" looks like are right.
- [ ] The list of who touches it, and through what, is right (it decides whether step 4 runs).
- [ ] The size is chosen.

## Step 2: Requirements

What it must do, how well (measurable), fixed limits, out of scope, user journeys. The outside rules it lives under are listed.

Written in `docs/02-requirements.md`.

### Owner checklist

- [ ] The requirements, limits and out-of-scope list are right.
- [ ] Each user journey is the one you want.
- [ ] The outside rules (laws, data licences, platform terms) are listed.

## Step 3: Architecture

Overall shape; parts and connections; the code layers, the one-way rule, the contracts, and the code tree with its "where things live" table; the threat model.

### Overall shape

The shape is chosen on purpose, before "Parts and connections". The owner picks from a decision table, in the same format as step 5's, with these options:

- **One program:** one thing to run, one thing to deploy.
- **One program of clean modules:** one thing to run, with the code split into feature modules that meet only through their front doors, so a module can later become its own service.
- **Separate services:** several programs that talk over a network.
- **Other,** when a requirement calls for it, such as small functions a hosting platform runs on demand, or a job run on a schedule.

The default recommendation is **one program of clean modules**, unless a requirement from step 2 needs something else: it is as easy to run as one program, and keeps the way open to split later.

The section also lists the **split triggers**: the events that would make us change the shape, such as a second program starting to use it. A later change of shape gets its own decision record. If step 1 says other people may use it later, this step also says whether the core records **whose data** each thing is from the start, because adding that once data is mixed is costly. The choice is a decision record, linked from `docs/03-architecture.md`.

### Swap tests and settings

- Each adapter has one shared set of swap tests. They run against a stand-in (an in-memory fake) on every check, and against the real service in a separate group, weekly or by hand.
- Settings and keys are read in one place, a settings adapter. Nothing else reads environment variables.

The full rules are in [Structure](03-structure.md).

Written in `docs/03-architecture.md` and `docs/security/threat-model.md`.

### Owner checklist

- [ ] You picked the overall shape from its decision table, and the split triggers are right.
- [ ] The parts and how they connect make sense to you.
- [ ] The code tree and its "where things live" table are approved.
- [ ] The threat model names what is sensitive and what protects it.

## Step 4: UX and UI design

Runs when step 1 lists an interface. The path is: journeys, then sketches, then visual direction, then a clickable prototype on fake data, desktop and phone, with pictures saved in `docs/design/`. The owner's sign-off on the prototype unlocks step 7. It runs alongside steps 3, 5 and 6.

Written in `docs/04-ux-and-ui-design.md`, with the design system in `docs/design/design-system.md`.

**Where prototypes live and how they are viewed.** The prototype's files and screenshots always live in the repo (`docs/design/`), so any AI tool can make them and the record lasts. Viewing is swappable, like an adapter: in Claude, a private artifact page the owner opens in the Claude app; with other tools, a private preview behind Cloudflare Access (on Cloudflare's free plan for small teams), or the file opened locally on the Mac.

### Defences against generic AI interfaces

Generic AI interfaces come from defaults: the same font, purple gradients, everything centred, cards for everything, emoji as icons, placeholder text. Step 4 adds five defences:

1. **Inputs before pixels.** The owner gives sites and apps they like and dislike (and why), the brand (colours, fonts, tone), and real content and data (with private details removed). Placeholder text is not allowed in a prototype.
2. **The owner picks the direction** from two or three real options.
3. **A design-system file** holds the project's colours, fonts, spacing and component styles. Screens may only use values from it; a lint check rejects anything else.
4. **Design skills and connectors are allowed for UI work:** frontend design, design critique, accessibility review, UX writing and chart skills, current web-platform guidance, and Figma when the owner connects it.
5. **Review with eyes.** Every round produces desktop and phone screenshots. A separate reviewer critiques them against an anti-slop checklist kept in the design template, and the owner compares them with the approved prototype.

### Owner checklist

- [ ] You gave the sites and apps you like and dislike, the brand, and real content and data.
- [ ] You picked the direction from the options shown.
- [ ] You opened the clickable prototype on desktop and phone.
- [ ] You compared the screenshots with the prototype and signed it off.

## Step 5: Technology map

What fills each part, why it won, what lost, and the cost.

**The project's needs choose the technology, never the playbook.** Compare the options on the requirements from step 2 and the architecture from step 3. Whether the playbook already has a profile never counts for or against an option, so it is not written in the decision table.

**The checks come after the choice, and nothing is left out.** For every language, framework, library and service, the owner hears what can go wrong, what catches it and why, and decides. "No good tool" is a fine answer, with what is done instead. The `set-up-checks` skill does this with the [guide](../guide/README.md), now and each time something new is added. What was decided goes in `docs/libraries.md`, and the check command stops at anything that is not there.

A profile is a ready-made set of checks for one technology. If one fits what was chosen, use it. When no profile fits, nothing stops: the project brings its own checks. Do 1 and 2 now, and 3 to 5 in the first slice:

1. For each question that applies, pick a tool that suits the chosen technology. Take what fits from the profiles there are.
2. Look up who publishes each tool, and show the owner the same one-page summary a profile has. Nothing is installed before they approve it.
3. Put each part in its place:
   - the checks in `.playbook/checks.tsv`, and the quick ones also in `.pre-commit-config.yaml`;
   - the installs in `.playbook/setup.txt` and `.github/workflows/ci.yml`;
   - in `.playbook/map.toml`: the folders, the code folders (`code_roots`), and, under `guard_rails`, the checks' settings files and the files that list packages, so that changing one is careful;
   - what answers each question in `docs/QUALITY.md`.
4. Prove each check: it must fail on a mistake planted on purpose.
5. A question that no tool answers stays a gap, with its reason.

One limit today: the checker reads tests in Python, TypeScript and JavaScript only. In another language it can't protect an approved feature yet (RE-7), so add that language to `scripts/playbook_check.py` first (a careful change; put it back after an upgrade). Tell the owner so once they have chosen: it is work for the first slice, not a point against the option.

When a second project uses the same technology, these checks can become a profile here.

Written in `docs/05-technology-map.md`.

The owner sees a decision table for every technology choice before picking. The table is stored in its decision record and linked from the technology map:

| | Option A | Option B | Option C | Without it (build it ourselves or skip) |
|---|---|---|---|---|
| Solves which requirements | | | | |
| Pros | | | | |
| Cons | | | | |
| Cost per month | | | | |
| Setup and learning effort | | | | |
| Exit plan: how we'd swap it, and roughly what it costs | | | | |
| Who publishes it, how mature | | | | |
| Risks | | | | |
| **Recommended** | | | | |
| **Owner picked, and why** (the owner's words) | | | | |

The "without it" column is always filled in. Larger decisions can also be shown as a private page the owner opens in the Claude app.

### Owner checklist

- [ ] You saw a decision table for each choice and picked, in your own words.
- [ ] Each profile, or the project's own set of checks, was approved from its one-page summary (what each tool checks, who publishes it, its threshold).
- [ ] For everything the project uses, you can say what checks it, or that nothing good exists and what is done instead.
- [ ] The cost of running it is acceptable.

## Step 6: Roles and rules

Who decides and builds; the AI instructions (`AGENTS.md`); the engineering and testing rules, which come from the profiles or the project's own checks.

Written in `docs/06-roles-and-rules.md`.

### Owner checklist

- [ ] Who decides and who builds is clear.
- [ ] `AGENTS.md` and its pointers are in place.
- [ ] The engineering and testing rules are the ones you accept.

## Step 7: Build plan, then slices

Slice 0 is always Foundations: the full code tree with a one-line README in each folder, all checks, CI, the setup guide, `QUALITY.md`. One slice is open at a time; ideas that come up mid-slice go to `docs/backlog.md`.

Written in `docs/07-build-plan.md`.

### Owner checklist

- [ ] The slices and their order are approved.
- [ ] For each slice: you have seen it work (screens compared with the prototype).
- [ ] You said "merge" before the slice was merged.

## Change lanes

Every change goes in one of three lanes. The project's checker decides which, from the change itself and the careful list in `.playbook/map.toml`; an AI tool's opinion does not count.

| Lane | What it is | What it needs |
|---|---|---|
| **Quick** | A small fix, wording, styling or a setting: 50 lines or fewer, tests not counted | The fast checks. A bug fix gets one test proving it stays fixed. No review, no record |
| **Normal** | A new feature, a change to the core rules, or more than 50 lines | All checks, tests, a short plan with the owner, a local review, one reviewer and a short review record |
| **Careful** | Anything on the careful list: money, private data, deleting data, logins, messages, the AI's own instructions, fair housing wording, paid services, hosting, the guard rails, a new package | All checks, a step-by-step plan with the owner, a local review, a reviewer and a full review record |

- Careful always wins, whatever the size. An AI tool may move a change up a lane, and must say why. It never moves one down. The owner may say "quick" to move a normal change down, never a careful one.
- Quick changes in one area add up. Past 150 lines since that area's last review, the next change there is normal.
- If a screen changed, a screenshot goes with the change, in every lane. The merge still needs the owner's "merge", and several quick changes can be merged in one go.
- In an emergency (the owner says "emergency"), the fast checks still run and must pass, and the fix merges once the owner says "merge". The review and the record follow within one day. A check is never turned off.
- Any merged change can be undone in one step, with `git revert -m 1 <merge commit>`, on a branch, then the usual pull request.

The reasons are in `docs/adr/ADR-0016-change-lanes.md`.

## From commit to merge

1. **Branch.** One for each change, never `main`.
2. **Commit.** The quick checks run by themselves: secrets, the commit message and the project's quick checks.
3. **Full check.** When the work is finished, run `scripts/check --base origin/main`. It must end with "All checks passed".
4. **Local review.** For a normal or careful change, an AI that did not build it reviews the branch with the `review` skill, from another company when one is installed. The builder fixes what is real, commits, and runs the full check again.
5. **Push.** The full check runs by itself and stops the push if it fails. A commit that passed step 3 is not checked again, unless this copy's `origin/main` has moved since (`git fetch origin main` brings it up to date).
6. **Pull request.** Opened only now, because GitHub runs the full check on every push to it. Its reviewers read it there.
7. **"Merge".** The owner says it, and `scripts/merge` merges only if every check on GitHub has passed. GitHub then checks `main` again. When GitHub has no minutes, the owner can say "backup merge" instead ([merge skill](../skills/merge/SKILL.md), section 6).

The slow checks run weekly and on release tags.

## Definition of done

A slice is done when:

- its checks are green,
- it has been reviewed when its lane needs it,
- the owner has seen it work (screens compared with the prototype),
- the setup guide and decision records are updated, and
- it's merged.

## Starting a project from each AI tool

The playbook treats each tool the way the code treats an outside service: one tool-neutral core, a thin adapter per tool. The start skill, run from whichever tool you are in, writes every adapter below into the project.

| Tool | Reads the rules from | Project settings | Gets the playbook's skills from | Runs check, review, merge through |
|---|---|---|---|---|
| Claude Code | `CLAUDE.md`, which loads `AGENTS.md` | `.claude/settings.json` | A plugin from this repo, installed once per machine | Skills |
| Codex | `AGENTS.md` (read natively) | `.codex/config.toml` (loads once the owner trusts the project) | Its skills support, if the format matches; otherwise `AGENTS.md` names the scripts | The scripts, named in `AGENTS.md` |
| Gemini CLI | `AGENTS.md`, set as its context file in `.gemini/settings.json` | `.gemini/settings.json` | A Gemini CLI extension from this repo, installed once per machine | Custom commands |
| Antigravity | A rule in `.agents/rules/` pointing to `AGENTS.md` | `.agents/` | `.agents/skills/` (it uses the same `SKILL.md` folder format as Claude skills) | Workflows in `.agents/workflows/` |

Two levels of setup:

- **Once per machine** (the owner, guided by `scripts/doctor`): install each tool, sign in with the existing accounts, and install the playbook plugin or extension where the tool has one.
- **Once per project** (automatic): the start skill writes every adapter above.

Where tools share the `SKILL.md` format, each skill is written once and installed into each tool. A check fails if any adapter stops pointing at `AGENTS.md`. How each tool is pointed at `AGENTS.md` is recorded in [AI tool adapters](../docs/learn/ai-tool-adapters.md).

### Seeing work while it is built, per tool

The repo always holds the files and screenshots, per step 4.

| Tool | Look at it while working | View on the phone or share |
|---|---|---|
| Claude (app or cloud) | A private artifact page | The same page |
| Codex app | Its in-app browser on a local preview | Codex "Sites" exists, but in preview for Business and Enterprise plans only (as of mid-2026) |
| Antigravity | Its built-in browser, plus screenshots and recordings in its own artifacts | No hosted page |
| Gemini CLI | Open the local preview in a browser on the Mac | No hosted page |

Sharing outside Claude uses the private Cloudflare preview from step 4.
