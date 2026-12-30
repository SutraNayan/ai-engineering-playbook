# AI Engineering Playbook

AI agents write most of my code. This playbook is how I decide whether I can rely on it.

It's a set of plain-language rules, automatic checks and starter templates. Every new project begins with the same standards, whichever AI tool I use: Claude Code, Codex, Gemini CLI or Antigravity.

**[See the twelve principles](playbook/00-principles.md)** · **[Try it](#try-it)** · **[See a real audit](docs/learn/audit-examples/open-house-quiz.md)**

## Why I built it

I'm a REALTOR® in Atlanta who builds software with AI agents. I don't write most of the code by hand, so I kept coming back to one question: how can I trust code I didn't read line by line?

My first rules lived inside one project, [Maya](https://nayansutradhar.com/projects/maya/), an AI phone assistant. Each new project meant pointing an AI back at Maya's notes, so I gave the rules a home of their own.

## How it works

```mermaid
flowchart TB
    A[I ask for a change] --> B[An AI agent builds it on a branch]
    B --> C{The checker picks a lane}
    C -->|small and safe| Q[Quick: fast checks]
    C -->|bigger| N[Normal: all checks and one review]
    C -->|risky| R[Careful: plan first, then a full review]
    Q --> M[I say merge]
    N --> M
    R --> M
```

The important part is the middle: **a script picks the lane, not the AI.** An agent can move a change up to a more careful lane, but never down.

| Lane | For | What it needs |
| --- | --- | --- |
| **Quick** | Small, safe changes of 50 lines or fewer | The fast checks |
| **Normal** | New features and bigger changes | All the checks, a short plan and one review |
| **Careful** | Money, private data, logins, messages to real people, fair housing wording, or the rules themselves | A plan I agree to first, all the checks and a full review |

## What's inside

- **[Twelve principles](playbook/00-principles.md)** that apply to every project
- **[45 quality questions](playbook/01-questions.md)**, each with the evidence a person can look at
- **[A seven-step process](playbook/02-process.md)** from idea to working code, with a checklist of what I approve at each step
- **A start command** that creates a new project with its checks, automatic tests and AI instructions already in place
- **An audit command** that compares an existing project with the playbook and writes a catch-up plan
- **Parts you can swap:** each outside library or service sits behind its own adapter, and the checks fail when it doesn't
- **A full check before you push a branch**, so problems are caught on your computer first
- **A "what works" list** of approved features: a change that alters or removes one of their tests always gets a careful review
- **[Nineteen decision records](docs/adr/README.md)** with the options, the choice and the reason

## Try it

You need a Mac or Linux, [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git. A new project's checks also need `gitleaks` (its setup guide shows how to install it), and [Node.js](https://nodejs.org/) if it has web screens. Windows hasn't been tried.

First, get the playbook:

```sh
git clone --branch v1.3.1 https://github.com/SutraNayan/ai-engineering-playbook.git
```

**Audit a project you already have.** This only reads it and changes nothing:

```sh
uv run --no-dev --project ai-engineering-playbook playbook audit path/to/your-project --output audit.md
```

**Or start a new project:**

```sh
uv run --no-dev --project ai-engineering-playbook playbook init my-new-project --name "My new project" --owner "Your Name" --size small --language python-service
```

Pick your technology from what the project needs. If there's no ready-made profile for it, leave `--language` out: the project then sets up its own checks ([step 5](playbook/02-process.md)).

The new project's `docs/setup/README.md` walks you through the rest. Its first check stops until you confirm what counts as careful in `.playbook/map.toml`. That's on purpose, because it's the one thing the playbook can't decide for you.

**Or do it from inside your AI tool.** For Claude Code (2.1.292 or later), run this once in a terminal, then type `/playbook:start-a-project` in Claude Code:

```sh
claude plugin install playbook --marketplace SutraNayan/ai-engineering-playbook
```

One more line covers Codex, Gemini CLI and others that share a skills folder: see [Connect your AI tools](docs/setup/ai-tools.md).

## How it's checked

- The playbook follows its own rules, and `scripts/check` runs every check in one go.
- It has more than 1,200 automatic tests, which cover 98% of the command's code.
- Three sample projects are built from the templates, and each one has to pass its own checks.

**It's still young.** Version 1.3.1 is from December 2026, and some parts haven't been proven in daily use. I keep an honest list in [What hasn't been proven yet](docs/known-limits.md).

## My role, and how AI helped

I set the goals, made or approved the decisions, and chose the limits, such as 50 lines for a quick change. Claude proposed many of the options, and Claude Code wrote the code and most of the documents. Each [decision record](docs/adr/README.md) says who decided.

This is a cleaned-up copy of my private playbook, with private project details and internal planning notes removed.

## Make it yours

The careful list and review checklist reflect my work in real estate, including fair housing and MLS rules. If you work in another field, change those first, in [`playbook/review-checklist.md`](playbook/review-checklist.md).

## Let's connect

If you build with AI agents, I'd love to know how you decide what to trust. If you see something I could do better, please open an issue. You can also find me on [LinkedIn](https://www.linkedin.com/in/nayansutradharatl/) or at [nayansutradhar.com](https://nayansutradhar.com/).

## License

[MIT](LICENSE)
