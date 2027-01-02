# Structure

Where things live. The fixed places are identical in every project, whatever the language. This is what lets the owner answer "where is ...?" in any repo.

## The fixed places

The table below is generated from `playbook/fixed-places.toml`. Do not edit it by hand; run `uv run playbook generate`. "Small and full" means a small tool has it too; "full only" means full projects only. "Applies when" says which projects need it: `always`, `screens` (there is an interface), `ai-agent` (there is an AI agent) or `runs-live` (it runs live).

`docs/design/` holds screens and pictures for step 4, and `docs/learn/` holds the plain-words explainers. A `GEMINI.md` appears only if a tool needs one; Gemini CLI is normally pointed at `AGENTS.md` through `.gemini/settings.json`.

<!-- generated:fixed-places -->
| Place | What it holds | Size | Applies when |
|---|---|---|---|
| `README.md` | What it is, how to run it, links to everything below | small and full | always |
| `AGENTS.md` | Rules, map and commands for every AI tool | small and full | always |
| `CLAUDE.md` | A pointer that loads AGENTS.md for Claude Code | small and full | always |
| `.gemini/settings.json` | Gemini CLI project settings that name AGENTS.md as the context file | small and full | always |
| `docs/01-mental-model.md` | Step 1: who has the problem, what goes wrong, what solved looks like, who touches it, the size | full only | always |
| `docs/02-requirements.md` | Step 2: what it must do, how well, fixed limits, out of scope, user journeys, outside rules | full only | always |
| `docs/03-architecture.md` | Step 3: parts and connections, code layers, contracts, the code tree and its where-things-live table, the threat model | full only | always |
| `docs/04-ux-and-ui-design.md` | Step 4: journeys, sketches, visual direction and the clickable prototype | full only | screens |
| `docs/05-technology-map.md` | Step 5: the technology map, with a decision table for each choice | full only | always |
| `docs/06-roles-and-rules.md` | Step 6: who decides and builds, AI instructions, engineering and testing rules | full only | always |
| `docs/07-build-plan.md` | Step 7: the build plan and its slices, starting with Slice 0 (Foundations) | full only | always |
| `docs/adr/README.md` | Decision records: the index and the rules for writing them | full only | always |
| `docs/design/README.md` | Screens and pictures for step 4 | full only | screens |
| `docs/design/design-system.md` | The project's colours, fonts, spacing and component styles | full only | screens |
| `docs/setup/README.md` | The from-zero setup guide | small and full | always |
| `docs/QUALITY.md` | The trust statement and the latest check results | small and full | always |
| `docs/what-works.md` | Each feature the owner has approved, and the tests that protect it | small and full | always |
| `docs/libraries.md` | Every language, framework and library in use, what checks it, and why | small and full | always |
| `docs/glossary.md` | Each project word with its one meaning | full only | always |
| `docs/backlog.md` | Ideas waiting for a slice | full only | always |
| `docs/security/threat-model.md` | What's sensitive and what protects it | full only | always |
| `docs/operations.md` | Deploy, rollback, logs, alerts, backups | full only | runs-live |
| `docs/learn/README.md` | Plain-words explainers and the top-to-bottom system explainer | full only | always |
| `docs/reviews/README.md` | One review record per slice | full only | always |
| `scripts/py` | Finds a Python 3.11 or newer (local, else through uv) for the project scripts | small and full | always |
| `scripts/check` | The one command that runs every check and writes the report | small and full | always |
| `.playbook-version` | Which playbook release the project follows | small and full | always |
<!-- /generated:fixed-places -->

## Code tree rules

- The tree is decided in step 3 and written into the "where things live" table; Slice 0 creates it.
- Full projects use the layers: **core** (business rules, plain code), **actions** (what the app does), **adapters** (outside services, databases, data sources, each behind an interface), **API** (the contract), **UI** (pages, components, styles). Small tools keep their rules in their own module with no framework imports.
- Dependencies point inward; a boundary check enforces it.
- **Full projects only, except settings.** The points from "Feature modules" to "Swap tests" below are for full projects; a small tool takes only "Settings in one place".
- **Feature modules.** Inside `core/` and `actions/` (on the web, `core/` and `features/`), the code is grouped into one folder per feature, with the same name in every layer. Each layer's folder is its own module with its own front door, even for the same feature name: `actions/scoring` uses `core/scoring` only through its front door. These rules start once there are two feature modules, whatever the overall shape.
- **Front doors.** Each module has a front door: Python's `__init__.py`, TypeScript's `index.ts`. Another module imports only from that front door, never from a file inside. A boundary check enforces it.
- **Database tables.** A module never reads another module's database tables; it asks the owning module through its front door. No machine checks this: reviewers do.
- **Outside libraries.** An outside library is any package that isn't part of the language's own standard library. The core imports only the standard library (in TypeScript, no `node:` built-ins either) and a short list of approved helpers, empty by default, each approved by the owner and recorded. Other outside libraries are imported only in `adapters/`, in the API layer (the web framework's edge), and, for the web interface, from an approved list of screen libraries. A boundary check fails on an import anywhere else, including a package nobody has listed. The standard library's helpers (`json`, `datetime`, `dataclasses`) are never wrapped. A database, file store or network service reached through the standard library or a global (`sqlite3`, `urllib`, `socket`, `fetch`, `localStorage`, `open`) is still an outside service and goes in an adapter; no machine sees that, reviewers do.
- **What the check can't see.** An import worked out while the program runs (`importlib.import_module`, `await import(name)`) can't be seen by these checks; reviewers look for it.
- **Data shapes.** The core defines its own data shapes in plain code. An adapter translates between the outside world's shape (a database row, a file line, a service's answer) and the core's. A database model or a web framework's request never reaches the core.
- **Settings in one place.** One settings adapter reads environment variables and settings files, checks them at start-up and hands plain values on. Nothing else reads environment variables. Keys stay out of the code and are named in one list in the setup guide. Small tools keep their settings in one module.
- **Swap tests.** Each adapter folder has a stand-in and a set of swap tests that any version of that adapter must pass. The settings adapter and the API layer are exempt. The tests run against the stand-in on every check, and against the real service in a separate group, weekly or by hand.
- The UI's view of the data is generated from the API contract, so a contract change breaks the build loudly, not the screen silently.
- One feature name in every layer; tests mirror the tree.
- A structure check fails when a file lands in a folder the map doesn't list.
- Changing the tree is allowed: a decision record and a map update in the same change.

## Naming

- **Code:** each language's official or community standard, written into its profile and checked by a linter.
- **Project words:** one meaning each, in `docs/glossary.md`, used the same in code, screens and documents.
- **Documents:** `NN-short-name.md` for the steps, `ADR-NNNN-short-title.md` for decisions, `YYYY-MM-DD-topic.md` for plans, designs and research.
- **Branches:** one per slice or change, with a name that says what it is.
- **Commits:** Conventional Commits (`feat:`, `fix:`, `docs:`, ...), checked before each commit.

## AI instruction files

`AGENTS.md` holds everything an AI agent needs: what the project is, its status, the rules, the map and the commands. Every other tool is pointed at it by its adapter: `CLAUDE.md` loads it, and Gemini CLI's project settings name it as the context file. A `GEMINI.md` is written only if a tool needs one. A check fails when a pointer stops pointing at `AGENTS.md` or starts holding rules of its own.

Every `AGENTS.md` starts with this block:

> **Before any task:**
> 1. Check which skills, plugins and connectors your tool has, and use the ones that fit this task. The playbook's skills map lists the usual ones by task.
> 2. If nothing fits, search for one: your tool's directory first, then the web. Before installing anything, check who publishes it, as with any package, and ask the owner. Never install silently.
> 3. Say in one line which ones you're using and why.

Searching is free; installing needs the owner's yes. Skills and plugins are instructions and code from other people, and a bad one can leak secrets or change things quietly. The skills map is [05-skills-map.md](05-skills-map.md).
