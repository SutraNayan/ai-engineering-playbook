# Astro profile: how an Astro site's code and pages are checked

For a site built with [Astro](https://astro.build/). A new project gets a `web/` folder with a first page, its settings and a first test. A **small** project runs only CQ-1, CQ-3, RE-2 and SE-7. A **full** project runs every row below.

| Question | The tool, in plain words | Who makes it | Pass mark | What it can't see |
|---|---|---|---|---|
| CQ-1 Style and formatting | Prettier lays out the code. ESLint finds common mistakes, also in `.astro` files: a picture nobody described, a visitor's text shown as page code, a setting read in the wrong place. stylelint keeps colours, fonts and spaces to the ones in `tokens.css` | Prettier team; ESLint team; ota-meshi, a community developer, for the Astro rules; stylelint team | No problems, not even a warning | Whether a page looks good |
| CQ-2 Names follow the standard | ESLint's naming rule for TypeScript | typescript-eslint team | No problems | None |
| CQ-3 Types are checked | `astro check`, strict: catches a value of the wrong kind, in the pages too | The Astro team; Microsoft | No errors | Kept below TypeScript 6.1 until the ESLint rules support it |
| CQ-4 Functions stay simple | ESLint counts the paths through each function | ESLint team | At most 10 | None |
| CQ-6 The rules depend on nothing around them | dependency-cruiser: fails if `core` uses `adapters`, `features`, `styles` or `pages` | Sander Verweij | No broken rule | None |
| CQ-8 Parts meet only through their front door | dependency-cruiser: fails if a file reaches inside another part instead of using its `index.ts` | Sander Verweij | No broken rule | None |
| CQ-9 Outside packages only in their adapter | dependency-cruiser: only `adapters` may use an outside package. Astro's own are allowed in the pages and features; you approve any other. ESLint checks the same in `.astro` files | Sander Verweij | No broken rule | A package whose name is worked out while the code runs |
| RE-2 Tests run, and cover enough | Vitest runs the tests of the rules and adapters | Vitest team | At least 80% of lines | `.astro` files are not counted: Astro calls its way to test one alone experimental. Playwright opens the pages instead |
| RE-3 The tests notice wrong code | Stryker makes small mistakes in the rules on purpose, and looks whether a test fails | Stryker Mutator team | At least 60% noticed | Runs weekly and before a release, because it is slow |
| RE-4 The approved journeys work | Playwright opens the built site in a real browser and clicks through it, on a desktop and a phone screen | Microsoft | Every journey passes | Starts with one journey, "the home screen opens". Add one for each you approve |
| RE-6 Each adapter has a stand-in | The playbook's own checker: fails if an adapter has no stand-in or no swap tests | The playbook | Nothing missing | The real service is tried only when you ask for it |
| SE-2 Unsafe code | semgrep, with its default rules and seven of the project's own (`.semgrep/safety.yml`): a visitor's text in a database question, run as a command, run as code or shown as page code, a badly kept password, and a connection that checks nothing | Semgrep Inc.; the playbook | Nothing found | A text put together in one place and used in another, a password scrambled in two steps, and a visitor's text in a name written in CAPITALS. **semgrep can't read `.astro` files**, so ESLint looks there, also in the `<script>` parts, for a visitor's text that runs or shows as page code |
| SE-7 Settings in one place | semgrep, with two rules of the project's own: settings are read in one file, and nothing that sounds like a secret gets a name starting with `PUBLIC_`, because Astro sends those to every visitor | Semgrep Inc. | Nothing found | A secret with an innocent name, such as `PUBLIC_APP_KEY` |
| SE-3 Packages with known holes | npm audit | npm (GitHub) | In what visitors use: none at all. In the tools: none that are high or critical | Holes nobody has reported yet |
| AC-1 Everyone can use it | axe looks for problems for people with disabilities, and a test uses the page with only the keyboard | Deque Systems | No problem found | axe finds only what a machine can test; a person checks the rest |
| PE-1 It is fast | Lighthouse loads the built pages three times, as a slow phone would | Google's Chrome team | First text within 1.8 s, main content within 2.5 s, at most 150 KB of scripts and 300 KB in all | Real visitors' phones |

**Your database:** this set has no check for one. If your site has a database, the `set-up-checks` skill suggests what fits.

**Before each commit:** CQ-1 and CQ-3. **Before each push and on GitHub:** everything.

**Setup:** `scripts/setup` installs the packages. The first time, it writes `web/package-lock.json`, the list of exact versions: commit it. You need Node.js 22 (22.23.4 or later), 24 (24.16.0 or later) or 26 (26.3.0 or later).

**Structured data for Google** (`set:html` with `JSON.stringify(data)`) is stopped too, because a text inside it can break out. Take the `<` out first, ask the owner, and put it in a small `.astro` file of its own, with the permission at the top:

```astro
---
/* eslint-disable astro/no-set-html-directive -- the < is taken out below */
const data = { name: "Studio" };
const text = JSON.stringify(data).replace(/</g, "\\u003c");
---

<script type="application/ld+json" is:inline set:html={text} />
```

**Two notes in `web/package.json`, under `overrides`:** one lets the accessibility rules work with the newest ESLint. The other asks for repaired versions of three small parts inside Astro that had known security holes on 2027-01-01. Take that one out when Astro brings them itself.

Who makes each tool, since when and how many people use it: `profile.toml`. Looked up on 2027-01-01.
