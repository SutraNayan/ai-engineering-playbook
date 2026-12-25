"""scripts/check and Dependabot's commits (CQ-7).

Dependabot cannot add the Built-with trailer. scripts/check lets its commit off the
trailer, and still checks the first line, only when GitHub vouches for the commit: in
CI, with GH_TOKEN and GITHUB_REPOSITORY set, GitHub's answer for the commit names
Dependabot's address as author, GitHub as committer, and a verified signature. A fake
`gh` answers `gh api repos/{repo}/commits/{sha}` from GH_COMMIT by running the script's
`--jq` filter with the system `jq`, as `gh` does with its built-in jq.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from test_project_scripts import environment, git, make_project, result_lines, run, write_tool

DEPENDABOT = "49699333+dependabot[bot]@users.noreply.github.com"
REPO = "someone/sample-app"
BUMP = "build(deps): bump actions/checkout from 7.0.1 to 7.1.0"
MESSAGE = (
    f"{BUMP}\n\nBumps actions/checkout.\n\nSigned-off-by: dependabot[bot] <support@github.com>"
)
LET_OFF = "PASS CQ-7 commit-msg (Dependabot's commit, verified by GitHub: no Built-with trailer)"
FAKE_GH = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$GH_LOG"
[ "$1" = api ] || exit 0
[ "${GH_FAIL:-}" = 1 ] && { echo "gh: Not Found (HTTP 404)" >&2; exit 1; }
printf '%s' "$GH_COMMIT" | jq -r "$4"
"""


def answer(
    author: str = DEPENDABOT, committer: str = "noreply@github.com", verified: bool = True
) -> str:
    """GitHub's answer for a commit, with the fields the check reads."""
    return json.dumps(
        {
            "commit": {
                "author": {"name": "dependabot[bot]", "email": author},
                "committer": {"name": "GitHub", "email": committer},
                "verification": {
                    "verified": verified,
                    "reason": "valid" if verified else "unsigned",
                },
            }
        }
    )


def ci_env(tmp_path: Path, **extra: str) -> dict[str, str]:
    """The environment of the CI step: a token, the repo's name and the fake gh."""
    env = environment(tmp_path, GH_TOKEN="dummy-token", GITHUB_REPOSITORY=REPO)  # noqa: S106
    write_tool(tmp_path / "fake bin", "gh", FAKE_GH)
    env["GH_COMMIT"] = answer()
    env.update(extra)
    return env


def commit_as(project: Path, author: str, committer: str, message: str) -> str:
    """Make an empty commit with this author and committer; return its SHA."""
    git(
        project,
        "-c",
        "user.name=Someone",
        "-c",
        f"user.email={committer}",
        "commit",
        "-q",
        "--allow-empty",
        f"--author=dependabot[bot] <{author}>",
        "-m",
        message,
    )
    done = subprocess.run(
        ["git", "rev-parse", "HEAD"],  # noqa: S607
        cwd=project,
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.strip()


def started(tmp_path: Path) -> Path:
    project = make_project(tmp_path, size="small")
    git(project, "init", "-q", "-b", "main")
    git(project, "add", ".")
    identity = ("-c", "user.name=T", "-c", "user.email=t@example.com")
    git(project, *identity, "commit", "-q", "-m", "feat: start\n\nBuilt-with: human")
    return project


def gh_calls(tmp_path: Path) -> list[str]:
    log = tmp_path / "gh.log"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


def cq7(output: str) -> str:
    (line,) = [line for line in result_lines(output) if " CQ-7 " in line]
    return line


@pytest.fixture(autouse=True)
def needs_jq() -> None:
    assert shutil.which("jq"), "the fake gh needs jq: brew install jq, or apt-get install jq"


def test_verified_dependabot_commit_needs_no_trailer(tmp_path: Path) -> None:
    project = started(tmp_path)
    sha = commit_as(project, DEPENDABOT, "noreply@github.com", MESSAGE)
    result = run(project, "check", ci_env(tmp_path))
    assert result.returncode == 0, result.stdout
    assert cq7(result.stdout) == LET_OFF
    (call,) = gh_calls(tmp_path)
    assert call.startswith(f"api repos/{REPO}/commits/{sha} --jq ")
    assert DEPENDABOT in call and "verification.verified == true" in call


def test_a_pull_request_merge_reads_the_dependabot_commit_merged_in(tmp_path: Path) -> None:
    """CI on a pull request, or on main after scripts/merge, checks HEAD^2."""
    project = started(tmp_path)
    git(project, "checkout", "-q", "-b", "dependabot/github_actions/actions/checkout-7.1.0")
    sha = commit_as(project, DEPENDABOT, "noreply@github.com", MESSAGE)
    git(project, "checkout", "-q", "main")
    identity = ("-c", "user.name=GitHub", "-c", "user.email=noreply@github.com")
    merge = "Merge pull request #3 from someone/dependabot/github_actions"
    git(
        project,
        *identity,
        "merge",
        "-q",
        "--no-ff",
        "-m",
        merge,
        "dependabot/github_actions/actions/checkout-7.1.0",
    )
    result = run(project, "check", ci_env(tmp_path))
    assert cq7(result.stdout) == LET_OFF
    assert gh_calls(tmp_path)[0].startswith(f"api repos/{REPO}/commits/{sha} ")


def test_unverified_dependabot_commit_still_needs_the_trailer(tmp_path: Path) -> None:
    project = started(tmp_path)
    commit_as(project, DEPENDABOT, "noreply@github.com", MESSAGE)
    result = run(project, "check", ci_env(tmp_path, GH_COMMIT=answer(verified=False)))
    assert result.returncode == 1
    assert cq7(result.stdout).startswith("FAIL CQ-7 commit-msg (a commit from Dependabot's address")
    assert "Built-with trailer is missing" in result.stdout


@pytest.mark.parametrize(
    "github_says",
    [
        # Signed with the person's own key: verified, but the committer is the person.
        answer(committer="t@example.com"),
        # GitHub's record of the commit names someone else as author.
        answer(author="t@example.com"),
    ],
)
def test_a_spoofed_dependabot_address_is_not_let_off(tmp_path: Path, github_says: str) -> None:
    project = started(tmp_path)
    commit_as(project, DEPENDABOT, "t@example.com", MESSAGE)
    result = run(project, "check", ci_env(tmp_path, GH_COMMIT=github_says))
    assert result.returncode == 1
    assert cq7(result.stdout).startswith("FAIL CQ-7 commit-msg")


def test_without_a_token_a_dependabot_commit_is_not_let_off(tmp_path: Path) -> None:
    """On a person's computer (no GH_TOKEN) GitHub is never asked, and nothing is let off."""
    project = started(tmp_path)
    commit_as(project, DEPENDABOT, "noreply@github.com", MESSAGE)
    env = ci_env(tmp_path)
    for key in ("GH_TOKEN", "GITHUB_REPOSITORY"):
        env.pop(key)
    result = run(project, "check", env)
    assert result.returncode == 1
    assert "only in CI, where GitHub confirms" in cq7(result.stdout)
    assert gh_calls(tmp_path) == []


def test_when_github_cannot_answer_nothing_is_let_off(tmp_path: Path) -> None:
    project = started(tmp_path)
    commit_as(project, DEPENDABOT, "noreply@github.com", MESSAGE)
    result = run(project, "check", ci_env(tmp_path, GH_FAIL="1"))
    assert result.returncode == 1
    assert cq7(result.stdout).startswith("FAIL CQ-7 commit-msg")


def test_a_verified_dependabot_commit_still_needs_a_conventional_first_line(
    tmp_path: Path,
) -> None:
    project = started(tmp_path)
    commit_as(
        project, DEPENDABOT, "noreply@github.com", "Bump actions/checkout from 7.0.1 to 7.1.0"
    )
    result = run(project, "check", ci_env(tmp_path))
    assert result.returncode == 1
    assert cq7(result.stdout).startswith("FAIL CQ-7 commit-msg (Dependabot's commit")
    assert "first line is not in the form" in result.stdout


def test_other_commits_never_ask_github(tmp_path: Path) -> None:
    project = started(tmp_path)
    result = run(project, "check", ci_env(tmp_path))
    assert result.returncode == 0, result.stdout
    assert cq7(result.stdout) == "PASS CQ-7 commit-msg"
    assert gh_calls(tmp_path) == []


def test_dependabot_exemption_is_per_commit(tmp_path: Path) -> None:
    """With --base, GitHub is asked about each Dependabot-authored commit, one by one."""
    project = started(tmp_path)
    git(project, "checkout", "-q", "-b", "bump")
    verified = commit_as(project, DEPENDABOT, "noreply@github.com", MESSAGE)
    spoofed = commit_as(project, DEPENDABOT, "t@example.com", MESSAGE + "\n\nmore")
    env = ci_env(tmp_path)
    write_tool(
        tmp_path / "fake bin",
        "gh",
        FAKE_GH.replace(
            "printf '%s' \"$GH_COMMIT\"",
            'case "$2" in *'
            + spoofed
            + "*) GH_COMMIT=$GH_SPOOF ;; esac; printf '%s' \"$GH_COMMIT\"",
        ),
    )
    env["GH_SPOOF"] = answer(committer="t@example.com")
    result = run(project, "check", env, "--base", "main")
    assert result.returncode == 1
    calls = gh_calls(tmp_path)
    assert [call.split()[1].rsplit("/", 1)[1] for call in calls] == [verified, spoofed]
    assert cq7(result.stdout).startswith("FAIL CQ-7 commit-msgs")
    assert f"{spoofed[:7]} " in result.stdout and f"{verified[:7]} " not in result.stdout
    fixed = run(project, "check", ci_env(tmp_path), "--base", "main")
    assert fixed.returncode == 0, fixed.stdout
    assert (
        "PASS CQ-7 commit-msgs (Dependabot's commits, verified by GitHub: no Built-with trailer)"
        in result_lines(fixed.stdout)
    )
