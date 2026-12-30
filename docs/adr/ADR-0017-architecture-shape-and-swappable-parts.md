# ADR-0017: Architecture shape and swappable parts

- **Status:** Accepted
- **Date:** 2026-12-27
- **Decided by:** Owner

## Context
The owner wants projects that can keep growing for years without rewrites. If a tool gets expensive, outdated or replaced by something better, it should be swappable while the rest stays. The overall shape of each project should be chosen on purpose, not drift into whatever the first version happened to be.

Without this, a project's rules, database and web server end up mixed together, so changing one means editing everything.

The playbook already had layers with dependencies pointing inward (principle 4, CQ-6), an interface in `adapters/` for each outside service, and a "how hard to swap out later" row in every technology decision table. This record keeps the decisions on what was missing, and the facts behind them.

## Options considered
The question was how the playbook makes the new rules hold.

1. **Rules plus machine checks in the tools the profiles already pin (chosen).** The documents and templates say the rules; import-linter, dependency-cruiser and semgrep enforce them. Good: enforced, and nothing new to trust. Bad: two sets of settings to maintain, one for Python and one for TypeScript.
2. **Written guidance only.** Good: fastest. Bad: not enforced, so the rules drift, which is what the owner wants to avoid.
3. **A new import checker inside `playbook_check.py`.** Good: one place for every language. Bad: it rebuilds what mature tools do, with more code to test and weaker results.

## Decision table

| | A. Rules plus checks in the existing tools | B. Written guidance only | C. Our own import checker | Without it (build it ourselves or skip) |
|---|---|---|---|---|
| Solves which requirements | Shape chosen on purpose; a swap means one new adapter; the machine enforces it | Shape chosen on purpose only | The same as A | Nothing enforced; column C is the build-it-ourselves case |
| Pros | Enforced; tools already pinned and publisher-checked | Nothing to maintain | One behaviour for every language | No work |
| Cons | Two sets of settings; Python needs two contract types of our own | Rules drift | Rebuilds mature tools | Projects mix rules and outside services |
| Cost per month | $0 | $0 | $0 | $0 |
| Setup and learning effort | None for a new project | None | Much to write and test | None |
| Exit plan: how we'd swap it, and roughly what it costs | Rewrite one profile's settings and its two contract types | Edit the documents | Delete the checker and move to A | Not applicable |
| Who publishes it, how mature | No new tool; the records are in each `profile.toml` | The playbook | The playbook | Not applicable |
| Risks | A new tool version changes how a setting behaves (import-linter 2.18 did) | The rules are forgotten | Misses imports the real tools catch | Rules and outside services get mixed |
| **Recommended** | Yes | No | No | No |
| **Owner picked, and why** (the owner's words) | Approved | | | |

## Decision
Every full project chooses its overall shape in step 3, and its code is built so that each outside library sits behind one adapter; the profiles' own tools enforce it.

**Five calls the owner approved (2026-12-26)**
1. The web layout gains `web/src/adapters/`. Approved screen libraries may be imported by the screens; every other npm package only in `adapters/`. `web/src/api/` counts as the adapter for the server.
2. The front-door rule applies from the second feature module, whatever the shape. The kit records no shape flag.
3. The outside-library check fails by default, including for a package nobody has listed. Projects keep a short list of allowed helpers, not a list of forbidden libraries.
4. A missing swap test or stand-in fails the check. The settings adapter and the API layer are exempt.
5. "A module never reads another module's database tables" is checked by reviewers only.

**The rules**
- **Overall shape.** One program, one program of clean modules (the default), separate services, or other, picked from a decision table. The split triggers are written down, and so is who might use it later.
- **Front doors.** Each layer's folder for a feature is its own module with its own front door, even when two layers use the same feature name: `actions/scoring` imports `core/scoring` only through its front door. In Python the layers are `core/` and `actions/`; in TypeScript they are `core/` and `features/`.
- **Outside libraries.** The core imports only the standard library (in TypeScript, no `node:` built-ins either) and approved helpers, none by default. In Python, everything outside `adapters/` and `api/` has the same limit. In the web front end, only `adapters/` and `api/` may import any package; all other code in `src/` may import only approved screen libraries.
- **Swap tests.** Each adapter folder has a stand-in and swap tests. The stand-in runs on every check; the real adapter runs in a separate group, weekly or by hand.
- **Settings and keys** are read in one place. This one applies to small tools too.
- **Exit plan.** Every technology choice says how it would be swapped and roughly what that costs.

**A principle change.** Principle 4 now reads: "**The brain is separate from the body.** Dependencies point one way; parts meet only through agreed contracts, and every outside library sits behind its own adapter." The words after "contracts" are new.

**A row renamed.** ADR-0009 names the decision-table row "How hard to swap out later". The row is now "Exit plan: how we'd swap it, and roughly what it costs". ADR-0009 is not rewritten.

**Questions.** Five new ones: CQ-8 (front doors), CQ-9 (outside libraries), RE-6 (stand-ins and swap tests), SE-7 (settings in one place) and EX-5 (the shape decision).

## Facts confirmed about the tools
Each setting was checked against the tool's docs or source at the pinned version, on 2026-12-26 or 2026-12-27. The source and date sit in a comment next to the setting.

- **import-linter 2.17 and 2.18.** Its built-in contract types cannot express either new rule, so a Python project ships two of its own in `server/boundaries.py`. With outside packages included, the import graph holds the standard library among them (Grimp 3.21), and the built-in types cannot leave it out. For front doors, the closest built-in (`forbidden` with wildcards) works in 2.17 but not in 2.18, which changed how overlapping modules are treated.
- **CQ-6 in Python** now runs `lint-imports --contract core-inward`, so each question reports its own failures.
- **pytest.** The live swap tests carry the `contract_live` marker, and `addopts` leaves them out of the normal run. `addopts` also sets `--import-mode=importlib`, so a swap test may share its file name with another test; RE-2's `--collect-only` count and mutmut 3.10.0 work with it (seen in runs with pytest 9.2.0).
- **dependency-cruiser 18.9.0.** Type-only imports count only with `tsPreCompilationDeps`. A package that names its files only in `exports` is found only with `enhancedResolveOptions`. An import that cannot be resolved has no npm type, so a separate rule (`couldNotResolve`) catches it.
- **Vite** fills in `import.meta.env` only where the code says `import.meta.env` itself, so the web settings adapter reads it in one expression. The web live swap tests run in Vitest's `contract-live` mode with `describe.runIf`; this is a convention, not registered in any settings file, while Python registers its marker.
- **semgrep 1.188.0.** An exclude glob with a slash in the middle is anchored at the git repo's root, so the settings adapter's exclude starts with `**/`.

## Why
- The machine enforces the rules, so nobody has to remember them (principle 7).
- No new tool or package: import-linter, dependency-cruiser and semgrep were already pinned and publisher-checked.
- Failing by default means a new library cannot slip in just because nobody listed it.

## Consequences
- Swapping an outside service means writing one new adapter and changing one line of wiring; the swap tests say when it is done.
- A new full project starts with ports, an adapters folder, a settings adapter and the three new boundary checks. A new small tool starts with a settings module and the SE-7 check.
- Each adapter costs a stand-in and swap tests.
- Python projects now own two contract types that a future import-linter version could break.
- Changing the settings of a new check is a careful change. A new project's map lists those files, and the checker also treats `server/boundaries.py`, both `.semgrep/settings.yml` files and both `depcruise-*.json` files as guard rails in every project, so an upgraded project is covered once it has the new checker.
- Existing projects are not rewritten. `playbook audit` tells them they are behind and points to the changelog, and in a full project it reports a `docs/03-architecture.md` without an "Overall shape" section (EX-5); it does not add the new checks or check the other new questions itself. The changelog's "Upgrading" notes say what to do.

**Limits we disclose**
- An import whose name is worked out while the program runs (`importlib.import_module`, `await import(name)`) cannot be seen by these tools. Reviewers look for it.
- A database, file store or network service reached through the standard library or a global (`sqlite3`, `urllib`, `socket`, `fetch`, `localStorage`, `open`) cannot be seen either: the core may import the standard library, and globals need no import. It still goes in an adapter; reviewers check that.
- "A module never reads another module's database tables" is checked by reviewers only.
- The approved helper and screen-library lists are only as good as the owner's approvals.
- A library is not tied to one particular adapter; reviewers check that.
- The settings check misses a read that renames on the way, such as `const { env: e } = process`.
- The web outside-package check leaves out type declaration files (`.d.ts`), which hold no code that runs.
- It also fails on a bare import it cannot resolve, so a build plugin's virtual module (`virtual:…`, `~icons/…`) in screen code fails until the owner approves an exception.
- dependency-cruiser's exit code is its number of errors, so exactly 256 errors (or a multiple) would read as success in a shell. This applied to CQ-6 before this release and now applies to CQ-8 and CQ-9 too.

## Exit plan
Each new check can be replaced on its own: one profile's answer and its settings file. For import-linter, replacing it means rewriting the two contract types in the new tool; the planted-violation tests in `tests/test_samples.py` say when the replacement catches what the old one did.

## Revisit if
- A new import-linter version breaks the two contract types, or gains built-in types that can replace them.
- A check fails on ordinary code often enough that people ignore it.
- A project picks separate services and the rules inside each service are not enough.
- A real project's build shows a rule that costs more than it saves.

## Updates
