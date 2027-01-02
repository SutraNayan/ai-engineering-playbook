"""`playbook init`: make a new project folder from the templates and profiles.

Which template files a project gets comes from two lists: the fixed places in
`playbook/fixed-places.toml`, and `templates/project/manifest.toml` for every
other template file. Each entry has a `min_size` and an `applies_when`. The
new project holds copies only, so it never depends on the playbook repo.

Each chosen profile's files are copied in too (its `files/` folder, or the
`[[files]]` folders that fit the project's size), with the same rules as the
templates (`.tmpl` files are filled in, others copied byte for byte). A
path segment `__package__`, in those files and in the profile's code roots,
folders, commands and working folders, becomes the Python package name made
from the project's name (see `package_name`). The profile's folders that fit
the size join the folder map, the map in `AGENTS.md` and the architecture document's table.

`init` refuses any folder that holds anything other than `.git`, a Mac's
`.DS_Store` and Claude Code's `.claude/settings.local.json` (both of which the
project's `.gitignore` leaves out), and changes nothing in it; existing
projects go through `playbook audit` instead. Every
problem (an unknown profile, an invalid profile, a missing template value, a
profile file that clashes with another file) is found before the first file is
written.
"""

import argparse
import json
import keyword
import re
import shlex
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from playbook_tools.compose import Composition, Step, compose
from playbook_tools.fixed_places import FixedPlace, load_fixed_places
from playbook_tools.generated import find_root
from playbook_tools.profiles import (
    PROFILE_FLAGS,
    FileSet,
    Folder,
    Profile,
    Threshold,
    find_profiles,
    fits,
    load_profile,
    validate_profile,
)
from playbook_tools.questions import Question, load_questions
from playbook_tools.render import output_path, plan_tree, template_files, write_tree

if TYPE_CHECKING:
    from playbook_tools.cli import Subparsers

type Size = Literal["small", "full"]

FLAGS: tuple[str, ...] = ("screens", "ai-agent", "runs-live")
SIZES: tuple[str, ...] = ("small", "full")
BASE = Path("base") / "common"
MANIFEST = "manifest.toml"
NEXT_STEPS = "## Next steps"
PACKAGE = "__package__"

# What each top-level folder holds, for `.playbook/map.toml`.
FOLDER_HOLDS: dict[str, str] = {
    ".agents": (
        "The Antigravity rule that points to AGENTS.md, the playbook's skills"
        " and the Antigravity workflows"
    ),
    ".claude": "Claude Code project settings: the skills it may use without asking",
    ".codex": "Codex project settings",
    ".gemini": "Gemini CLI settings that point it at AGENTS.md",
    ".github": "Continuous integration and dependency update settings",
    ".playbook": "Settings the playbook's checks read, such as the folder map",
    "docs": (
        "The project's documents: the setup guide, the quality statement and,"
        " in a full project, the seven steps and decisions"
    ),
    "scripts": "Scripts you run by hand or in CI, such as the check script",
}

# The Claude Code skills each project may use without asking, taken from the
# playbook's skills map (playbook/05-skills-map.md), by the flag that needs them.
CLAUDE_SKILLS: dict[str, tuple[str, ...]] = {
    "always": (
        "superpowers:brainstorming",
        "superpowers:writing-plans",
        "superpowers:executing-plans",
        "superpowers:subagent-driven-development",
        "superpowers:test-driven-development",
        "superpowers:verification-before-completion",
        "superpowers:systematic-debugging",
        "superpowers:requesting-code-review",
        "superpowers:receiving-code-review",
        "security-review",
        "superpowers:finishing-a-development-branch",
    ),
    "screens": ("frontend-design", "playwright-best-practices"),
    "runs-live": ("engineering:deploy-checklist", "engineering:incident-response"),
}


@dataclass(frozen=True)
class InitOptions:
    """What `init_project` needs to make a project."""

    target: Path
    name: str
    owner: str
    size: Size
    languages: list[str]
    products: list[str]
    flags: set[str]
    playbook_root: Path


class TargetNotEmpty(Exception):  # noqa: N818 (the name is set by the plan)
    """The target folder already holds something other than what counts as empty."""


# What a folder may hold and still count as empty: `.git`, the file a Mac's Finder
# drops, and the local settings file Claude Code writes when the folder is opened in it.
EMPTY_ENOUGH_FILES = (".DS_Store",)
CLAUDE_FOLDER = ".claude"
CLAUDE_LOCAL = "settings.local.json"


def _not_empty(target: Path) -> list[str]:
    """What `target` holds beyond what counts as empty, as paths relative to it."""
    found: list[str] = []
    for path in target.iterdir():
        if path.name == ".git" or (path.name in EMPTY_ENOUGH_FILES and path.is_file()):
            continue
        if path.name == CLAUDE_FOLDER and path.is_dir() and not path.is_symlink():
            found += [
                f"{CLAUDE_FOLDER}/{inner.name}"
                for inner in path.iterdir()
                if not (inner.name == CLAUDE_LOCAL and inner.is_file())
            ]
            continue
        found.append(path.name)
    return sorted(found)


def check_target(target: Path) -> None:
    """Raise TargetNotEmpty unless `target` is missing or holds only what counts as empty:
    `.git`, `.DS_Store` and `.claude/settings.local.json`."""
    advice = "init only fills an empty folder; for an existing project use `playbook audit`"
    if target.exists() and not target.is_dir():
        raise TargetNotEmpty(f"{target} is a file, not a folder; {advice}")
    if not target.exists():
        return
    found = _not_empty(target)
    if found:
        shown = ", ".join(found[:5]) + (", ..." if len(found) > 5 else "")
        raise TargetNotEmpty(f"{target} already holds {shown}; {advice}")


# Package names a project's own package may not take: the files and folders beside it.
# `boundaries` is server/boundaries.py, the import-linter contracts of a full project:
# a package of that name would be imported in its place and the CQ-8 and CQ-9 checks
# could not load.
TAKEN_NAMES = frozenset({"tests", "mutants", "boundaries"})


def package_name(name: str) -> str:
    """The Python package name for a project: lowercase, each run of other characters
    turned into `_`, no `_` at either end, and `p_` before a leading digit.

    Raise ValueError when nothing usable is left, or the result is a Python keyword,
    a standard library module, or the name of a file or folder beside the package.
    """
    package = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    if package[:1].isdigit():
        package = f"p_{package}"
    if not package:
        reason = "it has no letters or digits"
    elif keyword.iskeyword(package):
        reason = f"{package} is a Python keyword"
    elif package in sys.stdlib_module_names:
        reason = f"{package} is already a module in Python's standard library"
    elif package in TAKEN_NAMES:
        reason = f"{package} is already the name of a file or folder beside the package"
    else:
        return package
    raise ValueError(
        f"cannot make a Python package name from the project name {name!r}: {reason}; "
        "choose a different --name"
    )


def _swap(text: str | None, package: str) -> str | None:
    return None if text is None else text.replace(PACKAGE, package)


def _with_package(profile: Profile, package: str) -> Profile:
    """`profile` with `__package__` in its code roots, folders, commands and workdirs swapped."""
    answers = {
        qid: replace(
            answer,
            command=_swap(answer.command, package),
            workdir=_swap(answer.workdir, package),
        )
        for qid, answer in profile.answers.items()
    }
    return replace(
        profile,
        answers=answers,
        code_roots=tuple(root.replace(PACKAGE, package) for root in profile.code_roots),
        folders=tuple(Folder(f.path.replace(PACKAGE, package), f.holds) for f in profile.folders),
    )


def _needs_package(profile: Profile) -> bool:
    texts = [*profile.code_roots, *(f.path for f in profile.folders)]
    texts += [a.command or "" for a in profile.answers.values()]
    texts += [a.workdir or "" for a in profile.answers.values()]
    return bool(_file_dirs(profile)) or any(PACKAGE in text for text in texts)


def _file_dirs(profile: Profile) -> list[Path]:
    """The folders of files this profile copies in (already chosen for the size)."""
    return [file_set.path for file_set in profile.file_sets if file_set.path.is_dir()]


def _shipped(file_sets: Sequence[FileSet]) -> set[str]:
    """The project paths these file sets write (before any `__package__` swap)."""
    return {
        output_path(relative).as_posix()
        for file_set in file_sets
        if file_set.path.is_dir()
        for relative in template_files(file_set.path)
    }


def _for_size(profile: Profile, size: str) -> Profile:
    """`profile` with only the folders, file sets and guard rails that apply to `size`."""
    kept = tuple(s for s in profile.file_sets if fits(s.min_size, s.max_size, size))
    left_out = _shipped([s for s in profile.file_sets if s not in kept]) - _shipped(kept)
    return replace(
        profile,
        folders=tuple(f for f in profile.folders if fits(f.min_size, f.max_size, size)),
        file_sets=kept,
        guard_rails=tuple(path for path in profile.guard_rails if path not in left_out),
    )


def _package(name: str, chosen: list[Profile]) -> str:
    """The package name, or "" when no chosen profile needs one and none can be made."""
    try:
        return package_name(name)
    except ValueError:
        if any(_needs_package(p) for p in chosen):
            raise
        return ""


def _applies(min_size: str, applies_when: str, size: str, flags: set[str]) -> bool:
    size_ok = min_size == "small" or size == "full"
    return size_ok and (applies_when == "always" or applies_when in flags)


def load_rules(playbook_root: Path) -> dict[str, FixedPlace]:
    """The rule for every project file: fixed places plus the template manifest."""
    places = load_fixed_places(playbook_root / "playbook" / "fixed-places.toml")
    extra = load_fixed_places(playbook_root / "templates" / "project" / MANIFEST)
    rules = {p.path: p for p in places}
    for place in extra:
        if place.path in rules:
            raise ValueError(f"{place.path}: listed in both fixed-places.toml and {MANIFEST}")
        rules[place.path] = place
    return rules


def _check_options(opts: InitOptions) -> None:
    if opts.size not in SIZES:
        raise ValueError(f"unknown size {opts.size!r}; use small or full")
    unknown = sorted(opts.flags - set(FLAGS))
    if unknown:
        raise ValueError(f"unknown flag {', '.join(unknown)}; use {', '.join(FLAGS)}")
    for option, names in (("--language", opts.languages), ("--product", opts.products)):
        twice = sorted({name for name in names if names.count(name) > 1})
        if twice:
            raise ValueError(f"{option} {', '.join(twice)} is given more than once; give it once")


def _pick(found: dict[str, Profile], name: str, kind: str) -> Profile:
    profile = found.get(name)
    if profile is None:
        known = ", ".join(sorted(n for n, p in found.items() if p.kind == kind)) or "none"
        raise ValueError(f"no {kind} profile named {name}; known: {known}")
    if profile.kind != kind:
        raise ValueError(f"{name} is a {profile.kind} profile, not a {kind} profile")
    return profile


def choose_profiles(opts: InitOptions, questions: list[Question]) -> list[Profile]:
    """Load base/common plus the chosen profiles; raise ValueError listing any problems."""
    profiles_root = opts.playbook_root / "profiles"
    base_dir = profiles_root / BASE
    if not (base_dir / "profile.toml").is_file():
        raise ValueError(f"the base profile base/common is missing (looked in {base_dir})")
    found = find_profiles(profiles_root)
    chosen = [load_profile(base_dir)]
    chosen += [_pick(found, name, "language") for name in opts.languages]
    chosen += [_pick(found, name, "product") for name in opts.products]
    problems = [problem for p in chosen for problem in validate_profile(p, questions)]
    if problems:
        raise ValueError("the chosen profiles have problems:\n" + "\n".join(problems))
    return chosen


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def _threshold(threshold: Threshold) -> str:
    word = "at least" if threshold.direction == "min" else "at most"
    return f"{word} {threshold.value:g} {threshold.unit}".rstrip()


def _profile_answer(question: Question, comp: Composition) -> str:
    parts = [
        f"{s.tool} ({s.profile}{', weekly' if s.schedule == 'weekly' else ''})"
        for s in comp.steps
        if s.question_id == question.id
    ]
    parts += [f"gap: {reason} ({who})" for qid, who, reason in comp.gaps if qid == question.id]
    if not parts:
        return "gap: nothing answers this yet"
    threshold = comp.thresholds.get(question.id)
    if threshold is not None:
        parts.append(f"threshold: {_threshold(threshold)}")
    return "; ".join(parts)


# The QUALITY.md wording for kit questions whose answer is more than "built into the kit".
KIT_ANSWERS: dict[str, str] = {
    "EN-3": (
        "a pre-push hook, installed by `scripts/setup`, refuses a push to `main`;"
        " `AGENTS.md` forbids it; changes reach `main` only through `scripts/merge`"
    ),
    "EN-6": (
        "`scripts/setup` switches it on where GitHub allows it (private repos need GitHub Pro)"
        ' and notes the outcome under "Notes from setup" below'
    ),
}

# Extra words added to a question's row, whatever answers it.
ROW_NOTES: dict[str, str] = {
    "SE-3": (
        "automatic update requests for packages are off (playbook ADR-0014); Dependabot"
        " proposes updates for CI actions and hooks only"
    ),
}


def how_checked(question: Question, comp: Composition) -> str:
    """Plain words for how one question is answered in this project."""
    if question.answered_by == "kit":
        text = KIT_ANSWERS.get(question.id, "built into the kit")
    elif question.answered_by == "review":
        text = "checked in review"
    elif question.answered_by == "document":
        text = f"written in `{question.document}`"
    else:
        text = _profile_answer(question, comp)
    note = ROW_NOTES.get(question.id)
    return text if note is None else f"{text}; {note}"


def quality_rows(questions: list[Question], comp: Composition, size: str, flags: set[str]) -> str:
    """One table row per question that applies to this size and these flags."""
    rows = [
        f"| {q.id} | {_cell(q.text)} | {_cell(how_checked(q, comp))} |"
        for q in questions
        if _applies(q.min_size, q.applies_when, size, flags)
    ]
    return "\n".join(rows)


def _and(words: Sequence[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


# What `scripts/check` checks, by question, for the opening statement of QUALITY.md.
CHECKED_FOR: tuple[tuple[str, str], ...] = (
    ("CQ-1", "style"),
    ("CQ-3", "types"),
    ("RE-2", "tests with a coverage floor"),
)


def trust_statement(
    questions: list[Question], comp: Composition, opts: "InitOptions", rows: str
) -> str:
    """The first lines of QUALITY.md: sentences the owner can say out loud, each naming
    the questions that back it, and only those this project can back."""
    applies = {
        q.id for q in questions if _applies(q.min_size, q.applies_when, opts.size, opts.flags)
    }
    stepped = {step.question_id for step in comp.steps}
    checked = [(qid, label) for qid, label in CHECKED_FOR if qid in stepped] + [("SE-1", "secrets")]
    lines = [
        "Pre-commit hooks check each commit on the computer, and CI runs one command,"
        " `scripts/check`, on every pull request (EN-1, EN-2).",
        f"It checks {_and([label for _, label in checked])}"
        f" ({', '.join(qid for qid, _ in checked)}).",
    ]
    if "RE-3" in stepped:
        lines.append("A mutation test checks that the tests catch planted bugs (RE-3).")
    if {"EN-3", "EN-4"} <= applies:
        lines.append(
            "AI agents never push to `main`: a pre-push hook refuses it, and changes merge only"
            " through `scripts/merge`, which refuses failing checks, after"
            f' {opts.owner} says "merge" (EN-3, EN-4).'
        )
    if "gap: " in rows:
        lines.append('What is not covered, and why, is in the rows below marked "gap".')
    else:
        lines.append("Every question that applies here has a check, a document or a review.")
    if "EX-1" in applies:
        lines.append("CI runs `scripts/setup` on a clean machine for every pull request (EX-1).")
    return "\n".join(f"- {line}" for line in lines)


def map_folders(outputs: Sequence[str], chosen: Sequence[Profile]) -> list[Folder]:
    """Every folder for the map: each top-level folder written, plus the profiles' folders.

    A top-level folder is described by the kit (`FOLDER_HOLDS`) or by a profile's
    `[[folder]]`; a profile folder must hold at least one written file.
    """
    described = dict(FOLDER_HOLDS)
    added: list[str] = []
    for folder in (f for profile in chosen for f in profile.folders):
        path = folder.path.strip("/")
        if path not in described:
            described[path] = folder.holds
            added.append(path)
    tops = {path.split("/")[0] for path in outputs if "/" in path}
    missing = sorted(top for top in tops if top not in described)
    if missing:
        raise ValueError(f"no map description for folder {', '.join(missing)}")
    empty = [path for path in added if not any(o.startswith(f"{path}/") for o in outputs)]
    if empty:
        raise ValueError(f"profile folder {', '.join(empty)} would hold no file")
    return [Folder(path, described[path]) for path in sorted(tops | set(added))]


def _folders(folders: Sequence[Folder]) -> str:
    """The `[[folder]]` tables for `.playbook/map.toml`."""
    tables = [
        f"[[folder]]\npath = {json.dumps(f.path)}\nholds = {json.dumps(f.holds)}" for f in folders
    ]
    return "\n\n".join(tables)


def _map_list(folders: Sequence[Folder]) -> str:
    """The same folders as `.playbook/map.toml`, as a list for `AGENTS.md`."""
    return "\n".join(f"- `{f.path}/`: {f.holds}" for f in folders)


def _folder_rows(folders: Sequence[Folder]) -> str:
    """One "where things live" table row per mapped folder, for the architecture doc."""
    return "\n".join(f"| `{f.path}/` | {_cell(f.holds)} |" for f in folders)


def _library_rows(chosen: Sequence[Profile], size: str) -> str:
    """The lines of docs/libraries.md: what the chosen profiles bring, each with its checks."""
    rows = [
        f"| {', '.join(f'`{name}`' for name in library.names)} | {library.does}"
        f" | {library.checked_by} | {library.why} | at the start |"
        for profile in chosen
        for library in profile.libraries
        if fits(library.min_size, library.max_size, size)
    ]
    return "".join(f"\n{row}" for row in rows)


def _code_roots(chosen: Sequence[Profile]) -> str:
    """The `code_roots` list for `.playbook/map.toml`, as a TOML array."""
    return json.dumps(list(dict.fromkeys(r for profile in chosen for r in profile.code_roots)))


CAREFUL_KEYS: tuple[str, ...] = (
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


def _lanes_block(chosen: Sequence[Profile]) -> str:
    """The `[lanes]` tables for `.playbook/map.toml`: lists empty, guard rails from profiles."""
    rails = list(dict.fromkeys(path for profile in chosen for path in profile.guard_rails))
    lines = [
        "[lanes]",
        "# Filled in at project start with the owner (the start-a-project skill), then confirmed.",
        "# Until the owner agrees, leave confirmed_by_owner empty: the structure check fails.",
        "# core: where the main rules live; a change there is never quick.",
        "# guard_rails: config files the checks read (from the profiles); editing one is careful.",
        "# [lanes.careful]: the files of each risky area. An empty list is fine once the owner",
        "# has confirmed this project has none.",
        "# How a pattern matches a path:",
        "#   - ending in / : everything under that folder (db/migrations/);",
        "#   - no / at all : a file name in any folder (*.sql);",
        "#   - anything else: the whole path, and * also crosses folders (server/*/pay.py).",
        "# A pattern may not start with / or contain .. (it must stay inside the project).",
        'confirmed_by_owner = ""',
        "core = []",
        f"guard_rails = {json.dumps(rails)}",
        "",
        "[lanes.careful]",
        *(f"{key} = []" for key in CAREFUL_KEYS),
    ]
    return "\n".join(lines)


def _claude_allow(flags: set[str]) -> str:
    keys = ["always", *(flag for flag in FLAGS if flag in flags)]
    names = [name for key in keys for name in CLAUDE_SKILLS.get(key, ())]
    return ",\n".join(" " * 6 + json.dumps(f"Skill({name})") for name in names)


def _doc_links(rules: dict[str, FixedPlace], outputs: Sequence[str]) -> str:
    written = set(outputs)
    lines = [
        f"- [{path}]({path}): {rule.holds}"
        for path, rule in rules.items()
        if path in written and path != "README.md" and not rule.path.startswith(".")
    ]
    return "\n".join(lines)


def _breaks_line(value: str | None) -> bool:
    return value is not None and any(char in value for char in "\t\n\r")


def _check_data(chosen: list[Profile]) -> None:
    """Refuse a command, tool, folder or setup line that would break a one-line data entry."""
    problems = [
        f"{profile.name} {qid}: the {label} holds a tab or a line break"
        for profile in chosen
        for qid, answer in profile.answers.items()
        for label, value in (
            ("command", answer.command),
            ("tool", answer.tool),
            ("workdir", answer.workdir),
        )
        if _breaks_line(value)
    ]
    problems += [
        f"{profile.name} setup: the line {line!r} holds a tab or a line break"
        for profile in chosen
        for line in profile.setup
        if _breaks_line(line)
    ]
    if problems:
        problems.append("scripts/check and scripts/setup read one entry per line; split it up")
        raise ValueError("\n".join(problems))


def _checks_tsv(comp: Composition) -> str:
    """`.playbook/checks.tsv`: id, tool, schedule, workdir, command per step, tab-separated."""
    return "\n".join(
        "\t".join((s.question_id, s.tool, s.schedule, s.workdir or "", s.command))
        for s in comp.steps
    )


def _ci_steps(comp: Composition) -> str:
    """The CI steps the profiles add, one `uses:` line each, for `.github/workflows/ci.yml`."""
    indent = " " * 6
    if not comp.ci_setup:
        return f"{indent}# No profile adds a CI step."
    lines = [f"{indent}# Steps the profiles add (each pinned to a commit in its profile):"]
    for step in comp.ci_setup:
        lines.append(f"{indent}- uses: {step.uses}")
        if step.inputs:
            lines.append(f"{indent}  with:")
            lines += [f"{indent}    {name}: {json.dumps(value)}" for name, value in step.inputs]
    return "\n".join(lines)


def _hook_entry(step: Step) -> str:
    """The pre-commit `entry` for a step: bash runs its command, in its workdir if it has one."""
    command = step.command
    if step.workdir:
        command = f"cd {shlex.quote(step.workdir)} && {command}"
    return f"bash -c {shlex.quote(command)}"


def _precommit_hooks(chosen: list[Profile], comp: Composition) -> str:
    """One local pre-commit hook per step whose profile lists its question in `precommit`."""
    listed = {(p.name, qid) for p in chosen for qid in p.precommit}
    indent = " " * 6
    hooks: list[str] = []
    for step in comp.steps:
        if (step.profile, step.question_id) not in listed:
            continue
        hook_id = f"{step.question_id.lower()}-{step.profile}"
        name = f"{step.question_id} {step.tool} ({step.profile})"
        hooks.append(
            f"{indent}- id: {json.dumps(hook_id)}\n"
            f"{indent}  name: {json.dumps(name)}\n"
            f"{indent}  entry: {json.dumps(_hook_entry(step))}\n"
            f"{indent}  language: system\n"
            f"{indent}  pass_filenames: false\n"
            f"{indent}  always_run: true"
        )
    if not hooks:
        return f"{indent}# No profile adds a hook."
    return "\n".join(hooks)


def _setup_lines(comp: Composition) -> str:
    if not comp.setup:
        return "No profile adds a setup command yet."
    return "\n".join(f"- `{line}`" for line in comp.setup)


@dataclass(frozen=True)
class _Plan:
    """What init has worked out before it renders a file."""

    chosen: list[Profile]
    comp: Composition
    rules: dict[str, FixedPlace]
    outputs: list[str]
    package: str


def _values(opts: InitOptions, questions: list[Question], plan: _Plan) -> dict[str, str]:
    full = opts.size == "full"
    comp = plan.comp
    rows = quality_rows(questions, comp, opts.size, opts.flags)
    folders = map_folders(plan.outputs, plan.chosen)
    version = (opts.playbook_root / "VERSION").read_text(encoding="utf-8").strip()
    built = "Slice 0 (Foundations) not built yet" if full else "nothing built yet"
    architecture = (
        ' The full code tree and its "where things live" table are in `docs/03-architecture.md`.'
    )
    return {
        "name": opts.name,
        "owner": opts.owner,
        "version": version,
        "status": f"just started from playbook {version}; {built}.",
        "size_text": "full project" if full else "small tool",
        "flags_text": ", ".join(f for f in FLAGS if f in opts.flags) or "none",
        "package": plan.package,
        "profiles": ", ".join(p.name for p in plan.chosen),
        "quality_rows": rows,
        "trust_statement": trust_statement(questions, comp, opts, rows),
        "code_roots": _code_roots(plan.chosen),
        "library_rows": _library_rows(plan.chosen, opts.size),
        "lanes": _lanes_block(plan.chosen),
        "folders": _folders(folders),
        "map_list": _map_list(folders),
        "folder_rows": _folder_rows(folders),
        "claude_allow": _claude_allow(opts.flags),
        "doc_links": _doc_links(plan.rules, plan.outputs),
        "profile_setup": _setup_lines(comp),
        "checks_tsv": _checks_tsv(comp),
        "setup_txt": "\n".join(comp.setup),
        "ci_steps": _ci_steps(comp),
        "precommit_hooks": _precommit_hooks(plan.chosen, comp),
        "map_note": "`.playbook/map.toml` lists each top-level folder, and each folder inside "
        "the code roots, with what it holds. "
        "Keep it current when you add a folder." + (architecture if full else ""),
        "read_more": "\n2. `docs/adr/README.md`: what was already decided, and why."
        "\n3. `docs/07-build-plan.md`: what is being built now."
        if full
        else "",
        "other_problem": "Write it in `docs/backlog.md` and tell the owner."
        if full
        else "Tell the owner.",
        "first_step": "start step 1 in `docs/01-mental-model.md`"
        if full
        else "answer the five questions in `README.md`",
        "questions_note": "Step 1, `docs/01-mental-model.md`, answers them in full."
        if full
        else "Answer them here, before any code is written.",
    }


def init_project(opts: InitOptions) -> list[Path]:
    """Make the project in `opts.target`; return the files written.

    Some profiles turn on a flag (see `PROFILE_FLAGS`): `web-app`, `nextjs`, `astro` and
    `javascript-site` mean `screens`.
    """
    _check_options(opts)
    chosen_names = [*opts.languages, *opts.products]
    implied = {PROFILE_FLAGS[p] for p in chosen_names if p in PROFILE_FLAGS}
    opts = replace(opts, flags=opts.flags | implied)
    check_target(opts.target)
    questions = load_questions(opts.playbook_root / "playbook" / "questions.toml")
    loaded = [_for_size(profile, opts.size) for profile in choose_profiles(opts, questions)]
    package = _package(opts.name, loaded)
    chosen = [_with_package(profile, package) for profile in loaded]
    _check_data(chosen)
    comp = compose(chosen, questions, opts.size, opts.flags)
    rules = load_rules(opts.playbook_root)
    src = opts.playbook_root / "templates" / "project"

    def include(relative: Path) -> bool:
        if relative == Path(MANIFEST):
            return False
        out = output_path(relative).as_posix()
        rule = rules.get(out)
        if rule is None:
            raise ValueError(f"template {relative} has no entry in fixed-places.toml or {MANIFEST}")
        return _applies(rule.min_size, rule.applies_when, opts.size, opts.flags)

    outputs = [output_path(r).as_posix() for r in template_files(src) if include(r)]
    outputs += _profile_outputs(chosen, package, outputs)
    plan = _Plan(chosen, comp, rules, outputs, package)
    values = _values(opts, questions, plan)
    planned = plan_tree(src, values, include)
    for folder in (folder for profile in chosen for folder in _file_dirs(profile)):
        planned += plan_tree(folder, values, _every, _renamer(package))
    return write_tree(opts.target, planned)


def _every(_relative: Path) -> bool:
    return True


def _renamer(package: str) -> Callable[[Path], Path]:
    """Turn each `__package__` segment of a path into the package name."""

    def rename(relative: Path) -> Path:
        return Path(*(package if part == PACKAGE else part for part in relative.parts))

    return rename


def _profile_outputs(chosen: list[Profile], package: str, taken: list[str]) -> list[str]:
    """The paths each profile's files are written to; raise ValueError on a clash."""
    seen = {path: "the templates" for path in taken}
    found: list[str] = []
    rename = _renamer(package)
    for profile in chosen:
        for relative in (r for folder in _file_dirs(profile) for r in template_files(folder)):
            path = rename(output_path(relative)).as_posix()
            if path in seen:
                raise ValueError(f"profile {profile.name} and {seen[path]} both write {path}")
            seen[path] = f"profile {profile.name}"
            found.append(path)
    return found


def next_steps(project: Path) -> str:
    """The "Next steps" section of the project's setup guide, without its heading."""
    text = (project / "docs" / "setup" / "README.md").read_text(encoding="utf-8")
    after = text.split(NEXT_STEPS + "\n", 1)[1]
    return after.split("\n## ", 1)[0].strip()


def run(args: argparse.Namespace) -> int:
    """Handler for `playbook init`."""
    target: Path = args.target
    opts = InitOptions(
        target=target,
        name=args.name,
        owner=args.owner,
        size=args.size,
        languages=list(args.languages),
        products=list(args.products),
        flags={flag for flag in FLAGS if getattr(args, flag.replace("-", "_"))},
        playbook_root=args.playbook_root,
    )
    try:
        files = init_project(opts)
    except TargetNotEmpty as refusal:
        print(f"init refused: {refusal}", file=sys.stderr)
        return 1
    except ValueError as problem:
        print(f"init failed: {problem}", file=sys.stderr)
        return 1
    for path in files:
        print(f"wrote {path.relative_to(target)}")
    print(f"\nNext steps\n\n{next_steps(target)}")
    return 0


def register(subparsers: "Subparsers") -> None:
    parser = subparsers.add_parser("init", help="Make a new project folder from the templates.")
    target_help = "The new project folder: empty, or holding only .git, .DS_Store or"
    target_help += " .claude/settings.local.json"
    parser.add_argument("target", type=Path, help=target_help)
    parser.add_argument("--name", required=True, help="The project's name.")
    parser.add_argument("--owner", required=True, help="Who owns the project.")
    parser.add_argument("--size", required=True, choices=SIZES, help="small tool or full project.")
    parser.add_argument("--language", dest="languages", action="append", default=[])
    parser.add_argument("--product", dest="products", action="append", default=[])
    for flag in FLAGS:
        parser.add_argument(f"--{flag}", action="store_true", help=f"The project has {flag}.")
    parser.add_argument("--playbook-root", type=Path, default=find_root(), help=argparse.SUPPRESS)
    parser.set_defaults(handler=run)
