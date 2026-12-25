# ADR-0015: The TypeScript web and web app profiles

- **Status:** Accepted
- **Date:** 2026-12-08
- **Decided by:** Owner, from the two one-page profile summaries Claude proposed ("Go with the recommendation")

## Context
ADR-0013 says the owner approves each profile before its first use, from a one-page plain-words summary. Release 1's next two profiles are `profiles/language/typescript-web` (the code of a web front end, in `web/`) and `profiles/product/web-app` (the screens; it requires typescript-web). The summaries are `profiles/language/typescript-web/README.md` and `profiles/product/web-app/README.md`. Each tool's publisher was checked on 2026-12-08 (publisher, source repo, age, usage), and the records are in each `profile.toml`.

Most tools were already chosen in Maya: ESLint, TypeScript, Vitest, Playwright with axe-core, Lighthouse CI, semgrep, npm audit and Vite. typescript-eslint is used in the portfolio. Five were new to the owner: Prettier, dependency-cruiser, Stryker, stylelint, and the two stylelint plugins behind the design-token rule. The settings carried over from ADR-0014 were a nightly mutation check with a proposed 60% pass mark, a pinned semgrep, and Dependabot off for packages.

Building and running the profiles turned up five things that needed a decision:
- `npm audit` fails today on holes in development tools that the owner cannot fix.
- The newest TypeScript (7) is not yet supported by typescript-eslint.
- semgrep's TypeScript rules are weak.
- The token rule cannot sensibly check every size.
- The profile format needed two small additions.

## Options considered
1. **Approve both summaries as written, with the recommended settings below.** Good: the profiles can be used at once, and every looser setting is stated in the summary with its reason. Bad: SE-3 is looser than Python's audit for now, and some numbers (the 60% mark, the size budgets) have no real scores behind them yet.
2. **Make SE-3 as strict as Python's: any known hole in any package fails.** Good: one rule for both languages. Bad: on 2026-12-08 every change would fail on three moderate holes in development tools. One of them has no fix, so the owner could not make the check pass.
3. **Leave out the new tools and record gaps for their questions** (code layout, mutation testing, the token rule). Good: fewer publishers to trust. Bad: CQ-6 and RE-3 stay open for TypeScript, and design tokens are checked only by review.

## Decision table
| | Prettier (CQ-1) | dependency-cruiser (CQ-6) | Stryker (RE-3) | stylelint and two token plugins (web-app CQ-1) | Without them |
|---|---|---|---|---|---|
| Solves which requirements | CQ-1: one layout for all code | CQ-6: the core imports nothing from outer layers | RE-3: mutation testing proves the tests catch bugs | CQ-1 for stylesheets, plus the token rule: colours, fonts and spacing come from `tokens.css` | Questions stay open, recorded as gaps |
| Pros | No style debates; ESLint is left to find mistakes | One rule in `.dependency-cruiser.json`; names the import that broke it | Shows whether the tests notice a changed rule, not only whether code ran | Any colour written out anywhere outside `tokens.css` fails, including in shadows, gradients and `var()` fallbacks | Nothing to install |
| Cons | One more development package | One more development package | Slow, so it runs nightly and before releases; no pass mark of its own, so the check reads its report | Two small plugins from small publishers; widths and positions are not checked | Layout, test strength and tokens are checked only by review |
| Cost per month | $0 | $0 | $0, plus nightly CI minutes | $0 | $0 |
| Setup and learning effort | None: it rewrites the code | Low | Low; passes without a score until the core has code | Low; add a token to `tokens.css` first, then use it | None |
| How hard to swap out later | Easy | Easy: one command and one settings file | Easy: one command and one settings file | Easy: one settings file | Not applicable |
| Who publishes it, how mature | Prettier team, since 2016; about 793 million downloads a month | Sander Verweij, since 2016; about 41 million a month | Stryker Mutator team, since 2016; about 32 million a month | stylelint team, since 2014, about 60 million a month; plugins by Andreas Deuschlinger (since 2016) and the csstools group (since 2018) | Not applicable |
| Risks | Low | Low | Survivors may need tests written in a new way | A plugin falls behind stylelint (one already has: version 7.0.0 needs a stylelint that does not exist yet) | Broken layers, weak tests or stray colours go unnoticed |
| **Recommended** | Yes | Yes | Yes | Yes | No |
| **Owner picked, and why** (the owner's words) | Approved: "Go with the recommendation" | Approved | Approved, pass mark 60% | Approved | Not picked |

## Decision
Both profiles are approved as written, with the recommended settings:

1. **New tools approved:** Prettier, dependency-cruiser, Stryker, stylelint, and its two token plugins (stylelint-declaration-strict-value and stylelint-value-no-unknown-custom-properties).
2. **The Stryker (RE-3) pass mark is 60%** of changes caught, as for Python. It is revisited together with Python's after the first new project.
3. **SE-3 is accepted as built:** `npm audit --omit=dev && npm audit --audit-level=high`. Code that ships to visitors fails on any known hole; development tools fail only on high or critical ones.
4. **PE-1 budgets:** Google's "good" marks (first text within 1.8 s, main content within 2.5 s, blocked time under 200 ms, layout shift at most 0.1), plus at most 300 KB in all and 150 KB of scripts. Kept as set.
5. **TypeScript is held at 6** (6.0.3) until typescript-eslint supports 7.
6. **semgrep `p/typescript` is accepted as a backstop** despite weak rules: a test with a plain `eval` was not flagged. Types, ESLint and reviews do most of the work.
7. **The token rule leaves widths and positions unchecked.** It checks spacing on margin, padding and gap only.
8. **Two profile-format changes**, needed by this task:
   - A `ci_setup` step can pass inputs to its action, to pin Node.js 26 in CI through actions/setup-node. Unknown keys in a step are refused, and two profiles giving one action different pins or inputs is an error.
   - An answer can carry `min_size = "full"` (full projects only). It is refused where it would leave a required question unanswered for small projects.

CI runs Node.js 26, the Active LTS release. The local floor follows the tools' own engines, Node.js 22.22.2, 24.15.0 or 26 and later, as the typescript-web summary records.

## Why
The owner approved both summaries on 2026-12-08 with "Go with the recommendation".

- **SE-3:** on 2026-12-08 Stryker and Lighthouse CI bring three moderate holes in development tools, and one of them has no fix. A check that fails on them would block every change on something the owner cannot fix. Holes in code that ships stay strict.
- **The 60% mark and the size budgets:** they have no real scores behind them yet, so they are revisited once the first new project shows numbers.
- **TypeScript 6:** typescript-eslint 8.75.0 supports TypeScript below 6.1.0 only, and the naming check (CQ-2) depends on it.
- **semgrep:** it is kept because it costs nothing and may catch a risky library call.
- **Widths and positions:** checking them would flag ordinary layout values.
- **The format changes:** setup-node cannot pin a Node version without an input. Without an answer that applies to full projects only, web-app's stylesheet check would run in small projects, which have no stylesheets.

## Consequences
- `playbook init --language typescript-web` gives a small project `web/src/rules.ts` and a first test (CQ-1, CQ-3 and RE-2). A full project gets the four folders `web/src/{core,api,features,styles}` and every check in the summary.
- `--product web-app` adds the first screen, the design tokens, Playwright, axe, Lighthouse CI and stylelint, for full projects only.
- The first `scripts/setup` writes `web/package-lock.json`, which the owner commits. After that, `web/package.json` and the lock file hold every version, and versions change by hand. Nothing proposes npm updates in Release 1.
- The profile format now has `ci_setup` steps with `with` inputs and answers with `min_size`. Both are described in the docstring of `tools/playbook_tools/profiles.py`; the inputs also in `docs/learn/ai-tool-adapters.md`.
- The repo's own tests now need Node.js, npm and access to the npm registry, because they run the real stylelint rule.
- The semgrep check needs semgrep.dev to be reachable.

## Revisit if
- The first new project shows mutation scores far from 60% (together with Python's mark, ADR-0014).
- The first new project ships real packages to visitors: the strict half of SE-3 then applies to them automatically. Revisit whether development tools should be strict too.
- The first new project shows real page sizes and speeds, against the 300 KB and 150 KB budgets.
- typescript-eslint supports TypeScript 7.
- semgrep publishes stronger TypeScript rules, or a better scanner appears.
- Widths or positions drift from the design in review often enough to need a check.
- Release 2 starts: Dependabot for npm packages.

## Updates
None yet.
