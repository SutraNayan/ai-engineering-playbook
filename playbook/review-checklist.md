# Review checklist

Every reviewer uses this list: Codex, Claude and Gemini. Read `docs/review-notes.md` first, then this file. Go through the sections in order and comment on the lines you question. If a section does not apply to the change, skip it.

Skip anything the automatic checks already catch, such as formatting, lint and types. Say how serious each finding is: must fix, or nice to have. If you find nothing, say so.

## 1. What the change claims to do

Read the pull request's description (or, before there is one, the commit messages) and its lane line. Say in one sentence what the change really does. If that differs from what it claims, say so first.

## 2. Correctness

- Does the code do what the claim says, including for empty, missing, very large and unexpected input?
- Does anything else that depends on the changed code now break?
- Are errors reported in plain words, and never swallowed?
- Does an approved feature in `docs/what-works.md` behave differently now? If the lane line names existing tests that changed, is each change right, or was a test weakened to pass? Look too for added lines that switch an old test off, which the lane line cannot see: a second test with the same name, quotes around it, an early return.

### Shape and swappable parts

Full projects only, except Settings.

- **Shape:** does the change keep the overall shape written in `docs/03-architecture.md`, and has a split trigger happened?
- **Front doors:** does a module use another module only through its front door, and never read its database tables? No machine checks the tables.
- **Outside libraries:** is each outside library used only by the adapter that wraps it (the web framework in the API layer, approved screen libraries in the interface, approved core helpers in the core), and is nothing loaded by a name worked out while the program runs? A database, file store or network service reached through the standard library or a global (`sqlite3`, `urllib`, `socket`, `fetch`, `localStorage`, `open`) is an outside service too, and belongs in an adapter. No machine checks this.
- **Swap tests:** does each new or changed adapter have a stand-in and swap tests that say what any version of it must do? No adapter folder's name starts with `_`: the check skips those folders.
- **Data shapes:** does the core use its own data shapes, with no database model or web request leaking in?
- **Settings:** are settings and keys read only in the settings adapter (a small tool: its settings module)?
- **Exit plan:** does each new technology choice say how it would be swapped, and roughly what that costs?

## 3. A test proving a bug fix stays fixed

If the change fixes a bug, there must be a test that fails without the fix and passes with it. If there is none, say so. For wording and styling changes no test is needed.

## 4. Anything on the careful list

Anything on this list makes the change careful, whatever its size. If the change touches one of these and the lane line does not say careful, say so. If you are unsure, ask for the lane to move up. Never ask for it to move down.

1. Money and pricing: commission, price or offer calculations.
2. Your data: client records and private remarks, including anything that could show private remarks publicly (MLS rules forbid that).
3. Deleting data, and database structure changes.
4. Passwords, keys and logins.
5. Messages to real people: emails, texts, the bot's replies to leads. This includes consent to text and unsubscribe rules.
6. The AI's own instructions: a bot's prompt and the tools it may use.
7. Fair housing wording in listings and lead replies.
8. Anything that costs money to run: paid services and AI usage.
9. The guard rails themselves: the checks, the CI setup, the merge helper and the commit hooks. A quick change can never turn a check off.
10. Adding a new tool or package, which already needs a publisher check and the owner's approval.
11. Where and how the app runs: hosting and deploy settings.

Flag any new or loosened check config, inline suppressions (noqa, type: ignore, eslint-disable), and skipped or deleted tests. Also flag a test that stops the test run early or changes how it ends, such as one that calls `os._exit`, `pytest.exit` or `process.exit`, or uses `atexit` or `process.on`. A check that is switched off this way is a guard rail change, whatever the lane line says.

## 5. Secrets and private data

- No passwords, keys or tokens in any file, log, test or message.
- No client details in code, tests or logs.
- MLS private remarks are never shown publicly, and never sent to anyone who should not see them. Check every place where a remark could end up on a page, in a message, in a log, in an AI prompt, or in a bot reply to a lead.

## 6. Messages to people

For every email, text or bot reply that a real person can receive:

- Marketing emails and every text to a lead need a working opt-out: STOP for texts, unsubscribe for emails. A stop request is honoured at once.
- Marketing texts need written consent that is recorded, with when and how it was given.
- A purely service message the person asked for, such as a showing confirmation, may not need an opt-out. Flag it only if it also markets.
- Is it sent only to the people it is meant for?

## 7. Fair housing wording

Flag wording in listings and lead replies that names or implies a protected class, or that describes the people who live nearby. The federal protected classes are race, color, religion, national origin, sex (including sexual orientation and gender identity), familial status and disability, and any your state or city adds.

Examples to flag: "perfect for families", "no children", "great for young professionals", and "safe neighborhood" used as a stand-in for who lives there. Harmless property phrases such as "great for entertaining" are not findings.

## 8. Screens

If a screen changed, a screenshot must be attached to the pull request. Say so if it is missing. Check that the screenshot matches the change.

## 9. Plain words

Anything the owner reads (messages, screens, docs, errors) must be in plain words: short sentences, no jargon, and no blame. Flag words the owner would have to look up.

## 10. Don't repeat what `docs/review-notes.md` already settles

Do not raise a point that `docs/review-notes.md` lists under "Decided already" or "Don't raise again". If you think a decision there is now wrong, say that once, and say why.
