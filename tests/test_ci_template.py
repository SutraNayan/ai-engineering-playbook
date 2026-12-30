"""Tests for a new project's CI workflow, Dependabot settings and pre-commit hooks."""

import hashlib
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import Any, cast

import pytest
import yaml  # pyright: ignore[reportMissingModuleSource, reportMissingTypeStubs]

from test_project_scripts import make_project, write_tool

ROOT = Path(__file__).resolve().parent.parent
PINNED_USES = re.compile(r"^\s*-?\s*uses: [\w.-]+/[\w./-]+@[0-9a-f]{40} # v\d\S*$")
FAKE_PIN = "0123456789abcdef0123456789abcdef01234567"
# gitleaks_8.30.1_linux_x64.tar.gz, from the release's checksums file (checked 2026-12-08).
GITLEAKS_SHA256 = "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb"
RENDERED = (".github/workflows/ci.yml", ".github/dependabot.yml", ".pre-commit-config.yaml")


def load(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))  # pyright: ignore[reportUnknownMemberType]
    assert isinstance(data, dict)
    return cast(dict[str, Any], data)


def workflow(project: Path) -> dict[str, Any]:
    return load(project / ".github" / "workflows" / "ci.yml")


def step_runs(job: dict[str, Any]) -> list[str]:
    return [str(step.get("run", "")) for step in cast(list[dict[str, Any]], job["steps"])]


# --- The tests the brief names ---


def test_ci_template_has_alarm_job_on_main_only(tmp_path: Path) -> None:
    flow = workflow(make_project(tmp_path))
    alarm = flow["jobs"]["alarm"]
    assert alarm["needs"] == "check"
    assert alarm["if"] == "failure() && github.ref == 'refs/heads/main'"
    assert alarm["permissions"] == {"issues": "write"}
    (step,) = alarm["steps"]
    assert step["env"]["GH_TOKEN"] == "${{ github.token }}"  # noqa: S105 (an expression, not a secret)
    script = step["run"]
    assert 'gh api "repos/${GITHUB_REPOSITORY}/issues"' in script
    assert '-f "title=main is broken: ${short}"' in script
    assert 'short="${GITHUB_SHA:0:7}"' in script
    assert "actions/runs/${GITHUB_RUN_ID}" in script
    # One open "main is broken" issue at a time: a later failure comments on it.
    assert 'issues?state=open&per_page=100" --jq' in script
    assert 'startswith("main is broken:")' in script
    assert 'gh api "repos/${GITHUB_REPOSITORY}/issues/${open}/comments"' in script


def test_ci_template_actions_pinned(tmp_path: Path) -> None:
    project = make_project(tmp_path, languages=("fake-lang", "fake-strict"))
    found = subprocess.run(  # noqa: S603
        [sys.executable, "scripts/playbook_check.py", "workflows"],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )
    assert found.returncode == 0, found.stdout
    text = (project / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    uses = [line for line in text.splitlines() if "uses:" in line]
    assert uses, text
    for line in uses:
        assert PINNED_USES.match(line), line
    assert f"uses: example-org/setup-fake-lang@{FAKE_PIN} # v1.0.0" in text
    assert f"uses: example-org/setup-fake-strict@{FAKE_PIN} # v2.0.0" in text
    steps = cast(list[dict[str, Any]], workflow(project)["jobs"]["check"]["steps"])
    strict = next(s for s in steps if "setup-fake-strict" in str(s.get("uses")))
    assert strict["with"] == {"tool-version": "2"}


def test_precommit_has_commit_msg_hook(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    config = load(project / ".pre-commit-config.yaml")
    assert config["default_install_hook_types"] == ["pre-commit", "commit-msg", "pre-push"]
    assert config["default_stages"] == ["pre-commit"]
    hooks = {hook["id"]: hook for repo in config["repos"] for hook in repo["hooks"]}
    message = hooks["playbook-commit-msg"]
    assert message["entry"] == "scripts/py scripts/playbook_check.py commit-msg"
    assert message["stages"] == ["commit-msg"]
    assert message["language"] == "system"
    push = hooks["playbook-pre-push"]
    assert push["entry"] == "scripts/py scripts/playbook_check.py pre-push"
    assert push["stages"] == ["pre-push"]
    assert (push["pass_filenames"], push["always_run"]) == (False, True)
    (gitleaks,) = [
        r for r in config["repos"] if r["repo"] == "https://github.com/gitleaks/gitleaks"
    ]
    assert re.fullmatch(r"[0-9a-f]{40}", gitleaks["rev"])
    assert [h["id"] for h in gitleaks["hooks"]] == ["gitleaks"]
    valid = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "pre_commit", "validate-config", ".pre-commit-config.yaml"],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )
    assert valid.returncode == 0, valid.stdout + valid.stderr


# --- More checks on the same templates ---


def test_ci_check_job_runs_setup_then_check(tmp_path: Path) -> None:
    flow = workflow(make_project(tmp_path))
    check = flow["jobs"]["check"]
    assert "name" not in check  # the check run is named "check", as scripts/setup asks
    assert check["permissions"] == {"contents": "read"}
    steps = cast(list[dict[str, Any]], check["steps"])
    assert steps[0]["uses"].startswith("actions/checkout@")
    assert steps[0]["with"] == {"fetch-depth": 0}
    runs = step_runs(check)
    order = [runs.index("scripts/setup --ci"), runs.index("scripts/check")]
    assert order == sorted(order)
    assert "scripts/check --all" in runs
    (gitleaks,) = [s for s in steps if "sha256sum --check" in str(s.get("run", ""))]
    assert gitleaks["env"] == {"GITLEAKS_VERSION": "8.30.1", "GITLEAKS_SHA256": GITLEAKS_SHA256}
    assert "checksums.txt" not in gitleaks["run"]  # the literal above, not the release's own file
    for step in steps:
        if str(step.get("run", "")).startswith("scripts/check"):
            assert step["env"] == {"GH_TOKEN": "${{ github.token }}"}  # noqa: S105 (an expression)


def test_playbook_ci_checks_a_pull_request_update_once() -> None:
    # A bare `push:` also runs for every branch, so each update to an open pull request was
    # checked twice: once as a push and once as a pull request.
    flow = load(ROOT / ".github" / "workflows" / "ci.yml")
    triggers = cast(dict[Any, Any], flow)[True]  # YAML 1.1 reads the key `on` as true
    assert triggers == {"push": {"branches": ["main"]}, "pull_request": None}


def test_ci_runs_slow_checks_weekly_and_on_release_tags(tmp_path: Path) -> None:
    flow = workflow(make_project(tmp_path))
    triggers = cast(dict[Any, Any], flow)[True]  # YAML 1.1 reads the key `on` as true
    assert triggers["push"] == {"branches": ["main"], "tags": ["v*"]}
    assert "pull_request" in triggers
    (cron,) = [entry["cron"] for entry in triggers["schedule"]]
    assert cron.split()[0] not in ("0", "*"), cron
    assert cron.split()[4] == "1", cron  # Mondays only
    steps = {str(s.get("run")): s.get("if") for s in flow["jobs"]["check"]["steps"]}
    every = "github.event_name == 'schedule' || github.ref_type == 'tag'"
    assert steps["scripts/check --all"] == every
    assert steps["scripts/check"] == "github.event_name == 'push' && github.ref_type != 'tag'"


def test_rendered_files_keep_dollars_and_expressions(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    for relative in RENDERED:
        text = (project / relative).read_text(encoding="utf-8")
        assert "$$" not in text, relative
    ci = (project / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "${{ github.token }}" in ci
    assert "${GITLEAKS_VERSION}" in ci


def test_dependabot_updates_actions_and_hooks(tmp_path: Path) -> None:
    config = load(make_project(tmp_path) / ".github" / "dependabot.yml")
    assert config["version"] == 2
    ecosystems = {u["package-ecosystem"]: u for u in config["updates"]}
    assert set(ecosystems) == {"github-actions", "pre-commit"}
    for update in ecosystems.values():
        assert update["directory"] == "/"
        assert update["schedule"]["interval"] == "weekly"
        # build(deps): ..., a Conventional Commit; scripts/check lets off only the trailer.
        assert update["commit-message"] == {"prefix": "build", "include": "scope"}


def test_precommit_runs_each_listed_profile_step(tmp_path: Path) -> None:
    project = make_project(tmp_path, languages=("fake-lang", "fake-strict"))
    config = load(project / ".pre-commit-config.yaml")
    local = [h for r in config["repos"] if r["repo"] == "local" for h in r["hooks"]]
    profile_hooks = [h for h in local if not h["id"].startswith("playbook-")]
    # fake-lang lists CQ-1 and CQ-3; fake-strict lists CQ-1 only.
    ids = [h["id"] for h in profile_hooks]
    assert ids == ["cq-1-fake-lang", "cq-1-fake-strict", "cq-3-fake-lang"]
    for hook in profile_hooks:
        assert hook["language"] == "system"
        assert hook["pass_filenames"] is False
        assert hook["always_run"] is True
    lang = {h["id"]: h for h in profile_hooks}["cq-1-fake-lang"]
    assert lang["entry"] == "bash -c true"
    ran = subprocess.run(shlex.split(lang["entry"]), cwd=project, check=False)  # noqa: S603
    assert ran.returncode == 0


def test_precommit_hook_runs_in_the_step_workdir(tmp_path: Path) -> None:
    from test_init import PUBLISHER, SHAPE_IDS, make_root, write_profile

    root = make_root(tmp_path)
    body = (
        'precommit = ["CQ-1"]\n'
        '[answers.CQ-1]\ntool = "in-app"\ncommand = "test -f marker"\n'
        f'workdir = "app dir"\n{PUBLISHER}\n'
    )
    for qid in ("CQ-2", "CQ-3", "CQ-4", "CQ-6", "RE-2", "RE-3", "SE-2", "SE-3", "PE-1", *SHAPE_IDS):
        body += f'[answers.{qid}]\ngap = "not in this fixture"\n'
    write_profile(root / "profiles" / "language" / "wd", "wd", "language", body)
    project = make_project(tmp_path, languages=("wd",), root=root)
    (hook,) = [
        h
        for r in load(project / ".pre-commit-config.yaml")["repos"]
        for h in r["hooks"]
        if h["id"] == "cq-1-wd"
    ]
    (project / "app dir").mkdir()
    (project / "app dir" / "marker").write_text("x\n", encoding="utf-8")
    ran = subprocess.run(shlex.split(hook["entry"]), cwd=project, check=False)  # noqa: S603
    assert ran.returncode == 0, hook["entry"]


def test_precommit_installs_a_pre_push_hook_that_refuses_main(tmp_path: Path) -> None:
    """A real pre-commit (the dev dependency) installs the hooks; a push to main is refused.

    Only the `repo: local` hooks are kept, so nothing is fetched from the network.
    """
    project = make_project(tmp_path, size="small")
    config_path = project / ".pre-commit-config.yaml"
    config = load(config_path)
    assert config["default_install_hook_types"] == ["pre-commit", "commit-msg", "pre-push"]
    config["repos"] = [repo for repo in config["repos"] if repo["repo"] == "local"]
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")  # pyright: ignore[reportUnknownMemberType]
    env = {**os.environ, "PRE_COMMIT_HOME": str(tmp_path / "pre-commit home")}
    for key in ("GIT_DIR", "GIT_WORK_TREE"):
        env.pop(key, None)

    def sh(*args: str, cwd: Path = project) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603
            list(args), cwd=cwd, env=env, capture_output=True, text=True, check=False
        )

    identity = ("-c", "user.name=T", "-c", "user.email=t@example.com")
    remote = tmp_path / "remote.git"
    assert sh("git", "init", "-q", "--bare", str(remote), cwd=tmp_path).returncode == 0
    for args in (
        ("git", "init", "-q", "-b", "main"),
        ("git", "add", "-A"),
        ("git", *identity, "commit", "-q", "-m", "feat: start\n\nBuilt-with: human"),
        ("git", "remote", "add", "origin", str(remote)),
    ):
        assert sh(*args).returncode == 0, args
    installed = sh(sys.executable, "-m", "pre_commit", "install")
    assert installed.returncode == 0, installed.stdout + installed.stderr
    assert ".git/hooks/pre-push" in installed.stdout
    # The first push makes main on the remote; the setup guide says to skip the hook once.
    first = sh("git", "push", "-q", "--no-verify", "origin", "main")
    assert first.returncode == 0, first.stderr
    assert sh("git", "checkout", "-q", "-b", "work").returncode == 0
    message = "fix: a change\n\nBuilt-with: claude"
    assert sh("git", *identity, "commit", "-q", "--allow-empty", "-m", message).returncode == 0
    branch = sh("git", "push", "origin", "work")
    assert branch.returncode == 0, branch.stdout + branch.stderr
    assert "no push to main (EN-3)" in branch.stdout + branch.stderr
    for refspec in ("work:main", "HEAD:refs/heads/main"):
        refused = sh("git", "push", "origin", refspec)
        assert refused.returncode != 0, refspec
        assert "this push goes to main" in refused.stdout + refused.stderr, refspec
    assert sh("git", "checkout", "-q", "main").returncode == 0
    assert sh("git", *identity, "commit", "-q", "--allow-empty", "-m", message).returncode == 0
    refused = sh("git", "push", "origin", "main")
    assert refused.returncode != 0
    assert "this push goes to main" in refused.stdout + refused.stderr


ALARM_GH = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$GH_LOG"
case "$2" in
  *"issues?state=open"*)
    [ -n "${GH_LIST_FAIL:-}" ] && { echo "gh: HTTP 502" >&2; exit 1; }
    printf '%s' "$GH_ISSUES" | jq -r "$4" ;;
esac
"""


@pytest.mark.parametrize(
    ("issues", "list_fails", "expected"),
    [
        ("[]", False, "issues -f title=main is broken: abcdef1"),
        ('[{"number": 9, "title": "main is broken: 1234567"}]', False, "issues/9/comments"),
        ('[{"number": 9, "title": "main is broken: x", "pull_request": {}}]', False, "title="),
        ('[{"number": 9, "title": "main is broken: 1234567"}]', True, "title="),
    ],
)
def test_alarm_opens_one_issue_and_comments_on_it_after(
    tmp_path: Path, issues: str, list_fails: bool, expected: str
) -> None:
    (step,) = workflow(make_project(tmp_path))["jobs"]["alarm"]["steps"]
    folder = tmp_path / "bin"
    folder.mkdir()
    (folder / "gh").write_text(ALARM_GH, encoding="utf-8")
    (folder / "gh").chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{folder}{os.pathsep}{os.environ['PATH']}",
        "GH_LOG": str(tmp_path / "gh.log"),
        "GH_ISSUES": issues,
        "GITHUB_SHA": "abcdef1234567890",
        "GITHUB_REPOSITORY": "someone/sample-app",
        "GITHUB_SERVER_URL": "https://github.com",
        "GITHUB_RUN_ID": "42",
    }
    if list_fails:
        env["GH_LIST_FAIL"] = "1"
    done = subprocess.run(  # noqa: S603
        ["bash", "-e", "-c", step["run"]],  # noqa: S607 (GitHub runs a step's script with bash -e)
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    log = (tmp_path / "gh.log").read_text(encoding="utf-8").splitlines()
    writes = [line for line in log if line.startswith("api ")][1:]
    assert len(writes) == 1, writes
    assert expected in writes[0], writes


def test_ci_pull_request_passes_base(tmp_path: Path) -> None:
    flow = workflow(make_project(tmp_path))
    steps = cast(list[dict[str, Any]], flow["jobs"]["check"]["steps"])
    (pull,) = [s for s in steps if str(s.get("run", "")).startswith("scripts/check --base")]
    assert pull["run"] == 'scripts/check --base "origin/$GITHUB_BASE_REF"'
    assert pull["if"] == "github.event_name == 'pull_request'"
    assert pull["env"] == {"GH_TOKEN": "${{ github.token }}"}  # noqa: S105 (an expression)
    assert "${{" not in pull["run"]


# --- How to install gitleaks by hand: the setup guides ---


def gitleaks_steps(folder: Path) -> tuple[str, str]:
    """The part of a setup guide called "Install gitleaks", and the Linux commands in it."""
    text = (folder / "docs" / "setup" / "README.md").read_text(encoding="utf-8")
    (part,) = re.findall(r"^#+ Install gitleaks\n(.*?)(?=^#+ )", text, re.MULTILINE | re.DOTALL)
    (commands,) = re.findall(r"^```\n(.*?)^```$", part, re.MULTILINE | re.DOTALL)
    return part, commands


def test_setup_guides_install_the_gitleaks_that_ci_uses(tmp_path: Path) -> None:
    for folder in (make_project(tmp_path), ROOT):
        steps = cast(list[dict[str, Any]], workflow(folder)["jobs"]["check"]["steps"])
        (ci,) = [s for s in steps if "sha256sum --check" in str(s.get("run", ""))]
        part, commands = gitleaks_steps(folder)
        assert "`brew install gitleaks`" in part, folder
        assert f"version={ci['env']['GITLEAKS_VERSION']}\n" in commands, folder
        assert f"sha256={ci['env']['GITLEAKS_SHA256']}\n" in commands, folder
        address = "https://github.com/gitleaks/gitleaks/releases/download/v"
        assert address in ci["run"] and address in commands, folder
        assert "sha256sum --check --strict" in commands, folder


@pytest.mark.skipif(shutil.which("sha256sum") is None, reason="the commands are for Linux")
def test_the_guide_s_linux_commands_install_only_the_right_file(tmp_path: Path) -> None:
    """Run them with a stand-in for the download: refused as it is, installed once it matches."""
    _, commands = gitleaks_steps(make_project(tmp_path))
    write_tool(tmp_path / "made", "gitleaks", "#!/bin/sh\necho the real one\n")
    release = tmp_path / "release.tar.gz"
    with tarfile.open(release, "w:gz") as tar:
        tar.add(tmp_path / "made" / "gitleaks", "gitleaks")
    curl = '#!/bin/sh\nfor last; do :; done\ncp "$RELEASE" "${last##*/}"\n'
    write_tool(tmp_path / "bin", "curl", curl)
    env = {
        **os.environ,
        "PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(tmp_path / "home"),
        "TMPDIR": str(tmp_path),
        "RELEASE": str(release),
    }
    where = tmp_path / "here"
    where.mkdir()
    installed = tmp_path / "home" / ".local" / "bin" / "gitleaks"
    sha256 = hashlib.sha256(release.read_bytes()).hexdigest()
    for text, works in ((commands, False), (commands.replace(GITLEAKS_SHA256, sha256), True)):
        done = subprocess.run(  # noqa: S603
            ["bash", "-c", text],  # noqa: S607
            cwd=where,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert (done.returncode == 0) == works, done.stdout + done.stderr
        assert installed.exists() == works
    assert os.access(installed, os.X_OK)
    assert not list(where.iterdir()), "a file left in the project would stop the next push"
