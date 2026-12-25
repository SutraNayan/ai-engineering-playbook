"""Tests for the question catalogue."""

from pathlib import Path

import pytest

from playbook_tools import fixed_places, generated, questions

ROOT = generated.find_root()
CATALOGUE = ROOT / "playbook" / "questions.toml"
DOC = Path("playbook/01-questions.md")


GOOD = """
[[question]]
id = "CQ-1"
group = "code-quality"
text = "Style is checked"
min_size = "small"
applies_when = "always"
answered_by = "profile"
evidence = "The check command fails on bad style."
"""


def load_text(tmp_path: Path, text: str) -> list[questions.Question]:
    path = tmp_path / "q.toml"
    path.write_text(text, encoding="utf-8")
    return questions.load_questions(path)


def test_ids_unique_and_prefixed_by_group() -> None:
    loaded = questions.load_questions(CATALOGUE)
    ids = [q.id for q in loaded]
    assert len(ids) == len(set(ids)) == 39
    assert {q.group for q in loaded} == set(questions.GROUPS)
    for q in loaded:
        assert questions.PREFIXES[q.id.split("-")[0]] == q.group


def test_document_questions_name_a_fixed_place() -> None:
    loaded = questions.load_questions(CATALOGUE)
    documents = [q for q in loaded if q.answered_by == "document"]
    assert len(documents) == 11
    places = {
        p.path for p in fixed_places.load_fixed_places(ROOT / "playbook" / "fixed-places.toml")
    }
    assert all(q.document in places for q in documents)


def test_small_set_is_exactly() -> None:
    loaded = questions.load_questions(CATALOGUE)
    small = {q.id for q in loaded if q.min_size == "small"}
    assert small == {"CQ-1", "CQ-3", "RE-2", "SE-1", "EN-1", "EN-2", "EN-7", "EX-1"}


def test_good_entry_loads(tmp_path: Path) -> None:
    assert load_text(tmp_path, GOOD)[0].document is None


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('applies_when = "always"', 'applies_when = "sometimes"'),
        ('min_size = "small"', 'min_size = "tiny"'),
        ('answered_by = "profile"', 'answered_by = "magic"'),
        ('group = "code-quality"', 'group = "mystery"'),
        ('group = "code-quality"', 'group = "security"'),
        ('evidence = "The check command fails on bad style."', 'evidence = ""'),
        ('answered_by = "profile"', 'answered_by = "document"'),
        ('answered_by = "profile"', 'answered_by = "profile"\ndocument = "docs/x.md"'),
    ],
)
def test_rule_breaks_are_rejected_naming_the_id(tmp_path: Path, old: str, new: str) -> None:
    with pytest.raises(ValueError, match="CQ-1"):
        load_text(tmp_path, GOOD.replace(old, new))


def test_unknown_applies_when_rejected(tmp_path: Path) -> None:
    text = GOOD.replace('applies_when = "always"', 'applies_when = "sometimes"')
    with pytest.raises(ValueError, match="applies_when"):
        load_text(tmp_path, text)


def test_duplicate_id_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="CQ-1.*duplicate"):
        load_text(tmp_path, GOOD + GOOD)


def test_render_has_one_table_per_group() -> None:
    text = questions.render_tables(questions.load_questions(CATALOGUE))
    assert text.count("\n| ID |") + text.startswith("| ID |") == len(questions.GROUPS)
    assert "| CQ-1 **S** | Style and formatting are checked | always | profile |" in text
    assert "document `docs/operations.md`" in text


def test_01_questions_block_is_current() -> None:
    renderers = generated.BLOCKS[DOC]
    assert generated.stale_blocks(ROOT / DOC, renderers) == []
