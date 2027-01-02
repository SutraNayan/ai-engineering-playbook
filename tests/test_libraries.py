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
    bold = row("stripe", "**No good tool:** a person tries a test payment")
    assert "EN-8: no good tool for `stripe`" in libraries(tmp_path, bold)[1]


@pytest.mark.parametrize("answer", ["Nothing more", "pytest", "go vet", "None of its own: Vitest"])
def test_a_short_answer_is_an_answer(tmp_path: Path, answer: str) -> None:
    npm(tmp_path, dependencies={"stripe": "1.0.0"})
    assert libraries(tmp_path, row("stripe", answer))[0] == 0


@pytest.mark.parametrize(
    "empty",
    ["", "?", "??", "-", "—", "...", "<br>", "TODO", "tbd", "**TODO**", "TODO: decide", "none"]
    + [
        "Nothing",
        "later",
        "no",
        "to do",
        "n.a.",
        "&nbsp;",
        "not decided yet",
        "Not sure.",
        "No good tool",
        "`no good tool`.",
    ]
    + ["No good tool: todo", "**No good tool:** later"],
)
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
    assert "`moment` is in docs/libraries.md but not in the files. A service" in out
    ahead = row("moment", when="at the start")  # Its setup has not run yet.
    assert "not in the files" not in libraries(tmp_path, row("react"), ahead)[1]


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
    assert "not in the files" not in out, "it can't know that here"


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


def found(root: Path, files: dict[str, str]) -> set[str]:
    for name, text in files.items():
        write(root, name, text)
    used = checker.in_use(root)
    assert used.problems == []
    return set(used.found)


@pytest.mark.parametrize(
    ("files", "names"),
    [
        ({"requirements/base.txt": "Django==5\nstripe\n"}, {"Django", "stripe"}),
        ({"requirements.in": "celery\n"}, {"celery"}),
        ({"requirements.txt": "\ufeffstripe==1\nflask\n"}, {"stripe", "flask"}),
        ({"requirements.txt": "-r more.txt\na\n", "more.txt": "b\n"}, {"a", "b"}),
        ({"requirements.txt": "-e git+https://x.test/me/tool.git@v1#egg=kit\n"}, {"kit"}),
        ({"requirements.txt": "git+https://x.test/me/tool.git\n-e .\n"}, {"tool"}),
        (
            {"go.mod": "module x\nrequire (\n\ta.io/gin v1 // web (http)\n\tb.io/pay v1\n)\n"},
            {"a.io/gin", "b.io/pay"},
        ),
        ({"pyproject.toml": '[tool.uv]\ndev-dependencies = ["a"]\n'}, {"a"}),
        ({"pyproject.toml": '[tool.pdm.dev-dependencies]\nx = ["a"]\n'}, {"a"}),
        ({"pyproject.toml": '[tool.hatch.envs.t]\ndependencies = ["a"]\n'}, {"a"}),
        ({"pyproject.toml": '[tool.poetry.dependencies]\na = "1"\nb = {path = "b"}\n'}, {"a"}),
        (
            {
                "pyproject.toml": "[tool.setuptools.dynamic]\n"
                'dependencies = {file = ["needs.txt"]}\n',
                "needs.txt": "a\n",
            },
            {"a"},
        ),
        ({"gems.rb": "gem 'rails'\n"}, {"rails"}),
        ({"tool.py": '# /// script\n# dependencies = ["rich"]\n# ///\n'}, {"rich", "Python"}),
        ({"yarn.lock": "x"}, {"yarn.lock"}),
        ({"package.json": "{}", "yarn.lock": "x"}, set[str]()),
        (
            {
                "package.json": '\ufeff{"dependencies": {"ui": "*", "react": "1"}}',
                "packages/ui/package.json": '{"name": "ui"}',
            },
            {"react"},
        ),
    ],
)
def test_no_place_for_packages_is_missed(
    tmp_path: Path, files: dict[str, str], names: set[str]
) -> None:
    assert found(tmp_path, files) == names


@pytest.mark.parametrize(
    "name",
    ["libs.versions.toml", "x.gemspec", "conanfile.txt", "vcpkg.json", "x.cabal", "package.json5"]
    + ["setup.py", "mix.exs"],
)
def test_more_package_files_it_cannot_read_must_be_named(tmp_path: Path, name: str) -> None:
    assert found(tmp_path, {name: "x"}) == {name}


@pytest.mark.parametrize(
    ("name", "text", "language"),
    [
        ("Main.hs", "", "Haskell"),
        ("run.ps1", "", "PowerShell"),
        ("n.ipynb", "{}", "Jupyter"),
        ("schema.prisma", "", "Prisma"),
        ("page.mdx", "", "MDX"),
        ("tool", "#!/usr/bin/env python3\n", "Python"),
        ("tool", "#!/bin/bash\n", "Shell"),
        ("tool", "#!/usr/bin/env -S node --flag\n", "JavaScript"),
        ("Makefile", "", "Make"),
        ("docs/index.html", "", "HTML"),
        ("docs/app.js", "", "JavaScript"),
        ("play.brainfog", "", ".brainfog"),
        ("config.ru", "", "Ruby"),
        ("Fastfile", "", "Ruby"),
        ("justfile", "", "Just"),
        ("BUILD.bazel", "", "Bazel"),
    ],
)
def test_every_language_is_noticed(tmp_path: Path, name: str, text: str, language: str) -> None:
    assert found(tmp_path, {name: text}) == {language}


def test_a_language_it_does_not_know_stops_the_work_too(tmp_path: Path) -> None:
    write(tmp_path, "play.brainfog", "+")
    code, out = libraries(tmp_path)
    assert code == 1
    assert "play.brainfog: ends in `.brainfog`, which this check doesn't know" in out
    assert libraries(tmp_path, row(".brainfog"))[0] == 0


def test_documents_settings_and_pictures_are_not_languages(tmp_path: Path) -> None:
    names = (
        "README.md",
        "LICENSE",
        "a.json",
        "b.yaml",
        "c.png",
        "d.csv",
        "e.PDF",
        "man.1",
        "NOTES",
    )
    assert found(tmp_path, dict.fromkeys(names, "text")) == set[str]()


@pytest.mark.parametrize(
    ("code", "name"),
    [
        ('<script src="https://js.stripe.com/v3/"></script>', "js.stripe.com"),
        ("<script async src='//cdn.jsdelivr.net/npm/@scope/kit@1.2/x.js'></script>", "@scope/kit"),
        ('<script src="https://code.jquery.com/jquery-3.7.1.min.js"></script>', "jquery"),
        (
            '<link href="https://unpkg.com/leaflet@1.9/dist/leaflet.css" rel="stylesheet" />',
            "leaflet",
        ),
        (
            '<script src="https://cdnjs.cloudflare.com/ajax/libs/moment.js/2.1/m.js"></script>',
            "moment",
        ),
        ('<script type="module">import r from "https://esm.sh/react@19";</script>', "react"),
        ('<script>import("https://esm.sh/v135/vue");</script>', "vue"),
    ],
)
def test_a_library_from_a_web_address_is_noticed(tmp_path: Path, code: str, name: str) -> None:
    assert found(tmp_path, {"index.html": f"{code}\n"}) == {"HTML", name}


def test_a_page_in_another_alphabet_is_still_read(tmp_path: Path) -> None:
    page = '<p>caf\xe9</p><script src="https://js.stripe.com/v3/"></script>'
    (tmp_path / "index.html").write_bytes(page.encode("latin-1"))
    assert set(checker.in_use(tmp_path).found) == {"HTML", "js.stripe.com"}


def test_an_address_in_a_comment_is_not_a_library(tmp_path: Path) -> None:
    code = '// adapted from "https://example.com/a"\n/* from "https://x.test/b" */\nlet a = 1;\n'
    assert found(tmp_path, {"app.js": code}) == {"JavaScript"}


def test_what_common_tools_write_does_not_stop_anybody(tmp_path: Path) -> None:
    names = (
        "gradlew gradlew.bat app/proguard-rules.pro config/credentials.yml.enc Procfile.dev "
        "Package.resolved phpunit.xml.dist phpstan.neon lib/l10n/app_en.arb a.code-workspace"
    )
    files = {name: "#!/bin/sh\n" if name == "gradlew" else "x" for name in names.split()}
    assert found(tmp_path, files) == set[str]()


def test_requirements_that_lead_to_others_are_followed_to_the_end(tmp_path: Path) -> None:
    files = {"requirements.txt": "-r dev.txt\n", "dev.txt": "-r more.txt\na\n", "more.txt": "b\n"}
    assert found(tmp_path, files) == {"a", "b"}
    assert found(tmp_path / "x", {"docs/requirements/login.txt": "The user logs in"}) == set[str]()


def test_a_package_file_made_to_be_hard_does_not_crash_it(tmp_path: Path) -> None:
    write(tmp_path, "package.json", "[" * 200_000)
    assert "package.json: cannot be read" in libraries(tmp_path)[1]


def test_what_a_page_only_links_to_is_not_a_library(tmp_path: Path) -> None:
    page = (
        '<a href="https://example.com/a.js">x</a>\n<img src="https://x.test/a.png" />\n'
        '<!-- <script src="https://old.test/a.js"></script> -->\n'
        '<link rel="canonical" href="https://x.test/" />\n<script src="main.js"></script>\n'
    )
    assert found(tmp_path, {"index.html": page}) == {"HTML"}


def test_a_copied_library_is_noticed(tmp_path: Path) -> None:
    names = {"jquery.min.js", "JavaScript"}
    assert found(tmp_path, {"web/jquery.min.js": "x"}) == names


def test_github_actions_count(tmp_path: Path) -> None:
    assert found(tmp_path, {".github/workflows/a.yml": "on: push\n"}) == {"GitHub Actions"}


def test_a_broken_example_says_how_to_leave_it_out(tmp_path: Path) -> None:
    write(tmp_path, "tests/fixtures/package.json", "{")
    assert "leave it out with `borrowed` in .playbook/map.toml" in libraries(tmp_path)[1]
