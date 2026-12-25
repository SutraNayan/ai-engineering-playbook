"""Stack the chosen profiles into the check steps a project runs."""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from playbook_tools.profiles import CiStep, Profile, Schedule, Threshold, fits
from playbook_tools.questions import Question


@dataclass(frozen=True)
class Step:
    """One check a project runs."""

    question_id: str
    profile: str
    tool: str
    command: str
    workdir: str | None
    schedule: Schedule = "every"


@dataclass(frozen=True)
class Composition:
    """Everything the chosen profiles add up to."""

    steps: list[Step]
    gaps: list[tuple[str, str, str]]
    thresholds: dict[str, Threshold]
    setup: list[str]
    ci_setup: list[CiStep]
    precommit: list[str]


def stricter(a: Threshold, b: Threshold) -> Threshold:
    """Return the harder of two thresholds; mixed direction or unit is an error."""
    if a.direction != b.direction:
        raise ValueError(f"conflicting threshold direction: {a.direction} and {b.direction}")
    if a.unit != b.unit:
        raise ValueError(f"conflicting threshold unit: {a.unit!r} and {b.unit!r}")
    if a.direction == "min":
        return a if a.value >= b.value else b
    return a if a.value <= b.value else b


def _applies(question: Question, size: str, flags: set[str]) -> bool:
    if question.answered_by != "profile":
        return False
    if question.min_size == "full" and size != "full":
        return False
    return question.applies_when == "always" or question.applies_when in flags


def _number(value: float) -> str:
    return str(int(value)) if value == int(value) else str(value)


def _fill(command: str, thresholds: dict[str, Threshold], where: str) -> str:
    def swap(match: re.Match[str]) -> str:
        found = thresholds.get(match.group(1))
        if found is None:
            raise ValueError(
                f"{where}: command uses ${{{match.group(1)}}} but no chosen profile "
                f"sets a threshold for {match.group(1)}"
            )
        return _number(found.value)

    return re.sub(r"\$\{([A-Z]+-\d+)\}", swap, command)


def _check_requires(chosen: Sequence[Profile]) -> None:
    names = {p.name for p in chosen}
    for profile in chosen:
        for needed in profile.requires:
            if needed not in names:
                raise ValueError(f"{profile.name} requires profile {needed}, which is not chosen")


def _extend[T](target: list[T], lines: tuple[T, ...]) -> None:
    target.extend(line for line in lines if line not in target)


def _add_ci_steps(target: list[CiStep], steps: tuple[CiStep, ...], profile: str) -> None:
    """Add `profile`'s CI steps; one action given two pins or input sets is an error."""
    for step in steps:
        if step in target:
            continue
        action = _action(step)
        clash = next((known for known in target if _action(known) == action), None)
        if clash is not None:
            raise ValueError(
                f"{profile} ci_setup: {action} is already a CI step with other settings "
                f"({clash.uses}, inputs {dict(clash.inputs)}); a project runs one of each "
                f"action, so give it the same pin and inputs ({step.uses}, inputs "
                f"{dict(step.inputs)})"
            )
        target.append(step)


def _action(step: CiStep) -> str:
    return step.uses.split("@", 1)[0]


def compose(
    chosen: Sequence[Profile], questions: list[Question], size: str, flags: set[str]
) -> Composition:
    """Stack `chosen` profiles into steps, gaps, thresholds and setup lines."""
    _check_requires(chosen)
    wanted = [q for q in questions if _applies(q, size, flags)]
    thresholds: dict[str, Threshold] = {}
    pending: list[tuple[str, Profile]] = []
    gaps: list[tuple[str, str, str]] = []
    for question in wanted:
        for profile in chosen:
            answer = profile.answers.get(question.id)
            if answer is None or not fits(answer.min_size, "full", size):
                continue
            if answer.gap is not None:
                gaps.append((question.id, profile.name, answer.gap))
                continue
            pending.append((question.id, profile))
            if answer.threshold is not None:
                known = thresholds.get(question.id)
                thresholds[question.id] = (
                    answer.threshold if known is None else stricter(known, answer.threshold)
                )
    steps = [_step(qid, profile, thresholds) for qid, profile in pending]
    result = Composition(steps, gaps, thresholds, [], [], [])
    for profile in chosen:
        _extend(result.setup, profile.setup)
        _add_ci_steps(result.ci_setup, profile.ci_setup, profile.name)
        _extend(result.precommit, profile.precommit)
    return result


def _step(qid: str, profile: Profile, thresholds: dict[str, Threshold]) -> Step:
    answer = profile.answers[qid]
    return Step(
        question_id=qid,
        profile=profile.name,
        tool=answer.tool or "",
        command=_fill(answer.command or "", thresholds, f"{profile.name} {qid}"),
        workdir=answer.workdir,
        schedule=answer.schedule,
    )
