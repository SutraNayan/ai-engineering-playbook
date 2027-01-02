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
    assert len(ids) == len(set(ids)) == 46
    assert {q.group for q in loaded} == set(questions.GROUPS)
    for q in loaded:
        assert questions.PREFIXES[q.id.split("-")[0]] == q.group


def test_document_questions_name_a_fixed_place() -> None:
    loaded = questions.load_questions(CATALOGUE)
    documents = [q for q in loaded if q.answered_by == "document"]
    assert len(documents) == 12
    places = {
        p.path for p in fixed_places.load_fixed_places(ROOT / "playbook" / "fixed-places.toml")
    }
    assert all(q.document in places for q in documents)


def test_small_set_is_exactly() -> None:
    loaded = questions.load_questions(CATALOGUE)
    small = {q.id for q in loaded if q.min_size == "small"}
    assert small == {
        "CQ-1",
        "CQ-3",
        "RE-2",
        "RE-7",
        "SE-1",
        "SE-7",
        "EN-1",
        "EN-2",
        "EN-7",
        "EN-8",
        "EX-1",
    }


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


def test_ex5_loads_with_its_document() -> None:
    by_id = {q.id: q for q in questions.load_questions(CATALOGUE)}
    q = by_id["EX-5"]
    assert (q.group, q.min_size, q.applies_when) == ("explainability", "full", "always")
    assert (q.answered_by, q.document) == ("document", "docs/03-architecture.md")
    assert q.text == (
        "The overall shape was chosen with a decision table, "
        "and its split triggers are written down"
    )
    assert q.evidence == (
        '`docs/03-architecture.md` has an "Overall shape" section that links its decision '
        "record and lists the split triggers."
    )


SHAPE_QUESTIONS = {
    "CQ-8": (
        "code-quality",
        "full",
        "Feature modules meet only through their front doors",
        "The boundary check fails when a module imports a file inside another feature module.",
    ),
    "CQ-9": (
        "code-quality",
        "full",
        "Outside libraries are imported only in their adapter",
        "The boundary check fails on a planted outside import in the core or a feature module, "
        "including a package nobody listed.",
    ),
    "RE-6": (
        "reliability",
        "full",
        "Each adapter has a stand-in and swap tests run against both",
        "The check command fails when an adapter has no stand-in or no swap tests, and the live "
        "swap tests are a separate group run weekly or by hand.",
    ),
    "SE-7": (
        "security",
        "small",
        "Settings and keys are read in one place",
        "The check fails on a planted environment read outside the settings module.",
    ),
}


@pytest.mark.parametrize("qid", sorted(SHAPE_QUESTIONS))
def test_shape_questions_load_as_profile_questions(qid: str) -> None:
    by_id = {q.id: q for q in questions.load_questions(CATALOGUE)}
    q = by_id[qid]
    group, size, text, evidence = SHAPE_QUESTIONS[qid]
    assert (q.group, q.min_size, q.applies_when, q.answered_by) == (
        group,
        size,
        "always",
        "profile",
    )
    assert (q.text, q.evidence) == (text, evidence)


def test_re7_is_the_kits_question_for_every_project() -> None:
    q = {q.id: q for q in questions.load_questions(CATALOGUE)}["RE-7"]
    assert (q.group, q.min_size, q.applies_when) == ("reliability", "small", "always")
    assert q.answered_by == "kit"
    assert q.text == (
        "Every approved feature is listed with the tests that protect it, and those tests exist"
    )
    assert q.evidence == (
        "`docs/what-works.md` lists each approved feature, and the check command fails when a "
        "test it names is missing or empty. A feature may say `none yet`: every run then names it "
        "as not protected."
    )
