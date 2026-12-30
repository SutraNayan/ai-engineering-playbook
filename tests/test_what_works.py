"""Tests for the checker's `what-works` command and the list it reads, docs/what-works.md."""

from pathlib import Path

import pytest

from playbook_tools import generated
from test_lane import load_checker
from test_playbook_check import run_check

ROOT = generated.find_root()
TEMPLATE = ROOT / "templates" / "project" / "docs" / "what-works.md"
ARROW = "→"
HEADER = "| Feature | What must not change | Tests that protect it | Approved |"
HEAD = f"# What works\n\n{HEADER}\n|---|---|---|---|\n"
SCORE = '| Deal score | Same score | `tests/test_score.py` | 2027-01-20, "looks right" |\n'
PY_TEST = "def test_score() -> None:\n    assert True\n"

checker = load_checker()


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def row(tests: str, approved: str = "2027-01-20", feature: str = "Deal score") -> str:
    return f"| {feature} | Same score | {tests} | {approved} |\n"


def what_works(root: Path, *rows: str) -> tuple[int, list[str]]:
    """Write the list with these rows, run the command, and return its exit code and lines."""
    write(root, "docs/what-works.md", HEAD + "".join(rows))
    result = run_check(root, "what-works")
    assert result.stderr == ""
    return result.returncode, result.stdout.splitlines()


# --- approved_features: text in, rows out ---


def test_rows_are_read() -> None:
    text = HEAD + SCORE + row("`web/a.test.ts`, `tests/`", feature="Map") + row("none yet")
    assert checker.approved_features(text) == [
        checker.Approved("Deal score", ("tests/test_score.py",), '2027-01-20, "looks right"'),
        checker.Approved("Map", ("web/a.test.ts", "tests/"), "2027-01-20"),
        checker.Approved("Deal score", (), "2027-01-20"),
    ]


def test_the_template_is_an_empty_list() -> None:
    assert checker.approved_features(TEMPLATE.read_text(encoding="utf-8")) == []


def test_none_yet_may_be_in_backticks_as_the_template_shows_it() -> None:
    (item,) = checker.approved_features(HEAD + row("`none yet`"))
    assert item.tests == ()


def test_an_escaped_bar_stays_inside_its_cell() -> None:
    (item,) = checker.approved_features(HEAD + row("`tests/test_a.py`", feature=r"Yes \| no"))
    assert item == checker.Approved("Yes | no", ("tests/test_a.py",), "2027-01-20")


OTHER = "| Word | Meaning |\n|---|---|\n| a | b |\n"
NOT_IN_TABLE = "looks like a row of the list but is not in its table"


def test_another_table_above_or_below_is_left_alone() -> None:
    text = f"# What works\n\n{OTHER}\n{HEAD}{SCORE}\nMore:\n\n{OTHER}"
    assert [item.feature for item in checker.approved_features(text)] == ["Deal score"]


@pytest.mark.parametrize("between", [", ", " and ", "<br>", ", and ", "<br/>", " "])
def test_separators_between_test_paths_are_fine(between: str) -> None:
    (item,) = checker.approved_features(HEAD + row(f"`tests/test_a.py`{between}`tests/test_b.py`"))
    assert item.tests == ("tests/test_a.py", "tests/test_b.py")


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("", "no table with the header"),
        ("# What works\n\nNothing here.\n", "no table with the header"),
        (HEADER, "line 2 is not the row of dashes"),
        (f"{HEADER}\n{SCORE}", "line 2 is not the row of dashes"),
        (HEAD + "| Deal score | Same | `tests/test_a.py` |\n", "line 5 has 3 cells, not 4"),
        (HEAD + "| a | b | none yet | 2027-01-20 | extra |\n", "line 5 has 5 cells, not 4"),
        (HEAD + SCORE + "And a note.\n", "line 6 has 1 cell, not 4"),
        (HEAD + row("tests/test_a.py"), "line 5 names no test in backticks"),
        (HEAD + row(""), "line 5 names no test in backticks"),
        (HEAD + row("`tests/test_a.py`, tests/test_b.py"), "line 5 has something besides"),
        (HEAD + row("`tests/test_a.py`, none yet"), "line 5 has something besides"),
        (HEAD + row("none yet", feature=""), "line 5 does not name its feature"),
        (HEAD + row("`tests/test_a.py`, test_b.py"), "line 5 has something besides"),
        (HEAD + row("`tests/test_a.py` (the first half)"), "line 5 has something besides"),
        (f"{HEAD}{SCORE}\n{SCORE}", f"line 7 {NOT_IN_TABLE}"),
        (f"{HEAD}{SCORE}\nMore:\n{SCORE}", f"line 8 {NOT_IN_TABLE}"),
        (f"{HEAD}\n<!-- x -->\n\n{SCORE}", f"line 8 {NOT_IN_TABLE}"),
        (f"{HEAD}\nMore\n---\n{SCORE}", f"line 8 {NOT_IN_TABLE}"),
        (f"{HEAD}\n{OTHER}\n{SCORE}", f"line 10 {NOT_IN_TABLE}"),
        (f"{HEAD}\nDeal score | Same | none yet | 2027-01-20\n", f"line 6 {NOT_IN_TABLE}"),
        (f"{SCORE}\n{HEAD}", f"line 1 {NOT_IN_TABLE}"),
        (f"{HEAD}{SCORE}\n{HEAD}", "line 9 starts a second list"),
        (
            f"{HEAD}\n{OTHER}{HEADER}\n|---|---|---|---|\n{SCORE}",
            "line 9 needs an empty line above it",
        ),
        (f"{HEADER}\n|---|---|\n{SCORE}", "line 2 is not the row of dashes"),
    ],
)
def test_what_cannot_be_read_is_a_plain_error(text: str, words: str) -> None:
    with pytest.raises(ValueError, match=words):
        checker.approved_features(text)


# --- the command ---


def test_a_correct_list_passes(tmp_path: Path) -> None:
    write(tmp_path, "tests/test_score.py", PY_TEST)
    assert what_works(tmp_path, SCORE) == (0, ["RE-7: every approved feature has its tests"])


def test_an_empty_table_passes(tmp_path: Path) -> None:
    assert what_works(tmp_path) == (0, ["RE-7: no approved features yet"])


def test_none_yet_passes_and_is_reported(tmp_path: Path) -> None:
    write(tmp_path, "tests/test_score.py", PY_TEST)
    rows = (SCORE, row("none yet", feature="Map"), row("none yet", feature="Mail"))
    assert what_works(tmp_path, *rows) == (0, ["RE-7: no tests yet for: Map, Mail"])


def test_a_missing_list_fails(tmp_path: Path) -> None:
    result = run_check(tmp_path, "what-works")
    assert result.returncode == 1
    assert result.stdout == (
        f"RE-7: docs/what-works.md is missing {ARROW} add it (copy the one playbook init writes)\n"
    )


def test_a_list_that_cannot_be_read_gives_a_plain_message(tmp_path: Path) -> None:
    code, lines = what_works(tmp_path, "| Deal score | Same score | `tests/test_score.py` |\n")
    assert code == 1
    assert lines == [
        f"RE-7: docs/what-works.md cannot be read: line 5 has 3 cells, not 4 {ARROW} "
        f"write each feature as {HEADER}"
    ]


NOT_INSIDE = (
    "which is not a path inside the project "
    f"{ARROW} write its path from the project's top folder, like tests/test_prices.py"
)
NO_TESTS = f"which has no tests in it {ARROW} add a test there, or name the file that has them"


@pytest.mark.parametrize(
    ("path", "says"),
    [
        ("tests/test_gone.py", f"which does not exist {ARROW} fix the path or restore the test"),
        ("tests/gone/", f"which does not exist {ARROW} fix the path or restore the test"),
        ("tests/test_empty.py", NO_TESTS),
        ("tests/notes.txt", NO_TESTS),
        ("tests/empty/", NO_TESTS),
        ("../x_test.py", NOT_INSIDE),
        ("tests/../../x_test.py", NOT_INSIDE),
        ("/etc/x_test.py", NOT_INSIDE),
        ("./tests/test_score.py", NOT_INSIDE),
        ("tests/test_link.py", NOT_INSIDE),
        ("src/score.py", f"which is not a test file {ARROW} name the file that holds its tests"),
        ("tests", f"which is a folder {ARROW} end it with / to name every test in it"),
    ],
)
def test_a_listed_test_that_does_not_count_fails(tmp_path: Path, path: str, says: str) -> None:
    root = tmp_path / "project"
    write(tmp_path, "x_test.py", PY_TEST)
    write(root, "tests/test_score.py", PY_TEST)
    write(root, "tests/test_empty.py", "# def test_score(): was here\n")
    write(root, "tests/notes.txt", PY_TEST)
    write(root, "tests/empty/test_none.py", "")
    write(root, "src/score.py", PY_TEST)
    (root / "tests" / "test_link.py").symlink_to(tmp_path / "x_test.py")
    code, lines = what_works(root, SCORE, row(f"`{path}`", feature="Map"))
    assert (code, lines) == (1, [f"RE-7: Map names {path}, {says}"])


@pytest.mark.parametrize("approved", ["", '"looks right"', "2027-13-45", "20/01/2027"])
def test_a_line_without_a_real_date_fails(tmp_path: Path, approved: str) -> None:
    code, lines = what_works(tmp_path, row("none yet", approved))
    assert code == 1
    assert lines == [
        f"RE-7: Deal score has no approval date {ARROW} "
        "add the date the owner approved it, like 2026-12-14"
    ]


def test_a_folder_passes_with_one_test_in_it(tmp_path: Path) -> None:
    write(tmp_path, "web/src/deep/score.test.ts", 'it("scores", () => {});\n')
    assert what_works(tmp_path, row("`web/src/`"))[0] == 0


def test_a_hidden_folder_can_be_listed_by_name(tmp_path: Path) -> None:
    write(tmp_path, "web/.storybook/a.test.js", 'it("works", () => {});\n')
    assert what_works(tmp_path, row("`web/.storybook/`"))[0] == 0
    assert what_works(tmp_path, row("`web/`"))[0] == 1


@pytest.mark.parametrize(
    ("path", "real"),
    [
        ("tests/test_link.py", "tests/test_score.py"),
        ("linked/test_score.py", "tests/test_score.py"),
        ("linked/", "tests/"),
    ],
)
def test_a_link_inside_the_project_is_refused(tmp_path: Path, path: str, real: str) -> None:
    write(tmp_path, "tests/test_score.py", PY_TEST)
    (tmp_path / "tests" / "test_link.py").symlink_to("test_score.py")
    (tmp_path / "linked").symlink_to("tests")
    code, lines = what_works(tmp_path, row(f"`{path}`"))
    says = f"which is a link to another place {ARROW} write its real path, {real}"
    assert (code, lines) == (1, [f"RE-7: Deal score names {path}, {says}"])


def test_a_link_in_a_folder_does_not_count_as_its_test(tmp_path: Path) -> None:
    write(tmp_path, "tests/test_score.py", PY_TEST)
    (tmp_path / "more").mkdir()
    (tmp_path / "more" / "test_link.py").symlink_to("../tests/test_score.py")
    assert what_works(tmp_path, row("`more/`"))[0] == 1


def test_names_must_be_spelled_as_on_disk(tmp_path: Path) -> None:
    """On a disk that ignores capitals, as a Mac's does, a wrongly spelled path still opens."""
    write(tmp_path, "tests/test_score.py", PY_TEST)
    assert checker.spelled_as_on_disk(tmp_path, ["tests", "test_score.py"])
    assert not checker.spelled_as_on_disk(tmp_path, ["Tests", "test_score.py"])
    assert not checker.spelled_as_on_disk(tmp_path, ["tests", "Test_score.py"])


def test_an_installed_package_does_not_count_for_a_folder(tmp_path: Path) -> None:
    write(tmp_path, "web/node_modules/kit/a.test.js", 'it("works", () => {});\n')
    write(tmp_path, "web/.cache/b.test.js", 'it("works", () => {});\n')
    assert what_works(tmp_path, row("`web/`"))[0] == 1


@pytest.mark.parametrize(
    ("name", "text", "code"),
    [
        ("tests/test_a.py", "class TestA:\n    async def test_a(self): ...\n", 0),
        ("tests/test_a.py", "def helper(): ...\n", 1),
        ("web/a.test.ts", 'describe("a", () => { it("b", () => {}); });\n', 0),
        ("web/a.spec.tsx", 'test("b", () => {});\n', 0),
        ("web/a.test.js", "submit(form);\nif (/a/.test(name)) { exit(1); }\n", 1),
        ("web/a.test.js", '// it("b", () => {});\n', 1),
        ("web/a.test.ts", 'test.each([1, 2])("n %i", (n) => {});\n', 0),
        ("web/a.test.ts", "it.each`\n  n\n  ${1}\n`('n', () => {});\n", 0),
        ("web/a.test.ts", 'it.each<{ n: number }>([{ n: 1 }])("n", () => {});\n', 0),
        ("web/a.test.ts", 'test.only("b", () => {});\n', 0),
        ("web/a.test.ts", 'it.concurrent("b", async () => {});\n', 0),
        ("web/a.test.ts", 'test.concurrent.each([1])("b", async () => {});\n', 0),
        ("web/a.test.ts", 'test.skip("b", () => {});\nit.todo("c");\n', 1),
        ("web/a.test.ts", 'it.skip.each([1])("b", () => {});\n', 1),
        ("web/a.test.ts", 'test.concurrent.skip("b", () => {});\n', 1),
    ],
)
def test_what_counts_as_a_test(tmp_path: Path, name: str, text: str, code: int) -> None:
    write(tmp_path, name, text)
    assert what_works(tmp_path, row(f"`{name}`"))[0] == code


def test_this_repos_own_list_names_a_test_for_every_feature() -> None:
    problems, untested = checker.check_what_works(ROOT)
    assert (problems, untested) == ([], [])


@pytest.mark.parametrize(
    ("line", "is_test"),
    [
        ("def test_score():", True),
        ("    def testhealthy(self):", True),
        ("async def test_score():", True),
        ("def testing_tools():", True),
        ("def tidy_test():", False),
        ("# def test_score():", False),
    ],
)
def test_python_tests_are_found_as_pytest_finds_them(
    tmp_path: Path, line: str, is_test: bool
) -> None:
    file = tmp_path / "test_a.py"
    file.write_text(f"{line}\n    pass\n", encoding="utf-8")
    assert checker.holds_test(file) is is_test
