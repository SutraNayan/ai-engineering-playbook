# What to check for each technology, and why

Find what you build with, and see what should check it. Your AI tool uses the same guide: the `set-up-checks` skill reads your project and shows you only the parts you need.

- **Nothing here is installed by itself.** You say yes first.
- **Something missing?** The skill looks it up on the makers' own pages. It never skips it in silence.
- **"No good tool" is a fine answer,** with what to do instead.
- Every language also gets the basics: no passwords in the code, and tests before anything is merged.

The rules in `playbook/` name no technology: this guide is only a list to look things up in. It never counts for or against a choice.

This page is made from `technologies.toml` and `tools.toml`, next to it. Change those, then run `playbook generate`.

<!-- generated:technologies -->
## Languages

### TypeScript

The ready-made set `typescript-web` has these, each tested with a planted mistake. [Official page](https://www.typescriptlang.org/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [Prettier](https://prettier.io/) | the Prettier team | Keeps the code tidy, so the next person or AI can read it |
| Is the code tidy? | [ESLint](https://eslint.org/) | the ESLint team (OpenJS Foundation) | Catches common mistakes before they run |
| Is every value the right kind? | [TypeScript](https://www.typescriptlang.org/) | Microsoft | Catches a value of the wrong kind, like text where a price belongs |
| Does it still work? | [Vitest](https://vitest.dev/) | the Vitest team | Tells you when a change breaks something that worked |
| Is the code safe? | [semgrep](https://semgrep.dev/) | Semgrep Inc. | Finds common unsafe patterns |
| Are the packages safe? | [npm audit](https://docs.npmjs.com/cli/commands/npm-audit) | npm (GitHub) | Finds packages with known security holes |

**semgrep:** Use its default set (p/default). Its small sets for one language missed most of the security holes tried on them on 2027-01-01. For JavaScript and TypeScript, add the playbook's own rules: `.semgrep/safety.yml` in a ready-made set.

### JavaScript

The ready-made set `javascript-site` has these, each tested with a planted mistake. [Official page](https://developer.mozilla.org/en-US/docs/Web/JavaScript).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [Prettier](https://prettier.io/) | the Prettier team | Keeps the code tidy |
| Is the code tidy? | [ESLint](https://eslint.org/) | the ESLint team (OpenJS Foundation) | Catches common mistakes before they run |
| Is every value the right kind? | [TypeScript](https://www.typescriptlang.org/) | Microsoft | Can read plain JavaScript too, and catches a value of the wrong kind |
| Does it still work? | [Vitest](https://vitest.dev/) | the Vitest team | Tells you when a change breaks something that worked |
| Is the code safe? | [semgrep](https://semgrep.dev/) | Semgrep Inc. | Finds common unsafe patterns |
| Are the packages safe? | [npm audit](https://docs.npmjs.com/cli/commands/npm-audit) | npm (GitHub) | Finds packages with known security holes |

**semgrep:** Use its default set (p/default). Its small sets for one language missed most of the security holes tried on them on 2027-01-01. For JavaScript and TypeScript, add the playbook's own rules: `.semgrep/safety.yml` in a ready-made set.

### Python

The ready-made set `python-service` has these, each tested with a planted mistake. [Official page](https://docs.python.org/3/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [ruff](https://docs.astral.sh/ruff/) | Astral | Keeps the code tidy and catches common mistakes |
| Is every value the right kind? | [pyright](https://microsoft.github.io/pyright/) | Microsoft | Catches a value of the wrong kind |
| Does it still work? | [pytest](https://docs.pytest.org/) | the pytest team | Tells you when a change breaks something that worked |
| Is the code safe? | [semgrep](https://semgrep.dev/) | Semgrep Inc. | Finds common unsafe patterns |
| Are the packages safe? | [pip-audit](https://pypi.org/project/pip-audit/) | the Python Packaging Authority | Finds packages with known security holes |

**semgrep:** Use its default set (p/default). Its small sets for one language missed most of the security holes tried on them on 2027-01-01. For JavaScript and TypeScript, add the playbook's own rules: `.semgrep/safety.yml` in a ready-made set.

### Go

Tried on 2027-01-01 in a small project, with a planted mistake for each kind of check. [Official page](https://go.dev/doc/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [golangci-lint](https://golangci-lint.run/) | the golangci team | Runs many small checks at once |
| Is every value the right kind? | [go vet](https://pkg.go.dev/cmd/vet) | Google's Go team | Comes with Go, and finds suspicious code |
| Does it still work? | [go test](https://pkg.go.dev/testing) | Google's Go team | Comes with Go |
| Are the packages safe? | [govulncheck](https://go.dev/doc/tutorial/govulncheck) | Google's Go team | Tells you only about security holes your code really reaches |
| Is the code safe? | [semgrep](https://semgrep.dev/) | Semgrep Inc. | Finds common unsafe patterns |

**semgrep:** Use its default set (p/default). Its small sets for one language missed most of the security holes tried on them on 2027-01-01. For JavaScript and TypeScript, add the playbook's own rules: `.semgrep/safety.yml` in a ready-made set.

### Rust

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://www.rust-lang.org/learn).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [Clippy](https://doc.rust-lang.org/clippy/) | the Rust project | Comes with Rust, and finds common mistakes |
| Does it still work? | [cargo test](https://doc.rust-lang.org/cargo/commands/cargo-test.html) | the Rust project | Comes with Rust |
| Are the packages safe? | [cargo-audit](https://rustsec.org/) | the RustSec project | Finds packages with known security holes |
| Is the code safe? | [semgrep](https://semgrep.dev/) | Semgrep Inc. | Finds common unsafe patterns |

**semgrep:** Use its default set (p/default). Its small sets for one language missed most of the security holes tried on them on 2027-01-01. For JavaScript and TypeScript, add the playbook's own rules: `.semgrep/safety.yml` in a ready-made set.

### Java

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://dev.java/learn/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [Checkstyle](https://checkstyle.org/) | the Checkstyle team | Keeps the code tidy |
| Is it simple enough? | [SpotBugs](https://spotbugs.github.io/) | the SpotBugs team | Finds patterns that are usually bugs |
| Does it still work? | [JUnit](https://junit.org/) | the JUnit team | Tells you when a change breaks something that worked |
| Is the code safe? | [semgrep](https://semgrep.dev/) | Semgrep Inc. | Finds common unsafe patterns |

**semgrep:** Use its default set (p/default). Its small sets for one language missed most of the security holes tried on them on 2027-01-01. For JavaScript and TypeScript, add the playbook's own rules: `.semgrep/safety.yml` in a ready-made set.

**No good tool:** We have not chosen a tool for known holes in packages yet. Look one up when you start.

### PHP

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://www.php.net/manual/en/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [Laravel Pint](https://laravel.com/docs/pint) | the Laravel team | Keeps the code tidy, and comes with Laravel |
| Is every value the right kind? | [PHPStan](https://phpstan.org/) | Ondřej Mirtes | Finds bugs without running the code |
| Does it still work? | [PHPUnit](https://phpunit.de/) | Sebastian Bergmann | Tells you when a change breaks something that worked |
| Are the packages safe? | [composer audit](https://getcomposer.org/doc/03-cli.md) | the Composer team | Comes with Composer, and finds packages with known security holes |
| Is the code safe? | [semgrep](https://semgrep.dev/) | Semgrep Inc. | Finds common unsafe patterns |

**semgrep:** Use its default set (p/default). Its small sets for one language missed most of the security holes tried on them on 2027-01-01. For JavaScript and TypeScript, add the playbook's own rules: `.semgrep/safety.yml` in a ready-made set.

### Ruby

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://www.ruby-lang.org/en/documentation/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [RuboCop](https://rubocop.org/) | the RuboCop team | Keeps the code tidy and catches common mistakes |
| Does it still work? | [Rails's own tests](https://guides.rubyonrails.org/testing.html) | the Rails team | Comes with Rails. Without Rails, use the minitest it is built on |
| Is the code safe? | [Brakeman](https://brakemanscanner.org/) | Justin Collins | Finds security holes in Rails apps |
| Are the packages safe? | [bundler-audit](https://rubygems.org/gems/bundler-audit) | the rubysec group | Finds packages with known security holes |

**No good tool:** Ruby has no check for the kinds of values that most projects use. The tests carry that.

### C#

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://learn.microsoft.com/en-us/dotnet/csharp/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [dotnet format](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-format) | Microsoft | Comes with .NET, and keeps the code tidy |
| Is it simple enough? | [.NET's own code analysis](https://learn.microsoft.com/en-us/dotnet/fundamentals/code-analysis/overview) | Microsoft | Comes with .NET, and finds common mistakes |
| Does it still work? | [dotnet test](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-test) | Microsoft | Comes with .NET |
| Are the packages safe? | [dotnet package list](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-package-list) | Microsoft | Can list packages with known security holes |
| Is the code safe? | [semgrep](https://semgrep.dev/) | Semgrep Inc. | Finds common unsafe patterns |

**semgrep:** Use its default set (p/default). Its small sets for one language missed most of the security holes tried on them on 2027-01-01. For JavaScript and TypeScript, add the playbook's own rules: `.semgrep/safety.yml` in a ready-made set.

## Front end

### HTML

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://developer.mozilla.org/en-US/docs/Web/HTML).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [html-validate](https://html-validate.org/) | David Sveningsson | Finds broken pages that a browser hides from you |
| Do the screens work? | [Playwright](https://playwright.dev/) | Microsoft | Clicks through the pages like a visitor |
| Can everyone use it? | [axe](https://www.deque.com/axe/) | Deque Systems | Finds common problems for people with disabilities |
| Is it fast? | [Lighthouse](https://github.com/GoogleChrome/lighthouse-ci) | Google's Chrome team | Catches slow pages |

### CSS

The ready-made set `web-app` has these, each tested with a planted mistake. [Official page](https://developer.mozilla.org/en-US/docs/Web/CSS).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [stylelint](https://stylelint.io/) | the stylelint team | Finds mistakes in the styles, and colours outside your design |

**No good tool:** Nothing checks that a page looks right. Look at it, or compare screenshots.

### React

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://react.dev/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [React's hooks rules](https://react.dev/reference/eslint-plugin-react-hooks) | Meta, who make React | Catches the mistakes that make a screen freeze or show old data |
| Does it still work? | [Testing Library](https://testing-library.com/) | the Testing Library team | Tests a part of the screen the way a person uses it |
| Do the screens work? | [Playwright](https://playwright.dev/) | Microsoft | Clicks through the screens in a real browser |
| Can everyone use it? | [axe](https://www.deque.com/axe/) | Deque Systems | Finds common problems for people with disabilities |
| Are the packages safe? | [npm audit](https://docs.npmjs.com/cli/commands/npm-audit) | npm (GitHub) | Finds packages with known security holes |

### Next.js

The ready-made set `nextjs` has these, each tested with a planted mistake. [Official page](https://nextjs.org/docs/app/guides/testing).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [Next.js's ESLint rules](https://nextjs.org/docs/app/api-reference/config/eslint) | Vercel, who make Next.js | Catches what makes Next.js pages slow or broken |
| Is every value the right kind? | [TypeScript](https://www.typescriptlang.org/) | Microsoft | Catches a value of the wrong kind |
| Does it still work? | [Vitest](https://vitest.dev/) | the Vitest team | Tests the rules and the simple parts of a screen |
| Do the screens work? | [Playwright](https://playwright.dev/) | Microsoft | The Next.js guide's own advice for parts that load data on the server |
| Is it fast? | [Lighthouse](https://github.com/GoogleChrome/lighthouse-ci) | Google's Chrome team | Catches slow pages |
| Are the packages safe? | [npm audit](https://docs.npmjs.com/cli/commands/npm-audit) | npm (GitHub) | Finds packages with known security holes |

**No good tool:** Semgrep's own set for Next.js is empty today, so a reviewer looks at what the server sends to the browser.

### Astro

The ready-made set `astro` has these, each tested with a planted mistake. [Official page](https://docs.astro.build/en/guides/testing/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is every value the right kind? | [astro check](https://docs.astro.build/en/reference/cli-reference/) | the Astro team | Reads the .astro files, which other tools can't |
| Is the code tidy? | [Astro's ESLint rules](https://ota-meshi.github.io/eslint-plugin-astro/) | ota-meshi, a community developer | Catches mistakes in .astro files, missing picture descriptions too |
| Do the screens work? | [Playwright](https://playwright.dev/) | Microsoft | Clicks through the built site |
| Is it fast? | [Lighthouse](https://github.com/GoogleChrome/lighthouse-ci) | Google's Chrome team | Catches slow pages |
| Are the packages safe? | [npm audit](https://docs.npmjs.com/cli/commands/npm-audit) | npm (GitHub) | Finds packages with known security holes |

### Vue

Tried on 2027-01-01 in a small project, with planted mistakes. Playwright and axe were tried on other sites. [Official page](https://vuejs.org/guide/scaling-up/testing.html).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [Vue's ESLint rules](https://eslint.vuejs.org/) | the Vue team | Catches mistakes in .vue files. Let its warnings count too: one is a visitor's text shown as page code |
| Is every value the right kind? | [vue-tsc](https://vuejs.org/guide/typescript/overview.html) | the Vue team | Reads the .vue files, which plain TypeScript can't |
| Does it still work? | [Vue Test Utils](https://test-utils.vuejs.org/) | the Vue team | Tests one part of the screen |
| Do the screens work? | [Playwright](https://playwright.dev/) | Microsoft | Clicks through the screens in a real browser |
| Can everyone use it? | [axe](https://www.deque.com/axe/) | Deque Systems | Finds common problems for people with disabilities |
| Are the packages safe? | [npm audit](https://docs.npmjs.com/cli/commands/npm-audit) | npm (GitHub) | Finds packages with known security holes |

### Nuxt

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://nuxt.com/docs/getting-started/testing).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [Nuxt's ESLint rules](https://eslint.nuxt.com/) | the Nuxt team | Knows how a Nuxt project is laid out |
| Does it still work? | [Nuxt Test Utils](https://nuxt.com/docs/getting-started/testing) | the Nuxt team | Tests parts that need Nuxt around them |
| Is every value the right kind? | [vue-tsc](https://vuejs.org/guide/typescript/overview.html) | the Vue team | Reads the .vue files |
| Do the screens work? | [Playwright](https://playwright.dev/) | Microsoft | Clicks through the screens in a real browser |
| Are the packages safe? | [npm audit](https://docs.npmjs.com/cli/commands/npm-audit) | npm (GitHub) | Finds packages with known security holes |

### Svelte

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://svelte.dev/docs/svelte/testing).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is every value the right kind? | [svelte-check](https://svelte.dev/docs/cli/sv-check) | the Svelte team | Reads the .svelte files, and finds unused styles and missing picture descriptions |
| Is the code tidy? | [Svelte's ESLint rules](https://sveltejs.github.io/eslint-plugin-svelte/) | the Svelte team | Catches mistakes in .svelte files |
| Does it still work? | [Vitest](https://vitest.dev/) | the Vitest team | The Svelte guide's own choice for tests |
| Do the screens work? | [Playwright](https://playwright.dev/) | Microsoft | Clicks through the screens in a real browser |
| Are the packages safe? | [npm audit](https://docs.npmjs.com/cli/commands/npm-audit) | npm (GitHub) | Finds packages with known security holes |

### Angular

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://angular.dev/guide/testing).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Does it still work? | [Angular's own test command](https://angular.dev/guide/testing) | Google, who make Angular | Comes with Angular, and tests parts of the screen |
| Is the code tidy? | [Angular's ESLint rules](https://www.npmjs.com/package/angular-eslint) | the angular-eslint team | Catches mistakes in the code and the templates |
| Do the screens work? | [Playwright](https://playwright.dev/) | Microsoft | Clicks through the screens in a real browser |
| Can everyone use it? | [axe](https://www.deque.com/axe/) | Deque Systems | Finds common problems for people with disabilities |
| Are the packages safe? | [npm audit](https://docs.npmjs.com/cli/commands/npm-audit) | npm (GitHub) | Finds packages with known security holes |

### Tailwind

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://tailwindcss.com/docs/editor-setup).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [Tailwind's Prettier plugin](https://tailwindcss.com/docs/editor-setup) | Tailwind Labs | Keeps the long lists of classes in one order, so they can be read |

**No good tool:** No tool from Tailwind's makers checks that you stay inside your design. A reviewer looks for made-up sizes and colours.

## Back end

### Express

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://expressjs.com/en/advanced/best-practice-security.html).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Does it still work? | [supertest](https://www.npmjs.com/package/supertest) | the ladjs community | Calls each address and checks the answer, without starting a server |
| Is the code safe? | [semgrep](https://semgrep.dev/) | Semgrep Inc. | Has a rule set just for Express |
| Is it fast? | [autocannon](https://www.npmjs.com/package/autocannon) | Matteo Collina | Measures how fast the server answers when it is busy |
| Are the packages safe? | [npm audit](https://docs.npmjs.com/cli/commands/npm-audit) | npm (GitHub) | Finds packages with known security holes |

**semgrep:** Use its default set (p/default). Its small sets for one language missed most of the security holes tried on them on 2027-01-01. For JavaScript and TypeScript, add the playbook's own rules: `.semgrep/safety.yml` in a ready-made set.

### Fastify

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://fastify.dev/docs/latest/Guides/Testing/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Does it still work? | [Vitest](https://vitest.dev/) | the Vitest team | Fastify can call its own addresses in a test, so nothing else is needed |
| Is the code safe? | [semgrep](https://semgrep.dev/) | Semgrep Inc. | Finds common unsafe patterns |
| Is it fast? | [autocannon](https://www.npmjs.com/package/autocannon) | Matteo Collina | Measures how fast the server answers when it is busy |
| Are the packages safe? | [npm audit](https://docs.npmjs.com/cli/commands/npm-audit) | npm (GitHub) | Finds packages with known security holes |

**semgrep:** Use its default set (p/default). Its small sets for one language missed most of the security holes tried on them on 2027-01-01. For JavaScript and TypeScript, add the playbook's own rules: `.semgrep/safety.yml` in a ready-made set.

### Hono

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://hono.dev/docs/guides/testing).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Does it still work? | [Vitest](https://vitest.dev/) | the Vitest team | Hono can call its own addresses in a test, so nothing else is needed |
| Is the code safe? | [semgrep](https://semgrep.dev/) | Semgrep Inc. | Finds common unsafe patterns |
| Is it fast? | [autocannon](https://www.npmjs.com/package/autocannon) | Matteo Collina | Measures how fast the server answers when it is busy |
| Are the packages safe? | [npm audit](https://docs.npmjs.com/cli/commands/npm-audit) | npm (GitHub) | Finds packages with known security holes |

**semgrep:** Use its default set (p/default). Its small sets for one language missed most of the security holes tried on them on 2027-01-01. For JavaScript and TypeScript, add the playbook's own rules: `.semgrep/safety.yml` in a ready-made set.

### NestJS

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://docs.nestjs.com/fundamentals/testing).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Does it still work? | [Nest's testing tools](https://docs.nestjs.com/fundamentals/testing) | the NestJS team | Starts only the part you want to test |
| Does it still work? | [supertest](https://www.npmjs.com/package/supertest) | the ladjs community | Calls each address and checks the answer |
| Is the code safe? | [semgrep](https://semgrep.dev/) | Semgrep Inc. | Finds common unsafe patterns |
| Is it fast? | [autocannon](https://www.npmjs.com/package/autocannon) | Matteo Collina | Measures how fast the server answers when it is busy |
| Are the packages safe? | [npm audit](https://docs.npmjs.com/cli/commands/npm-audit) | npm (GitHub) | Finds packages with known security holes |

**semgrep:** Use its default set (p/default). Its small sets for one language missed most of the security holes tried on them on 2027-01-01. For JavaScript and TypeScript, add the playbook's own rules: `.semgrep/safety.yml` in a ready-made set.

### FastAPI

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://fastapi.tiangolo.com/tutorial/testing/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Does it still work? | [FastAPI's test client](https://fastapi.tiangolo.com/tutorial/testing/) | the FastAPI team | Calls each address and checks the answer |
| Is every value the right kind? | [pyright](https://microsoft.github.io/pyright/) | Microsoft | FastAPI works from the kinds of values, so a wrong one matters more |
| Is it fast? | [autocannon](https://www.npmjs.com/package/autocannon) | Matteo Collina | Measures how fast the server answers when it is busy |

### Django

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://docs.djangoproject.com/en/stable/howto/deployment/checklist/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code safe? | [Django's own checks](https://docs.djangoproject.com/en/stable/howto/deployment/checklist/) | the Django team | Finds settings that are not safe for a live site |
| Does it still work? | [pytest-django](https://pypi.org/project/pytest-django/) | the pytest-dev community | Tests with a database that is thrown away afterwards |
| Is the code safe? | [semgrep](https://semgrep.dev/) | Semgrep Inc. | Has a rule set just for Django |

**semgrep:** Use its default set (p/default). Its small sets for one language missed most of the security holes tried on them on 2027-01-01. For JavaScript and TypeScript, add the playbook's own rules: `.semgrep/safety.yml` in a ready-made set.

### Flask

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://flask.palletsprojects.com/en/stable/testing/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Does it still work? | [Flask's test client](https://flask.palletsprojects.com/en/stable/testing/) | the Pallets team | Calls each address and checks the answer |
| Is the code safe? | [semgrep](https://semgrep.dev/) | Semgrep Inc. | Has a rule set just for Flask |

**semgrep:** Use its default set (p/default). Its small sets for one language missed most of the security holes tried on them on 2027-01-01. For JavaScript and TypeScript, add the playbook's own rules: `.semgrep/safety.yml` in a ready-made set.

## Data

### SQL

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://docs.sqlfluff.com/en/stable/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [SQLFluff](https://docs.sqlfluff.com/en/stable/) | the SQLFluff community | Keeps the database code readable and finds mistakes |
| Is the code safe? | [semgrep](https://semgrep.dev/) | Semgrep Inc. | Has a rule set for the trick of sneaking commands into a database question |

**semgrep:** Use its default set (p/default). Its small sets for one language missed most of the security holes tried on them on 2027-01-01. For JavaScript and TypeScript, add the playbook's own rules: `.semgrep/safety.yml` in a ready-made set.

### Postgres

The ready-made set `typescript-service` has these, each tested with a planted mistake. [Official page](https://www.postgresql.org/docs/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Does it still work? | [PGlite](https://pglite.dev/docs/) | Electric | A real Postgres inside the tests, with nothing to install |
| Is the data safe? | [Squawk](https://squawkhq.com/docs/) | the Squawk team | Stops a database change that would lock or lose data |

**No good tool:** PGlite is for JavaScript and TypeScript. In another language, test against a real Postgres.

### SQLite

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://www.sqlite.org/docs.html).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Does it still work? | [The playbook's own checks](https://github.com/SutraNayan/ai-engineering-playbook) | this playbook | Test against a real SQLite file that is thrown away: it is small enough |

**No good tool:** No tool we trust checks changes to a SQLite database. Keep a copy before each change, and try the change on the copy first.

### Drizzle

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://orm.drizzle.team/docs/drizzle-kit-check).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the data safe? | [drizzle-kit check](https://orm.drizzle.team/docs/drizzle-kit-check) | the Drizzle team | Finds database changes that don't fit together, as when two people made one each |
| Is the data safe? | [Squawk](https://squawkhq.com/docs/) | the Squawk team | Reads the changes Drizzle writes, and stops the dangerous ones |

### Prisma

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://www.prisma.io/docs/orm/reference/prisma-cli-reference).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is every value the right kind? | [prisma validate](https://www.prisma.io/docs/orm/reference/prisma-cli-reference) | Prisma | Checks that the description of your data makes sense |
| Is the data safe? | [Squawk](https://squawkhq.com/docs/) | the Squawk team | Reads the changes Prisma writes for Postgres, and stops the dangerous ones |

### SQLAlchemy

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://alembic.sqlalchemy.org/en/latest/autogenerate.html).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the data safe? | [alembic check](https://alembic.sqlalchemy.org/en/latest/autogenerate.html) | the SQLAlchemy team | Tells you when the code and the database no longer match |
| Is every value the right kind? | [pyright](https://microsoft.github.io/pyright/) | Microsoft | Catches a value of the wrong kind |

## Around it

### Docker

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://docs.docker.com/build/checks/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [Docker's build checks](https://docs.docker.com/build/checks/) | Docker | Comes with Docker, and finds mistakes in the recipe |
| Is the code safe? | [semgrep](https://semgrep.dev/) | Semgrep Inc. | Has a small rule set for Docker files |

**semgrep:** Use its default set (p/default). Its small sets for one language missed most of the security holes tried on them on 2027-01-01. For JavaScript and TypeScript, add the playbook's own rules: `.semgrep/safety.yml` in a ready-made set.

### GitHub Actions

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://docs.zizmor.sh/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the automation safe? | [The playbook's own checks](https://github.com/SutraNayan/ai-engineering-playbook) | this playbook | Comes with every project: every outside step is pinned to one exact version |
| Is the code safe? | [zizmor](https://docs.zizmor.sh/) | the zizmor team | Finds ways a stranger could misuse your automation |

### Shell

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://www.shellcheck.net/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Is the code tidy? | [ShellCheck](https://www.shellcheck.net/) | Vidar Holen | Finds the small mistakes that make a script delete or skip the wrong thing |

### AI features

Looked up on 2027-01-01, not tested by the playbook yet. [Official page](https://www.promptfoo.dev/docs/intro/).

| The question | Tool | Made by | Why |
|---|---|---|---|
| Does the AI still answer well? | [promptfoo](https://www.promptfoo.dev/docs/intro/) | promptfoo | Asks the AI the same questions after every change, and compares the answers |

**No good tool:** No tool can prove that an AI never says something wrong. Keep a list of hard questions, and a person reads the answers before each release.
<!-- /generated:technologies -->
