"""Tests for a new project's scripts/cloud-start and the settings entry that runs it.

A Claude Code cloud session starts from a fresh copy of the project, where the git hooks
are not switched on. The setup step of the project made here writes the three hooks itself,
so no real pre-commit is needed.
"""

import json
import shutil
from pathlib import Path

from playbook_tools import generated
from test_project_scripts import (
    HOOK_NAMES,
    bare_bin,
    environment,
    git,
    make_project,
    notes_block,
    run,
)

ON = "The automatic checks are on.\n"
FAILED = "The automatic checks could not be switched on: run scripts/setup and read what it says.\n"
NO_GITLEAKS = (
    "Every push will be stopped until gitleaks is installed: "
    'see "Install gitleaks" in docs/setup/README.md.\n'
)
INSTALL_HOOKS = (
    'echo ran >> "$SETUP_LOG"\n'
    f"for hook in {' '.join(HOOK_NAMES)}; do "
    'printf \'#!/bin/sh\\n\' > ".git/hooks/$hook"; chmod +x ".git/hooks/$hook"; done\n'
)
COMMAND = '"$CLAUDE_PROJECT_DIR"/scripts/cloud-start'
SESSION_START = [
    {
        "matcher": "startup|resume",
        "hooks": [{"type": "command", "command": COMMAND, "timeout": 600}],
    }
]


def cloud_project(tmp_path: Path, setup: str = INSTALL_HOOKS) -> Path:
    project = make_project(tmp_path)
    git(project, "init", "-q", "-b", "main")
    git(project, "remote", "add", "origin", "https://github.com/someone/sample-app.git")
    (project / ".playbook" / "setup.txt").write_text(setup, encoding="utf-8")
    return project


def cloud_env(tmp_path: Path, remote: str | None = "true", **extra: str) -> dict[str, str]:
    env = environment(tmp_path, SETUP_LOG=str(tmp_path / "setup.log"), **extra)
    env.pop("CLAUDE_CODE_REMOTE", None)  # This test run may itself be in a cloud session.
    if remote is not None:
        env["CLAUDE_CODE_REMOTE"] = remote
    env["TMPDIR"] = str(tmp_path)
    return env


def start(project: Path, env: dict[str, str]) -> tuple[int, str, str]:
    result = run(project, "cloud-start", env, cwd=project.parent)
    return result.returncode, result.stdout, result.stderr


def setup_runs(tmp_path: Path) -> int:
    log = tmp_path / "setup.log"
    return len(log.read_text(encoding="utf-8").splitlines()) if log.exists() else 0


def hooks_there(project: Path) -> bool:
    return all((project / ".git" / "hooks" / name).is_file() for name in HOOK_NAMES)


def test_does_nothing_on_a_normal_computer(tmp_path: Path) -> None:
    project = cloud_project(tmp_path)
    for remote in (None, "false"):
        assert start(project, cloud_env(tmp_path, remote)) == (0, "", ""), remote
    assert setup_runs(tmp_path) == 0
    assert not hooks_there(project)


def test_switches_the_hooks_on_in_a_cloud_session(tmp_path: Path) -> None:
    project = cloud_project(tmp_path)
    before = notes_block(project)
    assert start(project, cloud_env(tmp_path)) == (0, ON, "")
    assert setup_runs(tmp_path) == 1
    assert hooks_there(project)
    # Opening a session changes nothing on GitHub or in docs/QUALITY.md.
    assert not (tmp_path / "gh.log").exists()
    assert notes_block(project) == before
    assert not list(tmp_path.glob("cloud-start.*")), "the log is removed after a good setup"


def test_switches_the_hooks_on_where_the_cloud_machine_sets_ci(tmp_path: Path) -> None:
    project = cloud_project(tmp_path)
    env = cloud_env(tmp_path, CI="true", PLAYBOOK_SETUP_CI="1")
    assert start(project, env) == (0, ON, "")
    assert hooks_there(project)


def test_does_nothing_when_the_hooks_are_on(tmp_path: Path) -> None:
    project = cloud_project(tmp_path)
    env = cloud_env(tmp_path)
    assert start(project, env) == (0, ON, "")
    assert start(project, env) == (0, "", "")
    assert setup_runs(tmp_path) == 1


def without_gitleaks(tmp_path: Path) -> dict[str, str]:
    folder = bare_bin(tmp_path)
    for name in ("mktemp", "chmod", "grep"):
        (folder / name).symlink_to(str(shutil.which(name)))
    return {**cloud_env(tmp_path), "PATH": str(folder)}


def test_says_so_when_gitleaks_is_missing(tmp_path: Path) -> None:
    project = cloud_project(tmp_path)
    env = without_gitleaks(tmp_path)
    assert start(project, env)[:2] == (0, ON + NO_GITLEAKS)
    # The hooks are on by now, and gitleaks is still missing.
    assert start(project, env)[:2] == (0, NO_GITLEAKS)
    assert setup_runs(tmp_path) == 1


def test_a_failed_setup_says_nothing_of_gitleaks(tmp_path: Path) -> None:
    project = cloud_project(tmp_path, "false\n")
    assert start(project, without_gitleaks(tmp_path))[:2] == (0, FAILED)


def test_a_check_that_does_not_use_gitleaks_does_not_ask_for_it(tmp_path: Path) -> None:
    project = cloud_project(tmp_path)
    (project / "scripts" / "check").write_text("#!/usr/bin/env bash\n", encoding="utf-8")
    assert start(project, without_gitleaks(tmp_path))[:2] == (0, ON)


def test_a_failed_setup_still_exits_0_and_says_so(tmp_path: Path) -> None:
    project = cloud_project(tmp_path, "echo broken; false\n")
    assert start(project, cloud_env(tmp_path)) == (0, FAILED, "")
    (log,) = tmp_path.glob("cloud-start.*")
    assert "broken" in log.read_text(encoding="utf-8")


def test_a_setup_that_leaves_the_hooks_off_is_not_called_on(tmp_path: Path) -> None:
    project = cloud_project(tmp_path, "true\n")
    assert start(project, cloud_env(tmp_path)) == (0, FAILED, "")


def test_a_project_git_refuses_to_open_is_not_called_on(tmp_path: Path) -> None:
    """Git refuses a folder another user owns ("dubious ownership"), so nobody can tell
    whether the hooks are on. The last variable is git's own way to test that."""
    project = cloud_project(tmp_path)
    env = cloud_env(
        tmp_path,
        GIT_CONFIG_GLOBAL="/dev/null",
        GIT_CONFIG_SYSTEM="/dev/null",
        GIT_TEST_ASSUME_DIFFERENT_OWNER="1",
    )
    assert start(project, env) == (0, FAILED, "")
    assert setup_runs(tmp_path) == 1


def test_runs_setup_when_the_hooks_cannot_be_asked_about_yet(tmp_path: Path) -> None:
    # No suitable Python until setup has run.
    project = cloud_project(tmp_path, INSTALL_HOOKS + "touch python-ready\n")
    launcher = project / "scripts" / "py"
    (project / "scripts" / "py-real").write_bytes(launcher.read_bytes())
    (project / "scripts" / "py-real").chmod(0o755)
    launcher.write_text(
        '#!/usr/bin/env bash\n[ -f python-ready ] || exit 127\nexec scripts/py-real "$@"\n',
        encoding="utf-8",
    )
    assert start(project, cloud_env(tmp_path)) == (0, ON, "")
    assert setup_runs(tmp_path) == 1


def test_setup_no_protection_never_calls_gh(tmp_path: Path) -> None:
    project = cloud_project(tmp_path, INSTALL_HOOKS + 'echo "ci=${PLAYBOOK_SETUP_CI:-no}"\n')
    before = notes_block(project)
    env = cloud_env(tmp_path, PLAYBOOK_SETUP_CI="1")
    result = run(project, "setup", env, "--no-protection")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ci=no" in result.stdout.splitlines()
    assert "Branch protection skipped (--no-protection)." in result.stdout.splitlines()
    assert hooks_there(project)
    assert not (tmp_path / "gh.log").exists()
    assert notes_block(project) == before


def test_settings_run_cloud_start_when_a_session_starts(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    for folder in (project, generated.find_root()):
        text = (folder / ".claude" / "settings.json").read_text(encoding="utf-8")
        assert json.loads(text)["hooks"] == {"SessionStart": SESSION_START}, folder
