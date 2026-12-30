"""Tests for scripts/push-check, the full check before a push, and the note it relies on.

The project under test has one fast fake check. It adds a line to a log outside the repo, so
runs can be counted, runs the shell command in $MESS if a test sets one, and fails while
`broken.txt` exists. `.check-report/passed` is the note scripts/check leaves for a commit
that passed; both scripts/check files (the project kit's and this repo's own) must write it
under the same conditions, so those tests run against each.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

import pytest
import yaml

from playbook_tools import generated
from test_project_scripts import (
    GITLEAKS_STEPS,
    HOOKS_OFF,
    IDENTITY,
    TRAILER,
    bare_bin,
    environment,
    git,
    make_project,
    run,
    write_tool,
)

ROOT = generated.find_root()
CHECK_COMMAND = (
    'printf \'run %s\\n\' "${GIT_DIR:-none}" >> "$RUN_LOG";'
    ' eval "${MESS:-true}"; test ! -e broken.txt'
)
STOPPED_DIRTY = (
    "Push stopped: some changes are not committed, so the check would not match what is "
    "pushed. Commit them or set them aside (git stash -u), then push again."
)
STOPPED_BRANCH = (
    "Push stopped: the branch being pushed is not the one open here. Switch to it, then push again."
)
STOPPED_FAILED = "Push stopped: fix what failed above, commit, then push again."
ALREADY = "Already checked: this commit passed every check."
STOPPED_CHANGED = (
    "Push stopped: something in this folder changed while the check ran, so it may not match "
    "what is pushed. Commit or set aside what changed, then push again."
)
# Stands in for uv when this repo's own scripts/check runs: the fake check above takes the
# place of `ruff check`, and the test run reports one passing test.
FAKE_UV = f"""#!/usr/bin/env bash
case "$*" in
  "run ruff check .") {CHECK_COMMAND}; exit $? ;;
  *--collect-only*) echo "1 test collected in 0.01s" ;;
  *--junitxml=*)
    printf '<testsuite tests="1"><testcase name="a"/></testsuite>' > "${{3#--junitxml=}}" ;;
esac
"""


def head(project: Path, ref: str = "HEAD") -> str:
    done = subprocess.run(  # noqa: S603
        ["git", "rev-parse", ref],  # noqa: S607
        cwd=project,
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.strip()


def commit(project: Path, name: str = "", env: dict[str, str] | None = None) -> str:
    """Commit a new file, or nothing at all; return the commit."""
    if name:
        (project / name).write_text("x\n", encoding="utf-8")
        git(project, "add", name)
    message = f"fix: a change{TRAILER}"
    git(project, *IDENTITY, "commit", "-q", "--allow-empty", "-m", message, env=env)
    return head(project)


def pushable(tmp_path: Path) -> Path:
    """A project on the branch `work`, one commit after `origin/main`."""
    project = make_project(tmp_path, size="small")
    row = f"RE-2\tfake\tevery\t\t{CHECK_COMMAND}\n"
    (project / ".playbook" / "checks.tsv").write_text(row, encoding="utf-8")
    git(project, "init", "-q", "-b", "main")
    git(project, "add", ".")
    git(project, *IDENTITY, "commit", "-q", "-m", f"feat: start{TRAILER}")
    git(project, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(project, "checkout", "-q", "-b", "work")
    commit(project, "work.txt")
    return project


def push_env(tmp_path: Path, **extra: str) -> dict[str, str]:
    return environment(tmp_path, RUN_LOG=str(tmp_path / "runs.log"), **extra)


def runs(tmp_path: Path) -> list[str]:
    log = tmp_path / "runs.log"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


def push_check(project: Path, tmp_path: Path, **extra: str) -> subprocess.CompletedProcess[str]:
    return run(project, "push-check", push_env(tmp_path, **extra))


# --- scripts/push-check ---


def test_a_passing_check_lets_the_push_go(tmp_path: Path) -> None:
    project = pushable(tmp_path)
    result = push_check(
        project,
        tmp_path,
        PRE_COMMIT_REMOTE_BRANCH="refs/heads/work",
        PRE_COMMIT_TO_REF=head(project),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "All checks passed" in result.stdout
    assert len(runs(tmp_path)) == 1
    report = (project / ".check-report" / "latest.md").read_text(encoding="utf-8")
    assert "Command: scripts/check --base origin/main\n" in report


def test_a_failing_check_stops_the_push(tmp_path: Path) -> None:
    project = pushable(tmp_path)
    commit(project, "broken.txt")
    result = push_check(project, tmp_path)
    assert result.returncode == 1
    assert STOPPED_FAILED in result.stdout + result.stderr
    assert len(runs(tmp_path)) == 1
    assert push_check(project, tmp_path).returncode == 1
    assert len(runs(tmp_path)) == 2


@pytest.mark.parametrize(
    "mess",
    ["git checkout -q --detach origin/main", "echo more >> work.txt", "echo new > stray.txt"],
    ids=["another commit is opened", "edits", "adds a file"],
)
def test_a_folder_that_changes_during_the_check_stops_the_push(tmp_path: Path, mess: str) -> None:
    project = pushable(tmp_path)
    result = push_check(project, tmp_path, MESS=mess)
    assert result.returncode == 1, result.stdout + result.stderr
    assert STOPPED_CHANGED in result.stdout + result.stderr
    assert len(runs(tmp_path)) == 1


def test_the_same_commit_is_not_checked_twice(tmp_path: Path) -> None:
    project = pushable(tmp_path)
    assert push_check(project, tmp_path).returncode == 0
    second = push_check(project, tmp_path)
    assert second.returncode == 0
    assert ALREADY in second.stdout
    assert len(runs(tmp_path)) == 1


def test_a_new_commit_is_checked_again(tmp_path: Path) -> None:
    project = pushable(tmp_path)
    assert push_check(project, tmp_path).returncode == 0
    commit(project)
    second = push_check(project, tmp_path)
    assert second.returncode == 0, second.stdout + second.stderr
    assert ALREADY not in second.stdout
    assert len(runs(tmp_path)) == 2


def test_a_moved_main_is_checked_again(tmp_path: Path) -> None:
    project = pushable(tmp_path)
    assert push_check(project, tmp_path).returncode == 0
    git(project, "update-ref", "refs/remotes/origin/main", "HEAD")
    second = push_check(project, tmp_path)
    assert second.returncode == 0, second.stdout + second.stderr
    assert ALREADY not in second.stdout
    assert len(runs(tmp_path)) == 2


@pytest.mark.parametrize("kind", ["edited", "staged", "untracked"])
def test_uncommitted_changes_stop_the_push(tmp_path: Path, kind: str) -> None:
    project = pushable(tmp_path)
    # Even for a commit that passed, and even when the person's git hides untracked files.
    git(project, "config", "status.showUntrackedFiles", "no")
    assert run(project, "check", push_env(tmp_path), "--base", "origin/main").returncode == 0
    (tmp_path / "runs.log").unlink()
    name = "stray.txt" if kind == "untracked" else "work.txt"
    (project / name).write_text("changed\n", encoding="utf-8")
    if kind == "staged":
        git(project, "add", name)
    result = push_check(project, tmp_path)
    assert result.returncode == 1
    assert STOPPED_DIRTY in result.stdout + result.stderr
    assert runs(tmp_path) == []


def test_another_branch_than_the_open_one_stops_the_push(tmp_path: Path) -> None:
    project = pushable(tmp_path)
    for other in (head(project, "origin/main"), "0123456789" * 4):
        result = push_check(project, tmp_path, PRE_COMMIT_TO_REF=other)
        assert result.returncode == 1
        assert STOPPED_BRANCH in result.stdout + result.stderr
    assert runs(tmp_path) == []


@pytest.mark.parametrize("to_ref", [None, ""])
def test_the_local_branch_is_compared_when_the_commit_is_not_named(
    tmp_path: Path, to_ref: str | None
) -> None:
    project = pushable(tmp_path)
    git(project, "branch", "other", "origin/main")
    hook = {"PRE_COMMIT_REMOTE_BRANCH": "refs/heads/x"}
    if to_ref is not None:
        hook["PRE_COMMIT_TO_REF"] = to_ref
    for local in ("refs/heads/other", "refs/heads/gone"):
        result = push_check(project, tmp_path, PRE_COMMIT_LOCAL_BRANCH=local, **hook)
        assert result.returncode == 1
        assert STOPPED_BRANCH in result.stdout + result.stderr
    assert runs(tmp_path) == []
    for local in ("refs/heads/work", "HEAD"):
        result = push_check(project, tmp_path, PRE_COMMIT_LOCAL_BRANCH=local, **hook)
        assert result.returncode == 0, result.stdout + result.stderr
    assert len(runs(tmp_path)) == 1


def test_the_named_commit_counts_before_the_local_branch(tmp_path: Path) -> None:
    project = pushable(tmp_path)
    result = push_check(
        project,
        tmp_path,
        PRE_COMMIT_REMOTE_BRANCH="refs/heads/x",
        PRE_COMMIT_LOCAL_BRANCH="refs/heads/work",
        PRE_COMMIT_TO_REF=head(project, "origin/main"),
    )
    assert result.returncode == 1
    assert STOPPED_BRANCH in result.stdout + result.stderr


def test_a_hook_that_cannot_tell_what_is_pushed_stops_the_push(tmp_path: Path) -> None:
    project = pushable(tmp_path)
    result = push_check(project, tmp_path, PRE_COMMIT_REMOTE_BRANCH="refs/heads/work")
    assert result.returncode == 1
    assert STOPPED_BRANCH in result.stdout + result.stderr
    assert runs(tmp_path) == []


def test_edits_set_aside_are_seen_in_a_cache_folder_that_is_a_link(tmp_path: Path) -> None:
    """This test is push-check's parent here, as pre-commit is in a real push."""
    project = pushable(tmp_path)
    cache = tmp_path / "real cache"
    cache.mkdir()
    (cache / f"patch1-{os.getpid()}").write_text("an edit\n", encoding="utf-8")
    link = tmp_path / "linked cache"
    link.symlink_to(cache)
    for folder in (cache, link):
        result = push_check(project, tmp_path, PRE_COMMIT_HOME=str(folder))
        assert result.returncode == 1, folder
        assert STOPPED_DIRTY in result.stdout + result.stderr, folder
    assert runs(tmp_path) == []


def test_a_tag_push_is_not_checked(tmp_path: Path) -> None:
    project = pushable(tmp_path)
    commit(project, "broken.txt")
    result = push_check(
        project,
        tmp_path,
        PRE_COMMIT_REMOTE_BRANCH="refs/tags/v1.0.0",
        PRE_COMMIT_TO_REF=head(project, "origin/main"),
    )
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    assert runs(tmp_path) == []


def test_without_origin_main_every_check_runs(tmp_path: Path) -> None:
    project = pushable(tmp_path)
    git(project, "update-ref", "-d", "refs/remotes/origin/main")
    result = push_check(project, tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    report = (project / ".check-report" / "latest.md").read_text(encoding="utf-8")
    assert "Command: scripts/check\n" in report
    assert push_check(project, tmp_path).returncode == 0
    assert len(runs(tmp_path)) == 2


def test_git_hook_variables_do_not_reach_the_checks(tmp_path: Path) -> None:
    project = pushable(tmp_path)
    result = push_check(
        project,
        tmp_path,
        GIT_DIR=str(tmp_path / "wrong"),
        GIT_INDEX_FILE=str(tmp_path / "wrong index"),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert runs(tmp_path) == ["run none"]


# --- The note, .check-report/passed, from each scripts/check ---


@pytest.fixture(params=["kit", "own"])
def noted(request: pytest.FixtureRequest, tmp_path: Path) -> Path:
    """A pushable project that runs the kit's scripts/check, or this repo's own."""
    project = pushable(tmp_path)
    if request.param == "own":
        shutil.copy2(ROOT / "scripts" / "check", project / "scripts" / "check")
        git(project, "add", ".")
        commit(project)
    return project


def check(project: Path, tmp_path: Path, *args: str, mess: str = "true") -> bool:
    """Run scripts/check, with `mess` run in the middle; whether every check passed.

    The project has no hooks, so each run must also say that they are off.
    """
    env = push_env(tmp_path, MESS=mess)
    write_tool(tmp_path / "fake bin", "uv", FAKE_UV)
    result = run(project, "check", env, *args)
    assert HOOKS_OFF in result.stdout.splitlines()
    passed = result.returncode == 0
    assert ("All checks passed" in result.stdout) == passed, result.stdout + result.stderr
    return passed


def test_without_gitleaks_the_check_fails_and_says_where_the_steps_are(
    noted: Path, tmp_path: Path
) -> None:
    folder = bare_bin(tmp_path)
    for name in ("mktemp", "tr"):
        (folder / name).symlink_to(str(shutil.which(name)))
    write_tool(folder, "uv", FAKE_UV)
    (folder / "rm").unlink()  # A link; the check has nothing to clear away in a new project.
    write_tool(folder, "rm", "#!/bin/sh\n")
    result = run(noted, "check", {**push_env(tmp_path), "PATH": str(folder)})
    assert result.returncode == 1, result.stdout + result.stderr
    assert GITLEAKS_STEPS in result.stdout + result.stderr
    assert "All checks passed" not in result.stdout


def test_the_note_names_the_commit_and_the_base(noted: Path, tmp_path: Path) -> None:
    assert check(noted, tmp_path, "--base", "origin/main")
    note = (noted / ".check-report" / "passed").read_text(encoding="utf-8")
    assert note == f"{head(noted)}\n{head(noted, 'origin/main')}\n"


def test_no_note_without_a_base(noted: Path, tmp_path: Path) -> None:
    assert check(noted, tmp_path, "--base", "origin/main")
    assert check(noted, tmp_path)
    assert not (noted / ".check-report" / "passed").exists()


def test_a_failed_check_leaves_no_note(noted: Path, tmp_path: Path) -> None:
    assert check(noted, tmp_path, "--base", "origin/main")
    commit(noted, "broken.txt")
    assert not check(noted, tmp_path, "--base", "origin/main")
    assert not (noted / ".check-report" / "passed").exists()


@pytest.mark.parametrize(
    "mess",
    [
        "echo more >> work.txt",
        "echo new > stray.txt",
        "git -c user.name=T -c user.email=t@example.com commit -q --allow-empty"
        " -m 'fix: y' -m 'Built-with: human'",
        "git update-ref refs/remotes/origin/main HEAD",
    ],
    ids=["edits", "adds a file", "commits", "main moves"],
)
def test_a_check_that_changes_a_file_leaves_no_note(noted: Path, tmp_path: Path, mess: str) -> None:
    assert check(noted, tmp_path, "--base", "origin/main", mess=mess)
    assert len(runs(tmp_path)) == 1
    assert not (noted / ".check-report" / "passed").exists()


def test_a_file_that_was_there_only_at_the_start_leaves_no_note(
    noted: Path, tmp_path: Path
) -> None:
    (noted / "stray.txt").write_text("x\n", encoding="utf-8")
    assert check(noted, tmp_path, "--base", "origin/main", mess="rm stray.txt")
    assert not (noted / "stray.txt").exists()
    assert not (noted / ".check-report" / "passed").exists()


# --- The hook ---


def hook_config(path: Path) -> list[dict[str, Any]]:
    data: Any = yaml.safe_load(path.read_text(encoding="utf-8"))  # pyright: ignore[reportUnknownMemberType]
    return [
        hook
        for repo in cast(list[dict[str, Any]], data["repos"])
        for hook in cast(list[dict[str, Any]], repo["hooks"])
    ]


def test_the_hook_runs_after_the_refusal_of_main(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    for path in (project / ".pre-commit-config.yaml", ROOT / ".pre-commit-config.yaml"):
        hooks = hook_config(path)
        ids = [hook["id"] for hook in hooks]
        refusal = ids.index("playbook-pre-push")
        assert ids[refusal + 1 :] == ["playbook-push-check"], path
        assert hooks[refusal]["fail_fast"] is True, path
        assert hooks[refusal + 1] == {
            "id": "playbook-push-check",
            "name": "full check before a push (EN-1)",
            "entry": "scripts/push-check",
            "language": "system",
            "stages": ["pre-push"],
            "pass_filenames": False,
            "always_run": True,
            "verbose": True,
        }, path


class Hooked:
    """A pushable project with the hooks installed by a real pre-commit, and a local bare
    repo as `origin` whose `main` is already pushed.

    Only the `repo: local` hooks are kept, so nothing is fetched from the network. Every
    command that can run a hook gets `env`, which keeps pre-commit's cache in `tmp_path`.
    """

    def __init__(self, tmp_path: Path) -> None:
        self.project = pushable(tmp_path)
        self.remote = tmp_path / "remote.git"
        self.env = push_env(tmp_path, PRE_COMMIT_HOME=str(tmp_path / "pre-commit home"))
        config_path = self.project / ".pre-commit-config.yaml"
        config: Any = yaml.safe_load(config_path.read_text(encoding="utf-8"))  # pyright: ignore[reportUnknownMemberType]
        config["repos"] = [repo for repo in config["repos"] if repo["repo"] == "local"]
        config_path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")  # pyright: ignore[reportUnknownMemberType]
        git(self.project, "add", ".")
        commit(self.project)
        git(tmp_path, "init", "-q", "--bare", str(self.remote))
        git(self.project, "remote", "add", "origin", str(self.remote))
        git(self.project, "push", "-q", "origin", "main")
        code, output = self.sh(sys.executable, "-m", "pre_commit", "install")
        assert code == 0, output

    def sh(self, *args: str) -> tuple[int, str]:
        done = subprocess.run(  # noqa: S603
            list(args), cwd=self.project, env=self.env, capture_output=True, text=True, check=False
        )
        return done.returncode, done.stdout + done.stderr

    def commit(self, name: str = "") -> str:
        return commit(self.project, name, env=self.env)

    def pushed(self, branch: str) -> str:
        """The commit `branch` is at on the remote, or nothing."""
        return self.sh("git", "ls-remote", "origin", f"refs/heads/{branch}")[1].split("\t")[0]


def test_a_real_push_runs_the_hook(tmp_path: Path) -> None:
    repo = Hooked(tmp_path)
    repo.commit("broken.txt")
    code, output = repo.sh("git", "push", "origin", "work")
    assert code != 0, output
    assert "FAIL RE-2 fake" in output and STOPPED_FAILED in output
    assert repo.pushed("work") == ""

    git(repo.project, "rm", "-q", "broken.txt")
    fixed = repo.commit()
    # pre-commit sets an unstaged edit aside before it runs a hook; the push still stops.
    (repo.project / "work.txt").write_text("an edit\n", encoding="utf-8")
    code, output = repo.sh("git", "push", "origin", "work")
    assert code != 0, output
    assert STOPPED_DIRTY in output
    assert repo.pushed("work") == ""
    assert (repo.project / "work.txt").read_text(encoding="utf-8") == "an edit\n"
    assert len(runs(tmp_path)) == 1

    git(repo.project, "checkout", "-q", "work.txt")
    code, output = repo.sh("git", "push", "origin", "work")
    assert code == 0, output
    assert "All checks passed" in output
    assert repo.pushed("work") == fixed
    assert runs(tmp_path) == ["run none"] * 2

    # A push to main is refused at once: the full check does not run.
    code, output = repo.sh("git", "push", "origin", "work:main")
    assert code != 0, output
    assert "this push goes to main" in output
    assert "Already checked" not in output and len(runs(tmp_path)) == 2


def test_a_real_push_of_another_branch_to_an_address_is_stopped(tmp_path: Path) -> None:
    """pre-commit takes a push to an address, not a remote's name, for the whole tree and
    leaves PRE_COMMIT_TO_REF out; the branch open here must not be checked in its place."""
    repo = Hooked(tmp_path)
    git(repo.project, "checkout", "-q", "-b", "bad", env=repo.env)
    repo.commit("broken.txt")
    git(repo.project, "checkout", "-q", "work", env=repo.env)
    code, output = repo.sh("git", "push", str(repo.remote), "bad:refs/heads/bad3")
    assert code != 0, output
    assert STOPPED_BRANCH in output
    assert repo.pushed("bad3") == ""
    assert runs(tmp_path) == []

    code, output = repo.sh("git", "push", str(repo.remote), "work")
    assert code == 0, output
    assert repo.pushed("work") == head(repo.project)
    assert len(runs(tmp_path)) == 1
