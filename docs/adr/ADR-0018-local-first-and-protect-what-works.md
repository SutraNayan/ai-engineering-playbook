# ADR-0018: Local checks first, and protect what works

- **Status:** Accepted
- **Date:** 2026-12-29
- **Decided by:** Owner. The calls made while building are Claude's; the owner has not been asked about each one.

## Context
**GitHub can stop checking.** A private repo has a monthly allowance of check minutes. When it runs out, GitHub starts no checks. `scripts/merge` accepted only GitHub's result, so nothing could merge.

**AI agents break things that already work.** The owner has seen it often: a fix for one thing changes another that was approved. The rules told an agent to run the checks and work on a branch. They never said what is approved, or to leave it alone.

## Options considered

**When minutes run out**

| | What it costs | Why, or why not |
|---|---|---|
| **A backup in the merge helper (chosen)** | Nothing | Works from any computer or a cloud session, and depends on no outside service |
| The owner's own computer as GitHub's check computer | Nothing, says GitHub today | It must be on, pull request code runs on it unattended, and it is not known whether it also stops when the minutes run out |
| Pay for more minutes | Money | Costs money every month |
| Make the repos public | Nothing | Not possible for a project that holds private data |
| Local checks only | Nothing | Loses the independent check. The owner said no. |

**Protecting what works**

| | Why, or why not |
|---|---|
| **A short list, tests, and an alarm (chosen)** | The tests stop a bad merge, and the alarm catches changed tests |
| Written rules only | Agents already miss written rules |
| Lock approved files completely | Shared code has to change sometimes, so agents would be stuck on harmless edits |

## Decision
The full check runs on the computer in use before every push, and GitHub's check stays the normal way to merge. When GitHub has no minutes, a backup merge runs the full check locally instead. Each project lists the features the owner has approved, with the tests that protect them, and a change to one of those tests is careful.

**What the owner decided**
- GitHub's check stays the normal way to merge. "Local only" is not wanted.
- Problems are caught locally first, so GitHub mostly confirms.
- A local backup is needed for when the minutes run out.
- Cloud sessions follow the same rules as the owner's computer.
- Approved, working features are protected.
- It must not slow small changes down.

**Five calls the owner approved (2026-12-28)**
1. "Backup merge" is the phrase that allows a backup. A plain "merge" never does.
2. The backup is allowed for careful changes too, because their review record is still required.
3. Changing a protected test makes a change careful, even when it is small.
4. Slow checks run weekly.
5. Small tools get the "what works" list too.

**Calls made while building (Claude)**
- A push also stops for new files that are not committed.
- An added line that switches an existing test off counts as changing that test.
- Protected tests are those on `main`'s list and those on the list where the branch started.
- A "what works" list on `main` that cannot be read makes every change careful.
- Starting a cloud session never changes GitHub settings.
- The backup refuses a pull request from another repo, counts every attempt of every check, and asks GitHub again right before it merges.
- In a backup, the pull request's code runs on the owner's computer with the owner's own access.
- `scripts/merge` refuses a base branch with an invisible character in its name, which could pass for another branch.

**What this changes in earlier records.** ADR-0013 says the slow checks run nightly; they now run weekly. ADR-0003 says the merge helper merges only when every check on GitHub has passed; a backup merge is now the one exception. Those records are not rewritten.

## Why
- A problem caught before the push costs no GitHub minutes.
- The backup keeps every other rule: the lane, the review record, and no way past a check that really failed.
- The machine backs up the written rule, so an agent that misses the rule is still noticed (principle 7).
- No new tool, package or paid service.

## Consequences
- A push takes as long as the full check, unless that commit already passed.
- After a backup merge, an issue stays open until GitHub has checked `main`. If that check fails, fixing `main` comes first.
- The scheduled run is weekly, and it includes the dependency audit. When nobody is changing a project, a broken outside tool or a newly found security hole in a package may take up to a week to show, instead of a day.
- Every project needs `docs/what-works.md`. An existing project adds it by hand; the changelog's "Upgrading" part lists the steps.

**Limits we disclose**
- **No test, no protection.** An approved feature that breaks in a way no test covers is not noticed.
- Added lines can still disable an old test unseen, such as an early `return`. Only a reviewer catches that.
- **Several repos in one cloud session:** Claude Code does not load a repo's start-up hook then, so the checks stay off until someone runs `scripts/setup`. `scripts/check` and `scripts/doctor` say so.
- **A backup merge has no independent computer** until `main` is checked on GitHub again. A problem that shows only on another computer can reach `main`. That is acceptable for an app only the owner uses; a project other people rely on should decide again, in its own record.
- **A backup of a Dependabot pull request is refused,** because only GitHub can vouch for its commits.
- **Where branch protection is on, GitHub refuses a backup merge.** Wait until GitHub can run its checks, and never switch protection off. `scripts/setup` switches it on wherever GitHub allows it.
- **The backup depends on the wording of GitHub's message.** If GitHub changes it, the backup refuses.
- **The automatic switch-on has not yet been seen in a real new cloud session.** Running the same script by hand worked.
- **Git older than 2.32** ignores the two settings that keep the owner's own git settings out of the backup's merge.
- **GitHub's list of earlier attempts** (`filter=all`) has only been read about. It has not been seen with a real re-run.
- **This repo's own list rests on results shown to the owner** on 2026-12-29, not on the owner trying each feature.
- No backup merge has been made for real yet, and these scripts have not been run on a Mac.

## Exit plan
Not a technology choice. Each part can be taken out on its own: the push hook, the `--backup` option, or the list with its check.

## Revisit if
- Other people come to rely on a project that uses the backup.
- The backup is needed most months: then paying for minutes may be the simpler answer.
- The check before a push is slow enough that people skip it.
- The alarm names tests so often that nobody reads it.

## Updates
**2026-12-30, a fact, not a decision:** `scripts/doctor`, `scripts/setup`, `scripts/check` and the hooks before a commit and a push have now been run on a Mac, by hand, on one small Python project made with 1.3.0. They worked. `scripts/merge` and `scripts/cloud-start` have not been run there. `docs/known-limits.md` keeps the current list.
