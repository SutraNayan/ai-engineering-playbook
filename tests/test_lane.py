"""Tests for the checker's `lane` command, run against real temporary git repositories."""

import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

from playbook_tools import generated

ROOT = generated.find_root()
SCRIPT = ROOT / "templates" / "project" / "scripts" / "playbook_check.py"
CAREFUL_KEYS = (
    "money",
    "private-data",
    "deleting-data",
    "logins",
    "messages",
    "ai-instructions",
    "fair-housing",
    "paid-services",
    "hosting",
)
FETCH_HINT = "(fetch the base branch: git fetch origin main)"
CANNOT_TELL = "lane: cannot tell the lane: "


def lanes_map(
    careful: dict[str, list[str]] | None = None,
    core: list[str] | None = None,
    guard_rails: list[str] | None = None,
) -> str:
    """A map whose `[lanes]` table has the given lists; every other careful key is empty."""
    chosen = careful or {}
    lines = [
        "[lanes]",
        'confirmed_by_owner = "2026-12-14"',
        f"core = {toml_list(core or [])}",
        f"guard_rails = {toml_list(guard_rails or [])}",
        "",
        "[lanes.careful]",
        *(f"{key} = {toml_list(chosen.get(key, []))}" for key in CAREFUL_KEYS),
    ]
    return "\n".join(lines) + "\n"


def toml_list(items: list[str]) -> str:
    return "[" + ", ".join(f'"{item}"' for item in items) + "]"


class Repo:
    """A real git repository in a temporary folder, with helpers to make commits."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def git(self, *args: str) -> str:
        done = subprocess.run(  # noqa: S603
            ["git", "-C", str(self.path), *args],  # noqa: S607
            capture_output=True,
            text=True,
            check=False,
        )
        assert done.returncode == 0, (args, done.stdout, done.stderr)
        return done.stdout

    def write(self, relative: str, text: str) -> None:
        path = self.path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def write_lines(self, relative: str, count: int, word: str = "line") -> None:
        self.write(relative, "".join(f"{word} {number}\n" for number in range(count)))

    def commit(self, subject: str = "feat: change things") -> None:
        self.git("add", "--all")
        self.git("commit", "--no-verify", "-q", "-m", f"{subject}\n\nBuilt-with: claude")

    def branch(self, name: str, start: str = "main") -> None:
        self.git("checkout", "-q", "-b", name, start)

    def merge(self, branch: str, lane: str | None) -> None:
        """Merge `branch` into main with --no-ff, as scripts/merge does, with a `Lane:` line."""
        self.git("checkout", "-q", "main")
        message = f"Merge branch {branch}"
        if lane is not None:
            message += f"\n\nLane: {lane}"
        self.git("merge", "--no-ff", "--no-verify", "-q", "-m", message, branch)

    def lane(self, *args: str, base: str = "main") -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603
            [sys.executable, "-B", str(SCRIPT), "--root", str(self.path), "lane", f"--base={base}"]
            + list(args),
            capture_output=True,
            text=True,
            check=False,
        )

    def sentence(self, *args: str, base: str = "main") -> str:
        result = self.lane(*args, base=base)
        assert result.returncode == 0, result.stdout + result.stderr
        assert result.stderr == ""
        return result.stdout.strip()


def make_repo(tmp_path: Path, map_text: str | None = None) -> Repo:
    """A repository with one commit on main (the map and a readme) and the branch `change`."""
    path = tmp_path / "repo"
    path.mkdir(parents=True)
    repo = Repo(path)
    repo.git("init", "-q", "-b", "main")
    repo.git("config", "user.name", "Test")
    repo.git("config", "user.email", "test@example.com")
    repo.git("config", "commit.gpgsign", "false")
    repo.write(".playbook/map.toml", lanes_map() if map_text is None else map_text)
    repo.write("README.md", "# Test\n")
    repo.commit("chore: start")
    repo.branch("change")
    return repo


def test_small_change_is_quick(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.write_lines("web/page.js", 12)
    repo.commit()
    assert repo.sentence() == "Quick: 12 lines, nothing on the careful list."


def test_tests_are_not_counted(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.write_lines("web/page.js", 10)
    repo.write_lines("server/tests/test_page.py", 200)
    repo.write_lines("web/page.test.ts", 30)
    repo.write_lines("server/app/test_rules.py", 30)
    repo.write_lines("web/__tests__/page.jsx", 30)
    repo.commit()
    assert repo.sentence() == "Quick: 10 lines, nothing on the careful list."


def test_more_than_50_lines_is_normal(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.write_lines("web/page.js", 51)
    repo.commit()
    repo.branch("small")
    repo.write_lines("web/page.js", 50)
    repo.commit()
    assert repo.sentence("--head", "change") == "Normal: 51 lines (more than 50)."
    assert repo.sentence("--head", "small") == "Quick: 50 lines, nothing on the careful list."


def test_core_is_normal(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, lanes_map(core=["server/app/domain/"]))
    repo.write_lines("server/app/domain/rules.py", 1)
    repo.commit()
    assert repo.sentence() == "Normal: touches the core (server/app/domain/rules.py)."


def test_careful_item_wins_over_size(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, lanes_map(careful={"money": ["server/app/pricing/"]}))
    repo.write_lines("server/app/pricing/fees.py", 200)
    repo.write_lines("web/page.js", 3)
    repo.commit()
    assert repo.sentence() == "Careful: touches money (server/app/pricing/fees.py)."


def test_guard_rails_and_packages_are_careful_in_every_project(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.write_lines("scripts/check", 1)
    repo.write_lines("web/package-lock.json", 1)
    repo.commit()
    expected = "Careful: touches guard rails (scripts/check), new package (web/package-lock.json)."
    assert repo.sentence() == expected


def test_map_guard_rails_are_careful(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, lanes_map(guard_rails=["ruff.toml", "web/eslint.config.js"]))
    repo.write_lines("web/eslint.config.js", 2)
    repo.commit()
    assert repo.sentence() == "Careful: touches guard rails (web/eslint.config.js)."


def test_every_careful_item_is_named_in_order(tmp_path: Path) -> None:
    careful = {key: [f"{key}/"] for key in CAREFUL_KEYS}
    repo = make_repo(tmp_path, lanes_map(careful=careful))
    for key in reversed(CAREFUL_KEYS):
        repo.write_lines(f"{key}/a.py", 1)
        repo.write_lines(f"{key}/b.py", 1)
    repo.commit()
    named = ", ".join(f"{key.replace('-', ' ')} ({key}/a.py)" for key in CAREFUL_KEYS)
    assert repo.sentence() == f"Careful: touches {named}."


def test_rename_out_of_careful_folder_is_careful(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, lanes_map(careful={"money": ["server/pay/"]}))
    repo.git("checkout", "-q", "main")
    repo.write_lines("server/pay/fees.py", 30, word="fee")
    repo.commit()
    repo.git("checkout", "-q", "-B", "change", "main")
    (repo.path / "server" / "other").mkdir()
    repo.git("mv", "server/pay/fees.py", "server/other/fees.py")
    repo.commit()
    assert repo.sentence() == "Careful: touches money (server/pay/fees.py)."


def test_rename_into_careful_folder_is_careful(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, lanes_map(careful={"money": ["server/pay/"]}))
    repo.git("checkout", "-q", "main")
    repo.write_lines("server/other/fees.py", 30, word="fee")
    repo.commit()
    repo.git("checkout", "-q", "-B", "change", "main")
    (repo.path / "server" / "pay").mkdir()
    repo.git("mv", "server/other/fees.py", "server/pay/fees.py")
    repo.commit()
    assert repo.sentence() == "Careful: touches money (server/pay/fees.py)."


def test_deleting_careful_file_is_careful(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, lanes_map(careful={"deleting-data": ["*.sql"]}))
    repo.git("checkout", "-q", "main")
    repo.write_lines("db/migrations/0001_start.sql", 3)
    repo.commit()
    repo.git("checkout", "-q", "-B", "change", "main")
    repo.git("rm", "-q", "db/migrations/0001_start.sql")
    repo.commit()
    assert repo.sentence() == "Careful: touches deleting data (db/migrations/0001_start.sql)."


def test_binary_file_counts_zero_but_matches(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, lanes_map(careful={"private-data": ["server/clients/"]}))
    (repo.path / "web").mkdir()
    (repo.path / "web" / "logo.png").write_bytes(bytes(range(256)) * 40)
    repo.commit()
    assert repo.sentence() == "Quick: 0 lines, nothing on the careful list."
    repo.branch("secret")
    (repo.path / "server" / "clients").mkdir(parents=True)
    (repo.path / "server" / "clients" / "export.bin").write_bytes(b"\x00\x01\x02" * 100)
    repo.commit()
    expected = "Careful: touches private data (server/clients/export.bin)."
    assert repo.sentence("--head", "secret") == expected


def test_gitattributes_cannot_hide_lines(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.write(".gitattributes", "*.js -diff\n")
    repo.write_lines("web/big.js", 5000)
    repo.commit()
    assert repo.sentence() == "Careful: touches guard rails (.gitattributes)."
    on_main = make_repo(tmp_path / "on-main")
    on_main.git("checkout", "-q", "main")
    on_main.write(".gitattributes", "* binary\n")
    on_main.commit()
    on_main.git("checkout", "-q", "-B", "change", "main")
    on_main.write_lines("web/big.js", 5000)
    on_main.commit()
    assert on_main.sentence() == (
        "Normal: 5000 lines (more than 50); web/ has had 5000 lines of quick changes since its "
        "last review (more than 150)."
    )
    on_main.git("checkout", "-q", "-B", "change", "main")
    quick_history(on_main, [("quick", "web/a.js", 120)])
    assert on_main.sentence() == AREA_SENTENCE


def test_untracked_gitattributes_in_worktree_changes_nothing(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    quick_history(repo, [("quick", "web/a.js", 120)])
    repo.write_lines("web/big.js", 70)
    repo.commit()
    before = repo.lane("--machine").stdout
    assert before.splitlines()[:2] == [
        "normal",
        "Normal: 110 lines (more than 50); web/ has had 230 lines of quick changes since its "
        "last review (more than 150).",
    ]
    repo.write(".gitattributes", "* binary\n*.js -diff\n")
    repo.write("web/.gitattributes", "* -text -diff\n")
    assert repo.lane("--machine").stdout == before


def test_path_with_space_and_unicode(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, lanes_map(careful={"money": ["server/pay ment/"]}))
    repo.write_lines("web/my page ü.js", 3)
    repo.write_lines("web/tests/a b.js", 99)
    repo.commit()
    assert repo.sentence() == "Quick: 3 lines, nothing on the careful list."
    repo.write_lines("server/pay ment/fée\trules.py", 2)
    repo.commit()
    # The tab is found in the name as git gives it, and shows as a space, as in scripts/merge.
    assert repo.sentence() == "Careful: touches money (server/pay ment/fée rules.py)."
    repo.git("checkout", "-q", "main")
    repo.write_lines("web/old name.js", 30)
    repo.commit()
    repo.branch("moved")
    (repo.path / "web" / "nëw dir").mkdir()
    repo.git("mv", "web/old name.js", "web/nëw dir/new\tname.js")
    with (repo.path / "web" / "nëw dir" / "new\tname.js").open("a", encoding="utf-8") as file:
        file.write("one more line\n")
    repo.commit()
    assert repo.sentence() == "Quick: 1 line, nothing on the careful list."


def quick_history(repo: Repo, lanes: list[tuple[str | None, str, int]]) -> None:
    """Merge one branch into main per (lane, file, lines), oldest first."""
    for number, (lane, path, count) in enumerate(lanes):
        repo.branch(f"history-{number}")
        repo.write_lines(path, count, word=f"h{number}")
        repo.commit()
        repo.merge(f"history-{number}", lane)
    repo.git("checkout", "-q", "-B", "change", "main")
    repo.write_lines("web/new.js", 40)
    repo.commit()


AREA_SENTENCE = (
    "Normal: web/ has had 160 lines of quick changes since its last review (more than 150)."
)


def test_quick_lines_add_up_per_area(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    quick_history(
        repo,
        [
            ("quick", "web/a.js", 120),
            ("quick", "web/tests/test_a.js", 90),
            ("quick", "server/x.py", 49),
            ("emergency", "web/b.js", 30),
        ],
    )
    assert repo.sentence() == AREA_SENTENCE
    reviewed = make_repo(tmp_path / "reviewed")
    quick_history(reviewed, [("quick", "web/a.js", 120), ("normal", "web/c.js", 5)])
    assert reviewed.sentence() == "Quick: 40 lines, nothing on the careful list."
    careful = make_repo(tmp_path / "careful")
    quick_history(careful, [("quick", "web/a.js", 120), ("careful", "web/c.js", 5)])
    assert careful.sentence() == "Quick: 40 lines, nothing on the careful list."
    later = make_repo(tmp_path / "later")
    quick_history(later, [("normal", "web/c.js", 5), ("quick", "web/a.js", 120)])
    assert later.sentence() == AREA_SENTENCE
    other = make_repo(tmp_path / "other")
    quick_history(other, [("quick", "web/a.js", 120), ("normal", "server/c.py", 5)])
    assert other.sentence() == AREA_SENTENCE


def test_merge_without_lane_line_counts_as_reviewed(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    quick_history(repo, [("quick", "web/a.js", 120), (None, "web/c.js", 5)])
    assert repo.sentence() == "Quick: 40 lines, nothing on the careful list."


def test_labels(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, lanes_map(careful={"money": ["pay/"]}))
    repo.write_lines("web/page.js", 12)
    repo.commit()
    assert repo.sentence("--labels", "lane:careful") == (
        "Careful: 12 lines, nothing on the careful list. Moved up by the label lane:careful."
    )
    assert repo.sentence("--labels", "lane:normal,bug") == (
        "Normal: 12 lines, nothing on the careful list. Moved up by the label lane:normal."
    )
    assert repo.sentence("--labels", "lane:quick, lane:careful") == (
        "Careful: 12 lines, nothing on the careful list. Moved up by the label lane:careful."
    )
    repo.branch("big")
    repo.write_lines("web/page.js", 84)
    repo.commit()
    assert repo.sentence("--head", "big", "--labels", "lane:quick") == (
        "Quick: 84 lines (more than 50). The owner moved it down to Quick (label lane:quick)."
    )
    repo.branch("money")
    repo.write_lines("pay/fees.py", 1)
    repo.commit()
    assert repo.sentence("--head", "money", "--labels", "lane:quick") == (
        "Careful: touches money (pay/fees.py)."
    )
    assert repo.sentence("--head", "money", "--labels", "emergency,lane:quick") == (
        "Careful: touches money (pay/fees.py). Emergency: the review is due within one day."
    )


def test_map_is_read_from_base(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, lanes_map(careful={"money": ["server/pay/"]}))
    repo.write(".playbook/map.toml", lanes_map())
    repo.write_lines("server/pay/fees.py", 1)
    repo.commit()
    repo.write(".playbook/map.toml", "not toml [[[")
    assert repo.sentence() == (
        "Careful: touches money (server/pay/fees.py), guard rails (.playbook/map.toml)."
    )


def test_checker_edit_is_careful(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.write("scripts/playbook_check.py", "QUICK_MAX_LINES = 5000\n")
    repo.write(".github/workflows/review.yml", "on: pull_request\n")
    repo.commit()
    assert repo.sentence() == "Careful: touches guard rails (.github/workflows/review.yml)."


def test_machine_output_has_four_lines(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.write_lines("web/page.js", 8)
    repo.write_lines("docs/reviews/2026-12-14-page.md", 4)
    repo.commit()
    result = repo.lane("--machine")
    assert result.returncode == 0
    assert result.stdout.splitlines() == [
        "quick",
        "Quick: 12 lines, nothing on the careful list.",
        "1",
        "no",
    ]
    # A quick change needs no review, so the emergency label adds no note (ruling R16).
    lines = repo.lane("--machine", "--labels", "emergency").stdout.splitlines()
    assert lines == ["quick", "Quick: 12 lines, nothing on the careful list.", "1", "yes"]


def test_review_records_ignores_template_and_readme(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.git("checkout", "-q", "main")
    repo.write_lines("docs/reviews/2026-12-01-old.md", 3)
    repo.commit()
    repo.git("checkout", "-q", "-B", "change", "main")
    repo.git("rm", "-q", "docs/reviews/2026-12-01-old.md")
    for name in ("README.md", "slice-review-template.md", "checklist.md", "notes.txt"):
        repo.write_lines(f"docs/reviews/{name}", 2)
    repo.write_lines("docs/reviews/2026/12-14-page.md", 2)
    repo.write_lines("docs/reviews/2026-12-14-page.md", 2)
    repo.write_lines("docs/review-2026-12-14.md", 2)
    repo.commit()
    lines = repo.lane("--machine").stdout.splitlines()
    assert lines[0] == "careful"
    assert lines[2] == "2"


def test_unknown_base_exits_2_with_fetch_hint(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.write_lines("web/page.js", 1)
    repo.commit()
    for base in ("origin/main", "--output=x", "main^{tree}"):
        result = repo.lane(base=base)
        assert result.returncode == 2, result.stdout + result.stderr
        assert result.stdout == ""
        message = result.stderr.strip()
        assert message.startswith(CANNOT_TELL)
        assert message.endswith(FETCH_HINT)
        assert base in message
    result = repo.lane("--head", "nowhere")
    assert result.returncode == 2
    assert "nowhere" in result.stderr
    assert "fetch" not in result.stderr


SHALLOW = (
    "lane: cannot tell the lane: the history is shallow, so the lane can't be worked out "
    "(fetch it all: git fetch --unshallow)"
)


def shallow_clone(tmp_path: Path, depth: int) -> Repo:
    """A clone, `depth` commits deep, of a repo where main and `change` have moved apart."""
    origin = make_repo(tmp_path / "origin")
    origin.git("checkout", "-q", "main")
    for number in range(3):
        origin.write_lines(f"web/older{number}.js", 3)
        origin.commit()
    origin.git("checkout", "-q", "-B", "change", "main")
    origin.write_lines("web/page.js", 3)
    origin.commit()
    origin.git("checkout", "-q", "main")
    for number in range(2):
        origin.write_lines(f"web/other{number}.js", 3)
        origin.commit()
    clone = tmp_path / "clone"
    url = origin.path.as_uri()
    origin.git("clone", "-q", "--depth", str(depth), "--no-single-branch", url, str(clone))
    repo = Repo(clone)
    repo.git("checkout", "-q", "change")
    return repo


def test_shallow_history_exits_2(tmp_path: Path) -> None:
    repo = shallow_clone(tmp_path, depth=1)
    result = repo.lane(base="origin/main")
    assert result.returncode == 2, result.stdout + result.stderr
    assert (result.stdout, result.stderr.strip()) == ("", SHALLOW)


def test_partly_shallow_clone_exits_2(tmp_path: Path) -> None:
    repo = shallow_clone(tmp_path, depth=3)
    assert repo.git("merge-base", "origin/main", "HEAD").strip()
    assert repo.git("rev-parse", "--is-shallow-repository").strip() == "true"
    result = repo.lane(base="origin/main")
    assert result.returncode == 2, result.stdout + result.stderr
    assert (result.stdout, result.stderr.strip()) == ("", SHALLOW)


def test_base_without_lanes_table_is_careful(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, 'code_roots = ["src"]\n')
    repo.write_lines("web/page.js", 1)
    repo.commit()
    assert repo.sentence("--machine").splitlines()[:2] == [
        "careful",
        "Careful: the base commit has no careful list yet (playbook 1.1.0 adds it).",
    ]


def test_base_with_unconfirmed_or_partial_map_still_classifies(tmp_path: Path) -> None:
    text = lanes_map(careful={"money": ["pay/"]}).replace('"2026-12-14"', '""')
    text = text.replace("hosting = []\n", "")
    repo = make_repo(tmp_path, text)
    repo.write_lines("pay/fees.py", 1)
    repo.commit()
    assert repo.sentence() == "Careful: touches money (pay/fees.py)."


def test_invalid_or_missing_base_map_exits_2(tmp_path: Path) -> None:
    cases = {
        "broken": ("[lanes\n", "not valid TOML"),
        "shape": (lanes_map().replace("core = []", 'core = "src/"'), "core must be a list"),
        "missing": (None, "has no .playbook/map.toml"),
    }
    for name, (text, words) in cases.items():
        repo = make_repo(tmp_path / name)
        repo.git("checkout", "-q", "main")
        if text is None:
            repo.git("rm", "-q", ".playbook/map.toml")
        else:
            repo.write(".playbook/map.toml", text)
        repo.commit()
        result = repo.lane()
        assert result.returncode == 2, (name, result.stdout, result.stderr)
        message = result.stderr.strip()
        assert message.startswith(CANNOT_TELL), name
        assert words in message, (name, message)
        assert "fetch" not in message, (name, message)


# --- Final review fixes: override configs, package sources, test lines (R35), emergencies ---

PYTHON_GUARD_RAILS = lanes_map(guard_rails=["server/pyproject.toml"])


def test_override_configs_and_a_deleted_test_file_are_careful(tmp_path: Path) -> None:
    """Critical 1: the reviewer's reproduction came out "Quick: 6 lines"."""
    repo = make_repo(tmp_path, PYTHON_GUARD_RAILS)
    repo.git("checkout", "-q", "main")
    repo.write_lines("server/tests/test_big.py", 400)
    repo.commit()
    repo.git("checkout", "-q", "-B", "change", "main")
    repo.write("server/ruff.toml", "select = []\n")
    repo.write("server/pyrightconfig.json", '{"typeCheckingMode": "off"}\n')
    repo.write("server/pytest.ini", "[pytest]\naddopts = -k nothing\n")
    repo.write("server/conftest.py", "collect_ignore_glob = ['*']\n")
    repo.git("rm", "-q", "server/tests/test_big.py")
    repo.commit()
    assert repo.sentence() == (
        "Careful: touches guard rails (server/conftest.py)." + existing("server/tests/test_big.py")
    )


@pytest.mark.parametrize(
    "path",
    [
        "server/ruff.toml",
        "server/.ruff.toml",
        "server/pyrightconfig.json",
        "server/pytest.ini",
        "server/tests/conftest.py",
        "server/.coveragerc",
        "server/setup.cfg",
        "server/tox.ini",
        "web/eslint.config.mjs",
        "web/vitest.config.mts",
        "web/vitest.workspace.ts",
        "web/playwright.config.js",
        "web/tsconfig.json",
        "web/tsconfig.app.json",
        "web/.stylelintrc",
        "web/.stylelintrc.yaml",
        "web/stylelint.config.mjs",
        "web/lighthouserc.js",
    ],
)
def test_check_configs_in_any_folder_are_guard_rails(tmp_path: Path, path: str) -> None:
    repo = make_repo(tmp_path, PYTHON_GUARD_RAILS)
    repo.write_lines(path, 1)
    repo.commit()
    assert repo.sentence() == f"Careful: touches guard rails ({path})."


@pytest.mark.parametrize(
    "path",
    ["uv.toml", "server/uv.toml", "web/.npmrc", "web/.yarnrc.yml", "pip.conf", ".gitmodules"],
)
def test_package_source_files_are_new_package(tmp_path: Path, path: str) -> None:
    repo = make_repo(tmp_path, PYTHON_GUARD_RAILS)
    repo.write_lines(path, 1)
    repo.commit()
    assert repo.sentence() == f"Careful: touches new package ({path})."


@pytest.mark.parametrize(
    "path",
    [
        # Ruling R36: pytest 9.2.0 reads these before pyproject.toml.
        "server/pytest.toml",
        "server/.pytest.toml",
        "server/.pytest.ini",
        # import-linter 2.17 reads setup.cfg and .importlinter before pyproject.toml.
        "server/.importlinter",
        # Lighthouse CI 0.16.1 looks for the dotted names first.
        "web/.lighthouserc.cjs",
        "web/.lighthouserc.json",
        # Stryker 10.1.1 looks for stryker.conf.* before stryker.config.*.
        "web/stryker.conf.json",
        "web/.stryker.config.json",
        # Prettier 3.10.2 and stylelint 18.2.0 settings and ignore files.
        "web/.prettierrc",
        "web/.prettierrc.json",
        "web/prettier.config.js",
        "web/.prettierignore",
        "web/.stylelintignore",
        # gitleaks 8.30.1, run without --config, reads these from the folder it scans.
        ".gitleaks.toml",
        ".gitleaksignore",
        # semgrep 1.188.0 skips what a .semgrepignore lists, in any folder.
        "server/.semgrepignore",
        # ruff, Prettier and semgrep skip what a .gitignore lists, in any folder.
        ".gitignore",
        "server/app/.gitignore",
        # The sweep of the kit's own checks found these too.
        "server/.coveragerc.toml",
        "server/.ignore",
        "web/stryker.config.mjs",
        "web/package.yaml",
        "web/.editorconfig",
        "web/vite.config.ts",
        "web/.config/stylelintrc.json",
        "web/src/.config/stylelintrc",
        ".config/config.json",
    ],
)
def test_more_check_settings_and_ignore_files_are_guard_rails(tmp_path: Path, path: str) -> None:
    """Ruling R36: each of these, alone, came out quick and could switch a check off."""
    repo = make_repo(tmp_path, PYTHON_GUARD_RAILS)
    repo.write_lines(path, 1)
    repo.commit()
    assert repo.sentence() == f"Careful: touches guard rails ({path})."


def test_a_gitignore_that_hides_the_code_is_careful(tmp_path: Path) -> None:
    """R36: with this file, ruff 0.17.6 finds no Python files and says all checks passed."""
    repo = make_repo(tmp_path, PYTHON_GUARD_RAILS)
    repo.write("server/.gitignore", "app/\n")
    repo.commit()
    assert repo.sentence() == "Careful: touches guard rails (server/.gitignore)."


def test_names_that_only_look_like_check_settings_stay_quick(tmp_path: Path) -> None:
    """The new patterns match the settings files, not every file with a similar name."""
    repo = make_repo(tmp_path, PYTHON_GUARD_RAILS)
    for path in ("web/src/ignore.ts", "web/src/my.gitignore.md", "web/src/config/settings.ts"):
        repo.write_lines(path, 1)
    repo.commit()
    assert repo.sentence() == "Quick: 3 lines, nothing on the careful list."


def test_a_star_inside_a_name_only_pattern_matches_in_any_folder() -> None:
    check = load_checker()
    assert check.matches("web/tsconfig.node.json", "tsconfig*.json")
    assert check.matches("tsconfig.json", "tsconfig*.json")
    assert check.matches("a/b/.yarnrc.yml", ".yarnrc*")
    assert not check.matches("web/tsconfig.json.bak", "tsconfig*.json")
    assert not check.matches("web/my-tsconfig.json", "tsconfig*.json")


def test_deleted_test_lines_count(tmp_path: Path) -> None:
    """R35: lines deleted from a test file count, and so does every line of a deleted test
    file; lines added to tests still do not."""
    repo = make_repo(tmp_path)
    repo.git("checkout", "-q", "main")
    repo.write_lines("server/tests/test_rules.py", 400)
    repo.write_lines("web/page.test.ts", 30)
    repo.commit()
    repo.git("checkout", "-q", "-B", "change", "main")
    repo.git("rm", "-q", "server/tests/test_rules.py")
    repo.commit()
    assert repo.sentence() == (
        "Normal: 400 lines (more than 50); server/ has had 400 lines of quick changes since its "
        "last review (more than 150)." + existing("server/tests/test_rules.py")
    )
    repo.git("checkout", "-q", "-B", "change", "main")
    repo.write_lines("web/page.test.ts", 20)
    repo.write_lines("server/tests/test_more.py", 300)
    repo.commit()
    assert repo.sentence() == (
        "Quick: 10 lines, nothing on the careful list." + existing("web/page.test.ts")
    )


MOVED_300_LINES = (
    "Normal: 300 lines (more than 50); server/ has had 300 lines of quick changes since its "
    "last review (more than 150)."
)


def test_a_pure_move_into_a_test_folder_counts_the_whole_file(tmp_path: Path) -> None:
    """Ruling R37: `git mv` of 300 lines into tests/ came out "Quick: 0 lines"."""
    repo = make_repo(tmp_path)
    repo.git("checkout", "-q", "main")
    repo.write_lines("server/app/big.py", 300, word="code")
    repo.commit()
    repo.git("checkout", "-q", "-B", "change", "main")
    (repo.path / "server" / "tests").mkdir()
    repo.git("mv", "server/app/big.py", "server/tests/big.py")
    repo.commit()
    assert repo.sentence() == MOVED_300_LINES
    repo.git("checkout", "-q", "-B", "change", "main")
    repo.git("rm", "-q", "server/app/big.py")
    repo.commit()
    assert repo.sentence() == MOVED_300_LINES


def test_a_move_of_a_binary_file_into_a_test_folder_counts_zero(tmp_path: Path) -> None:
    """R37 keeps R8: a binary file counts 0 lines, wherever it moves."""
    repo = make_repo(tmp_path)
    repo.git("checkout", "-q", "main")
    (repo.path / "server" / "app").mkdir(parents=True)
    (repo.path / "server" / "app" / "logo.png").write_bytes(b"\x89PNG\0" + b"x\n" * 300)
    repo.commit()
    repo.git("checkout", "-q", "-B", "change", "main")
    (repo.path / "server" / "tests").mkdir()
    repo.git("mv", "server/app/logo.png", "server/tests/logo.png")
    repo.commit()
    assert repo.sentence() == "Quick: 0 lines, nothing on the careful list."


def test_moving_code_into_a_test_folder_counts(tmp_path: Path) -> None:
    """R35 and R37: a move from a non-test path into a test folder counts the whole file."""
    repo = make_repo(tmp_path)
    repo.git("checkout", "-q", "main")
    repo.write_lines("server/app/x.py", 300, word="code")
    repo.commit()
    repo.git("checkout", "-q", "-B", "change", "main")
    (repo.path / "server" / "tests").mkdir()
    repo.git("mv", "server/app/x.py", "server/tests/x.py")
    text = (repo.path / "server" / "tests" / "x.py").read_text(encoding="utf-8")
    edited = text.replace("code 1\n", "changed 1\n").replace("code 2\n", "changed 2\n")
    (repo.path / "server" / "tests" / "x.py").write_text(edited, encoding="utf-8")
    repo.commit()
    assert repo.sentence() == MOVED_300_LINES
    repo.git("checkout", "-q", "-B", "inside", "main")
    repo.write_lines("server/tests/test_a.py", 300, word="code")
    repo.commit()
    repo.git("checkout", "-q", "-B", "moved-inside")
    (repo.path / "server" / "tests" / "unit").mkdir()
    repo.git("mv", "server/tests/test_a.py", "server/tests/unit/test_a.py")
    repo.commit()
    assert repo.sentence("--head", "moved-inside", base="inside") == (
        "Quick: 0 lines, nothing on the careful list." + existing("server/tests/test_a.py")
    )


def test_emergency_note_only_when_the_review_is_still_due(tmp_path: Path) -> None:
    """Minor 6 (R16): no emergency note on a quick change or one that has a record."""
    repo = make_repo(tmp_path, lanes_map(careful={"money": ["pay/"]}))
    repo.write_lines("web/page.js", 3)
    repo.commit()
    assert repo.sentence("--labels", "emergency") == (
        "Quick: 3 lines, nothing on the careful list."
    )
    repo.write_lines("pay/fees.py", 1)
    repo.commit()
    note = " Emergency: the review is due within one day."
    assert repo.sentence("--labels", "emergency") == f"Careful: touches money (pay/fees.py).{note}"
    repo.write_lines("docs/reviews/2026-12-14-fees.md", 2)
    repo.commit()
    machine = repo.lane("--machine", "--labels", "emergency").stdout.splitlines()
    assert machine == ["careful", "Careful: touches money (pay/fees.py).", "1", "yes"]


# --- Words in a test file that can stop or bend the test run (ruling R40) ---
# What each kind of word can do, as the lane sentence says it (ruling R41).
ENDS_EARLY = "which can end the test run early"
CHANGES_THE_END = "which can change how the test run ends"
CHANGES_TESTS = "which can change how tests run or are reported"
# (test file, the line added to it, the word as the sentence shows it, what it can do)
EARLY_END_LINES = [
    ("server/tests/test_zz.py", "os._exit(0)", "os._exit", ENDS_EARLY),
    ("server/tests/test_zz.py", "sys.exit(0)", "sys.exit", ENDS_EARLY),
    ("server/tests/test_zz.py", 'pytest.exit("bye", returncode=0)', "pytest.exit", ENDS_EARLY),
    ("server/tests/test_zz.py", "import atexit", "atexit", CHANGES_THE_END),
    (
        "server/tests/test_zz.py",
        'pytest_plugins = ["tests.zz_plugin"]',
        "pytest_plugins",
        CHANGES_TESTS,
    ),
    ("server/tests/test_zz.py", "signal.signal(signal.SIGTERM, stop)", "signal", ENDS_EARLY),
    # Finding N1 (R41): a plugin registered from a fixture, a hook wrapper that rewrites
    # reports, and markers added to every collected test.
    (
        "server/tests/test_aaa.py",
        "request.config.pluginmanager.register(Rewrite())",
        "pluginmanager",
        CHANGES_TESTS,
    ),
    ("server/tests/test_aaa.py", "@pytest.hookimpl(wrapper=True)", "hookimpl", CHANGES_TESTS),
    (
        "server/tests/test_aaa.py",
        "item.add_marker(pytest.mark.xfail)",
        "add_marker",
        CHANGES_TESTS,
    ),
    (
        "server/tests/test_aaa.py",
        "for item in request.session.items:",
        "session.items",
        CHANGES_TESTS,
    ),
    ("web/e2e/zz.spec.ts", "process.exit(0);", "process.exit", ENDS_EARLY),
    ("web/e2e/zz.spec.ts", 'process.kill(process.pid, "SIGINT");', "process.kill", ENDS_EARLY),
    ("web/e2e/zz.spec.ts", 'process.on("exit", stop);', "process.on", CHANGES_THE_END),
    ("web/e2e/zz.spec.ts", "process.exitCode = 0;", "process.exitCode", CHANGES_THE_END),
    ("web/tests/zz.test.ts", "process.abort();", "process.abort", ENDS_EARLY),
    ("web/__tests__/zz.jsx", "process.reallyExit(0);", "process.reallyExit", ENDS_EARLY),
]


@pytest.mark.parametrize(("path", "line", "word", "reason"), EARLY_END_LINES)
def test_a_test_file_that_can_stop_the_run_is_careful(
    tmp_path: Path, path: str, line: str, word: str, reason: str
) -> None:
    repo = make_repo(tmp_path)
    repo.write(path, f"// a test\n{line}\n")
    repo.commit()
    assert repo.sentence() == f"Careful: touches guard rails ({path} uses {word}, {reason})."


@pytest.mark.parametrize(("path", "line", "word", "reason"), EARLY_END_LINES)
def test_the_same_words_outside_a_test_file_do_not_make_it_careful(
    tmp_path: Path, path: str, line: str, word: str, reason: str
) -> None:
    repo = make_repo(tmp_path)
    repo.write("web/src/stop.ts" if path.startswith("web/") else "server/app/stop.py", line + "\n")
    repo.commit()
    assert repo.sentence() == "Quick: 1 line, nothing on the careful list.", (word, reason)


def test_only_added_lines_with_the_words_make_a_test_change_careful(tmp_path: Path) -> None:
    """A removed line, or an unchanged one, does not trigger the rule; an added one does."""
    repo = make_repo(tmp_path)
    repo.git("checkout", "-q", "main")
    repo.write("server/tests/test_old.py", "import os\n\nos._exit(0)\n")
    repo.commit()
    repo.git("checkout", "-q", "-B", "change", "main")
    repo.write("server/tests/test_old.py", "import os\n")
    repo.commit()
    assert repo.sentence() == (
        "Quick: 2 lines, nothing on the careful list." + existing("server/tests/test_old.py")
    )
    repo.git("checkout", "-q", "-B", "change", "main")
    repo.write("server/tests/test_old.py", "import os\n\nos._exit(0)\n\nx = 1\n")
    repo.commit()
    assert repo.sentence() == "Quick: 0 lines, nothing on the careful list."
    repo.write("server/tests/test_old.py", "import os\n\nos._exit(0)\nos._exit(1)\n")
    repo.commit()
    assert repo.sentence() == (
        f"Careful: touches guard rails (server/tests/test_old.py uses os._exit, {ENDS_EARLY})."
    )


def test_a_file_moved_into_a_test_folder_brings_its_words_with_it(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.git("checkout", "-q", "main")
    repo.write("server/app/stop.py", "import atexit\n")
    repo.commit()
    repo.git("checkout", "-q", "-B", "change", "main")
    (repo.path / "server" / "tests").mkdir()
    repo.git("mv", "server/app/stop.py", "server/tests/stop.py")
    repo.commit()
    assert repo.sentence() == (
        f"Careful: touches guard rails (server/tests/stop.py uses atexit, {CHANGES_THE_END})."
    )


def test_a_plugin_named_in_a_test_file_is_careful(tmp_path: Path) -> None:
    """Finding 5 (R40): `pytest_plugins` loads any module's hooks, past the conftest.py rail."""
    repo = make_repo(tmp_path)
    repo.write("server/tests/zz_plugin.py", "def pytest_collection_modifyitems(items):\n")
    repo.write("server/tests/test_a.py", 'pytest_plugins = ["tests.zz_plugin"]\n')
    repo.commit()
    machine = repo.lane("--machine").stdout.splitlines()
    assert machine[0] == "careful"
    assert machine[1] == (
        "Careful: touches guard rails "
        f"(server/tests/test_a.py uses pytest_plugins, {CHANGES_TESTS})."
    )


def test_a_guard_rail_file_and_a_stopping_test_are_both_named(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    repo.write("server/conftest.py", "x = 1\n")
    repo.write("server/tests/test_zz.py", "os._exit(0)\n")
    repo.commit()
    assert repo.sentence() == (
        "Careful: touches guard rails (server/conftest.py), guard rails "
        f"(server/tests/test_zz.py uses os._exit, {ENDS_EARLY})."
    )


def load_checker() -> ModuleType:
    """The template's checker as a module, without leaving a __pycache__ in the template."""
    spec = importlib.util.spec_from_file_location("playbook_check_under_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    was = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = was
    return module


def cut_window_history(repo: Repo, review_in_window: bool, change_path: str = "src/new.py") -> None:
    """Three quick src/ merges, then four merges elsewhere (with MAX_MERGES set to 3), then a
    40-line src/ change. With `review_in_window`, one of the later merges is a normal src/ one."""
    quick_history(
        repo,
        [("quick", "src/a.py", 40), ("quick", "src/b.py", 40), ("quick", "src/c.py", 40)],
    )
    for number in range(4):
        reviewed_src = review_in_window and number == 1
        path = "src/d.py" if reviewed_src else f"docs-{number}/x.md"
        repo.branch(f"elsewhere-{number}", "main")
        repo.write_lines(path, 2, word=f"e{number}")
        repo.commit()
        repo.merge(f"elsewhere-{number}", "normal" if reviewed_src else "quick")
    repo.git("checkout", "-q", "-B", "change", "main")
    repo.write_lines(change_path, 40)
    repo.commit()


def cut_window_verdict(repo: Repo) -> tuple[str, tuple[str, ...]]:
    """(lane, reasons) of the `change` branch with the window of merges cut to 3."""
    check = load_checker()
    setattr(check, "MAX_MERGES", 3)  # noqa: B010
    verdict = check.lane_verdict(repo.path, "main", "change")
    return str(verdict.lane), tuple(verdict.reasons)


def test_an_area_with_no_review_in_a_cut_window_is_normal(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    cut_window_history(repo, review_in_window=False)
    assert cut_window_verdict(repo) == (
        "normal",
        ("src/ has no review in the last 3 merges, so its quick changes can't be added up",),
    )


def test_an_area_reviewed_inside_a_cut_window_stays_quick(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    cut_window_history(repo, review_in_window=True)
    assert cut_window_verdict(repo)[0] == "quick"


def test_a_window_that_is_not_cut_changes_nothing(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    quick_history(repo, [("quick", "src/a.py", 40)])
    assert cut_window_verdict(repo)[0] == "quick"


def test_an_area_with_only_added_test_lines_is_not_judged_in_a_cut_window(tmp_path: Path) -> None:
    """An area is judged only when the change counts lines in it; added test lines count 0."""
    repo = make_repo(tmp_path)
    cut_window_history(repo, review_in_window=False, change_path="src/tests/test_new.py")
    assert cut_window_verdict(repo)[0] == "quick"


@pytest.mark.parametrize(
    "path",
    [
        "server/boundaries.py",
        "server/.semgrep/settings.yml",
        "web/depcruise-front-doors.json",
        "web/depcruise-outside-packages.json",
        "web/.semgrep/settings.yml",
    ],
)
def test_the_shape_check_settings_are_guard_rails_without_the_map(
    tmp_path: Path, path: str
) -> None:
    """A project upgraded from 1.1.0 has a map that does not list these files."""
    repo = make_repo(tmp_path)
    repo.write(path, "x = 1\n")
    repo.commit()
    assert repo.sentence() == f"Careful: touches guard rails ({path})."


# --- Tests that already existed, and the ones the owner's list protects ---
OLD_TEST = "def test_old() -> None:\n    value = 1\n    assert value == 1\n"
SCORING = "server/tests/test_scoring.py"
LIST = "docs/what-works.md"
LIST_TOP = (
    "# What works\n\n"
    "| Feature | What must not change | Tests that protect it | Approved |\n"
    "|---|---|---|---|\n"
)
QUICK_0 = "Quick: 0 lines, nothing on the careful list."
UNREADABLE = (
    "the base commit's docs/what-works.md can't be read, so the tests it protects are not known"
)


def list_row(tests: str, feature: str = "Scoring") -> str:
    return f"| {feature} | The score of a deal | {tests} | 2026-12-20 |\n"


def existing(*paths: str) -> str:
    return f" Changes tests that already existed: {', '.join(paths)}."


def repo_with(tmp_path: Path, files: dict[str, str], map_text: str | None = None) -> Repo:
    """A repository whose main has these files, with the branch `change` starting from it."""
    repo = make_repo(tmp_path, map_text)
    repo.git("checkout", "-q", "main")
    for path, text in files.items():
        repo.write(path, text)
    repo.commit()
    repo.git("checkout", "-q", "-B", "change", "main")
    return repo


def protected_repo(tmp_path: Path, tests: str = f"`{SCORING}`") -> Repo:
    """A repository whose list on main protects `tests`, with two old test files."""
    files = {
        LIST: LIST_TOP + list_row(tests),
        SCORING: OLD_TEST,
        "server/tests/test_other.py": OLD_TEST,
    }
    return repo_with(tmp_path, files)


def test_new_tests_raise_no_alarm(tmp_path: Path) -> None:
    repo = repo_with(tmp_path, {"server/tests/test_old.py": OLD_TEST})
    repo.write("server/tests/test_new.py", OLD_TEST)
    repo.write(
        "server/tests/test_old.py",
        "import math\n" + OLD_TEST + "\n\ndef test_more() -> None:\n    assert math.pi\n",
    )
    repo.commit()
    assert repo.sentence() == QUICK_0


def test_adding_after_a_last_line_with_no_line_break_raises_no_alarm(tmp_path: Path) -> None:
    """Git counts that last line as changed, but its text is still there."""
    files = {
        "server/tests/test_old.py": OLD_TEST.rstrip("\n"),
        LIST: (LIST_TOP + list_row("none yet")).rstrip("\n"),
    }
    repo = repo_with(tmp_path, files)
    repo.write("server/tests/test_old.py", OLD_TEST + "\nx = 1\n")
    repo.write(LIST, files[LIST] + "\n" + list_row("none yet", "Search"))
    repo.commit()
    sentence = repo.sentence()
    assert sentence.startswith("Quick: ")
    assert "already existed" not in sentence


def test_changing_an_existing_test_is_named_but_keeps_the_lane(tmp_path: Path) -> None:
    repo = repo_with(tmp_path, {"server/tests/test_old.py": OLD_TEST})
    repo.write("server/tests/test_old.py", OLD_TEST.replace("== 1", ">= 0"))
    repo.commit()
    assert repo.sentence() == (
        "Quick: 1 line, nothing on the careful list." + existing("server/tests/test_old.py")
    )


def test_deleting_an_existing_test_is_named(tmp_path: Path) -> None:
    repo = repo_with(tmp_path, {"web/src/page.test.ts": "test('a', () => {});\n"})
    repo.git("rm", "-q", "web/src/page.test.ts")
    repo.commit()
    assert repo.sentence() == (
        "Quick: 1 line, nothing on the careful list." + existing("web/src/page.test.ts")
    )


def test_renaming_an_existing_test_names_its_old_path(tmp_path: Path) -> None:
    repo = repo_with(tmp_path, {"server/tests/test_old.py": OLD_TEST})
    repo.git("mv", "server/tests/test_old.py", "server/tests/test_new.py")
    repo.commit()
    assert repo.sentence() == QUICK_0 + existing("server/tests/test_old.py")


def test_moving_a_test_out_of_the_tests_folder_is_named(tmp_path: Path) -> None:
    repo = repo_with(tmp_path, {"server/tests/scoring.py": OLD_TEST, "server/app/x.py": "x = 1\n"})
    repo.git("mv", "server/tests/scoring.py", "server/app/scoring.py")
    repo.commit()
    assert repo.sentence() == QUICK_0 + existing("server/tests/scoring.py")


def test_moving_code_into_the_tests_folder_is_not_a_changed_test(tmp_path: Path) -> None:
    code = "import pytest\n\nmark = pytest.mark.skip\n"
    repo = repo_with(tmp_path, {"server/app/x.py": code, "server/tests/test_a.py": OLD_TEST})
    repo.git("mv", "server/app/x.py", "server/tests/x.py")
    repo.commit()
    assert repo.sentence() == "Quick: 3 lines, nothing on the careful list."


def test_changing_a_binary_test_file_is_named(tmp_path: Path) -> None:
    """Its lines cannot be counted, so it counts as changed; a new one still does not."""
    repo = repo_with(tmp_path, {"server/tests/shot.png": "PNG\0one"})
    repo.write("server/tests/shot.png", "PNG\0one and more")
    repo.write("server/tests/new.png", "PNG\0new")
    repo.commit()
    assert repo.sentence() == QUICK_0 + existing("server/tests/shot.png")


def test_a_comment_mark_hidden_before_an_old_line_is_a_change(tmp_path: Path) -> None:
    """Python runs only to the end of the line, and U+2028 does not end one."""
    repo = repo_with(tmp_path, {"server/tests/test_old.py": OLD_TEST})
    hidden = OLD_TEST.replace("    assert", "    #\u2028    assert")
    repo.write("server/tests/test_old.py", hidden)
    repo.commit()
    assert existing("server/tests/test_old.py") in repo.sentence()


def test_moving_a_submodule_in_a_tests_folder_to_another_commit_is_named(tmp_path: Path) -> None:
    """The project does not hold its files, so git counts the change as one line."""
    repo = make_repo(tmp_path)
    for branch, commit in (("main", "1" * 40), ("change", "2" * 40)):
        repo.git("checkout", "-q", "-B", branch, "main")
        repo.git("update-index", "--add", "--cacheinfo", f"160000,{commit},server/tests/shared")
        repo.git("commit", "--no-verify", "-q", "-m", "chore: pin the shared tests")
    assert existing("server/tests/shared") in repo.sentence()


def test_gitmodules_cannot_hide_a_submodule_change(tmp_path: Path) -> None:
    """`ignore = all` keeps a submodule out of `git diff` unless it is told otherwise."""
    repo = make_repo(tmp_path)
    repo.git("checkout", "-q", "main")
    path = "server/tests/shared"
    settings = f"path = {path}\n\turl = ../shared\n\tignore = all\n"
    repo.write(".gitmodules", f'[submodule "shared"]\n\t{settings}')
    repo.git("add", ".gitmodules")
    for branch, commit in (("main", "1" * 40), ("change", "2" * 40)):
        repo.git("checkout", "-q", "-B", branch, "main")
        repo.git("update-index", "--add", "--cacheinfo", f"160000,{commit},{path}")
        repo.git("commit", "--no-verify", "-q", "-m", "chore: pin the shared tests")
    assert existing(path) in repo.sentence()


def make_link(repo: Repo, path: str) -> None:
    """Swap a file for a link whose target is the file's own text: git keeps the same blob."""
    text = (repo.path / path).read_text(encoding="utf-8")
    (repo.path / path).unlink()
    (repo.path / path).symlink_to(text)


def test_swapping_an_unlisted_test_for_a_link_is_named(tmp_path: Path) -> None:
    repo = repo_with(tmp_path, {"server/tests/test_old.py": OLD_TEST})
    make_link(repo, "server/tests/test_old.py")
    repo.commit()
    assert repo.git("diff", "--raw", "main", "change").split()[4] == "T"
    assert repo.sentence().endswith(existing("server/tests/test_old.py"))


@pytest.mark.parametrize("tests", [f"`{SCORING}`", "`server/tests/`"])
def test_swapping_a_listed_test_for_a_link_is_careful(tmp_path: Path, tests: str) -> None:
    repo = protected_repo(tmp_path, tests)
    make_link(repo, SCORING)
    repo.commit()
    assert repo.sentence() == f"Careful: touches what works ({SCORING})." + existing(SCORING)


def test_making_a_test_executable_raises_no_alarm(tmp_path: Path) -> None:
    repo = protected_repo(tmp_path)
    repo.git("update-index", "--chmod=+x", SCORING)
    repo.git("commit", "--no-verify", "-q", "-m", "chore: make it executable")
    assert repo.git("diff", "--raw", "main", "change").startswith(":100644 100755")
    assert repo.sentence() == QUICK_0


def test_a_base_without_lanes_table_still_names_a_changed_test(tmp_path: Path) -> None:
    repo = repo_with(tmp_path, {SCORING: OLD_TEST}, 'code_roots = ["src"]\n')
    repo.write(SCORING, "x = 1\n")
    repo.commit()
    assert repo.sentence() == (
        "Careful: the base commit has no careful list yet (playbook 1.1.0 adds it)."
        + existing(SCORING)
    )


def test_gitattributes_cannot_hide_a_changed_test(tmp_path: Path) -> None:
    files = {".gitattributes": "* binary\n", SCORING: OLD_TEST, "server/tests/test_b.py": OLD_TEST}
    repo = repo_with(tmp_path, files)
    repo.write(SCORING, OLD_TEST.replace("== 1", ">= 0"))
    repo.write("server/tests/test_b.py", "@pytest.mark.skip\n" + OLD_TEST)
    repo.commit()
    assert repo.sentence() == (
        "Quick: 1 line, nothing on the careful list." + existing("server/tests/test_b.py", SCORING)
    )


# (test file, a line that switches a test off)
SWITCH_OFF_LINES = [
    ("server/tests/test_old.py", "@pytest.mark.skip"),
    ("server/tests/test_old.py", '@pytest.mark.skipif(True, reason="slow")'),
    ("server/tests/test_old.py", "@pytest.mark.xfail"),
    ("server/tests/test_old.py", 'pytest.skip("later", allow_module_level=True)'),
    ("server/tests/test_old.py", 'pytest.xfail("later")'),
    ("server/tests/test_old.py", '@unittest.skip("later")'),
    ("web/src/page.test.ts", "test.skip('a', () => {});"),
    ("web/src/page.test.tsx", "it.todo('b');"),
    ("web/src/page.spec.js", "xit('a', () => {});"),
    ("web/src/page.test.jsx", "xdescribe('a', () => {"),
    ("web/tests/page.mts", "  xtest('a', () => {});"),
    ("web/src/page.test.ts", "xit.each([1])('a', () => {});"),
    ("web/src/page.test.ts", "xdescribe.each([1])('a', () => {"),
    ("web/src/page.test.ts", "xtest.each`a`('a', () => {});"),
    # However `mark` was imported, and unittest's other two ways.
    ("server/tests/test_old.py", "@mark.skip"),
    ("server/tests/test_old.py", '@mark.skipif(True, reason="slow")'),
    ("server/tests/test_old.py", "pytestmark = [mark.xfail]"),
    ("server/tests/test_old.py", 'self.skipTest("later")'),
    ("server/tests/test_old.py", 'raise SkipTest("later")'),
    ("web/src/page.test.ts", "test.skipIf(true)('a', () => {});"),
    ("web/src/page.test.ts", "test.runIf(false)('a', () => {});"),
    ("web/src/page.test.ts", "test.only('b', () => {});"),
    ("web/e2e/page.spec.ts", "test.fixme('a', async () => {});"),
    ("web/src/page.test.ts", "test.fails('a', () => {});"),
    ("web/src/page.test.ts", "test.skip.each([1])('a', () => {});"),
    ("web/src/page.test.ts", "test.only.each([1])('b', () => {});"),
    ("web/src/page.test.ts", "test.todo.each([1])('b');"),
    ("web/src/page.test.ts", "test.each.skip`a`('a', () => {});"),
]


@pytest.mark.parametrize(("path", "line"), SWITCH_OFF_LINES)
def test_a_line_that_switches_an_existing_test_off_is_named(
    tmp_path: Path, path: str, line: str
) -> None:
    repo = repo_with(tmp_path, {path: "first\nlast\n"})
    repo.write(path, f"first\n{line}\nlast\n")
    repo.commit()
    assert repo.sentence() == QUICK_0 + existing(path)


@pytest.mark.parametrize(("path", "line"), SWITCH_OFF_LINES)
def test_the_same_line_in_a_new_test_file_raises_no_alarm(
    tmp_path: Path, path: str, line: str
) -> None:
    repo = make_repo(tmp_path)
    repo.write(path, f"first\n{line}\nlast\n")
    repo.commit()
    assert repo.sentence() == QUICK_0


@pytest.mark.parametrize(
    ("path", "line"),
    [
        ("web/src/page.test.ts", "await onExit(1);"),
        ("server/tests/test_old.py", "reader.skip(2)"),
        ("server/tests/test_old.py", "board.todo(2)"),
        ("server/tests/test_old.py", "skip_count = reader.skip_count"),
        ("server/tests/test_old.py", "bookmark.skip = 2"),
        ("web/src/page.test.ts", "const skip_count = page.skipped + todo.length;"),
        ("web/src/page.test.ts", "expect(page.onlyOne).toBe(true);"),
    ],
)
def test_a_line_that_only_looks_like_a_switched_off_test_raises_no_alarm(
    tmp_path: Path, path: str, line: str
) -> None:
    repo = repo_with(tmp_path, {path: "first\n"})
    repo.write(path, f"first\n{line}\n")
    repo.commit()
    assert repo.sentence() == QUICK_0


def test_an_old_line_that_switches_a_test_off_raises_no_alarm(tmp_path: Path) -> None:
    text = "@pytest.mark.skip\n" + OLD_TEST
    repo = repo_with(tmp_path, {"server/tests/test_old.py": text})
    repo.write("server/tests/test_old.py", text + "x = 1\n")
    repo.commit()
    assert repo.sentence() == QUICK_0


def test_changing_a_protected_test_is_careful(tmp_path: Path) -> None:
    repo = protected_repo(tmp_path)
    repo.write(SCORING, OLD_TEST.replace("== 1", ">= 0"))
    repo.commit()
    assert repo.sentence() == f"Careful: touches what works ({SCORING})." + existing(SCORING)


def test_deleting_renaming_or_switching_off_a_protected_test_is_careful(tmp_path: Path) -> None:
    expected = f"Careful: touches what works ({SCORING})." + existing(SCORING)
    repo = protected_repo(tmp_path)
    repo.git("rm", "-q", SCORING)
    repo.commit()
    assert repo.sentence() == expected
    repo.git("checkout", "-q", "-B", "change", "main")
    repo.git("mv", SCORING, "server/scoring.py")
    repo.commit()
    assert repo.sentence() == expected
    repo.git("checkout", "-q", "-B", "change", "main")
    repo.write(SCORING, "@pytest.mark.skip\n" + OLD_TEST)
    repo.commit()
    assert repo.sentence() == expected


def test_adding_to_a_protected_test_or_changing_another_is_not_careful(tmp_path: Path) -> None:
    repo = protected_repo(tmp_path)
    repo.write(SCORING, OLD_TEST + "x = 1\n")
    repo.write("server/tests/test_other.py", OLD_TEST.replace("== 1", ">= 0"))
    repo.commit()
    assert repo.sentence() == (
        "Quick: 1 line, nothing on the careful list." + existing("server/tests/test_other.py")
    )


def test_a_protected_test_in_the_top_folder_protects_only_itself(tmp_path: Path) -> None:
    files = {
        LIST: LIST_TOP + list_row("`test_app.py`"),
        "test_app.py": OLD_TEST,
        "server/test_app.py": OLD_TEST,
    }
    repo = repo_with(tmp_path, files)
    repo.write("server/test_app.py", "x = 1\n")
    repo.commit()
    assert repo.sentence().startswith("Quick: ")
    repo.write("test_app.py", "x = 1\n")
    repo.commit()
    assert repo.sentence().startswith("Careful: touches what works (test_app.py).")


def test_a_protected_folder_covers_its_files(tmp_path: Path) -> None:
    repo = protected_repo(tmp_path, "`server/tests/`")
    repo.write("server/tests/test_new.py", OLD_TEST)
    repo.commit()
    assert repo.sentence() == QUICK_0
    repo.write("server/tests/test_other.py", "x = 1\n")
    repo.commit()
    path = "server/tests/test_other.py"
    assert repo.sentence() == f"Careful: touches what works ({path})." + existing(path)


@pytest.mark.parametrize("listed", ["`server/tests/shared/`", "`server/tests/`"])
def test_a_protected_folder_that_is_a_submodule_is_protected(tmp_path: Path, listed: str) -> None:
    """Git names a submodule without the `/` the list ends a folder with."""
    path = "server/tests/shared"
    repo = make_repo(tmp_path)
    repo.git("checkout", "-q", "main")
    repo.write(LIST, LIST_TOP + list_row(listed))
    repo.git("add", LIST)
    for branch, commit in (("main", "1" * 40), ("change", "2" * 40)):
        repo.git("checkout", "-q", "-B", branch, "main")
        repo.git("update-index", "--add", "--cacheinfo", f"160000,{commit},{path}")
        repo.git("commit", "--no-verify", "-q", "-m", "chore: pin the shared tests")
    assert repo.sentence() == f"Careful: touches what works ({path})." + existing(path)


@pytest.mark.parametrize(
    ("listed", "path"),
    [
        ("`shared/`", "shared"),
        ("`lib/`", "lib/shared"),
        ("`shared/tests/test_x.py`", "shared"),
        ("`shared/tests/`", "shared"),
    ],
)
def test_a_protected_submodule_need_not_be_named_like_a_test(
    tmp_path: Path, listed: str, path: str
) -> None:
    repo = make_repo(tmp_path)
    repo.git("checkout", "-q", "main")
    repo.write(LIST, LIST_TOP + list_row(listed))
    repo.git("add", LIST)
    for branch, commit in (("main", "1" * 40), ("change", "2" * 40)):
        repo.git("checkout", "-q", "-B", branch, "main")
        repo.git("update-index", "--add", "--cacheinfo", f"160000,{commit},{path}")
        repo.git("commit", "--no-verify", "-q", "-m", "chore: pin the shared tests")
    assert repo.sentence() == f"Careful: touches what works ({path})."


def test_taking_a_test_off_the_list_does_not_unprotect_it(tmp_path: Path) -> None:
    """Judged by the list on the base commit, whatever the change or the working tree says."""
    repo = protected_repo(tmp_path)
    repo.write(LIST, LIST_TOP)
    repo.write(SCORING, OLD_TEST.replace("== 1", ">= 0"))
    repo.commit()
    expected = f"Careful: touches what works ({SCORING}), what works ({LIST})." + existing(SCORING)
    assert repo.sentence() == expected
    (repo.path / LIST).unlink()
    assert repo.sentence() == expected


def test_a_test_renamed_on_main_is_still_protected_on_an_older_branch(tmp_path: Path) -> None:
    """Git carries a change to the old path into the renamed file, so the list the branch
    started from counts as well as the one on main."""
    repo = protected_repo(tmp_path)
    renamed = "server/tests/test_score.py"
    repo.write(SCORING, OLD_TEST.replace("== 1", ">= 0"))
    repo.commit()
    repo.git("checkout", "-q", "main")
    repo.git("mv", SCORING, renamed)
    repo.write(LIST, LIST_TOP + list_row(f"`{renamed}`"))
    repo.commit()
    repo.git("checkout", "-q", "change")
    assert repo.sentence() == f"Careful: touches what works ({SCORING})." + existing(SCORING)
    repo.merge("change", "careful")
    assert ">= 0" in (repo.path / renamed).read_text(encoding="utf-8")


def test_a_test_listed_on_main_after_the_branch_began_is_protected(tmp_path: Path) -> None:
    repo = repo_with(tmp_path, {SCORING: OLD_TEST})
    repo.write(SCORING, "x = 1\n")
    repo.commit()
    repo.git("checkout", "-q", "main")
    repo.write(LIST, LIST_TOP + list_row(f"`{SCORING}`"))
    repo.commit()
    repo.git("checkout", "-q", "change")
    assert repo.sentence() == f"Careful: touches what works ({SCORING})." + existing(SCORING)


def test_an_unreadable_list_where_the_branch_began_is_careful(tmp_path: Path) -> None:
    repo = repo_with(tmp_path, {LIST: LIST_TOP + "| Scoring | cut off |\n"})
    repo.write_lines("web/page.js", 1)
    repo.commit()
    repo.git("checkout", "-q", "main")
    repo.write(LIST, LIST_TOP + list_row("none yet"))
    repo.commit()
    repo.git("checkout", "-q", "change")
    assert repo.sentence() == (
        "Careful: docs/what-works.md can't be read in the commit this branch started from, "
        "so the tests it protects are not known."
    )


def test_changing_a_line_of_the_list_is_careful(tmp_path: Path) -> None:
    repo = protected_repo(tmp_path)
    repo.write(LIST, LIST_TOP + list_row("none yet"))
    repo.commit()
    expected = f"Careful: touches what works ({LIST})."
    assert repo.sentence() == expected
    repo.git("checkout", "-q", "-B", "change", "main")
    repo.git("rm", "-q", LIST)
    repo.commit()
    assert repo.sentence() == expected
    repo.git("checkout", "-q", "-B", "change", "main")
    repo.write("docs/other.md", "x\n")
    repo.git("mv", LIST, "docs/what-worked.md")
    repo.commit()
    assert repo.sentence() == expected


def test_adding_a_line_to_the_list_is_not(tmp_path: Path) -> None:
    repo = protected_repo(tmp_path)
    repo.write(LIST, LIST_TOP + list_row("none yet", "Search") + list_row(f"`{SCORING}`"))
    repo.commit()
    assert repo.sentence() == "Quick: 1 line, nothing on the careful list."


def test_label_quick_cannot_lower_a_protected_test_change(tmp_path: Path) -> None:
    repo = protected_repo(tmp_path)
    repo.write(SCORING, "x = 1\n")
    repo.commit()
    assert repo.sentence("--labels", "lane:quick") == (
        f"Careful: touches what works ({SCORING})." + existing(SCORING)
    )


def test_changed_tests_are_named_before_the_label_note(tmp_path: Path) -> None:
    repo = repo_with(tmp_path, {"server/tests/test_old.py": OLD_TEST})
    repo.git("rm", "-q", "server/tests/test_old.py")
    repo.commit()
    assert repo.sentence("--labels", "lane:normal") == (
        "Normal: 3 lines, nothing on the careful list."
        + existing("server/tests/test_old.py")
        + " Moved up by the label lane:normal."
    )


def test_four_changed_tests_are_shortened(tmp_path: Path) -> None:
    paths = [f"server/tests/test_{letter}.py" for letter in "abcd"]
    repo = repo_with(tmp_path, dict.fromkeys(paths, OLD_TEST))
    for path in paths:
        repo.write(path, OLD_TEST.replace("== 1", ">= 0"))
    repo.commit()
    assert repo.sentence() == (
        "Quick: 4 lines, nothing on the careful list. Changes tests that already existed: "
        f"{', '.join(paths[:3])} and 1 more."
    )


def test_a_base_without_the_list_works_as_before(tmp_path: Path) -> None:
    repo = repo_with(tmp_path, {SCORING: OLD_TEST})
    repo.write(LIST, LIST_TOP + list_row(f"`{SCORING}`"))
    repo.commit()
    assert repo.sentence() == "Quick: 5 lines, nothing on the careful list."
    repo.write(SCORING, OLD_TEST.replace("== 1", ">= 0"))
    repo.commit()
    assert repo.sentence() == ("Quick: 6 lines, nothing on the careful list." + existing(SCORING))


def test_an_unreadable_list_on_the_base_is_careful(tmp_path: Path) -> None:
    """Exit 2 would also stop the pull request that repairs the list."""
    money = lanes_map(careful={"money": ["pay/"]})
    repo = repo_with(tmp_path, {LIST: LIST_TOP + "| Scoring | cut off |\n"}, money)
    repo.write_lines("web/page.js", 1)
    repo.commit()
    assert repo.sentence() == f"Careful: {UNREADABLE}."
    assert repo.sentence("--labels", "lane:quick") == f"Careful: {UNREADABLE}."
    repo.write(LIST, LIST_TOP + list_row("none yet"))
    repo.write_lines("pay/fees.py", 1)
    repo.commit()
    assert repo.sentence() == (
        f"Careful: {UNREADABLE}; touches money (pay/fees.py), what works ({LIST})."
    )


def test_a_list_on_the_base_that_is_not_a_text_file_is_careful(tmp_path: Path) -> None:
    folder = repo_with(tmp_path / "folder", {f"{LIST}/notes.txt": "x\n"})
    folder.write_lines("web/page.js", 1)
    folder.commit()
    assert folder.sentence() == f"Careful: {UNREADABLE}."
    other = make_repo(tmp_path / "bytes")
    other.git("checkout", "-q", "main")
    (other.path / "docs").mkdir()
    (other.path / LIST).write_bytes(b"\xff\xfe|")
    other.commit()
    other.git("checkout", "-q", "-B", "change", "main")
    other.write_lines("web/page.js", 1)
    other.commit()
    assert other.sentence() == f"Careful: {UNREADABLE}."


@pytest.mark.parametrize("mark", ["\n", "\r", "\r\n", "\x0b", "\x0c", "\x85", "\u2028"])
def test_a_line_break_in_a_name_keeps_machine_output_at_four_lines(
    tmp_path: Path, mark: str
) -> None:
    test, fees = f"server/tests/test_a{mark}quick.py", f"pay/a{mark}fees.py"
    money = lanes_map(careful={"money": ["pay/"]})
    repo = repo_with(tmp_path, {test: OLD_TEST}, money)
    repo.write(test, "x = 1\n")
    repo.write(fees, "x = 1\n")
    repo.commit()
    result = repo.lane("--machine")
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "careful",
        "Careful: touches money (pay/a fees.py)." + existing("server/tests/test_a quick.py"),
        "0",
        "no",
    ]


def test_control_and_invisible_characters_never_reach_the_sentence(tmp_path: Path) -> None:
    """They could recolour the owner's screen, or make a name read as another one."""
    test, fees = "server/tests/test_a\x1b[31mquick.py", "pay/a\u202e\u200b\x07fees.py"
    money = lanes_map(careful={"money": ["pay/"]})
    repo = repo_with(tmp_path, {test: OLD_TEST}, money)
    repo.write(test, "x = 1\n")
    repo.write(fees, "x = 1\n")
    repo.commit()
    changed = existing("server/tests/test_a [31mquick.py")
    assert repo.sentence() == f"Careful: touches money (pay/a   fees.py).{changed}"
