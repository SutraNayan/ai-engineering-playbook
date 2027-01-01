"""Tests for a new project's scripts/check, scripts/setup and scripts/doctor.

Each test makes a project with `init_project` and fixture profiles whose
commands are `true` or `false`, then runs the script in a subprocess. Fake
`gh` and `gitleaks` programs on `PATH` stand in for the real ones.
"""

import json
import os
import re
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest

from playbook_tools import init
from test_init import PUBLISHER, SHAPE_IDS, confirm_lanes, make_root, options, write_profile

SCRIPTS = ("check", "setup", "doctor", "merge", "push-check", "cloud-start")
PROTECTION_403 = "Branch protection needs GitHub Pro on private repos; skipped."
NOTE_403 = (
    "- EN-6: branch protection is not available: GitHub refused it (HTTP 403); "
    "on a private repo it needs GitHub Pro (scripts/setup)"
)
NOTE_ON = (
    '- EN-6: branch protection is on for main, and the "check" CI job must pass (scripts/setup)'
)

# What this test run itself may have been started with: by CI, or by the pre-push hook.
HOOK_KEYS = (
    "CI",
    "PLAYBOOK_SETUP_CI",
    "PRE_COMMIT_LOCAL_BRANCH",
    "PRE_COMMIT_REMOTE_BRANCH",
    "PRE_COMMIT_TO_REF",
)
HOOK_NAMES = ("pre-commit", "commit-msg", "pre-push")
HOOKS_OFF = (
    "Note: the automatic checks are off in this copy of the project. "
    "Switch them on with scripts/setup."
)

IDENTITY = ("-c", "user.name=T", "-c", "user.email=t@example.com")
KIT_LINES = (
    "PASS CQ-5 structure",
    "PASS EN-7 adapters",
    "PASS SE-6 workflows",
    "PASS RE-7 what-works",
    "PASS EN-8 libraries",
    "SKIP CQ-7 commit-msg (no commits yet)",
    "PASS SE-1 gitleaks",
)
# Programs the scripts may call, linked into a bare PATH for tests that hide a tool.
BASICS = ("bash", "dirname", "python3", "git", "date", "mkdir", "rm", "tail", "sed", "cat")

FAKE_GH = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$GH_LOG"
case "$1" in
  auth) echo "Token: gho_FAKESECRET"; exit "${GH_AUTH_EXIT:-0}" ;;
  api)
    cat > "$GH_BODY"
    [ -n "${GH_API_ERR:-}" ] && echo "$GH_API_ERR" >&2
    exit "${GH_API_EXIT:-0}" ;;
  --version) echo "gh version 9.9.9 (fake)" ;;
esac
"""
# Where the scripts say the steps are; tests/test_ci_template.py checks they are there.
GITLEAKS_STEPS = 'see "Install gitleaks" in docs/setup/README.md'
FAKE_GITLEAKS = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$GITLEAKS_LOG"
echo "no leaks found"
"""


def write_tool(folder: Path, name: str, body: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(body, encoding="utf-8")
    path.chmod(0o755)


def fake_bin(tmp_path: Path) -> Path:
    folder = tmp_path / "fake bin"
    write_tool(folder, "gh", FAKE_GH)
    write_tool(folder, "gitleaks", FAKE_GITLEAKS)
    return folder


def bare_bin(tmp_path: Path) -> Path:
    """A folder holding only the basic programs, for a PATH without the optional tools."""
    folder = tmp_path / "bare bin"
    folder.mkdir()
    for name in BASICS:
        found = shutil.which(name)
        assert found, name
        (folder / name).symlink_to(found)
    return folder


def environment(tmp_path: Path, path: str | None = None, **extra: str) -> dict[str, str]:
    env = dict(os.environ)
    env["PATH"] = path if path is not None else f"{fake_bin(tmp_path)}{os.pathsep}{env['PATH']}"
    env["GH_LOG"] = str(tmp_path / "gh.log")
    env["GH_BODY"] = str(tmp_path / "gh-body.json")
    env["GITLEAKS_LOG"] = str(tmp_path / "gitleaks.log")
    for key in (*HOOK_KEYS, "GIT_DIR", "GIT_WORK_TREE", "GH_TOKEN", "GITHUB_TOKEN"):
        env.pop(key, None)
    env.update(extra)
    return env


def make_project(
    tmp_path: Path,
    languages: tuple[str, ...] = ("fake-lang",),
    size: str = "full",
    target: Path | None = None,
    root: Path | None = None,
) -> Path:
    opts = options(tmp_path, size=size, languages=languages, root=root)
    if target is not None:
        opts = replace(opts, target=target)
    init.init_project(opts)
    confirm_lanes(opts.target)
    return opts.target


def run(
    project: Path, script: str, env: dict[str, str], *args: str, cwd: Path | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [str(project / "scripts" / script), *args],
        cwd=cwd or project,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )


def git(project: Path, *args: str, env: dict[str, str] | None = None) -> None:
    subprocess.run(["git", *args], cwd=project, env=env, check=True, capture_output=True)  # noqa: S603, S607


def result_lines(output: str) -> list[str]:
    return [line for line in output.splitlines() if re.match(r"^(PASS|FAIL|SKIP) ", line)]


def notes_block(project: Path) -> str:
    text = (project / "docs" / "QUALITY.md").read_text(encoding="utf-8")
    return text.split("<!-- notes -->", 1)[1].split("<!-- /notes -->", 1)[0]


def results_block(project: Path) -> str:
    text = (project / "docs" / "QUALITY.md").read_text(encoding="utf-8")
    return text.split("<!-- results -->", 1)[1].split("<!-- /results -->", 1)[0]


# --- The tests the brief names ---


def test_check_runs_all_steps_and_fails_if_any_fail(tmp_path: Path) -> None:
    project = make_project(tmp_path, languages=("fake-lang", "fake-strict"))
    result = run(project, "check", environment(tmp_path))
    assert result.returncode == 1, result.stdout + result.stderr
    lines = result_lines(result.stdout)
    for qid in ("CQ-1", "CQ-2", "CQ-3", "CQ-4", "CQ-6", "RE-2", "SE-2", "SE-3", "PE-1"):
        assert f"PASS {qid} fake-{qid}" in lines, qid
        assert f"FAIL {qid} fake-{qid}" in lines, qid
    assert lines.count("SKIP RE-3 fake-RE-3 (weekly)") == 2
    for kit in KIT_LINES:
        assert kit in lines, kit
    assert len(lines) == 20 + len(KIT_LINES)
    assert "All checks passed" not in result.stdout
    assert "15 passed, 9 failed, 3 skipped" in result.stdout

    clean = make_project(tmp_path / "clean")
    passed = run(clean, "check", environment(tmp_path / "clean"))
    assert passed.returncode == 0, passed.stdout + passed.stderr
    assert passed.stdout.rstrip().endswith("All checks passed")
    assert "FAIL" not in passed.stdout


def test_check_report_lists_every_step(tmp_path: Path) -> None:
    project = make_project(tmp_path, languages=("fake-lang", "fake-strict"))
    result = run(project, "check", environment(tmp_path))
    report = (project / ".check-report" / "latest.md").read_text(encoding="utf-8")
    assert report.startswith("# Check report\n")
    assert re.search(r"^Date: \d{4}-\d{2}-\d{2}", report, re.MULTILINE)
    rows = [line for line in report.splitlines() if re.match(r"^\| [A-Z]+-\d+ \|", line)]
    printed = result_lines(result.stdout)
    assert len(rows) == len(printed)
    for row, line in zip(rows, printed, strict=True):
        word, qid, tool = line.split(" ")[:3]
        assert row.startswith(f"| {qid} | {tool} | {word} |"), (row, line)
    logs = sorted(p.name for p in (project / ".check-report").glob("*.log"))
    assert "CQ-1-1.log" in logs
    assert len(logs) == len([line for line in printed if not line.startswith("SKIP")])
    assert ".check-report/" in (project / ".gitignore").read_text(encoding="utf-8")


@pytest.mark.parametrize(("code", "explained"), [(1, False), (2, True), (7, True)])
def test_check_says_when_semgrep_could_not_work(tmp_path: Path, code: int, explained: bool) -> None:
    """semgrep gives 1 for a finding. When it can't work it gives another number, and no words."""
    project = make_project(tmp_path)
    line = f"SE-2\tsemgrep\tevery\t\tsemgrep() {{ return {code}; }}; semgrep\n"
    (project / ".playbook" / "checks.tsv").write_text(line, encoding="utf-8")
    result = run(project, "check", environment(tmp_path))
    assert "FAIL SE-2 semgrep" in result.stdout
    assert ("says nothing about your code" in result.stdout) is explained


def test_check_names_features_with_no_tests_though_the_step_passed(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    env = environment(tmp_path)
    assert "no tests yet for:" not in run(project, "check", env).stdout
    listed = project / "docs" / "what-works.md"
    row = "| Map | Pins stay put | none yet | 2027-01-20 |\n"
    listed.write_text(listed.read_text(encoding="utf-8") + row, encoding="utf-8")
    result = run(project, "check", env)
    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    after = lines[lines.index("PASS RE-7 what-works") + 1]
    assert after == "    RE-7: no tests yet for: Map"


def test_check_record_updates_quality_results_block(tmp_path: Path) -> None:
    project = make_project(tmp_path, languages=("fake-lang", "fake-strict"))
    quality = project / "docs" / "QUALITY.md"
    before = quality.read_text(encoding="utf-8")
    result = run(project, "check", environment(tmp_path), "--record")
    assert result.returncode == 1
    after = quality.read_text(encoding="utf-8")
    head, rest = before.split("<!-- results -->", 1)
    assert after.startswith(head + "<!-- results -->")
    assert after.endswith(rest.split("<!-- /results -->", 1)[1])
    block = results_block(project)
    assert re.search(r"\d{4}-\d{2}-\d{2}", block)
    assert re.search(r"^\| CQ-1 \| FAIL \|", block, re.MULTILINE)
    assert re.search(r"^\| CQ-5 \| PASS \|", block, re.MULTILINE)
    assert re.search(r"^\| RE-3 \| SKIP \|", block, re.MULTILINE)

    run(project, "check", environment(tmp_path), "--record", "--all")
    block = results_block(project)
    assert re.search(r"^\| RE-3 \| FAIL \|", block, re.MULTILINE)
    assert quality.read_text(encoding="utf-8").count("<!-- results -->") == 1


def test_setup_continues_when_protection_returns_403(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    git(project, "init", "-q", "-b", "main")
    git(project, "remote", "add", "origin", "https://github.com/someone/sample-app.git")
    error = "gh: Upgrade to GitHub Pro or make this repository public. (HTTP 403)"
    env = environment(tmp_path, GH_API_ERR=error, GH_API_EXIT="1")
    result = run(project, "setup", env)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "setup-fake-lang" in result.stdout
    assert PROTECTION_403 in result.stdout.splitlines()
    assert notes_block(project).strip() == NOTE_403
    assert "Noted in docs/QUALITY.md (EN-6)" in result.stdout
    calls = (tmp_path / "gh.log").read_text(encoding="utf-8")
    assert "api -X PUT repos/someone/sample-app/branches/main/protection --input -" in calls
    body = json.loads((tmp_path / "gh-body.json").read_text(encoding="utf-8"))
    assert body["required_status_checks"] == {"strict": False, "contexts": ["check"]}
    for key in ("enforce_admins", "required_pull_request_reviews", "restrictions"):
        assert key in body, key


def test_setup_is_idempotent(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    git(project, "init", "-q", "-b", "main")
    git(project, "remote", "add", "origin", "git@github.com:someone/sample-app.git")
    env = environment(tmp_path)
    before = sorted(p.relative_to(project).as_posix() for p in project.rglob("*"))
    first = run(project, "setup", env)
    second = run(project, "setup", env)
    assert (first.returncode, second.returncode) == (0, 0), first.stdout + first.stderr
    assert first.stdout == second.stdout
    assert "Branch protection is on for main" in first.stdout
    assert notes_block(project).strip() == NOTE_ON
    assert sorted(p.relative_to(project).as_posix() for p in project.rglob("*")) == before
    calls = (tmp_path / "gh.log").read_text(encoding="utf-8")
    assert calls.count("repos/someone/sample-app/branches/main/protection") == 2


def test_scripts_work_in_path_with_space(tmp_path: Path) -> None:
    project = make_project(tmp_path, target=tmp_path / "my project", size="small")
    env = environment(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    check = run(project, "check", env, "--record", cwd=elsewhere)
    assert check.returncode == 0, check.stdout + check.stderr
    assert (project / ".check-report" / "latest.md").is_file()
    assert re.search(r"^\| CQ-1 \| PASS \|", results_block(project), re.MULTILINE)
    setup = run(project, "setup", env, "--ci", cwd=elsewhere)
    assert setup.returncode == 0, setup.stdout + setup.stderr
    assert "setup-fake-lang" in setup.stdout
    doctor = run(project, "doctor", env, cwd=elsewhere)
    assert doctor.returncode == 0, doctor.stdout + doctor.stderr
    assert not (elsewhere / ".check-report").exists()


# Bash 4 (or later) features that macOS bash 3.2 lacks, plus `sed -i` with no backup suffix.
BASH4_ONLY = {
    "declare -A": r"\bdeclare\s+-[a-zA-Z]*A",
    "local -A": r"\blocal\s+-[a-zA-Z]*A",
    "nameref": r"\b(declare|local|typeset)\s+-[a-zA-Z]*n\b",
    "mapfile": r"\bmapfile\b",
    "readarray": r"\breadarray\b",
    "lower/upper case": r"\$\{[^}]*(,,|\^\^|,|\^)\}",
    "sed -i without backup": r"\bsed\b[^\n|;]*\s-i(\s|$)",
    "&>>": r"&>>",
    "|&": r"\|&",
    "coproc": r"\bcoproc\b",
    "${var@...}": r"\$\{[^}]*@[QEPAaKkUuL]\}",
    "globstar": r"\bglobstar\b",
    "negative index": r"\$\{[^}]*\[-\d+\]\}",
    "array expansion (unsafe under set -u in bash 3.2)": r"\[@\]",
    "[[ -v": r"\[\[\s+-v\b",
    "case fall-through ;& and ;;&": r";;&|;&\s*$",
    "wait -n": r"\bwait\s+-n\b",
    "declare -g": r"\b(declare|local|typeset)\s+-[a-zA-Z]*g",
    "EPOCHSECONDS/EPOCHREALTIME": r"\bEPOCH(SECONDS|REALTIME)\b",
    "brace range with a step": r"\{-?\d+\.\.-?\d+\.\.-?\d+\}",
    "BASH_ARGV0": r"\bBASH_ARGV0\b",
    "read -i": r"\bread\s+(-[a-zA-Z]*\s+)*-[a-zA-Z]*i\b",
}


def test_no_bash4_only_syntax(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    for name in SCRIPTS:
        script = project / "scripts" / name
        text = script.read_text(encoding="utf-8")
        assert text.startswith("#!/usr/bin/env bash\n"), name
        assert 'cd "$(dirname "$0")/.."' in text, name
        assert script.stat().st_mode & 0o111, name
        code = "\n".join(
            line.split(" #", 1)[0]
            for line in text.splitlines()
            if not line.lstrip().startswith("#")
        )
        for label, pattern in BASH4_ONLY.items():
            assert not re.search(pattern, code), (name, label)
        syntax = subprocess.run(["bash", "-n", str(script)], capture_output=True, check=False)  # noqa: S603, S607
        assert syntax.returncode == 0, syntax.stderr


def test_doctor_reports_missing_tool(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    folder = bare_bin(tmp_path)
    write_tool(folder, "gh", FAKE_GH)
    claude = '#!/usr/bin/env bash\n[ "$1" = auth ] && exit 1\necho "2.1.0 (Claude Code)"\n'
    write_tool(folder, "claude", claude)
    write_tool(folder, "gemini", '#!/usr/bin/env bash\necho "0.9.0"\n')
    env = environment(tmp_path, path=str(folder))
    result = run(project, "doctor", env)
    assert result.returncode == 0, result.stdout + result.stderr
    lines = {line.split(":", 1)[0]: line for line in result.stdout.splitlines() if ":" in line}
    for tool in ("codex", "uv", "node", "gitleaks"):
        assert "missing" in lines[tool], lines
    assert lines["gitleaks"] == f"gitleaks: missing ({GITLEAKS_STEPS})"
    assert "installed" in lines["claude"]
    assert "2.1.0 (Claude Code)" in lines["claude"]
    assert "not signed in" in lines["claude"]
    assert "gh version 9.9.9 (fake)" in lines["gh"]
    assert "signed in" in lines["gh"] and "not signed in" not in lines["gh"]
    assert "sign-in not checked" in lines["gemini"]
    assert "FAKESECRET" not in result.stdout + result.stderr


# --- More checks on the same scripts ---


def test_check_all_runs_weekly_steps(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    env = environment(tmp_path)
    fast = run(project, "check", env)
    assert "SKIP RE-3 fake-RE-3 (weekly)" in result_lines(fast.stdout), fast.stdout
    result = run(project, "check", env, "--all")
    assert result.returncode == 0, result.stdout
    assert "PASS RE-3 fake-RE-3" in result_lines(result.stdout)


def test_check_still_understands_nightly_from_an_older_project(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    checks = project / ".playbook" / "checks.tsv"
    text = checks.read_text(encoding="utf-8")
    assert "\tweekly\t" in text
    checks.write_text(text.replace("\tweekly\t", "\tnightly\t"), encoding="utf-8")
    env = environment(tmp_path)
    fast = run(project, "check", env)
    assert fast.returncode == 0, fast.stdout
    assert "SKIP RE-3 fake-RE-3 (weekly)" in result_lines(fast.stdout), fast.stdout
    result = run(project, "check", env, "--all")
    assert result.returncode == 0, result.stdout
    assert "PASS RE-3 fake-RE-3" in result_lines(result.stdout)


def test_check_without_gitleaks_fails_se_1(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    result = run(project, "check", environment(tmp_path, path=str(bare_bin(tmp_path))))
    assert result.returncode == 1
    line = f"FAIL SE-1 gitleaks (not installed: {GITLEAKS_STEPS})"
    assert line in result.stdout.splitlines()


def test_check_runs_commit_msg_and_gitleaks_git_in_a_repo(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    git(project, "init", "-q", "-b", "main")
    git(project, "add", ".")
    identity = ("-c", "user.name=T", "-c", "user.email=t@example.com")
    git(project, *identity, "commit", "-q", "-m", "feat: start\n\nBuilt-with: human")
    env = environment(tmp_path)
    result = run(project, "check", env)
    assert result.returncode == 0, result.stdout
    assert "PASS CQ-7 commit-msg" in result_lines(result.stdout)
    assert (tmp_path / "gitleaks.log").read_text(encoding="utf-8").startswith("git ")
    git(project, *identity, "commit", "-q", "--allow-empty", "-m", "added stuff")
    assert "FAIL CQ-7 commit-msg" in result_lines(run(project, "check", env).stdout)


def merge_history(project: Path) -> None:
    """A git repo whose HEAD is a merge commit with a bad message; the merged-in one is good."""
    git(project, "init", "-q", "-b", "main")
    git(project, "add", ".")
    git(project, *IDENTITY, "commit", "-q", "-m", "feat: start\n\nBuilt-with: human")
    git(project, "checkout", "-q", "-b", "work")
    git(project, *IDENTITY, "commit", "-q", "--allow-empty", "-m", "fix: x\n\nBuilt-with: codex")
    git(project, "checkout", "-q", "main")
    git(project, *IDENTITY, "commit", "-q", "--allow-empty", "-m", "docs: y\n\nBuilt-with: human")
    git(project, *IDENTITY, "merge", "-q", "--no-ff", "-m", "Merge branch work", "work")


def test_shallow_checkout_of_a_merge_says_ci_needs_full_history(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    merge_history(project)
    clone = tmp_path / "shallow clone"
    url = project.resolve().as_uri()
    subprocess.run(  # noqa: S603
        ["git", "clone", "-q", "--depth", "1", url, str(clone)],  # noqa: S607
        check=True,
        capture_output=True,
    )
    result = run(clone, "check", environment(tmp_path))
    assert result.returncode == 1
    fail = [line for line in result.stdout.splitlines() if line.startswith("FAIL CQ-7")]
    assert len(fail) == 1, result.stdout
    assert "shallow" in fail[0] and "fetch-depth: 0" in fail[0]
    full = run(project, "check", environment(tmp_path))
    assert not any("shallow" in line for line in full.stdout.splitlines())


def test_check_reads_the_merged_commit_for_a_merge(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    merge_history(project)
    lines = result_lines(run(project, "check", environment(tmp_path)).stdout)
    assert "PASS CQ-7 commit-msg" in lines


def test_check_uses_gitleaks_dir_without_git(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    run(project, "check", environment(tmp_path))
    assert (tmp_path / "gitleaks.log").read_text(encoding="utf-8").startswith("dir ")


def test_check_runs_each_step_in_its_workdir(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    body = (
        '[answers.CQ-1]\ntool = "in-app"\ncommand = "test -f marker"\n'
        f'workdir = "app dir"\n{PUBLISHER}\n'
        '[answers.CQ-3]\ntool = "at-root"\ncommand = "test -f AGENTS.md"\n'
        f"{PUBLISHER}\n"
    )
    for qid in ("CQ-2", "CQ-4", "CQ-6", "RE-2", "RE-3", "SE-2", "SE-3", "PE-1", *SHAPE_IDS):
        body += f'[answers.{qid}]\ngap = "not in this fixture"\n'
    write_profile(root / "profiles" / "language" / "wd", "wd", "language", body)
    project = make_project(tmp_path, languages=("wd",), root=root)
    (project / "app dir").mkdir()
    (project / "app dir" / "marker").write_text("x\n", encoding="utf-8")
    lines = result_lines(run(project, "check", environment(tmp_path)).stdout)
    assert "PASS CQ-1 in-app" in lines
    assert "PASS CQ-3 at-root" in lines


@pytest.mark.parametrize(
    ("remote", "gh_env", "says"),
    [
        (None, {}, "no origin remote"),
        ("https://gitlab.com/a/b.git", {}, "not a GitHub address"),
        ("https://github.com/a/b", {"GH_AUTH_EXIT": "1"}, "not signed in"),
        (
            "ssh://git@github.com/a/b.git",
            {"GH_API_ERR": "gh: Not Found (HTTP 404)", "GH_API_EXIT": "1"},
            "gh: Not Found (HTTP 404)",
        ),
    ],
)
def test_setup_skips_protection_plainly(
    tmp_path: Path, remote: str | None, gh_env: dict[str, str], says: str
) -> None:
    project = make_project(tmp_path, size="small")
    git(project, "init", "-q", "-b", "main")
    if remote is not None:
        git(project, "remote", "add", "origin", remote)
    result = run(project, "setup", environment(tmp_path, **gh_env))
    assert result.returncode == 0, result.stdout + result.stderr
    assert says in result.stdout
    assert "Branch protection" in result.stdout
    assert notes_block(project) == "\n"  # nothing is noted unless GitHub answered yes or 403


def test_setup_carries_on_when_the_note_cannot_be_written(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    git(project, "init", "-q", "-b", "main")
    git(project, "remote", "add", "origin", "https://github.com/someone/sample-app.git")
    (project / "docs" / "QUALITY.md").unlink()
    result = run(project, "setup", environment(tmp_path))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Could not note this in docs/QUALITY.md" in result.stdout
    assert result.stdout.endswith("Setup finished\n")


@pytest.mark.parametrize(
    ("remote", "shown"),
    [
        ("https://tok:SECRET@gitlab.com/o/r.git", "https://gitlab.com/o/r.git"),
        ("ssh://me:SECRET@example.com:22/o/r.git", "ssh://example.com:22/o/r.git"),
        ("SECRET@example.com:o/r.git", "example.com:o/r.git"),
    ],
)
def test_setup_never_prints_credentials_from_the_remote(
    tmp_path: Path, remote: str, shown: str
) -> None:
    project = make_project(tmp_path, size="small")
    git(project, "init", "-q", "-b", "main")
    git(project, "remote", "add", "origin", remote)
    result = run(project, "setup", environment(tmp_path))
    assert result.returncode == 0
    assert "SECRET" not in result.stdout + result.stderr
    assert f"({shown})" in result.stdout


def test_setup_without_gh_or_with_ci_flag_skips_protection(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    bare = run(project, "setup", environment(tmp_path, path=str(bare_bin(tmp_path))))
    assert bare.returncode == 0, bare.stdout + bare.stderr
    assert "gh" in bare.stdout and "not installed" in bare.stdout
    ci = run(project, "setup", environment(tmp_path), "--ci")
    assert ci.returncode == 0
    assert "skipped (--ci)" in ci.stdout
    assert not (tmp_path / "gh.log").exists()


def test_setup_stops_at_a_failing_step(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    (project / ".playbook" / "setup.txt").write_text("false\necho never\n", encoding="utf-8")
    result = run(project, "setup", environment(tmp_path), "--ci")
    assert result.returncode == 1
    assert "never" not in result.stdout
    assert "false" in result.stdout + result.stderr


def test_setup_lines_see_whether_setup_runs_for_ci(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    line = 'echo "ci=${PLAYBOOK_SETUP_CI:-0}"\n'
    (project / ".playbook" / "setup.txt").write_text(line, encoding="utf-8")
    ci = run(project, "setup", environment(tmp_path), "--ci")
    assert "ci=1" in ci.stdout, ci.stdout + ci.stderr
    bare = str(bare_bin(tmp_path))
    person = run(project, "setup", environment(tmp_path, path=bare))
    assert "ci=0" in person.stdout, person.stdout + person.stderr
    leftover = run(project, "setup", environment(tmp_path, path=bare, PLAYBOOK_SETUP_CI="1"))
    assert "ci=0" in leftover.stdout, leftover.stdout + leftover.stderr


def test_unknown_option_is_refused(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    for script in ("check", "setup"):
        result = run(project, script, environment(tmp_path), "--nope")
        assert result.returncode == 2, script
        assert "--nope" in result.stderr


def test_init_writes_check_and_setup_data(tmp_path: Path) -> None:
    project = make_project(tmp_path, languages=("fake-lang", "fake-strict"))
    rows = [
        line.split("\t")
        for line in (project / ".playbook" / "checks.tsv").read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    ]
    assert ["CQ-1", "fake-CQ-1", "every", "", "true"] in rows
    assert ["RE-3", "fake-RE-3", "weekly", "", "false"] in rows
    assert all(len(row) == 5 for row in rows)
    setup = (project / ".playbook" / "setup.txt").read_text(encoding="utf-8").splitlines()
    assert [line for line in setup if not line.startswith("#")] == [
        "echo setup-fake-lang",
        "echo setup-fake-strict",
    ]


@pytest.mark.parametrize("bad", ["true\\tfalse", "true\\nfalse", "true\\rfalse"])
def test_init_refuses_command_with_tab_or_newline(tmp_path: Path, bad: str) -> None:
    root = make_root(tmp_path)
    body = f'[answers.CQ-1]\ntool = "t"\ncommand = "{bad}"\n{PUBLISHER}\n'
    for qid in ("CQ-2", "CQ-3", "CQ-4", "CQ-6", "RE-2", "RE-3", "SE-2", "SE-3", "PE-1", *SHAPE_IDS):
        body += f'[answers.{qid}]\ngap = "not in this fixture"\n'
    write_profile(root / "profiles" / "language" / "tabby", "tabby", "language", body)
    opts = options(tmp_path, languages=("tabby",), root=root)
    with pytest.raises(ValueError, match=r"tabby CQ-1: .*tab or a line break"):
        init.init_project(opts)
    assert not opts.target.exists()


def test_init_refuses_setup_line_with_line_break(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    body = 'setup = ["echo a\\necho b"]\n'
    for qid in (
        "CQ-1",
        "CQ-2",
        "CQ-3",
        "CQ-4",
        "CQ-6",
        "RE-2",
        "RE-3",
        "SE-2",
        "SE-3",
        "PE-1",
        *SHAPE_IDS,
    ):
        body += f'[answers.{qid}]\ngap = "not in this fixture"\n'
    write_profile(root / "profiles" / "language" / "multi", "multi", "language", body)
    with pytest.raises(ValueError, match=r"multi setup: .*line break"):
        init.init_project(options(tmp_path, languages=("multi",), root=root))


# --- scripts/py: finds a Python 3.11 or newer ---

PY_SCRIPT = Path(__file__).resolve().parents[1] / "templates" / "project" / "scripts" / "py"
PY_PROBE = "import sys; sys.exit(sys.version_info < (3, 11))"


def fake_python(version_ok: bool) -> str:
    """A stub interpreter: answers the version probe, otherwise logs its arguments."""
    probe_exit = 0 if version_ok else 1
    return f"""#!/usr/bin/env bash
if [ "$1" = -c ] && [ "$2" = {PY_PROBE!r} ]; then exit {probe_exit}; fi
printf '%s\\n' "$0" >> "$PY_LOG"
for arg in "$@"; do printf '[%s]\\n' "$arg" >> "$PY_LOG"; done
exit "${{PY_EXIT:-0}}"
"""


FAKE_UV = """#!/usr/bin/env bash
printf 'uv' >> "$PY_LOG"
for arg in "$@"; do printf ' [%s]' "$arg" >> "$PY_LOG"; done
printf '\\n' >> "$PY_LOG"
"""


def run_py(
    tmp_path: Path, stubs: dict[str, str], *args: str, **extra: str
) -> subprocess.CompletedProcess[str]:
    folder = tmp_path / "py bin"
    folder.mkdir()
    bash = shutil.which("bash")
    assert bash
    (folder / "bash").symlink_to(bash)
    for name, body in stubs.items():
        write_tool(folder, name, body)
    env = {"PATH": str(folder), "PY_LOG": str(tmp_path / "py.log"), **extra}
    return subprocess.run(  # noqa: S603
        [bash, str(PY_SCRIPT), *args],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def py_log(tmp_path: Path) -> str:
    return (tmp_path / "py.log").read_text(encoding="utf-8")


def test_py_uses_first_python_that_is_new_enough(tmp_path: Path) -> None:
    stubs = {"python3.13": fake_python(True), "python3": fake_python(False)}
    result = run_py(tmp_path, stubs, "-c", "print(1)")
    assert result.returncode == 0, result.stderr
    log = py_log(tmp_path)
    assert log.splitlines()[0].endswith("/python3.13")
    assert "[-c]\n[print(1)]" in log


def test_py_skips_an_old_python3(tmp_path: Path) -> None:
    """Minor 11: --no-config, so a uv.toml in the current folder cannot steer uv."""
    stubs = {"python3": fake_python(False), "uv": FAKE_UV}
    result = run_py(tmp_path, stubs, "-c", "print(1)")
    assert result.returncode == 0, result.stderr
    assert py_log(tmp_path) == (
        "uv [run] [--no-project] [--no-config] [--python] [>=3.11] [python] [-c] [print(1)]\n"
    )


def test_py_says_what_to_do_when_nothing_fits(tmp_path: Path) -> None:
    result = run_py(tmp_path, {"python3": fake_python(False)}, "-c", "print(1)")
    assert result.returncode == 127
    assert result.stdout == ""
    assert result.stderr == (
        "scripts/py: needs Python 3.11 or newer. "
        "Install uv (https://docs.astral.sh/uv/) and run scripts/setup.\n"
    )


def test_py_passes_exit_code_and_arguments_through(tmp_path: Path) -> None:
    result = run_py(tmp_path, {"python3": fake_python(True)}, "a b", "", "--x=1 2", PY_EXIT="3")
    assert result.returncode == 3
    assert py_log(tmp_path).splitlines()[1:] == ["[a b]", "[]", "[--x=1 2]"]


def test_scripts_never_call_python3_directly() -> None:
    root = PY_SCRIPT.parents[3]
    files = [
        root / "scripts" / "check",
        root / "scripts" / "setup",
        root / "scripts" / "merge",
        root / "scripts" / "push-check",
        root / "scripts" / "cloud-start",
        root / "templates" / "project" / "scripts" / "check",
        root / "templates" / "project" / "scripts" / "setup",
        root / "templates" / "project" / "scripts" / "merge",
        root / "templates" / "project" / "scripts" / "push-check",
        root / "templates" / "project" / "scripts" / "cloud-start",
        root / "templates" / "project" / ".pre-commit-config.yaml.tmpl",
        root / ".pre-commit-config.yaml",
    ]
    for path in files:
        assert "python3 scripts/" not in path.read_text(encoding="utf-8"), path


def test_doctor_shows_which_python_scripts_py_would_use(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    folder = bare_bin(tmp_path)
    result = run(project, "doctor", environment(tmp_path, path=str(folder)))
    assert result.returncode == 0, result.stdout + result.stderr
    assert any(line.startswith("python: ") for line in result.stdout.splitlines())


# --- scripts/check --base ---

TWO_FOLDERS = "".join(
    f"{qid}\t{tool}\tevery\t{folder}\ttrue\n"
    for qid, tool, folder in (
        ("CQ-1", "server-tests", "server"),
        ("CQ-3", "web-tests", "web"),
        ("CQ-4", "root-tool", ""),
    )
)
TRAILER = "\n\nBuilt-with: claude"


def based_project(tmp_path: Path) -> Path:
    """A project on main with checks in `server` and `web`, and a branch `change` off it."""
    project = make_project(tmp_path, size="small")
    (project / ".playbook" / "checks.tsv").write_text(TWO_FOLDERS, encoding="utf-8")
    (project / ".gitignore").write_text(".check-report/\n", encoding="utf-8")
    map_file = project / ".playbook" / "map.toml"
    with map_file.open("a", encoding="utf-8") as handle:
        for folder in ("server", "web"):
            handle.write(f'\n[[folder]]\npath = "{folder}"\nholds = "the {folder} code"\n')
    with (project / "docs" / "libraries.md").open("a", encoding="utf-8") as handle:
        handle.write("| `JavaScript` | The pages | web-tests | To notice a break | 2027-01-02 |\n")
    for folder in ("server", "web"):
        (project / folder).mkdir()
        (project / folder / "keep.txt").write_text("x\n", encoding="utf-8")
    git(project, "init", "-q", "-b", "main")
    git(project, "add", ".")
    git(project, *IDENTITY, "commit", "-q", "-m", f"feat: start{TRAILER}")
    git(project, "checkout", "-q", "-b", "change")
    return project


def change(project: Path, relative: str, message: str = f"feat: change{TRAILER}") -> None:
    path = project / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("changed\n", encoding="utf-8")
    git(project, "add", ".")
    git(project, *IDENTITY, "commit", "-q", "-m", message)


def test_check_base_prints_lane_line(tmp_path: Path) -> None:
    project = based_project(tmp_path)
    change(project, "web/page.js")
    result = run(project, "check", environment(tmp_path), "--base", "main")
    assert result.returncode == 0, result.stdout
    lines = result.stdout.splitlines()
    assert lines[0] == "Lane: Quick: 1 line, nothing on the careful list.", lines[0]
    report = (project / ".check-report" / "latest.md").read_text(encoding="utf-8")
    assert f"\n{lines[0]}\n" in report
    assert "Command: scripts/check --base main" in report
    assert not any(line.startswith("| Lane") for line in report.splitlines())


def test_check_base_says_when_the_lane_cannot_be_told(tmp_path: Path) -> None:
    project = based_project(tmp_path)
    change(project, "web/page.js")
    result = run(project, "check", environment(tmp_path), "--base", "origin/nope")
    lane = result.stdout.splitlines()[0]
    assert lane.startswith("Lane: cannot tell: the base origin/nope is not a commit")
    assert "git fetch origin main" in lane
    assert result.returncode == 1  # the unknown base fails CQ-7, not the lane line
    assert "FAIL CQ-7 commit-msgs" in result_lines(result.stdout)
    assert "origin/nope" in result.stdout
    assert "FAIL" not in " ".join(
        line for line in result_lines(result.stdout) if not line.startswith("FAIL CQ-7")
    )
    # The checks still ran: an unknown base never skips one.
    assert "PASS CQ-1 server-tests" in result_lines(result.stdout)


def test_check_base_skips_untouched_workdir(tmp_path: Path) -> None:
    project = based_project(tmp_path)
    change(project, "web/page.js")
    result = run(project, "check", environment(tmp_path), "--base", "main")
    lines = result_lines(result.stdout)
    assert "SKIP CQ-1 server-tests (nothing changed in server/)" in lines
    assert "PASS CQ-3 web-tests" in lines
    assert "PASS CQ-4 root-tool" in lines
    assert "PASS CQ-7 commit-msgs" in lines


def test_check_base_runs_all_when_guard_rail_changed(tmp_path: Path) -> None:
    project = based_project(tmp_path)
    change(project, "web/page.js")
    change(project, ".github/workflows/other.yml")
    lines = result_lines(run(project, "check", environment(tmp_path), "--base", "main").stdout)
    assert "PASS CQ-1 server-tests" in lines
    assert not any(line.startswith("SKIP CQ-1") for line in lines)


def test_check_all_never_skips(tmp_path: Path) -> None:
    project = based_project(tmp_path)
    change(project, "web/page.js")
    lines = result_lines(
        run(project, "check", environment(tmp_path), "--all", "--base", "main").stdout
    )
    assert "PASS CQ-1 server-tests" in lines
    assert "PASS CQ-3 web-tests" in lines


def test_check_base_runs_checks_when_it_cannot_tell_the_changes(tmp_path: Path) -> None:
    project = based_project(tmp_path)
    change(project, "web/page.js")
    lines = result_lines(run(project, "check", environment(tmp_path), "--base", "nope").stdout)
    assert "PASS CQ-1 server-tests" in lines
    assert "PASS CQ-3 web-tests" in lines


def test_check_base_checks_every_commit_message(tmp_path: Path) -> None:
    project = based_project(tmp_path)
    change(project, "web/a.js")
    change(project, "web/b.js", "feat: no trailer")
    change(project, "web/c.js")
    result = run(project, "check", environment(tmp_path), "--base", "main")
    assert result.returncode == 1
    assert "FAIL CQ-7 commit-msgs" in result_lines(result.stdout)
    assert "feat: no trailer: the Built-with trailer is missing" in result.stdout


def test_check_base_in_a_pull_request_merge_checks_the_branch_commits(tmp_path: Path) -> None:
    project = based_project(tmp_path)
    change(project, "web/a.js", "feat: no trailer")
    git(project, "checkout", "-q", "main")
    git(project, "checkout", "-q", "-b", "merge-ref")
    git(project, *IDENTITY, "merge", "-q", "--no-ff", "-m", "Merge pull request #1", "change")
    result = run(project, "check", environment(tmp_path), "--base", "main")
    assert "FAIL CQ-7 commit-msgs" in result_lines(result.stdout)


def test_check_base_needs_a_value(tmp_path: Path) -> None:
    project = based_project(tmp_path)
    result = run(project, "check", environment(tmp_path), "--base")
    assert result.returncode == 2
    assert "--base needs" in result.stderr


def test_check_base_runs_when_the_checker_crashes(tmp_path: Path) -> None:
    """A checker that dies with exit 1 proves nothing, so no check is skipped."""
    project = based_project(tmp_path)
    change(project, "web/page.js")
    git(project, "checkout", "-q", "main")
    checker = project / "scripts" / "playbook_check.py"
    real = checker.read_text(encoding="utf-8")
    checker.write_text(
        real.replace(
            "def run_needs_run(",
            "def run_needs_run(*a):\n    raise SystemExit(1)\n\n\ndef _unused(",
            1,
        ),
        encoding="utf-8",
    )
    git(project, *IDENTITY, "commit", "-qam", f"chore: break needs-run{TRAILER}")
    git(project, "checkout", "-q", "change")
    git(project, *IDENTITY, "rebase", "-q", "main")
    result = run(project, "check", environment(tmp_path), "--base", "main")
    lines = result_lines(result.stdout)
    assert "PASS CQ-1 server-tests" in lines, result.stdout
    assert not any(line.startswith("SKIP CQ-1") for line in lines)


# --- The note that says the hooks are off ---


def committed_project(tmp_path: Path) -> Path:
    project = make_project(tmp_path, size="small")
    git(project, "init", "-q", "-b", "main")
    git(project, "add", ".")
    git(project, *IDENTITY, "commit", "-q", "-m", f"feat: start{TRAILER}")
    return project


def add_hooks(folder: Path, names: tuple[str, ...] = HOOK_NAMES) -> None:
    for name in names:
        write_tool(folder, name, "#!/usr/bin/env bash\nexit 0\n")


def says_hooks_are_off(project: Path, env: dict[str, str]) -> bool:
    """Whether scripts/check and scripts/doctor both print the note; both must still pass."""
    said: list[bool] = []
    for script in ("check", "doctor"):
        result = run(project, script, env)
        assert result.returncode == 0, result.stdout + result.stderr
        assert result.stderr == ""
        said.append(HOOKS_OFF in result.stdout.splitlines())
    assert said[0] == said[1]
    return said[0]


def test_check_says_when_the_hooks_are_off(tmp_path: Path) -> None:
    project = committed_project(tmp_path)
    env = environment(tmp_path)
    assert says_hooks_are_off(project, env)
    add_hooks(project / ".git" / "hooks", ("pre-commit", "commit-msg"))
    assert says_hooks_are_off(project, env)


def test_the_note_is_quiet_in_ci_and_when_hooks_are_on(tmp_path: Path) -> None:
    assert not says_hooks_are_off(make_project(tmp_path / "no git"), environment(tmp_path))
    project = committed_project(tmp_path)
    assert not says_hooks_are_off(project, environment(tmp_path, CI="true"))
    assert not says_hooks_are_off(project, environment(tmp_path, PLAYBOOK_SETUP_CI="1"))
    add_hooks(project / ".git" / "hooks")
    assert not says_hooks_are_off(project, environment(tmp_path))


def test_the_note_is_right_in_a_worktree(tmp_path: Path) -> None:
    project = committed_project(tmp_path)
    worktree = tmp_path / "work tree"
    git(project, "worktree", "add", "-q", "-b", "work", str(worktree))
    assert (worktree / ".git").is_file()
    env = environment(tmp_path)
    assert says_hooks_are_off(worktree, env)
    add_hooks(project / ".git" / "hooks")
    assert not says_hooks_are_off(worktree, env)


# --- A technology the playbook has no profile for (ADR-0019) ---


def test_a_project_can_bring_checks_for_a_technology_without_a_profile(tmp_path: Path) -> None:
    project = make_project(tmp_path, languages=())
    env = environment(tmp_path)
    quality = (project / "docs" / "QUALITY.md").read_text(encoding="utf-8")
    assert "| CQ-1 | Style and formatting are checked | gap: " in quality
    checks = project / ".playbook" / "checks.tsv"
    ours = checks.read_text(encoding="utf-8")
    checks.write_text(ours + "CQ-1\tour-tool\tevery\t\ttrue\n", encoding="utf-8")
    passed = run(project, "check", env)
    assert "PASS CQ-1 our-tool" in result_lines(passed.stdout)
    assert passed.returncode == 0, passed.stdout + passed.stderr
    checks.write_text(ours + "CQ-1\tour-tool\tevery\t\tfalse\n", encoding="utf-8")
    failed = run(project, "check", env)
    assert "FAIL CQ-1 our-tool" in result_lines(failed.stdout)
    assert failed.returncode == 1
