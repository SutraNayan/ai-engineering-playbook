"""Tests for the guide (guide/*.toml) and `playbook suggest`, which shows a person what should
check the languages and libraries their project uses."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from playbook_tools import guide, profiles, questions
from playbook_tools.cli import main

ROOT = Path(__file__).resolve().parent.parent
GUIDE = guide.load_guide(ROOT)
HEADER = (
    "| What we use | What it does here | What checks it | Why | Decided |\n|---|---|---|---|---|\n"
)


def known_profiles() -> set[str]:
    return set(profiles.find_profiles(ROOT / "profiles"))


def test_the_guide_breaks_none_of_its_rules() -> None:
    assert guide.guide_problems(GUIDE, known_profiles()) == []
    asked = {q.id for q in questions.load_questions(ROOT / "playbook" / "questions.toml")}
    assert set(guide.ASKS) <= asked


def test_a_ready_set_has_every_tool_the_guide_says_it_has() -> None:
    found = profiles.find_profiles(ROOT / "profiles")
    below = {"web-app": "typescript-web"}
    for tech in (t for t in GUIDE.technologies if t.ready):
        names = {tech.ready, below.get(tech.ready, tech.ready), "common"}
        pages = [p for p in (ROOT / "profiles").glob("*/*/*") if p.parent.name in names]
        pages = [p for p in pages if p.name in ("README.md", "profile.toml")]
        text = "".join(p.read_text(encoding="utf-8") for p in pages).lower()
        for check in tech.checks:
            words = {check.tool.lower(), *(p.lower() for p in GUIDE.tools[check.tool].packages)}
            assert any(word in text for word in words), (tech.name, check.tool)
        assert tech.ready in found


def test_the_guide_covers_what_people_build_with() -> None:
    names = {tech.name for tech in GUIDE.technologies}
    front = {"React", "Next.js", "Astro", "Vue", "Nuxt", "Svelte", "Angular", "Tailwind"}
    back = {"Express", "Fastify", "Hono", "NestJS", "FastAPI", "Django", "Flask"}
    languages = {"JavaScript", "TypeScript", "Python", "Go", "Rust", "Java", "PHP", "Ruby", "C#"}
    data = {"Postgres", "SQLite", "Drizzle", "Prisma", "SQLAlchemy"}
    around = {"HTML", "CSS", "SQL", "Docker", "GitHub Actions", "Shell", "AI features"}
    assert front | back | languages | data | around <= names


@pytest.mark.parametrize(
    ("change", "words"),
    [
        ({"area": "Other"}, "unknown area"),
        ({"checks": (), "gap": ""}, "neither a check nor a gap"),
        ({"ready": "no-such-set"}, "no ready-made set named no-such-set"),
        ({"link": "x"}, "needs its official page"),
        ({"found_by": ()}, "found_by is missing"),
        ({"checks": (guide.Check("CQ-1", "Magic", "Why"),)}, "Magic is not in tools.toml"),
        ({"checks": (guide.Check("ZZ-9", "ruff", "Why"),)}, "no plain words"),
        ({"checks": (guide.Check("CQ-1", "ruff", ""),)}, "ruff does not say why"),
    ],
)
def test_a_rule_that_is_broken_is_named(change: dict[str, object], words: str) -> None:
    broken = replace(GUIDE.technologies[0], **change)  # type: ignore[arg-type]
    found = guide.guide_problems(replace(GUIDE, technologies=(broken,)), known_profiles())
    assert any(words in line for line in found), found


def test_a_tool_needs_a_maker_a_link_and_a_date() -> None:
    empty = guide.Tool("Magic", "", "http://x", (), "soon")
    found = guide.guide_problems(replace(GUIDE, tools={"Magic": empty}, technologies=()), set())
    assert len(found) == 3, found


def test_one_name_belongs_to_one_technology() -> None:
    first = GUIDE.technologies[0]
    twice = replace(GUIDE, technologies=(first, replace(first, name="Other")))
    assert any("also belongs to" in p for p in guide.guide_problems(twice, known_profiles()))


def suggest(capsys: pytest.CaptureFixture[str], repo: Path) -> tuple[int, str, str]:
    code = main(["suggest", str(repo)])
    out = capsys.readouterr()
    return code, out.out, out.err


def test_suggest_explains_what_the_project_uses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    packages = {"dependencies": {"next": "16", "stripe": "1"}, "devDependencies": {"vitest": "5"}}
    (tmp_path / "package.json").write_text(json.dumps(packages), encoding="utf-8")
    (tmp_path / "go.mod").write_text("module x\n", encoding="utf-8")
    (tmp_path / "main.go").write_text("package main\n", encoding="utf-8")
    code, out, err = suggest(capsys, tmp_path)
    assert (code, err) == (0, "")
    assert "Nothing is installed until you say yes." in out
    assert "## Next.js\n\nFound: `next` in package.json." in out
    assert "**No good tool:** Semgrep's own set for Next.js is empty today" in out
    assert "## Go\n" in out and "govulncheck" in out
    look_up = out.partition("## Not in the guide: look these up")[2]
    assert "- `stripe` in package.json" in look_up
    assert "- `vitest` in package.json: part of Vitest" in out
    assert "## Vue" not in out


def test_suggest_leaves_out_what_is_decided(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    row = "| `Python` | The app | ruff | To keep it tidy | 2027-01-02 |\n"
    (tmp_path / "docs" / "libraries.md").write_text(f"# L\n\n{HEADER}{row}", encoding="utf-8")
    assert suggest(capsys, tmp_path)[1] == "Every language and library has its checks decided.\n"


def test_suggest_says_when_it_cannot_read(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert suggest(capsys, tmp_path / "nowhere")[0] == 2
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "libraries.md").write_text("no table\n", encoding="utf-8")
    code, _, err = suggest(capsys, tmp_path)
    assert code == 1
    assert "docs/libraries.md: cannot be read" in err
