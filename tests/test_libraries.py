"""Tests for the checker's `libraries` command and the list it reads, docs/libraries.md.

What matters most: a project can't use a language, framework or library without somebody
having decided what checks it. "No good tool" is an answer; silence is not.
"""

import json
import subprocess
from pathlib import Path

import pytest

from test_lane import load_checker
from test_playbook_check import run_check

HEADER = "| What we use | What it does here | What checks it | Why | Decided |"
HEAD = f"# Libraries\n\n{HEADER}\n|---|---|---|---|---|\n"
ASK = "decide it with the set-up-checks skill"

checker = load_checker()


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def row(names: str, checked: str = "Vitest", why: str = "To notice a break", when: str = "") -> str:
    quoted = ", ".join(f"`{name}`" for name in names.split())
    return f"| {quoted} | Shows the screens | {checked} | {why} | {when or '2027-01-02'} |\n"


def libraries(root: Path, *rows: str) -> tuple[int, str]:
    write(root, "docs/libraries.md", HEAD + "".join(rows))
    result = run_check(root, "libraries")
    assert result.stderr == ""
    return result.returncode, result.stdout


def npm(root: Path, **groups: dict[str, str]) -> None:
    write(root, "web/package.json", json.dumps({"name": "web", **groups}))


def test_a_new_library_stops_the_work_until_it_is_decided(tmp_path: Path) -> None:
    npm(tmp_path, dependencies={"react": "19.0.0", "stripe": "1.0.0"})
    code, out = libraries(tmp_path, row("react"))
    assert code == 1
    assert out.startswith("web/package.json: uses `stripe`, and nobody has decided what checks it")
    assert ASK in out
    assert '"no good tool" is an answer too' in out
    code, out = libraries(tmp_path, row("react"), row("stripe"))
    assert (code, out) == (0, "EN-8: every language and library has its checks decided (2)\n")


def test_a_language_counts_even_with_no_package_file(tmp_path: Path) -> None:
    write(tmp_path, "site/index.html", "<p>Hi</p>")
    write(tmp_path, "site/app.js", "alert(1)")
    write(tmp_path, "Dockerfile", "FROM scratch")
    code, out = libraries(tmp_path)
    assert code == 1
    for name in ("HTML", "JavaScript", "Docker"):
        assert f"`{name}`" in out
    assert libraries(tmp_path, row("HTML JavaScript Docker"))[0] == 0


def test_no_good_tool_is_an_answer_and_is_said_on_every_run(tmp_path: Path) -> None:
    npm(tmp_path, dependencies={"stripe": "1.0.0"})
    code, out = libraries(tmp_path, row("stripe", "No good tool: a person tries a test payment"))
    assert code == 0
    assert "EN-8: no good tool for `stripe`" in out


@pytest.mark.parametrize("empty", ["", "?", "TODO", "-", "tbd", "No good tool", "`no good tool`."])
def test_an_empty_answer_is_not_an_answer(tmp_path: Path, empty: str) -> None:
    npm(tmp_path, dependencies={"stripe": "1.0.0"})
    code, out = libraries(tmp_path, row("stripe", empty))
    assert code == 1
    assert '(stripe) has no answer under "What checks it"' in out
    assert ("say what you do instead" in out) == ("good tool" in empty.lower())
    assert 'no answer under "Why"' in libraries(tmp_path, row("stripe", why=empty))[1]


def test_a_decision_has_a_date_or_came_with_the_project(tmp_path: Path) -> None:
    npm(tmp_path, dependencies={"react": "19.0.0"})
    assert libraries(tmp_path, row("react", when="At the start"))[0] == 0
    code, out = libraries(tmp_path, row("react", when="2027-02-31"))
    assert code == 1
    assert "(react) has no date" in out


def test_without_the_list_it_fails(tmp_path: Path) -> None:
    result = run_check(tmp_path, "libraries")
    assert result.returncode == 1
    assert result.stdout.startswith("docs/libraries.md: is missing")
    assert ASK in result.stdout


def test_an_empty_project_passes(tmp_path: Path) -> None:
    assert libraries(tmp_path) == (0, "EN-8: no languages or libraries yet\n")


@pytest.mark.parametrize("line", ["| `a` | b | c |\n", "| react | b | c | d | 2027-01-02 |\n"])
def test_a_row_that_is_not_in_shape_is_never_skipped(tmp_path: Path, line: str) -> None:
    code, out = libraries(tmp_path, line)
    assert code == 1
    assert "docs/libraries.md: cannot be read: line 5" in out


def test_a_library_that_is_gone_is_named_but_does_not_stop_anything(tmp_path: Path) -> None:
    npm(tmp_path, dependencies={"react": "19.0.0"})
    code, out = libraries(tmp_path, row("react moment"))
    assert code == 0
    assert "`moment` is not used any more" in out
    ahead = row("moment", when="at the start")  # Its setup has not run yet.
    assert "not used any more" not in libraries(tmp_path, row("react"), ahead)[1]


PACKAGES = {
    "package.json": (
        '{"dependencies": {"a": "1"}, "devDependencies": {"b": "1", "own": "workspace:*"},'
        ' "optionalDependencies": {"c": "1"}, "peerDependencies": {"@d/e": "1"}}',
        {"a", "b", "c", "@d/e"},
    ),
    "pyproject.toml": (
        '[project]\ndependencies = ["a[x]>=1; python_version > \'3\'", "own"]\n'
        '[project.optional-dependencies]\nx = ["b ~= 2"]\n'
        '[dependency-groups]\ndev = ["c==1", {include-group = "y"}]\n'
        "[tool.uv.sources]\nown = {workspace = true}\n"
        '[tool.poetry.dependencies]\npython = "3"\nd = "1"\n'
        '[tool.poetry.group.t.dependencies]\ne = "1"\n',
        {"a", "b", "c", "d", "e"},
    ),
    "requirements-dev.txt": (
        "# all\n-r other.txt\na==1  # why\nb @ https://x.test/b.zip\n./own\n\n",
        {"a", "b"},
    ),
    "go.mod": (
        "module x\nrequire github.com/a/b v1\nrequire (\n\tc.io/d v2\n\te.io/f v1 // indirect\n)\n",
        {"github.com/a/b", "c.io/d"},
    ),
    "Cargo.toml": (
        '[dependencies]\na = "1"\nown = {path = "../own"}\n'
        '[dev-dependencies]\nb = {version = "1"}\n'
        "[target.'cfg(unix)'.dependencies]\nc = \"1\"\n",
        {"a", "b", "c"},
    ),
    "composer.json": (
        '{"require": {"php": "8", "ext-json": "*", "a/b": "1"}, "require-dev": {"c/d": "1"}}',
        {"a/b", "c/d"},
    ),
    "Gemfile": ("source 'x'\ngem 'a', '~> 1'\n  gem \"b\"\n# gem 'no'\n", {"a", "b"}),
}


@pytest.mark.parametrize("name", PACKAGES)
def test_every_kind_of_package_file_is_read(tmp_path: Path, name: str) -> None:
    text, names = PACKAGES[name]
    write(tmp_path, f"app/{name}", text)
    assert set(checker.in_use(tmp_path).found) == names
    code, out = libraries(tmp_path)
    assert code == 1
    assert f"app/{name}: uses " in out


def test_one_library_has_one_name_however_it_is_spelled(tmp_path: Path) -> None:
    write(tmp_path, "pyproject.toml", '[project]\ndependencies = ["Foo_Bar.baz"]\n')
    assert libraries(tmp_path, row("foo-bar-baz"))[0] == 0


@pytest.mark.parametrize("name", ["pom.xml", "build.gradle.kts", "App.csproj", "pubspec.yaml"])
def test_a_package_file_it_cannot_read_must_be_named(tmp_path: Path, name: str) -> None:
    write(tmp_path, name, "anything")
    code, out = libraries(tmp_path, row("Kotlin"))
    assert code == 1
    assert f"{name}: is a list of packages this check can't read" in out
    code, out = libraries(tmp_path, row("Kotlin"), row(f"{name} spring-boot"))
    assert code == 0
    assert "not used any more" not in out, "it can't know that here"


def test_a_broken_package_file_fails(tmp_path: Path) -> None:
    write(tmp_path, "package.json", "{")
    code, out = libraries(tmp_path)
    assert code == 1
    assert out.startswith("package.json: cannot be read")


def test_installed_hidden_kit_and_borrowed_files_are_not_the_project_s(tmp_path: Path) -> None:
    for name in (
        "node_modules/x/package.json",
        ".venv/a.py",
        ".agents/a.sh",
        "docs/example.go",
        "scripts/playbook_check.py",
        "samples/go.mod",
    ):
        write(tmp_path, name, '{"dependencies": {"x": "1"}}' if name.endswith("json") else "x")
    write(tmp_path, ".playbook/map.toml", 'borrowed = ["samples/"]\n')
    assert libraries(tmp_path) == (0, "EN-8: no languages or libraries yet\n")
    write(tmp_path, "scripts/import.py", "x = 1\n")
    assert "scripts/import.py: uses `Python`" in libraries(tmp_path)[1]


def test_with_git_ignored_files_do_not_count_and_new_ones_do(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)  # noqa: S603, S607
    write(tmp_path, ".gitignore", "made/\n")
    write(tmp_path, "made/a.py", "x = 1\n")
    assert libraries(tmp_path)[0] == 0
    write(tmp_path, "new.rb", "x = 1\n")  # Not even added yet.
    assert "new.rb: uses `Ruby`" in libraries(tmp_path)[1]
