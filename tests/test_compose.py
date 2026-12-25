"""Tests for stacking profiles."""

from dataclasses import replace
from pathlib import Path

import pytest

from playbook_tools import compose, profiles
from playbook_tools.questions import Question

FIXTURES = Path(__file__).parent / "fixtures" / "profiles"


def q(qid: str, applies: str = "always", size: str = "small", by: str = "profile") -> Question:
    return Question(
        id=qid,
        group="code-quality",
        text="t",
        min_size=size,  # type: ignore[arg-type]
        applies_when=applies,  # type: ignore[arg-type]
        answered_by=by,  # type: ignore[arg-type]
        evidence="e",
        document=None,
    )


def load(*names: str) -> list[profiles.Profile]:
    found = profiles.find_profiles(FIXTURES)
    return [found[n] for n in names]


CAT = [
    q("CQ-1"),
    q("RE-2"),
    q("RE-3", size="full"),
    q("RE-4", "screens", "full"),
    q("AC-1", "screens", "full"),
    q("PE-1", size="full"),
    q("OP-1", by="kit"),
]


def test_stricter_min_and_max() -> None:
    lo = profiles.Threshold(70, "min", "%")
    hi = profiles.Threshold(80, "min", "%")
    assert compose.stricter(lo, hi) == hi
    assert compose.stricter(hi, lo) == hi
    big = profiles.Threshold(10, "max", "n")
    small = profiles.Threshold(5, "max", "n")
    assert compose.stricter(big, small) == small


def test_conflicting_directions_raise() -> None:
    with pytest.raises(ValueError, match="direction"):
        compose.stricter(profiles.Threshold(1, "min", "%"), profiles.Threshold(1, "max", "%"))
    with pytest.raises(ValueError, match="unit"):
        compose.stricter(profiles.Threshold(1, "min", "%"), profiles.Threshold(1, "min", "n"))


def test_two_profiles_same_question_both_steps_run_and_threshold_is_stricter() -> None:
    result = compose.compose(load("fake-lang", "fake-strict"), CAT, "full", set())
    re2 = [s for s in result.steps if s.question_id == "RE-2"]
    assert [s.profile for s in re2] == ["fake-lang", "fake-strict"]
    assert result.thresholds["RE-2"].value == 90
    assert result.setup == ["echo setup-fake-lang", "echo setup-fake-strict"]
    pin = "0123456789abcdef0123456789abcdef01234567"
    assert result.ci_setup == [
        profiles.CiStep(f"example-org/setup-fake-lang@{pin} # v1.0.0"),
        profiles.CiStep(f"example-org/setup-fake-strict@{pin} # v2.0.0", (("tool-version", "2"),)),
    ]
    assert result.precommit == ["CQ-1", "CQ-3"]


def test_steps_keep_catalogue_then_profile_order_and_skip_non_profile() -> None:
    result = compose.compose(load("fake-strict", "fake-lang"), CAT, "full", set())
    keys = [(s.question_id, s.profile) for s in result.steps]
    assert keys[:4] == [
        ("CQ-1", "fake-strict"),
        ("CQ-1", "fake-lang"),
        ("RE-2", "fake-strict"),
        ("RE-2", "fake-lang"),
    ]
    assert all(s.question_id != "OP-1" for s in result.steps)


def test_threshold_placeholder_replaced(tmp_path: Path) -> None:
    lang = profiles.load_profile(FIXTURES / "language" / "fake-lang")
    answers = dict(lang.answers)
    answers["RE-2"] = profiles.Answer(
        "RE-2",
        "pytest",
        "pytest --cov-fail-under=${RE-2}",
        None,
        answers["RE-2"].threshold,
        "p",
        None,
    )
    patched = replace(lang, answers=answers)
    strict = load("fake-strict")[0]
    result = compose.compose([patched, strict], CAT, "small", set())
    cmd = next(
        s.command for s in result.steps if s.profile == "fake-lang" and s.question_id == "RE-2"
    )
    assert cmd == "pytest --cov-fail-under=90"


def test_schedule_is_carried_into_step() -> None:
    result = compose.compose(load("fake-lang"), CAT, "full", set())
    by_id = {s.question_id: s for s in result.steps}
    assert by_id["RE-3"].schedule == "nightly"
    assert by_id["CQ-1"].schedule == "every"


def test_missing_required_profile_raises(tmp_path: Path) -> None:
    lang = profiles.load_profile(FIXTURES / "language" / "fake-lang")
    needy = replace(lang, requires=("ghost",))
    with pytest.raises(ValueError, match="ghost"):
        compose.compose([needy], CAT, "full", set())
    ok = compose.compose([needy, replace(lang, name="ghost")], CAT, "small", set())
    assert ok.steps


def test_small_size_yields_only_small_questions() -> None:
    result = compose.compose(load("fake-lang"), CAT, "small", set())
    assert {s.question_id for s in result.steps} == {"CQ-1", "RE-2"}


def test_screens_flag_adds_RE4_AC1() -> None:  # noqa: N802 (name fixed by the plan)
    without = compose.compose(load("fake-lang", "web-app"), CAT, "full", set())
    with_flag = compose.compose(load("fake-lang", "web-app"), CAT, "full", {"screens"})
    assert not {"RE-4", "AC-1"} & {s.question_id for s in without.steps}
    assert {"RE-4", "AC-1"} <= {s.question_id for s in with_flag.steps}
    pe1 = [s.profile for s in with_flag.steps if s.question_id == "PE-1"]
    assert pe1 == ["fake-lang", "web-app"]


def test_gaps_are_reported(tmp_path: Path) -> None:
    lang = profiles.load_profile(FIXTURES / "language" / "fake-lang")
    answers = dict(lang.answers)
    answers["RE-3"] = profiles.Answer("RE-3", None, None, None, None, None, "covered elsewhere")
    gappy = replace(lang, answers=answers)
    result = compose.compose([gappy], CAT, "full", set())
    assert result.gaps == [("RE-3", "fake-lang", "covered elsewhere")]


def _with_command(command: str, qid: str = "CQ-1") -> profiles.Profile:
    lang = profiles.load_profile(FIXTURES / "language" / "fake-lang")
    answers = dict(lang.answers)
    answers[qid] = replace(answers[qid], command=command)
    return replace(lang, answers=answers)


def test_placeholder_without_threshold_raises() -> None:
    with pytest.raises(ValueError, match=r"fake-lang CQ-1.*\$\{SE-9\}"):
        compose.compose([_with_command("run ${SE-9}")], CAT, "small", set())


def test_two_placeholders_in_one_command() -> None:
    cat = [q("CQ-1"), q("RE-2")]
    lang = _with_command("x ${RE-2} y ${RE-2}")
    result = compose.compose([lang], cat, "small", set())
    assert result.steps[0].command == "x 80 y 80"


def test_answer_for_full_projects_only_is_skipped_for_small() -> None:
    lang = profiles.load_profile(FIXTURES / "language" / "fake-lang")
    answers = dict(lang.answers)
    answers["CQ-1"] = replace(answers["CQ-1"], min_size="full")
    sized = replace(lang, answers=answers)
    small = compose.compose([sized], CAT, "small", set())
    full = compose.compose([sized], CAT, "full", set())
    assert "CQ-1" not in {s.question_id for s in small.steps}
    assert "CQ-1" in {s.question_id for s in full.steps}


def test_one_action_with_two_settings_is_an_error() -> None:
    lang = profiles.load_profile(FIXTURES / "language" / "fake-lang")
    pin = "0123456789abcdef0123456789abcdef01234567"
    node = profiles.CiStep(f"actions/setup-node@{pin} # v7.2.0", (("node-version", "26"),))
    same = replace(lang, name="same", ci_setup=(node,))
    first = replace(lang, ci_setup=(node,))
    result = compose.compose([first, same], CAT, "small", set())
    assert result.ci_setup.count(node) == 1
    other_input = replace(node, inputs=(("node-version", "24"),))
    other_pin = replace(node, uses=f"actions/setup-node@{'f' * 40} # v7.1.0")
    for clash in (other_input, other_pin):
        second = replace(lang, name="second", ci_setup=(clash,))
        with pytest.raises(ValueError, match="second ci_setup: actions/setup-node is already"):
            compose.compose([first, second], CAT, "small", set())
