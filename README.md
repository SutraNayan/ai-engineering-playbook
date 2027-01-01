# AI Engineering Playbook

Know which checks your AI-built project needs, why it needs them, and have them set up for you.

The playbook works with Claude Code, Codex and Gemini CLI. You don't need to be an engineer to use it.

**[How it works](#how-it-works)** · **[Which checks, and why](#which-checks-and-why)** · **[Install](#install)** · **[Use](#use)** · **[Update](#update)** · **[Remove](#remove)**

## Why I made it

I'm a REALTOR® in Atlanta, and I vibe code: I tell an AI what I want, and it writes the code. But I was never sure about the result. Is the code good enough? Is it safe? Will it be easy to change later? Is it efficient?

There are plenty of tools that check these things. My problem was knowing which ones my project needed, why, and how to set them up. It's different for every technology, and it was confusing.

So I put the answers in one place. The playbook looks at every language, framework and library you use. It tells you what can go wrong with each one, what checks it and why, then sets that up after you say yes.

## How it works

```mermaid
flowchart TB
    A["You say what<br/>you want to build"] --> B["You choose the technology,<br/>with your AI's help"]
    B --> C["The playbook gives you<br/>the checks, and says why"]
    C --> D["The AI builds<br/>one change"]
    D --> G["<b>Good enough?</b><br/>Tests"]
    D --> S["<b>Safe?</b><br/>Leaked passwords,<br/>security holes"]
    D --> M["<b>Easy to change?</b><br/>Clear, tidy code"]
    D --> E["<b>Efficient?</b><br/>Speed"]
    G --> F{"All passed?"}
    S --> F
    M --> F
    E --> F
    F -->|"No, the AI fixes it"| D
    F -->|Yes| Y["You look at it<br/>and say <b>merge</b>"]
```

The checks run on your computer before anything goes to GitHub, and again on GitHub. They don't take the AI's word for it. The slowest one, whether your tests notice wrong code, runs once a week and before a release.

## Which checks, and why

| Your question | What gets checked | Why it matters |
| --- | --- | --- |
| **Good enough?** | The tests pass, and cover most of the code | You find out when a change breaks something that worked |
| | A real browser clicks through your screens | The parts can work alone and still fail together |
| | The tests of your main rules notice wrong code | A test that can't fail proves nothing |
| **Safe?** | Passwords or keys left in the code | Anyone who sees the code could use them |
| | Common unsafe patterns in the code | Some mistakes let attackers in |
| | Known security holes in the packages you use | Most of your app is code other people wrote |
| **Easy to change?** | Tidy code, and simple functions | You, or the next AI, can still understand it later |
| | Every value is the kind it should be | It catches mix-ups before anyone runs the code |
| | The parts stay separate | You can replace one part without breaking the rest |
| **Efficient?** | Pages load fast, and servers answer fast | People leave when they have to wait |
| **For everyone?** | Common accessibility problems | People with disabilities should be able to use it |

### Nothing gets forgotten

Every project has a list of what it uses, what checks it, and why. Add a library that isn't on the list, and the checks stop until it is. Sometimes there is no good tool. That's fine: then the list says so, and what you do instead.

### Ready-made sets

If you build with one of these, the whole set is ready. Each check was tested by making a mistake on purpose and seeing it caught.

| You build with | Good enough? | Safe? | Easy to change? | Efficient, and for everyone? |
| --- | --- | --- | --- | --- |
| [Next.js](profiles/language/nextjs/README.md) | Vitest, Testing Library, Playwright, Stryker | gitleaks, semgrep, npm audit | Prettier, ESLint, TypeScript, dependency-cruiser | Lighthouse, axe |
| [Astro](profiles/language/astro/README.md) | Vitest, Playwright, Stryker | gitleaks, semgrep, npm audit | Prettier, ESLint, astro check, dependency-cruiser | Lighthouse, axe |
| [HTML, CSS and JavaScript](profiles/language/javascript-site/README.md) | Vitest, Playwright, Stryker | gitleaks, semgrep, npm audit | Prettier, ESLint, html-validate, TypeScript, dependency-cruiser | Lighthouse, axe |
| [TypeScript](profiles/language/typescript-web/README.md) [web app with Vite](profiles/product/web-app/README.md) | Vitest, Playwright, Stryker | gitleaks, semgrep, npm audit | Prettier, ESLint, TypeScript, dependency-cruiser | Lighthouse, axe |
| [TypeScript back end with Postgres](profiles/language/typescript-service/README.md) | Vitest, PGlite, Stryker | gitleaks, semgrep, Squawk, npm audit | Prettier, ESLint, TypeScript, dependency-cruiser | autocannon |
| [Python](profiles/language/python-service/README.md) | pytest, mutmut | gitleaks, semgrep, pip-audit | ruff, pyright, import-linter | – |

Each link says who makes each tool and what it can't see.

### Anything else

Vue, Svelte, Go, Rust, PHP, Django, Docker and many more are in [the guide](guide/README.md): what to check, with which tool, who makes it, and why. What isn't in the guide, your AI tool looks up on the makers' own pages. For a Go server, you would see this before anything is installed:

> | The question | Tool | Made by | Why |
> | --- | --- | --- | --- |
> | Does it still work? | go test | Google's Go team | Comes with Go |
> | Are the packages safe? | govulncheck | Google's Go team | Tells you only about security holes your code really reaches |
> | Is the code safe? | semgrep | Semgrep Inc. | Finds common unsafe patterns |
>
> Should I set these up?

**No tool finds everything.** These catch common problems, and you still look at the result before you say merge.

**A small tool gets fewer checks:** tests, tidy code, the kinds of values, leaked passwords, and keys kept in one place. A full project gets them all.

**Already have a project?** The playbook can look it over and list what's missing. It adds one report and doesn't change your code.

## Install

You need a Mac or Linux, [Git](https://git-scm.com/downloads), [uv](https://docs.astral.sh/uv/getting-started/installation/), and at least one AI tool: Claude Code, Codex or Gemini CLI. For your first project you'll also need a free [GitHub](https://github.com/signup) account and a few small tools. The project's setup tells you which ones are missing.

Run these two lines in a terminal:

```sh
git clone https://github.com/SutraNayan/ai-engineering-playbook.git playbook-setup
playbook-setup/scripts/update-playbook
```

It sets up every tool it can and tells you what it did. If it shows you one more line to paste, paste it and open a new terminal. You can then delete the `playbook-setup` folder.

[What it changes on your computer, and how to do it by hand](docs/setup/ai-tools.md)

## Use

Open your AI tool in an empty folder for a new project, or in the folder of a project you already have. Then type:

| Your tool | Start a new project | Look over a project you have | Decide what checks it |
| --- | --- | --- | --- |
| Claude Code | `/playbook:start-a-project` | `/playbook:audit-a-project` | `/playbook:set-up-checks` |
| Codex | `$start-a-project` | `$audit-a-project` | `$set-up-checks` |
| Gemini CLI | `Use the start-a-project skill` | `Use the audit-a-project skill` | `Use the set-up-checks skill` |

After that, tell your AI tool what you want in plain words. For each change, it works like this:

1. The AI builds the change on its own branch, away from your working version.
2. A script decides how careful to be. The AI can ask for more care, never for less.
3. The checks run. If one fails, the AI fixes the problem before going on.
4. You look at the result. When you're happy, you say "merge".

| The change is | For example | What it needs |
| --- | --- | --- |
| **Quick** | A small fix or new wording, 50 lines or fewer | The fast checks |
| **Normal** | A new feature | All the checks and one review |
| **Careful** | Money, private data, logins, messages to real people | A plan you agree to first, all the checks and a full review |

## Update

```sh
update-playbook
```

This updates your AI tools. Projects you've already made stay as they are, so an update can't break them. See [what's new](CHANGELOG.md).

## Remove

```sh
update-playbook --remove
```

This takes the playbook out of your AI tools. Your projects keep working.

## Good to know

- **It's still young.** Some parts haven't been proven in daily use, and Windows hasn't been tried. Here's [the honest list](docs/known-limits.md).
- **It started in real estate,** so its review list includes fair housing and private listing remarks. If you work in another field, change `docs/reviews/checklist.md` in your project.
- **Want to know more?** Read [the principles](playbook/00-principles.md), [the seven steps](playbook/02-process.md) or [how it all fits together](docs/learn/README.md).

I set the goals and made the decisions. Claude Code wrote the code and most of the documents.

If something doesn't work or could be clearer, please [open an issue](https://github.com/SutraNayan/ai-engineering-playbook/issues). You can also find me on [LinkedIn](https://www.linkedin.com/in/nayansutradharatl/) or at [nayansutradhar.com](https://nayansutradhar.com/).

[MIT license](LICENSE)
