"""Tests for the project checker script, run as a subprocess against new projects."""

import ast
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from playbook_tools import generated, init
from test_init import TEMPLATES, confirm_lanes, options
from test_lane import Repo, lanes_map, load_checker, make_repo

ROOT = generated.find_root()
SCRIPT = TEMPLATES / "scripts" / "playbook_check.py"
PINNED = "actions/checkout@" + "a" * 40
ARROW = "→"
GOOD_MESSAGE = "feat(core): add the thing\n\nBuilt-with: claude\n"


def run_check(project: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [sys.executable, "-B", str(SCRIPT), "--root", str(project), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def make_project(tmp_path: Path, size: str = "full") -> Path:
    opts = options(tmp_path, size=size)
    init.init_project(opts)
    confirm_lanes(opts.target)
    return opts.target


def assert_fails(result: subprocess.CompletedProcess[str], *words: str) -> None:
    assert result.returncode == 1, result.stdout + result.stderr
    lines = result.stdout.strip().splitlines()
    assert lines
    assert all(ARROW in line and ": " in line for line in lines), lines
    for word in words:
        assert word in result.stdout


def test_fresh_project_passes_all(tmp_path: Path) -> None:
    for size in ("small", "full"):
        project = make_project(tmp_path / size, size)
        for command in ("structure", "adapters", "workflows"):
            result = run_check(project, command)
            assert (result.returncode, result.stdout) == (0, ""), (size, command, result.stdout)
        workflow = project / ".github" / "workflows"
        workflow.mkdir(parents=True, exist_ok=True)
        (workflow / "ci.yml").write_text(f"steps:\n  - uses: {PINNED} # v4\n", encoding="utf-8")
        assert run_check(project, "workflows").returncode == 0
        assert not list(project.rglob("__pycache__"))


def test_check_writes_nothing_into_the_project(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    before = sorted(p.relative_to(project).as_posix() for p in project.rglob("*"))
    run_check(project, "structure")
    run_check(project, "adapters")
    run_check(project, "workflows")
    assert sorted(p.relative_to(project).as_posix() for p in project.rglob("*")) == before


def test_unlisted_top_level_folder_fails_with_fix_hint(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    (project / "stuff").mkdir()
    assert_fails(run_check(project, "structure"), "stuff/", "add a [[folder]] table")


def test_ignored_folders_are_not_checked(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    (project / ".venv").mkdir()
    assert run_check(project, "structure").returncode == 0


def test_tool_cache_folders_and_files_do_not_fail_structure(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    for name in (".pytest_cache", ".ruff_cache", ".mypy_cache", "__pycache__", ".idea", ".vscode"):
        (project / name).mkdir()
    (project / ".DS_Store").write_bytes(b"")
    assert run_check(project, "structure").returncode == 0


def test_code_root_subfolder_must_be_listed(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    map_file = project / ".playbook" / "map.toml"
    text = map_file.read_text(encoding="utf-8").replace("code_roots = []", 'code_roots = ["src"]')
    map_file.write_text(text, encoding="utf-8")
    (project / "src" / "core").mkdir(parents=True)
    (project / "src" / "__pycache__").mkdir()
    assert_fails(run_check(project, "structure"), "src/core")
    map_file.write_text(
        text + '\n[[folder]]\npath = "src"\nholds = "Code"\n\n'
        '[[folder]]\npath = "src/core"\nholds = "Rules"\n',
        encoding="utf-8",
    )
    arch = project / "docs" / "03-architecture.md"
    arch.write_text(arch.read_text(encoding="utf-8") + "\n`src/` `src/core/`\n", encoding="utf-8")
    assert run_check(project, "structure").returncode == 0


def test_map_path_missing_from_architecture_doc_fails(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    arch = project / "docs" / "03-architecture.md"
    arch.write_text(arch.read_text(encoding="utf-8").replace("scripts", "tools"), encoding="utf-8")
    assert_fails(run_check(project, "structure"), "docs/03-architecture.md", "scripts")


def test_small_project_needs_no_architecture_doc_and_missing_folder_fails(tmp_path: Path) -> None:
    project = make_project(tmp_path, "small")
    assert run_check(project, "structure").returncode == 0
    shutil.rmtree(project / "scripts")
    assert_fails(run_check(project, "structure"), "scripts", "does not exist")


def test_missing_or_broken_map_fails(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    map_file = project / ".playbook" / "map.toml"
    map_file.write_text("not = [valid", encoding="utf-8")
    assert_fails(run_check(project, "structure"), "not valid TOML")
    map_file.unlink()
    assert_fails(run_check(project, "structure"), "missing")


def test_rules_added_to_claude_md_fail(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    claude = project / "CLAUDE.md"
    claude.write_text(claude.read_text(encoding="utf-8") + "\nAlways use tabs.\n", encoding="utf-8")
    assert_fails(run_check(project, "adapters"), "CLAUDE.md")


def test_gemini_context_changed_fails(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    settings = project / ".gemini" / "settings.json"
    for text in ('{"context": {"fileName": ["GEMINI.md"]}}', "{", "[]", '{"context": 1}'):
        settings.write_text(text, encoding="utf-8")
        assert_fails(run_check(project, "adapters"), ".gemini/settings.json")
    settings.write_text('{"context": {"fileName": ["GEMINI.md", "AGENTS.md"]}}', encoding="utf-8")
    assert run_check(project, "adapters").returncode == 0


def test_antigravity_rule_changed_or_missing_fails(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    rule = project / ".agents" / "rules" / "agents-md.md"
    rule.write_text(rule.read_text(encoding="utf-8") + "Use tabs.\n", encoding="utf-8")
    assert_fails(run_check(project, "adapters"), ".agents/rules/agents-md.md")
    rule.unlink()
    assert_fails(run_check(project, "adapters"), "is missing")


def test_unpinned_action_fails(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    workflow = project / ".github" / "workflows"
    workflow.mkdir(parents=True, exist_ok=True)
    (workflow / "ci.yml").write_text(
        "steps:\n"
        "  - uses: actions/checkout@v4\n"
        "  - uses: ./local-action\n"
        f"  - uses: {PINNED}\n"
        "  - uses: actions/setup-python@" + "b" * 39 + "\n"
        "  - uses: docker://alpine:3\n"
        f"  - uses: {PINNED} extra\n",
        encoding="utf-8",
    )
    result = run_check(project, "workflows")
    assert_fails(result, ".github/workflows/ci.yml", "checkout@v4", "setup-python", "docker://")
    assert len(result.stdout.strip().splitlines()) == 4
    assert "local-action" not in result.stdout


def commit(tmp_path: Path, message: str) -> subprocess.CompletedProcess[str]:
    file = tmp_path / "COMMIT_EDITMSG"
    file.write_text(message, encoding="utf-8")
    return run_check(tmp_path, "commit-msg", str(file))


def test_commit_without_trailer_fails(tmp_path: Path) -> None:
    assert_fails(commit(tmp_path, "feat: add the thing\n"), "Built-with")
    assert_fails(commit(tmp_path, "feat: add the thing\n\nBuilt-with: robots\n"), "Built-with")
    assert_fails(commit(tmp_path, "feat: add\n\nBuilt-with: claude\n\nMore text after\n"))


def test_commit_with_bad_subject_fails(tmp_path: Path) -> None:
    for subject in ("added a thing", "Feat: x", "feat(Core): x", 'Merge branch "x"', ""):
        assert_fails(commit(tmp_path, f"{subject}\n\nBuilt-with: human\n"), "first line")


def test_conventional_commit_with_trailer_passes(tmp_path: Path) -> None:
    assert commit(tmp_path, GOOD_MESSAGE).returncode == 0
    trailing = "fix(a-b)!: x\n\nBody.\n\nCo-Authored-By: X\nBuilt-with: codex\n\n\n"
    assert commit(tmp_path, trailing).returncode == 0
    comments = "feat: x\n\nBuilt-with: human\n\n# Please enter the commit message\n# lines\n"
    assert commit(tmp_path, comments).returncode == 0


def test_unreadable_commit_file_fails(tmp_path: Path) -> None:
    result = run_check(tmp_path, "commit-msg", str(tmp_path / "nope"))
    assert_fails(result, "cannot be read")


def test_root_defaults_to_current_directory(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-B", str(SCRIPT), "structure"],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0


def test_root_after_the_command_also_works(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    (project / "stuff").mkdir()
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-B", str(SCRIPT), "structure", "--root", str(project)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1


def test_script_imports_only_stdlib() -> None:
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    assert names
    assert names <= sys.stdlib_module_names


def test_version_constant_matches_version_file() -> None:
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert f'PLAYBOOK_VERSION = "{version}"' in SCRIPT.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("constant", "template"),
    [("CLAUDE_MD", "CLAUDE.md"), ("ANTIGRAVITY_RULE", ".agents/rules/agents-md.md")],
)
def test_embedded_adapter_text_equals_the_template(constant: str, template: str) -> None:
    namespace: dict[str, object] = {}
    source = SCRIPT.read_text(encoding="utf-8")
    exec(compile(source, str(SCRIPT), "exec"), {"__name__": "check"} | namespace, namespace)  # noqa: S102
    assert namespace[constant] == (TEMPLATES / template).read_bytes().decode("utf-8")


REPORT = """# Check report

Date: 2026-12-07 10:30
Command: scripts/check
Result: 2 passed, 1 failed, 2 skipped

| ID | Check | Result | Output |
|---|---|---|---|
| CQ-1 | fake-CQ-1 | PASS | [log](CQ-1-1.log) |
| CQ-1 | other\\|tool | FAIL | [log](CQ-1-2.log) |
| RE-3 | fake-RE-3 | SKIP | weekly |
| SE-1 | gitleaks | PASS | [log](SE-1-4.log) |
| CQ-7 | commit-msg | SKIP | no commits yet |
"""


def write_report(tmp_path: Path, text: str = REPORT) -> Path:
    report = tmp_path / "latest.md"
    report.write_text(text, encoding="utf-8")
    return report


def test_record_rewrites_only_the_results_block(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    quality = project / "docs" / "QUALITY.md"
    before = quality.read_text(encoding="utf-8")
    result = run_check(project, "record", str(write_report(tmp_path)))
    assert (result.returncode, result.stdout) == (0, ""), result.stdout + result.stderr
    after = quality.read_text(encoding="utf-8")
    head, tail = before.split("<!-- results -->\n<!-- /results -->")
    assert after.startswith(head + "<!-- results -->\n")
    assert after.endswith("<!-- /results -->" + tail)
    block = after[len(head) : len(after) - len(tail)]
    assert "2026-12-07" in block
    assert "2 passed, 1 failed, 2 skipped" in block
    assert "| CQ-1 | FAIL | fake-CQ-1 PASS, other\\|tool FAIL |" in block
    assert "| RE-3 | SKIP | fake-RE-3 SKIP |" in block
    assert "| SE-1 | PASS | gitleaks PASS |" in block
    assert block.index("| CQ-1 |") < block.index("| RE-3 |") < block.index("| CQ-7 |")
    assert run_check(project, "record", str(write_report(tmp_path))).returncode == 0
    assert quality.read_text(encoding="utf-8") == after


def test_record_refuses_bad_inputs_and_changes_nothing(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    quality = project / "docs" / "QUALITY.md"
    before = quality.read_text(encoding="utf-8")
    assert_fails(run_check(project, "record", str(tmp_path / "nope.md")), "cannot be read")
    no_rows = write_report(tmp_path, "# Check report\n\nDate: 2026-12-07 10:30\n")
    assert_fails(run_check(project, "record", str(no_rows)), "no results")
    no_date = write_report(tmp_path, REPORT.replace("Date: 2026-12-07 10:30\n", ""))
    assert_fails(run_check(project, "record", str(no_date)), "Date")
    assert quality.read_text(encoding="utf-8") == before
    quality.write_text(before.replace("<!-- /results -->", ""), encoding="utf-8")
    assert_fails(run_check(project, "record", str(write_report(tmp_path))), "docs/QUALITY.md")
    quality.unlink()
    assert_fails(run_check(project, "record", str(write_report(tmp_path))), "docs/QUALITY.md")


def test_record_keeps_crlf_line_endings_outside_the_block(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    quality = project / "docs" / "QUALITY.md"
    crlf = quality.read_bytes().replace(b"\n", b"\r\n")
    quality.write_bytes(crlf)
    assert run_check(project, "record", str(write_report(tmp_path))).returncode == 0
    after = quality.read_bytes()
    head, tail = crlf.split(b"<!-- results -->\r\n<!-- /results -->")
    assert after.startswith(head + b"<!-- results -->\r\n")
    assert after.endswith(b"<!-- /results -->" + tail)
    assert b"| SE-1 | PASS | gitleaks PASS |\r\n" in after
    assert b"\n" not in after.replace(b"\r\n", b"")


# --- Final review fixes: Dependabot's first-line check, trailing spaces, pre-push, notes ---


def test_no_trailer_checks_the_first_line_only(tmp_path: Path) -> None:
    file = tmp_path / "MSG"
    file.write_text("build(deps): bump x from 1 to 2\n\nSigned-off-by: someone\n", encoding="utf-8")
    assert run_check(tmp_path, "commit-msg", "--no-trailer", str(file)).returncode == 0
    assert_fails(run_check(tmp_path, "commit-msg", str(file)), "Built-with")
    file.write_text("Bump x from 1 to 2\n", encoding="utf-8")
    assert_fails(run_check(tmp_path, "commit-msg", "--no-trailer", str(file)), "first line")


def test_a_trailing_space_after_the_trailer_is_accepted(tmp_path: Path) -> None:
    assert commit(tmp_path, "feat: x\n\nBuilt-with: claude  \n").returncode == 0
    assert commit(tmp_path, "feat: x\n\nBuilt-with: claude\t\r\n").returncode == 0
    assert_fails(commit(tmp_path, "feat: x\n\nBuilt-with: claude x\n"), "Built-with")


def push_check(remote_branch: str | None) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("PRE_COMMIT_")}
    if remote_branch is not None:
        env["PRE_COMMIT_REMOTE_BRANCH"] = remote_branch
    return subprocess.run(  # noqa: S603
        [sys.executable, "-B", str(SCRIPT), "pre-push"],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def test_pre_push_refuses_a_push_to_main() -> None:
    assert_fails(push_check("refs/heads/main"), "main", "pull request", "scripts/merge")


@pytest.mark.parametrize(
    "branch", ["refs/heads/feat-x", "refs/heads/main-fix", "refs/tags/v1.0.0", None]
)
def test_pre_push_lets_other_pushes_through(branch: str | None) -> None:
    result = push_check(branch)
    assert (result.returncode, result.stdout) == (0, ""), result.stdout


def notes_block(project: Path) -> str:
    text = (project / "docs" / "QUALITY.md").read_text(encoding="utf-8")
    return text.split("<!-- notes -->", 1)[1].split("<!-- /notes -->", 1)[0]


def test_record_note_writes_one_line_per_question_and_replaces_it(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    quality = project / "docs" / "QUALITY.md"
    before = quality.read_text(encoding="utf-8")
    assert notes_block(project) == "\n"
    assert run_check(project, "record", "--note", "EN-6", "not available").returncode == 0
    assert notes_block(project) == "\n\n- EN-6: not available\n\n"
    assert run_check(project, "record", "--note", "XX-1", "other").returncode == 0
    assert run_check(project, "record", "--note", "EN-6", "on for main").returncode == 0
    assert notes_block(project) == "\n\n- EN-6: on for main\n- XX-1: other\n\n"
    after = quality.read_text(encoding="utf-8")
    head = before.split("<!-- notes -->", 1)[0]
    tail = before.split("<!-- /notes -->", 1)[1]
    assert after.startswith(head) and after.endswith(tail)
    report = write_report(tmp_path)
    assert run_check(project, "record", str(report)).returncode == 0
    assert notes_block(project) == "\n\n- EN-6: on for main\n- XX-1: other\n\n"


def test_record_note_refuses_bad_input_and_changes_nothing(tmp_path: Path) -> None:
    project = make_project(tmp_path, size="small")
    quality = project / "docs" / "QUALITY.md"
    before = quality.read_text(encoding="utf-8")
    assert_fails(run_check(project, "record", "--note", "en-6", "x"), "question ID")
    assert_fails(run_check(project, "record", "--note", "EN-6", "two\nlines"), "one line")
    assert_fails(run_check(project, "record", "--note", "EN-6", "  "), "one line")
    assert_fails(run_check(project, "record"), "either a report or --note")
    both = ("record", str(write_report(tmp_path)), "--note", "EN-6", "x")
    assert_fails(run_check(project, *both), "either a report or --note")
    assert quality.read_text(encoding="utf-8") == before
    quality.write_text(before.replace("<!-- /notes -->", ""), encoding="utf-8")
    assert_fails(run_check(project, "record", "--note", "EN-6", "x"), "<!-- notes -->")


def test_playbook_check_parses_as_python_3_11() -> None:
    path = ROOT / "templates" / "project" / "scripts" / "playbook_check.py"
    ast.parse(path.read_text(encoding="utf-8"), feature_version=(3, 11))


def set_lanes(project: Path, text: str) -> None:
    """Replace the whole `[lanes]` part of the project's map with `text`."""
    path = project / ".playbook" / "map.toml"
    old = path.read_text(encoding="utf-8")
    head = old[: old.index("\n[lanes]\n") + 1]
    tail = old[old.index("\n[[folder]]\n") + 1 :]
    path.write_text(head + text + "\n" + tail, encoding="utf-8")


def lanes_text(
    confirmed: str = "2026-12-14", careful: str | None = None, extra: str = "core = []"
) -> str:
    keys = [
        "money",
        "private-data",
        "deleting-data",
        "logins",
        "messages",
        "ai-instructions",
        "fair-housing",
        "paid-services",
        "hosting",
    ]
    body = careful if careful is not None else "".join(f"{k} = []\n" for k in keys)
    return (
        f'[lanes]\nconfirmed_by_owner = "{confirmed}"\n{extra}\nguard_rails = []\n\n'
        f"[lanes.careful]\n{body}"
    )


def test_structure_fails_until_owner_confirms_lanes(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    set_lanes(project, lanes_text(confirmed=""))
    result = run_check(project, "structure")
    assert_fails(
        result,
        "the careful list in .playbook/map.toml has not been confirmed with the owner yet: "
        "fill it in with the start-a-project skill",
    )


def test_structure_names_missing_careful_keys(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    careful = "".join(f"{k} = []\n" for k in ("money", "private-data", "hosting"))
    set_lanes(project, lanes_text(careful=careful))
    assert_fails(run_check(project, "structure"), "fair-housing", "logins")


def test_structure_rejects_unknown_careful_key(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    keys = "money private-data deleting-data logins messages ai-instructions".split()
    keys += "fair-housing paid-services hosting mony".split()
    set_lanes(project, lanes_text(careful="".join(f"{k} = []\n" for k in keys)))
    result = run_check(project, "structure")
    assert_fails(result, "mony", "money, private-data, deleting-data")


@pytest.mark.parametrize("pattern", ["/etc/passwd", "../outside/", "a/../b", ".."])
def test_structure_rejects_pattern_outside_repo(tmp_path: Path, pattern: str) -> None:
    project = make_project(tmp_path)
    set_lanes(project, lanes_text(extra=f'core = ["{pattern}"]'))
    assert_fails(run_check(project, "structure"), pattern, "core")


@pytest.mark.parametrize(
    ("lanes", "word"),
    [
        (lanes_text(extra="core = [1]"), "core"),
        (lanes_text(extra='core = "src/"'), "core"),
        ("[other]\nx = 1\n", "[lanes]"),
        (lanes_text(confirmed="soon"), "confirmed_by_owner"),
        (lanes_text().replace('"2026-12-14"', "20261214"), "confirmed_by_owner"),
        (lanes_text().replace("[lanes.careful]", "careful = 3\n[x]"), "careful"),
    ],
)
def test_structure_rejects_wrong_shapes(tmp_path: Path, lanes: str, word: str) -> None:
    project = make_project(tmp_path)
    set_lanes(project, lanes)
    assert_fails(run_check(project, "structure"), word)


def test_structure_accepts_confirmed_empty_lists(tmp_path: Path) -> None:
    project = make_project(tmp_path)
    set_lanes(project, lanes_text())
    result = run_check(project, "structure")
    assert (result.returncode, result.stdout) == (0, "")
    set_lanes(project, lanes_text(extra='core = ["src/", "*.sql"]'))
    assert run_check(project, "structure").returncode == 0


# --- commit-msgs and needs-run: the parts of scripts/check --base ---


def checker(repo: Repo, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [sys.executable, "-B", str(SCRIPT), "--root", str(repo.path), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def head_sha(repo: Repo, rev: str = "HEAD") -> str:
    return repo.git("rev-parse", rev).strip()


def three_commits(tmp_path: Path) -> tuple[Repo, list[str]]:
    """main plus a branch of three commits; the middle one has no Built-with trailer."""
    repo = make_repo(tmp_path)
    shas: list[str] = []
    for number, trailer in enumerate(("Built-with: claude", "", "Built-with: human")):
        repo.write(f"web/f{number}.txt", "x\n")
        repo.git("add", "--all")
        message = f"feat: change {number}" + (f"\n\n{trailer}" if trailer else "")
        repo.git("commit", "--no-verify", "-q", "-m", message)
        shas.append(head_sha(repo))
    return repo, shas


def test_commit_msgs_checks_every_commit(tmp_path: Path) -> None:
    repo, shas = three_commits(tmp_path)
    result = checker(repo, "commit-msgs", "--base", "main")
    assert result.returncode == 1, result.stdout + result.stderr
    (line,) = result.stdout.splitlines()
    assert line.startswith(f"{shas[1][:7]} feat: change 1: ")
    assert "Built-with" in line


def test_commit_msgs_passes_when_every_commit_is_good(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.write("web/a.txt", "x\n")
    repo.commit()
    result = checker(repo, "commit-msgs", "--base", "main")
    assert (result.returncode, result.stdout) == (0, "")


def test_commit_msgs_exempt_only_named_sha(tmp_path: Path) -> None:
    repo, shas = three_commits(tmp_path)
    repo.write("web/more.txt", "x\n")
    repo.git("add", "--all")
    repo.git("commit", "--no-verify", "-q", "-m", "feat: another one")
    other = head_sha(repo)
    result = checker(repo, "commit-msgs", "--base", "main", "--exempt", shas[1])
    assert result.returncode == 1
    (line,) = result.stdout.splitlines()
    assert line.startswith(other[:7])
    both = checker(repo, "commit-msgs", "--base", "main", "--exempt", shas[1], "--exempt", other)
    assert (both.returncode, both.stdout) == (0, "")


def test_exempt_commit_still_needs_a_conventional_subject(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.write("web/a.txt", "x\n")
    repo.git("add", "--all")
    repo.git("commit", "--no-verify", "-q", "-m", "Bump something")
    result = checker(repo, "commit-msgs", "--base", "main", "--exempt", head_sha(repo))
    assert result.returncode == 1
    assert "first line" in result.stdout


def test_commit_msgs_unknown_base_fails_plainly(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    result = checker(repo, "commit-msgs", "--base", "origin/nope")
    assert result.returncode == 1
    assert "origin/nope" in result.stdout and "Traceback" not in result.stderr


def test_commit_msgs_skips_the_merge_commit_but_checks_the_pull_request(tmp_path: Path) -> None:
    """CI on a pull request checks out GitHub's merge of the branch into the base."""
    repo, shas = three_commits(tmp_path)
    repo.git("checkout", "-q", "main")
    repo.write("docs/other.md", "y\n")
    repo.commit("docs: main moves on")
    repo.git("checkout", "-q", "-b", "pr-merge")
    repo.git("merge", "--no-ff", "--no-verify", "-q", "-m", "Merge pull request #1", "change")
    assert len(repo.git("rev-list", "--merges", "-1", "HEAD").split()) == 1
    result = checker(repo, "commit-msgs", "--base", "main")
    assert result.returncode == 1
    (line,) = result.stdout.splitlines()
    assert line.startswith(shas[1][:7])


def test_needs_run_when_the_workdir_changed(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.write("web/a.txt", "x\n")
    repo.commit()
    assert checker(repo, "needs-run", "--base", "main", "--workdir", "web").stdout == "run\n"
    assert checker(repo, "needs-run", "--base", "main", "--workdir", "web/").stdout == "run\n"
    assert checker(repo, "needs-run", "--base", "main", "--workdir", "server").stdout == "skip\n"
    assert checker(repo, "needs-run", "--base", "main", "--workdir", "we").stdout == "skip\n"


def test_needs_run_when_a_guard_rail_or_package_file_changed(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.write("web/a.txt", "x\n")
    repo.write("scripts/check", "echo\n")
    repo.commit()
    assert checker(repo, "needs-run", "--base", "main", "--workdir", "server").stdout == "run\n"
    repo.git("reset", "-q", "--hard", "main")
    repo.write("server/pyproject.toml", "x\n")
    repo.commit()
    assert checker(repo, "needs-run", "--base", "main", "--workdir", "web").stdout == "run\n"


def test_needs_run_reads_guard_rails_from_the_base_map(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, lanes_map(guard_rails=["config/"]))
    repo.write("config/a.txt", "x\n")
    repo.commit()
    assert checker(repo, "needs-run", "--base", "main", "--workdir", "web").stdout == "run\n"
    # A change that adds a guard rail to the map does not get to use it for itself.
    repo.git("reset", "-q", "--hard", "main")
    repo.write(".playbook/map.toml", lanes_map(guard_rails=["config/", "docs/"]))
    repo.git("add", "--all")
    repo.git("commit", "--no-verify", "-q", "-m", "chore: map\n\nBuilt-with: claude")
    repo.write("docs/a.md", "x\n")
    repo.commit()
    assert checker(repo, "needs-run", "--base", "main", "--workdir", "web").stdout == "run\n"
    repo.git("reset", "-q", "--hard", "HEAD~2")
    repo.write("docs/a.md", "x\n")
    repo.commit()
    assert checker(repo, "needs-run", "--base", "main", "--workdir", "web").stdout == "skip\n"


def test_needs_run_without_a_map_or_lanes_uses_the_built_ins(tmp_path: Path) -> None:
    for text in (None, "[project]\nname = 'x'\n"):
        repo = make_repo(tmp_path / ("none" if text is None else "bare"))
        repo.git("checkout", "-q", "main")
        repo.git("rm", "-q", ".playbook/map.toml")
        if text is not None:
            repo.write(".playbook/map.toml", text)
        repo.commit("chore: map")
        repo.git("checkout", "-q", "-B", "change")
        repo.write("docs/a.md", "x\n")
        repo.commit()
        assert checker(repo, "needs-run", "--base", "main", "--workdir", "web").stdout == "skip\n"
        repo.write("scripts/x", "x\n")
        repo.commit()
        assert checker(repo, "needs-run", "--base", "main", "--workdir", "web").stdout == "run\n"


def test_needs_run_runs_when_it_cannot_tell(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.write("docs/a.md", "x\n")
    repo.commit()
    assert checker(repo, "needs-run", "--base", "origin/nope", "--workdir", "web").stdout == "run\n"
    clone = tmp_path / "shallow"
    subprocess.run(  # noqa: S603
        ["git", "clone", "-q", "--depth", "1", repo.path.as_uri(), str(clone)],  # noqa: S607
        check=True,
        capture_output=True,
    )
    shallow = Repo(clone)
    assert (
        checker(shallow, "needs-run", "--base", "origin/main", "--workdir", "web").stdout == "run\n"
    )
    repo.git("checkout", "-q", "main")
    repo.write(".playbook/map.toml", "[lanes\nbroken\n")
    repo.commit("chore: break the map")
    repo.git("checkout", "-q", "change")
    repo.git("rebase", "-q", "main")
    assert checker(repo, "needs-run", "--base", "main", "--workdir", "web").stdout == "run\n"


def test_needs_run_normalizes_dot_slash_workdir(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.write("web/a.txt", "x\n")
    repo.commit()
    for workdir in ("./web", "web//", "./web/", ".//web"):
        done = checker(repo, "needs-run", "--base", "main", "--workdir", workdir)
        assert (done.returncode, done.stdout) == (0, "run\n"), workdir
    assert checker(repo, "needs-run", "--base", "main", "--workdir", "./server").stdout == "skip\n"


# --- test-results: proof that a test run finished (rulings R39 and R40) ---

# The fix each message points to, in the `<path>: <what is wrong> → <how to fix it>` form.
STOP_FIX = (
    "find the test that ends the run early (for example one that calls os._exit, sys.exit, "
    "pytest.exit or process.exit) and take that call out"
)
BEND_FIX = (
    "fix the failing tests, then find the test that changes how the run ends (for example "
    "one that uses atexit, process.on or process.exitCode) and take that out"
)
STOPPED = "RE-2: the test run stopped before it finished"
# When pytest printed no count before the run (ruling R41): it says what else can hide it.
COUNT_FIX = (
    "run `pytest --collect-only -q --color=no` and check that its last line gives a count "
    "(colour codes, or an extra -q in the pytest settings' addopts, can hide it); if the run "
    "stops before that line, find the test that ends it early (for example one that calls "
    "os._exit, sys.exit or pytest.exit) and take that call out"
)
# A pytest 9.2.0 report (src/_pytest/junitxml.py, LogXML.pytest_sessionfinish) and a
# Playwright 1.65.2 one (packages/playwright/src/reporters/junit.ts, onEnd), cut down.
PYTEST_REPORT = (
    '<?xml version="1.0" encoding="utf-8"?><testsuites name="pytest tests">'
    '<testsuite name="pytest" errors="0" failures="0" skipped="1" tests="2">'
    '<testcase classname="tests.test_a" name="test_one" time="0.001" />'
    '<testcase classname="tests.test_a" name="test_two" time="0.001">'
    '<skipped type="pytest.skip" message="later" /></testcase>'
    "</testsuite></testsuites>"
)
PLAYWRIGHT_REPORT = (
    '<testsuites id="" name="" tests="1" failures="0" skipped="0" errors="0" time="1.2">\n'
    '<testsuite name="home.spec.ts" hostname="desktop" tests="1" failures="0" skipped="0">\n'
    '<testcase name="the home screen opens" classname="home.spec.ts" time="0.3">\n'
    "</testcase>\n</testsuite>\n</testsuites>"
)


def check_results(
    tmp_path: Path, text: str | None, name: str = "results.xml", collected: str | None = None
) -> subprocess.CompletedProcess[str]:
    results = tmp_path / name
    if text is not None:
        results.write_text(text, encoding="utf-8")
    extra: list[str] = []
    if collected is not None:
        (tmp_path / "collected.txt").write_text(collected, encoding="utf-8")
        extra = ["--collected", str(tmp_path / "collected.txt")]
    return run_check(tmp_path, "test-results", "RE-2", str(results), *extra)


@pytest.mark.parametrize("report", [PYTEST_REPORT, PLAYWRIGHT_REPORT])
def test_test_results_pass_for_a_finished_run(tmp_path: Path, report: str) -> None:
    done = check_results(tmp_path, report)
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")


def test_test_results_fail_when_no_results_were_written(tmp_path: Path) -> None:
    done = check_results(tmp_path, None)
    assert done.returncode == 1
    assert done.stdout == f"{STOPPED} (no test results were written) {ARROW} {STOP_FIX}\n"


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("", "its test results file is empty"),
        ("  \n", "its test results file is empty"),
        ('<testsuites name="pytest tests"><testsuite', "its test results file could not be read"),
        ("not a report", "its test results file could not be read"),
        ("<html><body>hello</body></html>", "its test results file is not a test report"),
    ],
)
def test_test_results_fail_when_the_file_is_empty_or_broken(
    tmp_path: Path, text: str, why: str
) -> None:
    done = check_results(tmp_path, text)
    assert done.returncode == 1
    assert done.stdout == f"{STOPPED} ({why}) {ARROW} {STOP_FIX}\n"


NO_TESTS = (
    f"RE-2: the test run finished without running any tests {ARROW} add a test, or {STOP_FIX}\n"
)


@pytest.mark.parametrize(
    "report",
    [
        '<testsuites name="pytest tests"><testsuite name="pytest" tests="0" /></testsuites>',
        # pytest 9.2.0 when the first test calls pytest.exit(returncode=0): an empty
        # testcase for the test it stopped in, and tests="0".
        '<testsuites name="pytest tests"><testsuite name="pytest" errors="0" failures="0" '
        'skipped="0" tests="0"><testcase time="0.000" /></testsuite></testsuites>',
        # A Playwright report with no test file in it has no <testsuite> at all.
        '<testsuites id="" name="" tests="0" failures="0" skipped="0" errors="0">\n</testsuites>',
    ],
)
def test_test_results_fail_when_no_test_ran(tmp_path: Path, report: str) -> None:
    done = check_results(tmp_path, report)
    assert done.returncode == 1
    assert done.stdout == NO_TESTS


@pytest.mark.parametrize(
    "report",
    [
        '<testsuites><testsuite name="x"><testcase name="t" /></testsuite></testsuites>',
        '<testsuite name="x" tests="many"><testcase name="t" /></testsuite>',
    ],
)
def test_test_results_fail_when_the_count_of_tests_is_missing(tmp_path: Path, report: str) -> None:
    done = check_results(tmp_path, report)
    assert done.returncode == 1
    assert (
        done.stdout == f"{STOPPED} (its test results file could not be read) {ARROW} {STOP_FIX}\n"
    )


def test_test_results_count_every_suite(tmp_path: Path) -> None:
    report = (
        '<testsuites tests="3"><testsuite tests="0" /><testsuite tests="2">'
        '<testcase name="a" /><testcase name="b" /></testsuite></testsuites>'
    )
    assert check_results(tmp_path, report).returncode == 0


@pytest.mark.parametrize("element", ["failure", "error"])
def test_test_results_fail_when_a_test_failed_but_the_tool_said_it_passed(
    tmp_path: Path, element: str
) -> None:
    report = PYTEST_REPORT.replace(
        'name="test_one" time="0.001" />',
        f'name="test_one" time="0.001"><{element} message="assert False" /></testcase>',
    )
    done = check_results(tmp_path, report)
    assert done.returncode == 1
    assert done.stdout == (
        "RE-2: the test results show 1 failed test, but the test run said all passed "
        f"{ARROW} {BEND_FIX}\n"
    )


# `pytest --collect-only -q` output from pytest 9.2.0 (_pytest/terminal.py,
# _build_collect_only_summary_stats_line): the node IDs, then one summary line.
COLLECTED_2 = "tests/test_a.py::test_one\ntests/test_a.py::test_two\n\n2 tests collected in 0.01s\n"


@pytest.mark.parametrize(
    "collected",
    [
        COLLECTED_2,
        "tests/test_a.py::test_one\n\n1 test collected in 0.01s\n",
        "2/7 tests collected (5 deselected) in 0.02s\n",
        "=== 2 tests collected in 0.01s ===\n",
        "no tests collected in 0.01s\n",
        "2/5 tests collected (3 deselected), 1 error in 75.00s (0:01:15)\n",
        # A test whose ID holds the summary's words is not the summary (seen in this repo).
        "tests/test_a.py::test_count[9 tests collected in 0.01s]\n\n2 tests collected in 0.01s\n",
    ],
)
def test_test_results_pass_when_every_collected_test_ran(tmp_path: Path, collected: str) -> None:
    done = check_results(tmp_path, PYTEST_REPORT, collected=collected)
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")


def test_test_results_fail_when_fewer_tests_ran_than_were_collected(tmp_path: Path) -> None:
    """Finding 2 (R40): pytest.exit(returncode=0) after other tests passed."""
    done = check_results(tmp_path, PYTEST_REPORT, collected="5 tests collected in 0.01s\n")
    assert done.returncode == 1
    assert done.stdout == (
        "RE-2: the test results record 2 tests, but pytest found 5 before the run, so 3 never "
        f"ran {ARROW} {STOP_FIX}\n"
    )


@pytest.mark.parametrize(
    "collected",
    [
        None,
        "",
        "tests/test_a.py::test_one\n",
        "!!!!!!!!!!! _pytest.outcomes.Exit: bye !!!!!!!!!!!\n",
        "2 tests collected in 0.01s\n1 test collected in 0.00s\n",
    ],
)
def test_test_results_fail_when_the_collected_count_is_missing(
    tmp_path: Path, collected: str | None
) -> None:
    if collected is None:
        (tmp_path / "results.xml").write_text(PYTEST_REPORT, encoding="utf-8")
        missing = str(tmp_path / "missing.txt")
        args = ("test-results", "RE-2", str(tmp_path / "results.xml"), "--collected", missing)
        done = run_check(tmp_path, *args)
    else:
        done = check_results(tmp_path, PYTEST_REPORT, collected=collected)
    assert done.returncode == 1
    assert done.stdout == (
        "RE-2: pytest gave no count of the tests before the run, so there is no telling "
        f"whether every test ran {ARROW} {COUNT_FIX}\n"
    )


# Finding Minor A (R41): with FORCE_COLOR=1 or PY_COLORS=1, pytest 9.2.0 wraps the summary
# line in colour codes (_pytest/_io/terminalwriter.py, should_do_markup).
COLOURED = "tests/test_a.py::test_one\n\n\x1b[32m2 tests collected\x1b[0m\x1b[32m in 0.01s\x1b[0m\n"


def test_test_results_read_a_count_in_colour(tmp_path: Path) -> None:
    done = check_results(tmp_path, PYTEST_REPORT, collected=COLOURED)
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")
    done = check_results(tmp_path, PYTEST_REPORT, collected=COLOURED.replace("2 tests", "5 tests"))
    assert done.returncode == 1
    assert "but pytest found 5 before the run, so 3 never ran" in done.stdout


# A Playwright 1.65.2 JSON report (packages/playwright/src/reporters/json.ts, onEnd), cut
# down: one entry per test, with its status, expectedStatus and results.
def playwright_json(*tests: tuple[str, str, list[str]], errors: int = 0) -> str:
    specs = [
        {
            "title": f"test {number}",
            "tests": [
                {
                    "status": status,
                    "expectedStatus": expected,
                    "results": [{"status": result} for result in results],
                }
            ],
        }
        for number, (status, expected, results) in enumerate(tests)
    ]
    suite = {"title": "a.spec.ts", "specs": specs[1:], "suites": [{"specs": specs[:1]}]}
    report: dict[str, object] = {
        "config": {},
        "suites": [suite],
        "errors": [{"message": "boom"}] * errors,
        "stats": {},
    }
    return json.dumps(report)


PASSED = ("expected", "passed", ["passed"])


@pytest.mark.parametrize(
    "report",
    [
        playwright_json(PASSED),
        playwright_json(PASSED, ("skipped", "skipped", ["skipped"])),
        playwright_json(PASSED, ("flaky", "passed", ["failed", "passed"])),
        playwright_json(PASSED, ("expected", "failed", ["failed"])),
    ],
)
def test_test_results_pass_a_finished_playwright_json_run(tmp_path: Path, report: str) -> None:
    done = check_results(tmp_path, report, name="results.json")
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")


@pytest.mark.parametrize(
    ("report", "count"),
    [
        # Finding 3 (R40): one test interrupted by SIGINT, one never started.
        (
            playwright_json(
                PASSED, ("skipped", "passed", ["interrupted"]), ("skipped", "passed", [])
            ),
            2,
        ),
        (playwright_json(PASSED, ("unexpected", "passed", ["failed", "interrupted"])), 1),
        (playwright_json(PASSED, ("skipped", "passed", ["skipped"])), 1),
    ],
)
def test_test_results_fail_when_playwright_tests_were_stopped(
    tmp_path: Path, report: str, count: int
) -> None:
    done = check_results(tmp_path, report, name="results.json")
    assert done.returncode == 1
    noun = "test was" if count == 1 else "tests were"
    assert done.stdout == f"RE-2: {count} {noun} stopped or never ran {ARROW} {STOP_FIX}\n"


def test_test_results_fail_when_a_playwright_test_failed_or_erred(tmp_path: Path) -> None:
    report = playwright_json(PASSED, ("unexpected", "passed", ["failed"]))
    done = check_results(tmp_path, report, name="results.json")
    assert done.returncode == 1
    assert done.stdout.startswith("RE-2: the test results show 1 failed test, but the test run")
    done = check_results(tmp_path, playwright_json(PASSED, errors=2), name="results.json")
    assert done.returncode == 1
    assert done.stdout == (
        "RE-2: the test results show 2 errors outside the tests, but the test run said all "
        f"passed {ARROW} {BEND_FIX}\n"
    )


@pytest.mark.parametrize(
    ("text", "why"),
    [
        (None, "no test results were written"),
        ("", "its test results file is empty"),
        ('{"suites": [', "its test results file could not be read"),
        ('["a list"]', "its test results file is not a test report"),
        ('{"config": {}}', "its test results file is not a test report"),
    ],
)
def test_test_results_fail_when_the_playwright_json_is_missing_or_broken(
    tmp_path: Path, text: str | None, why: str
) -> None:
    done = check_results(tmp_path, text, name="results.json")
    assert done.returncode == 1
    assert done.stdout == f"{STOPPED} ({why}) {ARROW} {STOP_FIX}\n"


def test_test_results_fail_when_the_playwright_json_has_no_tests(tmp_path: Path) -> None:
    done = check_results(tmp_path, playwright_json(), name="results.json")
    assert done.returncode == 1
    assert done.stdout == NO_TESTS


# --- The playbook repo's own scripts/check runs its tests with the same guard (R40) ---
# Stands in for uv: `run pytest --collect-only` prints FAKE_COLLECTED; `run pytest` writes
# FAKE_REPORT to its --junitxml file (nothing when empty, as a run ended early leaves);
# `run coverage` exits FAKE_COVERAGE; everything else (ruff, pyright, playbook) passes.
FAKE_UV = """#!/bin/sh
printf '%s\\n' "$*" >> "$FAKE_LOG"
case "$2 $3" in
  "pytest --collect-only") printf '%s\\n' "$FAKE_COLLECTED"; exit 0 ;;
esac
if [ "$2" = pytest ]; then
  for arg in "$@"; do
    case "$arg" in --junitxml=*) out=${arg#--junitxml=} ;; esac
  done
  if [ -n "$FAKE_REPORT" ] && [ -n "${out:-}" ]; then printf '%s' "$FAKE_REPORT" > "$out"; fi
  exit 0
fi
[ "$2" = coverage ] && exit "$FAKE_COVERAGE"
exit 0
"""


def run_own_check(tmp_path: Path, report: str, coverage: int = 0) -> str:
    """Run a copy of this repo's scripts/check with a stand-in uv; return what it printed."""
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True, exist_ok=True)
    for name in ("check", "py", "playbook_check.py"):
        shutil.copy2(ROOT / "scripts" / name, repo / "scripts" / name)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    (bin_dir / "uv").write_text(FAKE_UV, encoding="utf-8")
    (bin_dir / "uv").chmod(0o755)
    temp = tmp_path / "tmp"
    temp.mkdir(exist_ok=True)
    env = {
        "PATH": f"{bin_dir}:{Path(sys.executable).parent}:/usr/local/bin:/usr/bin:/bin",
        "TMPDIR": str(temp),
        "FAKE_COLLECTED": "2 tests collected in 0.01s",
        "FAKE_REPORT": report,
        "FAKE_COVERAGE": str(coverage),
        "FAKE_LOG": str(tmp_path / "uv-calls.txt"),
    }
    done = subprocess.run(  # noqa: S603 (a copy of this repo's own script)
        ["bash", str(repo / "scripts" / "check")],  # noqa: S607
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert list(temp.iterdir()) == [], "the test results folder was not cleaned up"
    return done.stdout + done.stderr


def test_own_check_fails_when_a_test_ends_the_run_early(tmp_path: Path) -> None:
    """Finding 4 (R40): the playbook's own tests could be switched off the same way."""
    output = run_own_check(tmp_path, "")
    assert (
        f"pytest: the test run stopped before it finished (no test results were written) {ARROW}"
        in output
    )
    assert "== doccheck ==" not in output
    assert "== doccheck ==" in run_own_check(tmp_path, PYTEST_REPORT)
    assert "== doccheck ==" not in run_own_check(tmp_path, PYTEST_REPORT, coverage=2)
    # Finding Minor A (R41): the count is asked for without colour codes.
    calls = (tmp_path / "uv-calls.txt").read_text(encoding="utf-8").splitlines()
    assert "run pytest --collect-only -q --color=no --no-cov" in calls


def make_adapters(root: Path, *files: str) -> tuple[Path, Path]:
    """An adapters and a swap-tests folder holding `files` (paths under `root`)."""
    for name in files:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
    return root / "adapters", root / "tests"


def swap_problems(root: Path, kind: str, *files: str) -> list[str]:
    adapters, tests = make_adapters(root, *files)
    found = load_checker().swap_test_problems(adapters, tests, kind)
    return [line.replace(f"{tests.as_posix()}/", "tests/") for line in found]


def test_swap_tests_pass_with_fake_and_test(tmp_path: Path) -> None:
    found = swap_problems(
        tmp_path,
        "python",
        "adapters/__init__.py",
        "adapters/README.md",
        "adapters/maps/__init__.py",
        "adapters/maps/fake.py",
        "tests/test_maps.py",
    )
    assert found == []


def test_swap_tests_name_missing_fake(tmp_path: Path) -> None:
    found = swap_problems(tmp_path, "python", "adapters/maps/real.py", "tests/test_maps.py")
    assert found == [f"RE-6: adapter maps has no stand-in {ARROW} add adapters/maps/fake.py"]


def test_swap_tests_name_missing_test(tmp_path: Path) -> None:
    found = swap_problems(tmp_path, "python", "adapters/maps/fake.py", "adapters/mail/fake.py")
    assert found == [
        f"RE-6: adapter mail has no swap tests {ARROW} add tests/test_mail.py",
        f"RE-6: adapter maps has no swap tests {ARROW} add tests/test_maps.py",
    ]


def test_swap_tests_ignore_pycache_hidden_and_settings(tmp_path: Path) -> None:
    found = swap_problems(
        tmp_path,
        "python",
        "adapters/__pycache__/x.pyc",
        "adapters/.cache/x",
        "adapters/_shared/x.py",
        "adapters/.DS_Store",
        "adapters/settings/env.py",
    )
    assert found == []


def test_swap_tests_reject_loose_module(tmp_path: Path) -> None:
    found = swap_problems(tmp_path, "python", "adapters/maps.py")
    assert found == [
        f"RE-6: adapters/maps.py is not in its own folder {ARROW} "
        "put each adapter in its own folder, with its stand-in"
    ]


def test_swap_tests_typescript_names(tmp_path: Path) -> None:
    files = ("adapters/index.ts", "adapters/maps/fake.ts", "tests/maps.test.ts")
    assert swap_problems(tmp_path / "good", "typescript", *files) == []
    wrong = ("adapters/maps/fake.py", "tests/test_maps.py")
    assert swap_problems(tmp_path / "bad", "typescript", *wrong) == [
        f"RE-6: adapter maps has no stand-in {ARROW} add adapters/maps/fake.ts",
        f"RE-6: adapter maps has no swap tests {ARROW} add tests/maps.test.ts",
    ]


def test_swap_tests_missing_adapters_folder_passes(tmp_path: Path) -> None:
    assert swap_problems(tmp_path, "python") == []


def test_swap_tests_fail_when_the_adapters_parent_is_missing(tmp_path: Path) -> None:
    # A wrong --adapters path, such as another project's package name copied into
    # checks.tsv, must not pass as "no adapters yet".
    adapters = tmp_path / "otherpkg" / "adapters"
    found = load_checker().swap_test_problems(adapters, tmp_path / "tests", "python")
    assert found == [
        f"RE-6: {adapters.parent.as_posix()} does not exist, so the adapters folder path is "
        f"wrong {ARROW} check the --adapters path in .playbook/checks.tsv"
    ]


def test_swap_tests_skip_leftover_folders(tmp_path: Path) -> None:
    # A folder left behind with only compiled files or hidden entries is not an adapter.
    found = swap_problems(
        tmp_path,
        "python",
        "adapters/old/__pycache__/live.cpython-313.pyc",
        "adapters/gone/.DS_Store",
        "adapters/both/__pycache__/x.pyc",
        "adapters/both/.hidden/x",
    )
    assert found == []
    # One real file makes it an adapter again.
    found = swap_problems(tmp_path, "python", "adapters/old/live.py")
    assert found == [
        f"RE-6: adapter old has no stand-in {ARROW} add adapters/old/fake.py",
        f"RE-6: adapter old has no swap tests {ARROW} add tests/test_old.py",
    ]


def test_swap_tests_cli_exit_codes(tmp_path: Path) -> None:
    def swap(kind: str) -> subprocess.CompletedProcess[str]:
        args = ("--adapters", "adapters", "--tests", "tests/swap", "--kind", kind)
        return subprocess.run(  # noqa: S603
            [sys.executable, "-B", str(SCRIPT), "swap-tests", *args],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=False,
        )

    passed = "RE-6: every adapter has its stand-in and swap tests\n"
    empty = swap("python")
    assert (empty.returncode, empty.stdout) == (0, passed), empty.stderr
    make_adapters(tmp_path, "adapters/maps/real.py")
    failed = swap("python")
    assert failed.returncode == 1, failed.stderr
    assert failed.stdout.splitlines() == [
        f"RE-6: adapter maps has no stand-in {ARROW} add adapters/maps/fake.py",
        f"RE-6: adapter maps has no swap tests {ARROW} add tests/swap/test_maps.py",
    ]
    make_adapters(tmp_path, "adapters/maps/fake.py", "tests/swap/test_maps.py")
    fixed = swap("python")
    assert (fixed.returncode, fixed.stdout) == (0, passed), fixed.stderr
    wrong_path = subprocess.run(  # noqa: S603
        [sys.executable, "-B", str(SCRIPT), "swap-tests", "--adapters", "nopkg/adapters"]
        + ["--tests", "tests/swap", "--kind", "python"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert wrong_path.returncode == 1, wrong_path.stderr
    assert wrong_path.stdout.startswith("RE-6: nopkg does not exist"), wrong_path.stdout
    wrong = swap("ruby")
    assert wrong.returncode == 2
    assert "invalid choice" in wrong.stderr


# --- hooks: are the automatic checks on in this copy? ---

HOOKS_OFF = (
    "Note: the automatic checks are off in this copy of the project. "
    "Switch them on with scripts/setup.\n"
)


def hooks_check(root: Path, **extra: str) -> tuple[int, str]:
    env = {k: v for k, v in os.environ.items() if k not in ("CI", "PLAYBOOK_SETUP_CI")}
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-B", str(SCRIPT), "--root", str(root), "hooks"],
        capture_output=True,
        text=True,
        check=False,
        env={**env, **extra},
    )
    assert done.stderr == ""
    return done.returncode, done.stdout


def put_hooks(folder: Path, mode: int = 0o755) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("pre-commit", "commit-msg", "pre-push"):
        (folder / name).write_text("#!/bin/sh\n", encoding="utf-8")
        (folder / name).chmod(mode)


def git_init(folder: Path) -> Path:
    subprocess.run(["git", "init", "-q", str(folder)], check=True)  # noqa: S603, S607
    return folder


@pytest.mark.parametrize("missing", ["pre-commit", "commit-msg", "pre-push"])
def test_hooks_says_when_any_hook_is_missing(tmp_path: Path, missing: str) -> None:
    repo = git_init(tmp_path / "repo")
    assert hooks_check(repo) == (1, HOOKS_OFF)
    put_hooks(repo / ".git" / "hooks")
    assert hooks_check(repo) == (0, "")
    (repo / ".git" / "hooks" / missing).unlink()
    assert hooks_check(repo) == (1, HOOKS_OFF)


def test_hooks_counts_only_hooks_git_would_run(tmp_path: Path) -> None:
    repo = git_init(tmp_path / "repo")
    put_hooks(repo / ".git" / "hooks", mode=0o644)
    assert hooks_check(repo) == (1, HOOKS_OFF)


def test_hooks_is_quiet_outside_git_and_in_ci(tmp_path: Path) -> None:
    (tmp_path / "plain").mkdir()
    assert hooks_check(tmp_path / "plain") == (0, "")
    repo = git_init(tmp_path / "repo")
    assert hooks_check(repo, CI="true") == (0, "")
    assert hooks_check(repo, PLAYBOOK_SETUP_CI="1") == (0, "")


@pytest.mark.parametrize("absolute", [True, False])
def test_hooks_looks_where_core_hookspath_points(tmp_path: Path, absolute: bool) -> None:
    repo = git_init(tmp_path / "repo")
    put_hooks(repo / ".git" / "hooks")
    value = str(tmp_path / "shared hooks") if absolute else "my hooks"
    subprocess.run(  # noqa: S603
        ["git", "-C", str(repo), "config", "core.hooksPath", value],  # noqa: S607
        check=True,
    )
    assert hooks_check(repo) == (1, HOOKS_OFF)
    put_hooks(repo / value)
    assert hooks_check(repo) == (0, "")
