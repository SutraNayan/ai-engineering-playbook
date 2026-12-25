# Common profile: what every project gets

Every project gets this profile, whatever language it is written in. It answers no quality question by itself: the kit's own checks (the secret scan, the folder map, the AI tool files, the CI pins and the commit messages) are built into `scripts/check`. This profile records who makes the two outside tools those checks rely on, and switches on the checks before each commit.

| What it does | The tool, in plain words | Who publishes it | Threshold | Gaps |
|---|---|---|---|---|
| SE-1 Secret scanning (built into the kit) | gitleaks: reads every commit and every file you commit, looking for passwords and keys | The gitleaks project, led by Zachary Rice, since 2018; 235 contributors; free (MIT) | No secret found | None |
| Checks before each commit (they run SE-1, the commit message check CQ-7 and the quick checks each language profile marks) | pre-commit: runs the quick checks on your computer before each commit and checks the commit message | The pre-commit team, led by Anthony Sottile, since 2014; about 152 million downloads a month; free (MIT) | Every check passes | CI does not install the hooks; it runs every check itself. The pre-commit version (4.7.0) is fixed in the setup line, so nothing proposes updates; change it by hand |

What `scripts/setup` does for this profile: on your computer, it installs pre-commit 4.7.0 once (`uv tool install pre-commit==4.7.0`) and switches its checks on in the repo (`uvx pre-commit install`). In CI it skips this, because CI runs every check on every change anyway.

Both tools were already used in Maya. Their makers were checked again on 2026-12-08; the full records, with sources, are in `profile.toml`.
