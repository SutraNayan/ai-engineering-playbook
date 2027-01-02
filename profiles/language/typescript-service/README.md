# TypeScript service profile: how a back end in TypeScript is checked

For a back end: what runs on a server, answers other programs and keeps the data. A new project gets a `server/` folder with its settings, a first address and its tests. A **small** project has no database and runs only CQ-1, CQ-3, RE-2 and SE-7. A **full** project uses [Postgres](https://www.postgresql.org/) and runs every row below.

**It chooses no web framework.** It starts with Node.js's own server. If you choose Hono, Fastify, Express or another one, it goes in `src/api`, and the `set-up-checks` skill says what checks it.

It can stand next to one of the web sets, but not next to the Python set: both put their code in `server/`.

| Question | The tool, in plain words | Who makes it | Pass mark | What it can't see |
|---|---|---|---|---|
| CQ-1 Style and formatting | Prettier lays out the code. ESLint finds common mistakes | Prettier team; ESLint team | No problems, not even a warning | None |
| CQ-2 Names follow the standard | ESLint's naming rule for TypeScript | typescript-eslint team | No problems | None |
| CQ-3 Types are checked | TypeScript, strict: catches a value of the wrong kind | Microsoft | No errors | Kept below TypeScript 6.1 until the ESLint rules support it |
| CQ-4 Functions stay simple | ESLint counts the paths through each function | ESLint team | At most 10 | None |
| CQ-6 The rules depend on nothing around them | dependency-cruiser: fails if `core` uses `adapters`, `actions`, `api` or `main.ts` | Sander Verweij | No broken rule | None |
| CQ-8 Parts meet only through their front door | dependency-cruiser: fails if a file reaches inside another part instead of using its `index.ts` | Sander Verweij | No broken rule | None |
| CQ-9 Outside packages only in their adapter | dependency-cruiser: only `adapters` and `api` may use an outside package. You approve any other | Sander Verweij | No broken rule | A package whose name is worked out while the code runs |
| RE-2 Tests run, and cover enough | Vitest runs the tests. They call the server's addresses, and ask a real Postgres that lives in memory (PGlite), with every change in `migrations/` made | Vitest team; Electric, a database company | At least 80% of lines | Two people changing the same thing at once: PGlite takes one question at a time. `main.ts` is not counted; the speed check runs it |
| RE-3 The tests notice wrong code | Stryker makes small mistakes in the rules on purpose, and looks whether a test fails | Stryker Mutator team | At least 60% noticed | Runs weekly and before a release, because it is slow |
| RE-6 Each adapter has a stand-in | The playbook's own checker: fails if an adapter has no stand-in or no swap tests | The playbook | Nothing missing | The real service is tried only when you ask for it |
| SE-2 Unsafe code and database changes | semgrep, with its default rules and seven of the project's own (`.semgrep/safety.yml`): a visitor's text in a database question, run as a command, run as code or shown as page code, a badly kept password, and a connection that checks nothing. Squawk stops a database change that would lock people out or lose data | Semgrep Inc.; the playbook; the Squawk team | Nothing found | A text put together in one place and used in another, a password scrambled in two steps, and a visitor's text in a name written in CAPITALS, and **who may see or change what**. A reviewer looks at both |
| SE-7 Settings in one place | semgrep, with a rule of the project's own: settings are read in one file | Semgrep Inc. | Nothing found | A read that renames on the way |
| SE-3 Packages with known holes | npm audit | npm (GitHub) | In what the server uses: none at all. In the tools: none that are high or critical | Holes nobody has reported yet |
| PE-1 It is fast | autocannon calls each address in `speed.json` for five seconds, as ten visitors at once | Matteo Collina, a Node.js developer | 39 of 40 answers within 0.2 s, and no errors | Your real server and real data. Add a line to `speed.json` for each address people wait for |

**Before each commit:** CQ-1 and CQ-3. **Before each push and on GitHub:** everything.

**Setup:** `scripts/setup` installs the packages. The first time, it writes `server/package-lock.json`, the list of exact versions: commit it. You need Node.js 22 (22.22.2 or later), 24 (24.15.0 or later) or 26.

Who makes each tool, since when and how many people use it: `profile.toml`. Looked up on 2027-01-01.
