# Plain JavaScript profile: how a site in HTML, CSS and JavaScript is checked

For a site with no framework and nothing to build: the folder `web/src` is the site, ready to put online. A new project gets a first page, its settings and a first test. A **small** project runs only CQ-1, CQ-3 and RE-2. A **full** project runs every row below.

| Question | The tool, in plain words | Who makes it | Pass mark | What it can't see |
|---|---|---|---|---|
| CQ-1 Style and formatting | Prettier lays out the code. ESLint finds common mistakes. html-validate finds broken HTML, and outside code without a fingerprint. stylelint keeps colours, fonts and spaces to the ones in `tokens.css` | Prettier team; ESLint team; David Sveningsson, for html-validate; stylelint team | No problems, not even a warning | Whether a page looks good |
| CQ-2 Names follow the standard | typescript-eslint's naming rule | typescript-eslint team | No problems | None |
| CQ-3 Types are checked | TypeScript reads the plain JavaScript and catches a value of the wrong kind. Comments say what each value is | Microsoft | No errors | Kept below TypeScript 6.1 until the ESLint rules support it |
| CQ-4 Functions stay simple | ESLint counts the paths through each function | ESLint team | At most 10 | None |
| CQ-6 The rules depend on nothing around them | dependency-cruiser: fails if `core` uses `adapters`, `features`, `styles` or `main.js` | Sander Verweij | No broken rule | None |
| CQ-8 Parts meet only through their front door | dependency-cruiser: fails if a file reaches inside another part instead of using its `index.js` | Sander Verweij | No broken rule | None |
| CQ-9 Outside code only in its adapter | dependency-cruiser: only `adapters` may load code from another address or a package | Sander Verweij | No broken rule | An address that is worked out while the code runs |
| RE-2 Tests run, and cover enough | Vitest runs the tests. They run in jsdom, a stand-in for the browser | Vitest team; the jsdom project | At least 80% of lines | `main.js` is not counted: it only starts the features. Playwright opens the page instead |
| RE-3 The tests notice wrong code | Stryker makes small mistakes in the rules on purpose, and looks whether a test fails | Stryker Mutator team | At least 60% noticed | Runs weekly and before a release, because it is slow |
| RE-4 The approved journeys work | Playwright opens the site in a real browser and clicks through it, on a desktop and a phone screen | Microsoft | Every journey passes | Starts with one journey, "the home screen opens". Add one for each you approve |
| RE-6 Each adapter has a stand-in | The playbook's own checker: fails if an adapter has no stand-in or no swap tests | The playbook | Nothing missing | The real service is tried only when you ask for it |
| SE-2 Unsafe code | semgrep, with its default rules and seven of the project's own (`.semgrep/safety.yml`): a visitor's text run as code or shown as page code, code written inside an HTML page (put it in a `.js` file, where the checks can read it), and four holes that matter once there is a server | Semgrep Inc.; the playbook | Nothing found | A text put together in one place and used in another, a password scrambled in two steps, and a visitor's text in a name written in CAPITALS. A reviewer looks for that |
| SE-7 Settings in one place | No check | Not applicable | Not applicable | A page without a build step has no settings to read. **Nothing secret can be in it:** every visitor can read all of its files. A service with a secret key needs a small server in between |
| SE-3 Packages with known holes | npm audit | npm (GitHub) | None that are high or critical. Visitors get none of these packages: they are all tools | Holes nobody has reported yet |
| AC-1 Everyone can use it | axe looks for problems for people with disabilities, and a test uses the page with only the keyboard | Deque Systems | No problem found | axe finds only what a machine can test; a person checks the rest |
| PE-1 It is fast | Lighthouse loads the pages three times, as a slow phone would | Google's Chrome team | First text within 1.8 s, main content within 2.5 s, at most 150 KB of scripts and 300 KB in all | Real visitors' phones |

**Before each commit:** CQ-1 and CQ-3. **Before each push and on GitHub:** everything.

**Setup:** `scripts/setup` installs the packages. The first time, it writes `web/package-lock.json`, the list of exact versions: commit it. You need Node.js 22 (22.22.2 or later), 24 (24.15.0 or later) or 26.

Who makes each tool, since when and how many people use it: `profile.toml`. Looked up on 2027-01-01.
