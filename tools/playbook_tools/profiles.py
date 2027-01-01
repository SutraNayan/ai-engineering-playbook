"""Profiles: which tool answers each quality question for a language or product.

A profile is a folder holding `profile.toml`, a README (the owner's summary)
and an optional `files/` folder. `load_profile` reads one, `validate_profile`
lists every rule it breaks, `find_profiles` finds them all under a root.

Kinds:
- `language` answers, or records a `gap` for, every profile question that
  always applies, and those of the flag it turns on, if any (see `PROFILE_FLAGS`).
- `product` answers, or records a gap for, the profile questions whose
  `applies_when` matches its product flag (see `PROFILE_FLAGS`; the product
  name is the profile name). It may answer other profile questions too.
- `base` answers nothing. Its tools are listed as `[tools.NAME]` tables with a
  `publisher` record, which is the only thing checked for them.

An answer has `tool`, `command` and `publisher`, plus an optional
`threshold`, `schedule` ("every" by default, or "weekly") and `min_size`
("small" by default, or "full": the answer applies to full projects only, for
a check that needs files only full projects get; refused on a question the
profile must cover for small projects too). A gap has a non-empty `gap`
reason instead.

A profile may also add code folders: `code_roots` (folders whose subfolders
the structure check maps) and `[[folder]]` tables with a `path` and what it
`holds`. `playbook init` merges them into the project's folder map. A path
segment `__package__` stands for the project's Python package name.

A profile may list `guard_rails`: the config files its checks read (for
example `server/pyproject.toml`), as paths from the project root. A change that
edits one is a careful change, so `playbook init` copies them into the
project's map (`[lanes] guard_rails`). Each entry must be a string.

Files: by default everything in `files/` is copied into every project. A
profile whose files differ by size lists `[[files]]` tables instead, each a
`path` (a folder inside the profile) copied into the project root. A
`[[files]]` or `[[folder]]` table may carry `min_size` and `max_size` ("small"
or "full"; the defaults are small and full), so it applies only to project
sizes in that range: `max_size = "small"` means small projects only,
`min_size = "full"` full projects only.

Two lists feed a project's CI and pre-commit files:
- `ci_setup`: CI steps, each one `owner/repo@<40-character commit> # vX`, the
  text that follows `uses:` in the workflow. A step that needs inputs is a
  table instead: `{ uses = "owner/repo@<commit> # vX", with = { name = "value" } }`;
  each input becomes a line under the step's `with:`. Any other key is refused.
  Two profiles may list the same step; giving one action two different pins or
  inputs is an error when the profiles are stacked.
- `precommit`: IDs of questions this profile answers with a tool and a
  command, on the "every" schedule (a weekly check is too slow for every
  commit); each becomes a pre-commit hook running that command. A base
  profile answers nothing, so it lists none (the kit's own hooks are built in).
"""

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, cast, get_args

from playbook_tools.questions import Question

type Direction = Literal["min", "max"]
type Kind = Literal["base", "language", "product"]
type Schedule = Literal["every", "weekly"]
type Size = Literal["small", "full"]

KINDS: tuple[str, ...] = get_args(Kind.__value__)
DIRECTIONS: tuple[str, ...] = get_args(Direction.__value__)
SCHEDULES: tuple[str, ...] = get_args(Schedule.__value__)
SIZES: tuple[str, ...] = get_args(Size.__value__)

# The profiles that turn on a flag: choosing one means the project has screens.
PROFILE_FLAGS: dict[str, str] = dict.fromkeys(
    ("web-app", "nextjs", "astro", "javascript-site"), "screens"
)

# One `uses:` value: an action pinned to a full commit, then its version as a comment.
PINNED_ACTION = re.compile(r"[\w.-]+/[\w./-]+@[0-9a-f]{40} # v\d\S*")
# One input name under a CI step's `with:`.
INPUT_NAME = re.compile(r"[A-Za-z0-9_-]+")


@dataclass(frozen=True)
class Threshold:
    """A number a check must reach (`min`) or stay under (`max`)."""

    value: float
    direction: Direction
    unit: str


@dataclass(frozen=True)
class Answer:
    """One profile's answer to one question: a tool, or a recorded gap."""

    question_id: str
    tool: str | None
    command: str | None
    workdir: str | None
    threshold: Threshold | None
    publisher: str | None
    gap: str | None
    schedule: Schedule = "every"
    min_size: Size = "small"


@dataclass(frozen=True)
class CiStep:
    """One CI step a profile adds: the `uses:` value and its `with:` inputs."""

    uses: str
    inputs: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Folder:
    """One `[[folder]]` a profile adds to the project's map, for sizes min_size to max_size."""

    path: str
    holds: str
    min_size: str = "small"
    max_size: str = "full"


@dataclass(frozen=True)
class Library:
    """One `[[library]]`: a line this profile adds to the project's docs/libraries.md, for sizes
    min_size to max_size. It names what the profile brings, and says what checks it and why."""

    names: tuple[str, ...]
    does: str
    checked_by: str
    why: str
    min_size: str = "small"
    max_size: str = "full"


@dataclass(frozen=True)
class FileSet:
    """A folder of files a profile copies into projects of sizes min_size to max_size."""

    path: Path
    min_size: str = "small"
    max_size: str = "full"


def fits(min_size: str, max_size: str, size: str) -> bool:
    """Whether a project of `size` lies between `min_size` and `max_size`."""
    order = {name: rank for rank, name in enumerate(SIZES)}
    rank = order[size]
    return order.get(min_size, rank) <= rank <= order.get(max_size, rank)


@dataclass(frozen=True)
class Profile:
    """A loaded profile."""

    name: str
    kind: Kind
    summary: str
    requires: tuple[str, ...]
    answers: dict[str, Answer]
    files_dir: Path
    setup: tuple[str, ...]
    ci_setup: tuple[CiStep, ...]
    precommit: tuple[str, ...]
    tools: dict[str, str] = field(default_factory=lambda: {})
    code_roots: tuple[str, ...] = ()
    folders: tuple[Folder, ...] = ()
    file_sets: tuple[FileSet, ...] = ()
    guard_rails: tuple[str, ...] = ()
    libraries: tuple[Library, ...] = ()


def _str_or_none(raw: dict[str, object], key: str) -> str | None:
    value = raw.get(key)
    return value if isinstance(value, str) else None


def _strings(raw: dict[str, object], key: str) -> tuple[str, ...]:
    return tuple(str(item) for item in cast(list[object], raw.get(key, [])))


def _guard_rails(name: str, data: dict[str, object]) -> tuple[str, ...]:
    raw = data.get("guard_rails", [])
    if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):  # pyright: ignore[reportUnknownVariableType]
        raise ValueError(f"{name}: guard_rails must be a list of file paths (strings)")
    return tuple(cast(list[str], raw))


def _threshold(where: str, raw: object) -> Threshold | None:
    if raw is None:
        return None
    table = cast(dict[str, object], raw)
    direction = table.get("direction")
    value = table.get("value")
    if direction not in DIRECTIONS:
        raise ValueError(f"{where}: unknown threshold direction {direction!r}; use min or max")
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{where}: threshold value must be a number")
    return Threshold(float(value), cast(Direction, direction), str(table.get("unit", "")))


def _answer(profile: str, qid: str, raw: dict[str, object]) -> Answer:
    where = f"{profile} {qid}"
    schedule = raw.get("schedule", "every")
    if schedule not in SCHEDULES:
        raise ValueError(f"{where}: unknown schedule {schedule!r}; use every or weekly")
    return Answer(
        question_id=qid,
        tool=_str_or_none(raw, "tool"),
        command=_str_or_none(raw, "command"),
        workdir=_str_or_none(raw, "workdir"),
        threshold=_threshold(where, raw.get("threshold")),
        publisher=_str_or_none(raw, "publisher"),
        gap=_str_or_none(raw, "gap"),
        schedule=cast(Schedule, schedule),
        min_size=cast(Size, _str_or_none(raw, "min_size") or "small"),
    )


def _ci_step(profile: str, raw: object) -> CiStep:
    """One `ci_setup` entry: a `uses:` string, or a table with `uses` and `with`."""
    if not isinstance(raw, dict):
        return CiStep(str(raw))
    table = cast(dict[str, object], raw)
    uses = str(table.get("uses", ""))
    unknown = sorted(set(table) - {"uses", "with"})
    if unknown:
        raise ValueError(
            f"{profile} ci_setup {uses!r}: unknown key {unknown[0]!r}; use uses and with"
        )
    inputs = table.get("with", {})
    if not isinstance(inputs, dict):
        raise ValueError(f"{profile} ci_setup {uses!r}: with must be a table of inputs")
    pairs = cast(dict[str, object], inputs).items()
    wrong = [name for name, value in pairs if not isinstance(value, str)]
    if wrong:
        raise ValueError(f"{profile} ci_setup {uses!r}: input {wrong[0]} must be a string")
    return CiStep(uses, tuple((name, str(value)) for name, value in pairs))


def load_profile(directory: Path) -> Profile:
    """Read `directory/profile.toml`; raise ValueError for a malformed file."""
    data = tomllib.loads((directory / "profile.toml").read_text(encoding="utf-8"))
    name = _str_or_none(data, "name")
    if not name:
        raise ValueError(f"{directory}: name is missing")
    kind = data.get("kind")
    if kind not in KINDS:
        raise ValueError(f"{name}: unknown kind {kind!r}; use one of {', '.join(KINDS)}")
    summary_file = directory / (_str_or_none(data, "summary") or "README.md")
    if not summary_file.is_file():
        raise ValueError(f"{name}: summary file {summary_file.name} is missing")
    raw_answers = cast(dict[str, dict[str, object]], data.get("answers", {}))
    raw_tools = cast(dict[str, dict[str, object]], data.get("tools", {}))
    raw_folders = cast(list[dict[str, object]], data.get("folder", []))
    raw_sets = cast(list[dict[str, object]], data.get("files", [{"path": "files"}]))
    raw_libraries = cast(list[dict[str, object]], data.get("library", []))
    return Profile(
        name=name,
        kind=cast(Kind, kind),
        summary=summary_file.read_text(encoding="utf-8"),
        requires=_strings(data, "requires"),
        answers={qid: _answer(name, qid, raw) for qid, raw in raw_answers.items()},
        files_dir=directory / "files",
        setup=_strings(data, "setup"),
        ci_setup=tuple(_ci_step(name, raw) for raw in cast(list[object], data.get("ci_setup", []))),
        precommit=_strings(data, "precommit"),
        tools={tool: _str_or_none(raw, "publisher") or "" for tool, raw in raw_tools.items()},
        code_roots=_strings(data, "code_roots"),
        folders=tuple(
            Folder(
                _str_or_none(raw, "path") or "",
                _str_or_none(raw, "holds") or "",
                *_size_range(raw),
            )
            for raw in raw_folders
        ),
        file_sets=tuple(
            FileSet(directory / (_str_or_none(raw, "path") or "").strip(), *_size_range(raw))
            for raw in raw_sets
        ),
        guard_rails=_guard_rails(name, data),
        libraries=tuple(
            Library(
                _strings(raw, "names"),
                _str_or_none(raw, "does") or "",
                _str_or_none(raw, "checked_by") or "",
                _str_or_none(raw, "why") or "",
                *_size_range(raw),
            )
            for raw in raw_libraries
        ),
    )


def _size_range(raw: dict[str, object]) -> tuple[str, str]:
    return (_str_or_none(raw, "min_size") or "small", _str_or_none(raw, "max_size") or "full")


def _blank(value: str | None) -> bool:
    return value is None or not value.strip()


def _check_answer(profile: str, answer: Answer) -> list[str]:
    where = f"{profile} {answer.question_id}"
    errors: list[str] = []
    if answer.min_size not in SIZES:
        errors.append(f"{where}: unknown min_size {answer.min_size!r}; use {' or '.join(SIZES)}")
    if answer.gap is not None:
        if _blank(answer.gap):
            errors.append(f"{where}: gap needs a reason")
        return errors
    return errors + [
        f"{where}: {label} is missing"
        for label, value in (
            ("tool", answer.tool),
            ("command", answer.command),
            ("publisher", answer.publisher),
        )
        if _blank(value)
    ]


def _required(profile: Profile, questions: list[Question]) -> tuple[list[str], list[str]]:
    """Return (errors, IDs this profile must answer or gap)."""
    flag = PROFILE_FLAGS.get(profile.name)
    if profile.kind == "language":
        when = {"always", flag}
        return [], [q.id for q in questions if q.applies_when in when and _by_profile(q)]
    if flag is None:
        known = "web-app"
        return [f"{profile.name}: unknown product name; known products: {known}"], []
    return [], [q.id for q in questions if q.applies_when == flag and _by_profile(q)]


def _by_profile(question: Question) -> bool:
    return question.answered_by == "profile"


def _hook_and_ci_errors(profile: Profile) -> list[str]:
    """Problems with the `precommit` and `ci_setup` lists."""
    errors = [
        f"{profile.name} precommit {qid}: not a question this profile answers with a tool"
        " and a command"
        for qid in profile.precommit
        if (answer := profile.answers.get(qid)) is None
        or answer.gap is not None
        or _blank(answer.tool)
        or _blank(answer.command)
    ]
    errors += [
        f"{profile.name} precommit {qid}: its check runs weekly, too slow for every commit"
        for qid in profile.precommit
        if (answer := profile.answers.get(qid)) is not None and answer.schedule == "weekly"
    ]
    for step in profile.ci_setup:
        errors += _ci_step_errors(profile.name, step)
    return errors


def _ci_step_errors(profile: str, step: CiStep) -> list[str]:
    where = f"{profile} ci_setup {step.uses!r}"
    errors: list[str] = []
    if PINNED_ACTION.fullmatch(step.uses) is None:
        errors.append(f"{where}: not pinned; write owner/repo@<40-character commit> # vX")
    for name, value in step.inputs:
        if INPUT_NAME.fullmatch(name) is None:
            errors.append(f"{where}: input name {name!r} may hold only letters, digits, - and _")
        elif _breaks(value):
            errors.append(f"{where}: input {name} holds a line break")
    return errors


def _breaks(value: str) -> bool:
    return any(char in value for char in "\n\r")


def _size_errors(where: str, min_size: str, max_size: str) -> list[str]:
    errors = [
        f"{where}: unknown {label} {value!r}; use {' or '.join(SIZES)}"
        for label, value in (("min_size", min_size), ("max_size", max_size))
        if value not in SIZES
    ]
    if not errors and SIZES.index(min_size) > SIZES.index(max_size):
        errors.append(f"{where}: min_size {min_size} is above max_size {max_size}")
    return errors


def _folder_errors(profile: Profile) -> list[str]:
    errors: list[str] = []
    for number, folder in enumerate(profile.folders, start=1):
        where = f"{profile.name} folder {folder.path or f'#{number}'}"
        if _blank(folder.path):
            errors.append(f"{where}: path is missing")
        elif _blank(folder.holds):
            errors.append(f"{where}: holds is missing")
        errors += _size_errors(where, folder.min_size, folder.max_size)
    for number, file_set in enumerate(profile.file_sets, start=1):
        where = f"{profile.name} files #{number}"
        if file_set.path == profile.files_dir.parent:
            errors.append(f"{where}: path is missing")
        errors += _size_errors(where, file_set.min_size, file_set.max_size)
    return errors


def _library_errors(profile: Profile) -> list[str]:
    """A profile brings no language or library without saying what checks it, and why."""
    errors: list[str] = []
    for number, library in enumerate(profile.libraries, start=1):
        where = f"{profile.name} library {library.names[0] if library.names else f'#{number}'}"
        answers = {"does": library.does, "checked_by": library.checked_by, "why": library.why}
        if not library.names:
            errors.append(f"{where}: names is missing")
        errors += [f"{where}: {key} is missing" for key, text in answers.items() if _blank(text)]
        if any(_breaks(text) or "|" in text for text in (*library.names, *answers.values())):
            errors.append(f"{where}: a bar or a line break would break the table")
        errors += _size_errors(where, library.min_size, library.max_size)
    return errors


def validate_profile(profile: Profile, questions: list[Question]) -> list[str]:
    """List every rule `profile` breaks; an empty list means it is valid."""
    errors = [
        f"{profile.name} {tool}: publisher record is missing"
        for tool, publisher in profile.tools.items()
        if _blank(publisher)
    ]
    errors += _folder_errors(profile)
    errors += _library_errors(profile)
    errors += _hook_and_ci_errors(profile)
    if profile.kind == "base":
        errors += [
            f"{profile.name} {qid}: a base profile answers nothing" for qid in profile.answers
        ]
        return errors
    known = {q.id: q for q in questions}
    for qid, answer in profile.answers.items():
        if qid not in known:
            errors.append(f"{profile.name} {qid}: unknown question")
        elif not _by_profile(known[qid]):
            errors.append(f"{profile.name} {qid}: not answered by a profile")
        else:
            errors += _check_answer(profile.name, answer)
    more, required = _required(profile, questions)
    errors += more
    errors += [
        f"{profile.name} {qid}: min_size full leaves small projects with neither an answer"
        " nor a gap, but this profile must cover the question for them; drop min_size"
        for qid in required
        if (answer := profile.answers.get(qid)) is not None
        and answer.min_size == "full"
        and known[qid].min_size == "small"
    ]
    errors += [
        f"{profile.name} {qid}: needs an answer or a gap"
        for qid in required
        if qid not in profile.answers
    ]
    return errors


def find_profiles(root: Path) -> dict[str, Profile]:
    """Load every `profile.toml` below `root`, keyed by profile name."""
    found: dict[str, Profile] = {}
    for path in sorted(root.rglob("profile.toml")):
        profile = load_profile(path.parent)
        if profile.name in found:
            raise ValueError(f"{profile.name}: duplicate profile name (also at {path.parent})")
        found[profile.name] = profile
    return found
