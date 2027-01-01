"""Tests for the fixed places list."""

from pathlib import Path

import pytest

from playbook_tools import fixed_places, generated, questions

ROOT = generated.find_root()
PLACES = ROOT / "playbook" / "fixed-places.toml"
SMALL = {
    "README.md",
    "AGENTS.md",
    "CLAUDE.md",
    ".gemini/settings.json",
    "scripts/check",
    "scripts/py",
    "docs/setup/README.md",
    "docs/QUALITY.md",
    "docs/what-works.md",
    "docs/libraries.md",
    ".playbook-version",
}
GOOD = """
[[place]]
path = "README.md"
holds = "What it is"
min_size = "small"
applies_when = "always"
"""


def load_text(tmp_path: Path, text: str) -> list[fixed_places.FixedPlace]:
    path = tmp_path / "p.toml"
    path.write_text(text, encoding="utf-8")
    return fixed_places.load_fixed_places(path)


def test_small_set_is_exactly() -> None:
    loaded = fixed_places.load_fixed_places(PLACES)
    assert {p.path for p in loaded if p.min_size == "small"} == SMALL


def test_paths_are_unique_and_concrete() -> None:
    paths = [p.path for p in fixed_places.load_fixed_places(PLACES)]
    assert len(paths) == len(set(paths))
    assert not any(p.endswith("/") or "…" in p for p in paths)


def test_conditional_places() -> None:
    by_path = {p.path: p.applies_when for p in fixed_places.load_fixed_places(PLACES)}
    assert by_path["docs/04-ux-and-ui-design.md"] == "screens"
    assert by_path["docs/design/README.md"] == "screens"
    assert by_path["docs/design/design-system.md"] == "screens"
    assert by_path["docs/operations.md"] == "runs-live"


def test_every_question_document_is_a_fixed_place() -> None:
    paths = {p.path for p in fixed_places.load_fixed_places(PLACES)}
    for q in questions.load_questions(questions.CATALOGUE):
        if q.document is not None:
            assert q.document in paths


def test_good_entry_loads(tmp_path: Path) -> None:
    assert load_text(tmp_path, GOOD)[0].path == "README.md"


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('min_size = "small"', 'min_size = "tiny"'),
        ('applies_when = "always"', 'applies_when = "sometimes"'),
        ('holds = "What it is"', 'holds = ""'),
        ('path = "README.md"', 'path = ""'),
    ],
)
def test_bad_values_are_rejected(tmp_path: Path, old: str, new: str) -> None:
    with pytest.raises(ValueError, match="README.md|place"):
        load_text(tmp_path, GOOD.replace(old, new))


def test_duplicate_path_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="duplicate"):
        load_text(tmp_path, GOOD + GOOD)


def test_render_has_one_row_per_place() -> None:
    text = fixed_places.render()
    assert text.startswith("| Place |")
    assert "| `docs/operations.md` |" in text
    assert text.count("\n") == len(fixed_places.load_fixed_places(PLACES)) + 1
