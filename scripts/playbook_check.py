#!/usr/bin/env python3
"""Checks that a project keeps the shape the engineering playbook asks for.

    python3 scripts/playbook_check.py [--root PATH] structure
    python3 scripts/playbook_check.py [--root PATH] adapters
    python3 scripts/playbook_check.py [--root PATH] workflows
    python3 scripts/playbook_check.py [--root PATH] commit-msg [--no-trailer] FILE
    python3 scripts/playbook_check.py [--root PATH] pre-push
    python3 scripts/playbook_check.py [--root PATH] record REPORT
    python3 scripts/playbook_check.py [--root PATH] record --note ID TEXT
    python3 scripts/playbook_check.py [--root PATH] lane --base REF [--head REF]
        [--labels CSV] [--machine]
    python3 scripts/playbook_check.py test-results ID FILE [--collected FILE]

Each command but `lane` exits 0 when clean. Otherwise it prints one line per problem,
`<path>: <what is wrong> → <how to fix it>`, and exits 1. The first five only
read: they write nothing into the project. `record` is the one command that
writes: it copies the results from a `scripts/check` report into the results
block of `docs/QUALITY.md`, or, with `--note`, writes one note into its notes
block (scripts/setup notes there whether GitHub allows branch protection). It
changes nothing else in the file.

`commit-msg --no-trailer` checks the first line only. scripts/check uses it for
Dependabot's commits, which cannot carry the Built-with trailer, and only after
GitHub has confirmed the commit is Dependabot's own. `pre-push` is the hook that
refuses a push to `main`: pre-commit runs it before each `git push` and names the
branch being pushed to in PRE_COMMIT_REMOTE_BRANCH.

`lane` only reads too. It says which lane a change takes (quick, normal or
careful) and why, in one sentence; with `--machine` it prints four lines: the
lane, the sentence, the number of review records and `yes` or `no` for an
emergency. It judges the change from `git diff BASE...HEAD` with the careful list
of the base commit's `.playbook/map.toml`, never the working tree's, so a change
cannot rewrite the rules that judge it. It exits 0, or 2 with a plain reason when
it cannot tell (the base is unknown, the history is shallow or the base's map is
not valid).

`test-results` only reads too. A check that runs tests calls it after the test run, with
the check's question ID and the results file the run was told to write: JUnit XML, or
Playwright's JSON report for a name ending in `.json`. The test tool writes that file only
at the very end of a run, so a run that a test ended early leaves none, even when it exits
0. It passes only if the file is there, records at least one test, records none stopped or
never started and none failed. With `--collected`, the output of `pytest --collect-only -q`
from before the run, it also fails when fewer tests ran than pytest found. It cannot catch a
test written to fake these files on purpose.

The script uses the standard library only, so it runs anywhere Python 3.11 or
later does. This copy came from playbook PLAYBOOK_VERSION below; a later
playbook release replaces it.
"""

import argparse
import difflib
import fnmatch
import json
import os
import re
import subprocess
import sys
import tomllib
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import NamedTuple, cast
from xml.etree import ElementTree

PLAYBOOK_VERSION = "1.1.0"

MAP_FILE = ".playbook/map.toml"
ARCHITECTURE = "docs/03-architecture.md"
FULL_MARKER = "docs/07-build-plan.md"
ARROW = "→"

# These two must equal templates/project/CLAUDE.md and
# templates/project/.agents/rules/agents-md.md in the playbook; a playbook test checks it.
CLAUDE_MD = "@AGENTS.md\n"
ANTIGRAVITY_RULE = (
    "---\n"
    "trigger: always_on\n"
    "---\n"
    "\n"
    "# Follow AGENTS.md\n"
    "\n"
    "Before any task, read `AGENTS.md` at the top of this project and follow it. "
    "It holds every rule, the map and the commands.\n"
    "\n"
    "Put no rules in this file. Rules go in `AGENTS.md`, "
    "so every AI tool reads the same ones.\n"
)

COMMIT_SUBJECT = re.compile(
    r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([a-z0-9-]+\))?!?: .+"
)
COMMIT_TRAILER = re.compile(r"Built-with: (claude|codex|gemini|antigravity|human)")
USES_LINE = re.compile(r"^\s*(?:-\s*)?uses:\s*(?P<ref>\S+)(?P<rest>.*)$")
PINNED = re.compile(r".+@[0-9a-f]{40}")
SKIPPED_IN_CODE_ROOTS = {"__pycache__"}
# The risky areas the owner fills in at project start. `guard-rails` and `new-package` are
# also careful, but the checker detects those itself in every project.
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
QUALITY = "docs/QUALITY.md"
RESULTS = re.compile(r"<!-- results -->(?P<eol>\r?\n)(?P<body>.*?)<!-- /results -->", re.DOTALL)
NOTES = re.compile(r"<!-- notes -->(?P<eol>\r?\n)(?P<body>.*?)<!-- /notes -->", re.DOTALL)
QUESTION_ID = re.compile(r"[A-Z]+-\d+")
PROTECTED_BRANCH = "refs/heads/main"
REPORT_ROW = re.compile(r"^\| (?P<id>[A-Z]+-\d+) \| (?P<tool>.*?) \| (?P<result>PASS|FAIL|SKIP) \|")
REPORT_DATE = re.compile(r"^Date: (?P<date>\d{4}-\d{2}-\d{2})", re.MULTILINE)
REPORT_SUMMARY = re.compile(r"^Result: (?P<summary>.+)$", re.MULTILINE)


def problem(path: str, what: str, fix: str) -> str:
    """One problem line in the shape every command prints."""
    return f"{path}: {what} {ARROW} {fix}"


def read_text(path: Path) -> str | None:
    """The file's text, or None when it is missing or not readable text."""
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def read_exact(path: Path) -> str | None:
    """Like read_text, but keeps line endings exactly as they are (no newline translation)."""
    try:
        with path.open(encoding="utf-8", newline="") as file:
            return file.read()
    except (OSError, UnicodeDecodeError):
        return None


def load_map(root: Path) -> tuple[dict[str, object] | None, list[str]]:
    """Read `.playbook/map.toml`; return its data, or None with the problems found."""
    text = read_text(root / MAP_FILE)
    if text is None:
        fix = "restore it from the playbook templates (templates/project/.playbook/map.toml.tmpl)"
        return None, [problem(MAP_FILE, "the folder map is missing or unreadable", fix)]
    try:
        return tomllib.loads(text), []
    except tomllib.TOMLDecodeError as error:
        what = f"the folder map is not valid TOML ({error})"
        fix = "correct the TOML syntax at the place named above"
        return None, [problem(MAP_FILE, what, fix)]


def string_list(data: dict[str, object], key: str) -> list[str]:
    value = data.get(key, [])
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]  # pyright: ignore[reportUnknownVariableType]


def map_paths(data: dict[str, object]) -> list[str]:
    """The `path` of every `[[folder]]` table."""
    folders = data.get("folder", [])
    if not isinstance(folders, list):
        return []
    paths: list[str] = []
    for folder in folders:  # pyright: ignore[reportUnknownVariableType]
        if isinstance(folder, dict):
            path = folder.get("path")  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
            if isinstance(path, str):
                paths.append(path.strip("/"))
    return paths


def subfolders(folder: Path, skip: set[str]) -> list[str]:
    if not folder.is_dir():
        return []
    return sorted(p.name for p in folder.iterdir() if p.is_dir() and p.name not in skip)


def unlisted_folders(root: Path, data: dict[str, object]) -> list[str]:
    listed = set(map_paths(data))
    ignore = set(string_list(data, "ignore"))
    lines: list[str] = []
    for name in subfolders(root, ignore):
        if name not in listed:
            what = f"the folder {name}/ is not in {MAP_FILE}"
            fix = f'add a [[folder]] table with path = "{name}" and a holds line to {MAP_FILE}'
            lines.append(problem(f"{name}/", what, fix))
    for code_root in string_list(data, "code_roots"):
        base = code_root.strip("/")
        for name in subfolders(root / base, ignore | SKIPPED_IN_CODE_ROOTS):
            if f"{base}/{name}" not in listed:
                what = f"the folder {base}/{name}/ is not in {MAP_FILE}"
                fix = f'add a [[folder]] table with path = "{base}/{name}" to {MAP_FILE}'
                lines.append(problem(f"{base}/{name}/", what, fix))
    return lines


def architecture_problems(root: Path, paths: list[str]) -> list[str]:
    text = read_text(root / ARCHITECTURE)
    if text is None:
        fix = "restore it; the full project keeps its map table there"
        return [problem(ARCHITECTURE, "the architecture document is missing", fix)]
    lines: list[str] = []
    for path in paths:
        if path not in text:
            what = f"{path} is in {MAP_FILE} but not in the document"
            fix = f'add a row for {path}/ to the "Where things live" table'
            lines.append(problem(ARCHITECTURE, what, fix))
    return lines


@dataclass(frozen=True)
class Lanes:
    """The careful list from the `[lanes]` table of the map.

    `careful` holds every key of CAREFUL_KEYS, in that order, then any unknown keys the map
    has. A key the map lacks gets an empty tuple and is named in `missing`, so
    `lanes_problems` can still report it. Patterns match paths as `matches` explains: a
    pattern ending in `/` matches everything under that folder, a pattern with no `/` matches
    a file name in any folder, and anything else is `fnmatch.fnmatchcase` on the whole path
    (`*` crosses folders).
    """

    core: tuple[str, ...]
    careful: dict[str, tuple[str, ...]]
    guard_rails: tuple[str, ...]
    confirmed_by_owner: str
    missing: tuple[str, ...] = ()


class NoLanesTableError(ValueError):
    """The map has no `[lanes]` table: it comes from a playbook before release 1.1.0."""


def lane_patterns(where: str, value: object) -> tuple[str, ...]:
    """A list of pattern strings from the map; ValueError when it is not one."""
    if not isinstance(value, list):
        raise ValueError(f"{where} must be a list of file patterns, each one a string")
    items = cast(list[object], value)
    if not all(isinstance(item, str) for item in items):
        raise ValueError(f"{where} must be a list of file patterns, each one a string")
    return tuple(str(item) for item in items)


def lanes_table(text: str) -> dict[str, object]:
    """The `[lanes]` table of the map's text; ValueError (NoLanesTableError if absent)."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f"the map is not valid TOML ({error})") from error
    table = data.get("lanes")
    if not isinstance(table, dict):
        raise NoLanesTableError("the map has no [lanes] table")
    return cast(dict[str, object], table)


def parse_lanes(text: str) -> Lanes:
    """Read the `[lanes]` table from the map's text; ValueError with a plain message if wrong."""
    lanes = lanes_table(text)
    careful = lanes.get("careful", {})
    if not isinstance(careful, dict):
        raise ValueError("[lanes.careful] must be a table")
    confirmed = lanes.get("confirmed_by_owner", "")
    if not isinstance(confirmed, str):
        raise ValueError('confirmed_by_owner must be a date in quotes, like "2026-12-14"')
    given = {
        str(key): lane_patterns(f"[lanes.careful] {key}", value)
        for key, value in cast(dict[str, object], careful).items()
    }
    padded = {key: given.get(key, ()) for key in CAREFUL_KEYS}
    padded.update(given)
    return Lanes(
        core=lane_patterns("core", lanes.get("core", [])),
        careful=padded,
        guard_rails=lane_patterns("guard_rails", lanes.get("guard_rails", [])),
        confirmed_by_owner=confirmed,
        missing=tuple(key for key in CAREFUL_KEYS if key not in given),
    )


def pattern_problem(pattern: str) -> str | None:
    """Why a pattern may not be used, or None. A pattern must stay inside the project."""
    if not pattern.strip():
        return "is empty"
    if pattern.startswith("/"):
        return "starts with /, but patterns are paths from the project root"
    if ".." in pattern.split("/"):
        return "contains .., which would leave the project"
    return None


def lanes_problems(lanes: Lanes) -> list[str]:
    """Plain-language problems with the careful list, as lines in the checker's shape."""
    lines: list[str] = []
    if lanes.confirmed_by_owner == "":
        what = (
            f"the careful list in {MAP_FILE} has not been confirmed with the owner yet: "
            "fill it in with the start-a-project skill"
        )
        lines.append(
            problem(MAP_FILE, what, "ask the owner, then set confirmed_by_owner to today's date")
        )
    else:
        try:
            date.fromisoformat(lanes.confirmed_by_owner)
        except ValueError:
            what = f"confirmed_by_owner is {lanes.confirmed_by_owner!r}, not a date"
            lines.append(problem(MAP_FILE, what, 'write it like "2026-12-14"'))
    allowed = ", ".join(CAREFUL_KEYS)
    for key in lanes.missing:
        what = f"[lanes.careful] has no {key} list"
        fix = f"add {key} = [] (an empty list means this project has none)"
        lines.append(problem(MAP_FILE, what, fix))
    for key in lanes.careful:
        if key not in CAREFUL_KEYS:
            what = f"[lanes.careful] has an unknown key {key}"
            lines.append(problem(MAP_FILE, what, f"use only these keys: {allowed}"))
    groups = {"core": lanes.core, "guard_rails": lanes.guard_rails}
    groups.update({f"[lanes.careful] {key}": value for key, value in lanes.careful.items()})
    for name, patterns in groups.items():
        for pattern in patterns:
            why = pattern_problem(pattern)
            if why is not None:
                what = f"the pattern {pattern!r} in {name} {why}"
                lines.append(
                    problem(MAP_FILE, what, "write a path from the project root, like src/pay/")
                )
    return lines


def map_lanes_problems(root: Path) -> list[str]:
    """Problems with the `[lanes]` table of the map in `root`."""
    text = read_text(root / MAP_FILE) or ""
    try:
        lanes = parse_lanes(text)
    except ValueError as error:
        fix = f"fix the [lanes] table in {MAP_FILE} (the template shows its shape)"
        return [problem(MAP_FILE, str(error), fix)]
    return lanes_problems(lanes)


def check_structure(root: Path) -> list[str]:
    data, lines = load_map(root)
    if data is None:
        return lines
    lines += map_lanes_problems(root)
    lines += unlisted_folders(root, data)
    paths = map_paths(data)
    for path in paths:
        if not (root / path).is_dir():
            what = f"{path} is in {MAP_FILE} but the folder does not exist"
            lines.append(problem(MAP_FILE, what, f"make the folder or remove its table for {path}"))
    if (root / FULL_MARKER).is_file():
        lines += architecture_problems(root, paths)
    return lines


def exact_file(root: Path, relative: str, expected: str, source: str) -> list[str]:
    actual = read_text(root / relative)
    if actual == expected:
        return []
    what = "is missing" if actual is None else "has been changed from the playbook's version"
    fix = f"restore it to exactly {source}; put rules in AGENTS.md, not here"
    return [problem(relative, what, fix)]


def gemini_problems(root: Path) -> list[str]:
    relative = ".gemini/settings.json"
    fix = 'set "context": {"fileName": ["AGENTS.md"]} in it'
    text = read_text(root / relative)
    if text is None:
        return [problem(relative, "is missing", fix)]
    try:
        data: object = json.loads(text)
    except json.JSONDecodeError:
        return [problem(relative, "is not valid JSON", fix)]
    context = data.get("context") if isinstance(data, dict) else None  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
    names = context.get("fileName") if isinstance(context, dict) else None  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
    if isinstance(names, list) and "AGENTS.md" in names:  # pyright: ignore[reportUnknownVariableType]
        return []
    return [problem(relative, "context.fileName does not include AGENTS.md", fix)]


def check_adapters(root: Path) -> list[str]:
    return [
        *exact_file(root, "CLAUDE.md", CLAUDE_MD, "the line @AGENTS.md"),
        *gemini_problems(root),
        *exact_file(
            root,
            ".agents/rules/agents-md.md",
            ANTIGRAVITY_RULE,
            "templates/project/.agents/rules/agents-md.md in the playbook",
        ),
    ]


def workflow_files(root: Path) -> list[Path]:
    folder = root / ".github" / "workflows"
    if not folder.is_dir():
        return []
    return sorted([*folder.glob("*.yml"), *folder.glob("*.yaml")])


def unpinned_uses(text: str) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        match = USES_LINE.match(line)
        if match is None:
            continue
        ref = match["ref"].strip("'\"")
        rest = match["rest"].strip()
        pinned = PINNED.fullmatch(ref) is not None and (rest == "" or rest.startswith("#"))
        if not ref.startswith("./") and not pinned:
            found.append((number, ref))
    return found


def check_workflows(root: Path) -> list[str]:
    lines: list[str] = []
    for path in workflow_files(root):
        relative = path.relative_to(root).as_posix()
        for number, ref in unpinned_uses(read_text(path) or ""):
            what = f"line {number} uses {ref}, which is not pinned to a full commit"
            fix = "end it with @ and the 40-character commit hash, then a # vX comment"
            lines.append(problem(relative, what, fix))
    return lines


def message_lines(text: str) -> list[str]:
    """The message without git's `#` comment lines or trailing blank lines."""
    lines = [line for line in text.splitlines() if not line.startswith("#")]
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


def last_paragraph(lines: list[str]) -> list[str]:
    paragraph: list[str] = []
    for line in reversed(lines):
        if not line.strip():
            break
        paragraph.append(line)
    return paragraph


def message_problems(text: str, trailer: bool = True) -> list[tuple[str, str]]:
    """(what is wrong, how to fix it) for a message; with `trailer` False, the first line only."""
    lines = message_lines(text)
    found: list[tuple[str, str]] = []
    if not lines or COMMIT_SUBJECT.match(lines[0]) is None:
        what = "the first line is not in the form type(scope): summary"
        fix = "start with feat, fix, docs, style, refactor, perf, test, build, ci, chore or revert"
        found.append((what, fix))
    has_trailer = any(COMMIT_TRAILER.fullmatch(line.rstrip()) for line in last_paragraph(lines))
    if trailer and not has_trailer:
        what = "the Built-with trailer is missing from the last paragraph"
        fix = "add a last line such as Built-with: claude (or codex, gemini, antigravity, human)"
        found.append((what, fix))
    return found


def check_commit_msg(file: Path, trailer: bool = True) -> list[str]:
    """The message's problems; with `trailer` False, only the first line is checked."""
    text = read_text(file)
    name = str(file)
    if text is None:
        return [problem(name, "the commit message file cannot be read", "give git's message file")]
    return [problem(name, what, fix) for what, fix in message_problems(text, trailer)]


def check_pre_push(remote_branch: str | None) -> list[str]:
    """Refuse a push to `main`. `remote_branch` is the ref pre-commit names (refs/heads/...)."""
    if remote_branch != PROTECTED_BRANCH:
        return []
    what = "this push goes to main, and changes reach main only through a pull request"
    fix = "push a branch instead, open a pull request and merge it with scripts/merge"
    return [problem("git push", what, fix)]


def report_rows(text: str) -> list[tuple[str, str, str]]:
    """(question ID, tool, PASS/FAIL/SKIP) for each row of a check report, in order."""
    rows: list[tuple[str, str, str]] = []
    for line in text.splitlines():
        match = REPORT_ROW.match(line)
        if match is not None:
            rows.append((match["id"], match["tool"], match["result"]))
    return rows


def overall(results: list[str]) -> str:
    """One result for a question: FAIL if any check failed, else PASS if any passed, else SKIP."""
    for word in ("FAIL", "PASS"):
        if word in results:
            return word
    return "SKIP"


def results_text(date: str, summary: str, rows: list[tuple[str, str, str]]) -> str:
    """The new body of the results block: the date, the totals and one row per question."""
    by_question: dict[str, list[tuple[str, str]]] = {}
    for qid, tool, result in rows:
        by_question.setdefault(qid, []).append((tool, result))
    lines = [
        "",
        f"Last run of `scripts/check`: {date}. {summary}.",
        "",
        "| ID | Result | Checks |",
        "|---|---|---|",
    ]
    for qid, checks in by_question.items():
        detail = ", ".join(f"{tool} {result}" for tool, result in checks)
        lines.append(f"| {qid} | {overall([r for _, r in checks])} | {detail} |")
    return "\n".join(lines) + "\n\n"


def parse_report(report: Path) -> tuple[str | None, list[str]]:
    """The results block body built from `report`, or None with the problems found."""
    name = str(report)
    text = read_text(report)
    if text is None:
        return None, [problem(name, "the report cannot be read", "run scripts/check first")]
    rows = report_rows(text)
    if not rows:
        return None, [problem(name, "the report holds no results", "run scripts/check again")]
    date = REPORT_DATE.search(text)
    if date is None:
        fix = "run scripts/check again; its report starts with the date"
        return None, [problem(name, "the report has no Date: line", fix)]
    summary = REPORT_SUMMARY.search(text)
    totals = summary["summary"] if summary is not None else f"{len(rows)} checks"
    return results_text(date["date"], totals, rows), []


def rewrite_block(
    root: Path, block: re.Pattern[str], name: str, body_for: Callable[[str], str]
) -> list[str]:
    """Replace the body of one marked block of docs/QUALITY.md with `body_for(old body)`.

    `body_for` works with plain newlines; the file keeps its own line endings.
    """
    text = read_exact(root / QUALITY)
    if text is None:
        fix = "restore it from the playbook templates"
        return [problem(QUALITY, "is missing or unreadable", fix)]
    match = block.search(text)
    if match is None:
        what = f"the <!-- {name} --> and <!-- /{name} --> markers are missing"
        fix = "put the two markers back from the playbook templates, each on its own line"
        if name == "results":
            fix = "put the two markers back at the end of the file, each on its own line"
        return [problem(QUALITY, what, fix)]
    eol = match["eol"]
    body = body_for(match["body"].replace(eol, "\n")).replace("\n", eol)
    new = text[: match.start("body")] + body + text[match.end("body") :]
    if new != text:
        with (root / QUALITY).open("w", encoding="utf-8", newline="") as file:
            file.write(new)
    return []


def record_results(root: Path, report: Path) -> list[str]:
    """Rewrite only the results block of docs/QUALITY.md from a check report."""
    body, problems = parse_report(report)
    if body is None:
        return problems
    return rewrite_block(root, RESULTS, "results", lambda _old: body)


def notes_text(old: str, qid: str, text: str) -> str:
    """The notes block body with the note for `qid` put in place of any earlier one."""
    note = f"- {qid}: {text}"
    notes = [line for line in old.splitlines() if line.startswith("- ")]
    kept = [line if not line.startswith(f"- {qid}: ") else note for line in notes]
    if note not in kept:
        kept.append(note)
    return "\n" + "\n".join(kept) + "\n\n"


def record_note(root: Path, qid: str, text: str) -> list[str]:
    """Write one note, for question `qid`, into the notes block of docs/QUALITY.md."""
    if QUESTION_ID.fullmatch(qid) is None:
        return [problem(QUALITY, f"{qid!r} is not a question ID", "give an ID such as EN-6")]
    if not text.strip() or any(char in text for char in "\r\n"):
        return [problem(QUALITY, "a note must be one line of text", "give the note on one line")]
    return rewrite_block(root, NOTES, "notes", lambda old: notes_text(old, qid, text.strip()))


# A test run's results file (rulings R39 and R40): the proof that the run finished and that
# every test in it ran. A test can end the run early (os._exit, pytest.exit, process.exit) or
# bend how it ends (atexit, process.on, process.exitCode), so the run's exit code alone
# proves nothing; its results file and pytest's count of the tests before the run do.
STOP_FIX = (
    "find the test that ends the run early (for example one that calls os._exit, sys.exit, "
    "pytest.exit or process.exit) and take that call out"
)
BEND_FIX = (
    "fix the failing tests, then find the test that changes how the run ends (for example "
    "one that uses atexit, process.on or process.exitCode) and take that out"
)
COUNT_FIX = (
    "run `pytest --collect-only -q --color=no` and check that its last line gives a count "
    "(colour codes, or an extra -q in the pytest settings' addopts, can hide it); if the run "
    "stops before that line, find the test that ends it early (for example one that calls "
    "os._exit, sys.exit or pytest.exit) and take that call out"
)
REPORT_ROOTS = ("testsuites", "testsuite")
# Terminal colour codes (ESC [ … letter), which FORCE_COLOR=1 or PY_COLORS=1 make pytest
# print even into a file (pytest 9.2.0, _pytest/_io/terminalwriter.py, should_do_markup).
COLOUR_CODE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
# The one summary line of `pytest --collect-only -q` (pytest 9.2.0, _pytest/terminal.py,
# _build_collect_only_summary_stats_line and format_session_duration): "N test(s)
# collected", "N/M tests collected (K deselected)" or "no tests collected", maybe ", N
# error(s)", then " in 0.12s" or " in 75.00s (0:01:15)". The whole line must match: `-q`
# prints each test's ID on a line of its own, and an ID can hold any text.
COLLECTED = re.compile(
    r"(?:=+ )?(?:(?P<count>\d+)(?:/\d+)? tests? collected|no tests collected)"
    r"(?: \(\d+ deselected\))?(?:, \d+ errors?)? in \d+\.\d\ds(?: \([\d:]+\))?(?: =+)?"
)


@dataclass(frozen=True)
class RunRecord:
    """What a test results file records: its tests, the failed ones, the ones stopped before
    they finished or never started, and errors outside any test."""

    tests: int
    failed: int = 0
    unfinished: int = 0
    errors: int = 0


def plural(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def read_results(results: Path) -> tuple[bytes | None, str]:
    """The bytes of a results file, or None and why there are none."""
    try:
        data = results.read_bytes()
    except OSError:
        return None, "no test results were written"
    if not data.strip():
        return None, "its test results file is empty"
    return data, ""


def junit_record(data: bytes) -> tuple[RunRecord | None, str]:
    """A JUnit XML report (pytest, Playwright): the sum of each `testsuite`'s `tests` count
    and the test cases holding a `failure` or `error`. No `testsuite` at all is no tests."""
    try:
        # The test tool on this computer wrote it, for this run, into a new empty folder.
        report = ElementTree.fromstring(data)  # noqa: S314
    except ElementTree.ParseError:
        return None, "its test results file could not be read"
    if report.tag not in REPORT_ROOTS:
        return None, "its test results file is not a test report"
    counts = [suite.get("tests", "") for suite in report.iter("testsuite")]
    if not all(count.isdigit() for count in counts):
        return None, "its test results file could not be read"
    cases = report.iter("testcase")
    failed = [c for c in cases if c.find("failure") is not None or c.find("error") is not None]
    return RunRecord(sum(int(count) for count in counts), len(failed)), ""


def json_tests(value: object) -> list[dict[str, object]]:
    """Every test entry in a Playwright JSON report's suites: each holds `expectedStatus`."""
    if isinstance(value, list):
        return [test for item in cast(list[object], value) for test in json_tests(item)]
    if not isinstance(value, dict):
        return []
    entry = cast(dict[str, object], value)
    if "expectedStatus" in entry:
        return [entry]
    return [test for item in entry.values() for test in json_tests(item)]


def unfinished(test: Mapping[str, object]) -> bool:
    """A Playwright test that was stopped ("interrupted") or never started: no results, or
    only skipped ones although the test was not marked to be skipped (Playwright 1.65.2,
    computeTestCaseOutcome in packages/playwright/src/isomorphic/teleReceiver.ts)."""
    results = test.get("results")
    items = cast(list[object], results) if isinstance(results, list) else []
    statuses = [cast(dict[str, object], r).get("status") for r in items if isinstance(r, dict)]
    skipped = test.get("status") == "skipped" and test.get("expectedStatus") != "skipped"
    return not statuses or "interrupted" in statuses or skipped


def json_record(data: bytes) -> tuple[RunRecord | None, str]:
    """A Playwright JSON report: its tests, those whose status is "unexpected", those stopped
    or never started, and the errors outside any test."""
    try:
        report: object = json.loads(data)
    except ValueError:
        return None, "its test results file could not be read"
    if not isinstance(report, dict) or "suites" not in report:
        return None, "its test results file is not a test report"
    found = cast(dict[str, object], report)
    tests = json_tests(found["suites"])
    errors = found.get("errors")
    return RunRecord(
        len(tests),
        sum(1 for test in tests if test.get("status") == "unexpected"),
        sum(1 for test in tests if unfinished(test)),
        len(cast(list[object], errors)) if isinstance(errors, list) else 0,
    ), ""


def tests_collected(collected: Path) -> int | None:
    """The count in `pytest --collect-only -q` output, with any colour codes taken out; None
    unless there is exactly one."""
    text = read_text(collected) or ""
    lines = (COLOUR_CODE.sub("", line).strip() for line in text.splitlines())
    found = [match for match in map(COLLECTED.fullmatch, lines) if match]
    if len(found) != 1:
        return None
    return int(found[0]["count"] or 0)


def collected_problem(record: RunRecord, collected: Path) -> tuple[str, str] | None:
    """Whether fewer tests ran than pytest found before the run."""
    count = tests_collected(collected)
    if count is None:
        why = "pytest gave no count of the tests before the run, so there is no telling "
        return why + "whether every test ran", COUNT_FIX
    if record.tests < count:
        what = f"the test results record {plural(record.tests, 'test')}, but pytest found "
        return what + f"{count} before the run, so {count - record.tests} never ran", STOP_FIX
    return None


def record_problem(record: RunRecord, collected: Path | None) -> tuple[str, str] | None:
    """What is wrong with a finished run's record, as (what is wrong, how to fix it)."""
    if record.tests == 0:
        return "the test run finished without running any tests", f"add a test, or {STOP_FIX}"
    if record.unfinished:
        noun = "test was" if record.unfinished == 1 else "tests were"
        return f"{record.unfinished} {noun} stopped or never ran", STOP_FIX
    found = None if collected is None else collected_problem(record, collected)
    if found is not None:
        return found
    said = "but the test run said all passed"
    if record.failed:
        return f"the test results show {plural(record.failed, 'failed test')}, {said}", BEND_FIX
    if record.errors:
        what = f"the test results show {plural(record.errors, 'error')} outside the tests"
        return f"{what}, {said}", BEND_FIX
    return None


def check_test_results(qid: str, results: Path, collected: Path | None = None) -> list[str]:
    """`test-results`: the run that should have written `results` finished, ran at least one
    test, stopped none, ran as many as pytest found in `collected`, and none failed.

    `results` is Playwright's JSON report when its name ends in `.json`, else JUnit XML.
    """
    data, why = read_results(results)
    record: RunRecord | None = None
    if data is not None:
        reader = json_record if results.suffix == ".json" else junit_record
        record, why = reader(data)
    if record is None:
        return [problem(qid, f"the test run stopped before it finished ({why})", STOP_FIX)]
    found = record_problem(record, collected)
    return [] if found is None else [problem(qid, *found)]


# The lane check: which lane a change takes (quick, normal or careful) and why.
QUICK_MAX_LINES = 50
AREA_REVIEW_LINES = 150
LANES_IN_ORDER: tuple[str, ...] = ("quick", "normal", "careful")
# Always careful, in every project: the checks, the CI setup, the hooks and the AI rules.
# A name with no "/" is that file in any folder. Some are the kit's own scripts, CI, map and
# hooks (.pre-commit-config.yaml). Some are what the AI tools and reviewers read (AGENTS.md,
# CLAUDE.md, GEMINI.md, the AI tools' folders, the review notes and checklist). Some say how
# git or the kit treats the project (.gitattributes, .playbook-version). The rest are
# settings or ignore files that one of the kit's checks reads, often before or instead of the
# one the project keeps, so a new copy could switch the check off or change what it measures.
GUARD_RAILS: tuple[str, ...] = (
    "scripts/",
    ".github/",
    ".playbook/",
    ".pre-commit-config.yaml",
    ".playbook-version",
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    ".gemini/",
    ".claude/",
    ".codex/",
    ".agents/",
    "docs/review-notes.md",
    "docs/reviews/checklist.md",
    ".gitattributes",
    "ruff.toml",
    ".ruff.toml",
    "pyrightconfig.json",
    "pytest.ini",
    "conftest.py",
    ".coveragerc",
    "setup.cfg",
    "tox.ini",
    "eslint.config.*",
    "vitest.config.*",
    "vitest.workspace.*",
    "playwright.config.*",
    "tsconfig*.json",
    ".stylelintrc*",
    "stylelint.config.*",
    "lighthouserc*",
    "pytest.toml",
    ".pytest.toml",
    ".pytest.ini",
    ".importlinter",
    ".lighthouserc*",
    "stryker.conf.*",
    "stryker.config.*",
    ".stryker.*",
    ".prettierrc*",
    "prettier.config.*",
    ".prettierignore",
    ".stylelintignore",
    ".gitleaks.toml",
    ".gitleaksignore",
    ".semgrepignore",
    ".coveragerc.toml",
    "vite.config.*",
    ".editorconfig",
    "package.yaml",
    # Ignore files: a check skips what they list, so one could hide the code from it.
    ".gitignore",
    ".ignore",
    # The `.config` folder in any folder, where stylelint's settings loader also looks.
    ".config/",
    "*/.config/*",
)
# Always careful, in every project: a change here can add a new tool or package, or change
# where packages come from.
PACKAGE_FILES: tuple[str, ...] = (
    "pyproject.toml",
    "uv.lock",
    "requirements*.txt",
    "package.json",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "uv.toml",
    ".npmrc",
    ".yarnrc*",
    "pip.conf",
    ".gitmodules",
)
TEST_FOLDERS = frozenset({"tests", "test", "__tests__"})
TEST_NAME = re.compile(r"test_.*\.py|.*_test\.py|.+\.(test|spec)\.(ts|tsx|js|jsx)")
# Always careful, in every project (rulings R40 and R41): a line added to a test file that
# uses one of these words can end the test run early, change how it ends, or change how tests
# run or are reported (a plugin, a hook, or a marker put on every test). A test file is code
# that runs with full power, and its lines do not count toward the lane. Each word comes with
# what it can do, as the lane sentence says it. `process.exitCode` comes before
# `process.exit`, which it contains.
ENDS_EARLY = "can end the test run early"
CHANGES_THE_END = "can change how the test run ends"
CHANGES_TESTS = "can change how tests run or are reported"
EARLY_END_WORDS: tuple[tuple[str, str], ...] = (
    ("os._exit", ENDS_EARLY),
    ("sys.exit", ENDS_EARLY),
    ("pytest.exit", ENDS_EARLY),
    ("atexit", CHANGES_THE_END),
    ("pytest_plugins", CHANGES_TESTS),
    ("pluginmanager", CHANGES_TESTS),
    ("hookimpl", CHANGES_TESTS),
    ("add_marker", CHANGES_TESTS),
    ("session.items", CHANGES_TESTS),
    ("signal.", ENDS_EARLY),
    ("process.exitCode", CHANGES_THE_END),
    ("process.exit", ENDS_EARLY),
    ("process.kill", ENDS_EARLY),
    ("process.on(", CHANGES_THE_END),
    ("process.abort", ENDS_EARLY),
    ("process.reallyExit", ENDS_EARLY),
)
REVIEWS_FOLDER = "docs/reviews/"
NOT_REVIEW_RECORDS = frozenset({"README.md", "slice-review-template.md", "checklist.md"})
LANE_LINE = re.compile(r"^Lane: *(?P<lane>\S+) *$", re.MULTILINE)
MERGE_LANES = frozenset({"quick", "normal", "careful", "emergency"})
MAX_MERGES = 500
MIN_SHA = 7
NO_CAREFUL_LIST = "the base commit has no careful list yet (playbook 1.1.0 adds it)"
FETCH_HINT = "fetch the base branch: git fetch origin main"
SHALLOW_HISTORY = (
    "the history is shallow, so the lane can't be worked out (fetch it all: git fetch --unshallow)"
)
# Git's own rule for a binary file: a NUL byte in its first 8000 bytes.
BINARY_PROBE_BYTES = 8000
GITLINK_MODE = "160000"


class LaneUnknownError(Exception):
    """The lane cannot be told: the base is unknown, the history is shallow or the map is bad."""


@dataclass(frozen=True)
class FileChange:
    """One changed file. `old_path` is set for a rename; `lines` is 0 for a binary file.

    `lines` is the lines added plus the lines taken out; `removed` is the lines taken out;
    `old_lines` is every line of the old file of a rename (0 when either side is binary);
    `stops_early` is the first of EARLY_END_WORDS on a line added to a test file.
    """

    path: str
    old_path: str | None
    lines: int
    deleted: bool
    removed: int = 0
    old_lines: int = 0
    stops_early: str | None = None


@dataclass(frozen=True)
class Verdict:
    """The lane of a change and why. `found_lane` is the lane before any label moved it."""

    lane: str
    reasons: tuple[str, ...]
    lines: int
    records: tuple[str, ...]
    emergency: bool
    found_lane: str = ""


def matches(path: str, pattern: str) -> bool:
    """Whether a path from the project root matches a careful-list pattern.

    Ending in `/`: everything under that folder. No `/`: a file name in any folder.
    Anything else: `fnmatch.fnmatchcase` on the whole path. A pattern also matches its exact
    text, so a folder like `app/[id]/` works without its brackets being read as a pattern.
    """
    if pattern.endswith("/"):
        return path.startswith(pattern) or fnmatch.fnmatchcase(path, pattern + "*")
    target = path if "/" in pattern else path.rsplit("/", 1)[-1]
    return target == pattern or fnmatch.fnmatchcase(target, pattern)


def is_test_file(path: str) -> bool:
    """Whether a path holds tests, whose lines do not count towards the lane."""
    *folders, name = path.split("/")
    return any(folder in TEST_FOLDERS for folder in folders) or bool(TEST_NAME.fullmatch(name))


def area(path: str) -> str:
    """The first folder of a path, or "(root)" for a file at the top level."""
    return path.split("/", 1)[0] if "/" in path else "(root)"


def git(root: Path, *args: str, data: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
    """Run git in `root` with fixed arguments and no shell; the caller checks the result."""
    try:
        return subprocess.run(  # noqa: S603 (fixed arguments, no shell)
            ["git", "-C", str(root), *args],  # noqa: S607 (git from PATH, as the other scripts)
            input=data,
            capture_output=True,
            check=False,
        )
    except OSError as error:
        raise LaneUnknownError(f"git could not be run ({error})") from error


def git_text(root: Path, *args: str) -> str:
    """The output of a git command that must work; LaneUnknownError when it does not."""
    done = git(root, *args)
    if done.returncode != 0:
        why = done.stderr.decode("utf-8", "replace").strip().splitlines()
        raise LaneUnknownError(f"git {args[0]} failed ({why[-1] if why else 'no message'})")
    return done.stdout.decode("utf-8", "replace")


Counts = tuple[int, int]  # (lines added plus lines taken out, lines taken out)


def numstat_entries(output: str) -> list[tuple[str, str | None, Counts | None]]:
    """(path, old path or None, counts) from `git diff -z --numstat` output.

    Counts are None where git printed `-` because it took the file for binary.
    """
    entries: list[tuple[str, str | None, Counts | None]] = []
    items = iter(output.split("\0"))
    for item in items:
        if not item:
            continue
        added, deleted, path = item.split("\t", 2)
        old: str | None = None
        if path == "":
            old, path = next(items), next(items)
        counts = (
            None if added == "-" or deleted == "-" else (int(added) + int(deleted), int(deleted))
        )
        entries.append((path, old, counts))
    return entries


@dataclass(frozen=True)
class Blobs:
    """The old and new blob of a changed file (None for a side with no file), and if deleted."""

    old: str | None
    new: str | None
    deleted: bool


def blob_name(mode: str, sha: str) -> str | None:
    """The blob hash of one side of a raw diff line; None for no file or a submodule commit."""
    return sha if mode != GITLINK_MODE and sha.strip("0") else None


def raw_entries(output: str) -> dict[str, Blobs]:
    """{path: its blobs} from `git diff -z --raw --no-abbrev` output; the new path of a rename."""
    found: dict[str, Blobs] = {}
    items = iter(output.split("\0"))
    for header in items:
        if not header:
            continue
        old_mode, new_mode, old_sha, new_sha, status = header.lstrip(":").split(" ")
        path = next(items)
        if status[0] in "RC":
            path = next(items)
        old, new = blob_name(old_mode, old_sha), blob_name(new_mode, new_sha)
        found[path] = Blobs(old, new, status == "D")
    return found


def read_blobs(root: Path, shas: Collection[str]) -> dict[str, bytes]:
    """The contents of the given blobs, read from git's object store, never the working tree."""
    wanted = sorted(set(shas))
    if not wanted:
        return {}
    done = git(root, "cat-file", "--batch", data="".join(f"{sha}\n" for sha in wanted).encode())
    if done.returncode != 0:
        raise LaneUnknownError("git cat-file could not read the changed files")
    out, at, contents = done.stdout, 0, dict[str, bytes]()
    for sha in wanted:
        end = out.index(b"\n", at)
        header, at = out[at:end].split(), end + 1
        if len(header) == 3:
            size = int(header[2])
            contents[sha] = out[at : at + size]
            at += size + 1
    return contents


def is_binary(content: bytes) -> bool:
    """Git's own rule for a binary file: a NUL byte in its first 8000 bytes."""
    return b"\0" in content[:BINARY_PROBE_BYTES]


def text_lines_changed(old: bytes, new: bytes) -> Counts:
    """Lines added plus deleted, and lines deleted, for a file git would not diff as text."""
    before = old.decode("utf-8", "replace").splitlines()
    after = new.decode("utf-8", "replace").splitlines()
    matcher = difflib.SequenceMatcher(None, before, after)
    changed = [op for op in matcher.get_opcodes() if op[0] != "equal"]
    removed = sum(end_a - start_a for _, start_a, end_a, _, _ in changed)
    added = sum(end_b - start_b for _, _, _, start_b, end_b in changed)
    return added + removed, removed


def counted_lines(git_counts: Counts | None, blobs: Blobs, contents: Mapping[str, bytes]) -> Counts:
    """The lines a change counts: 0 only for a file that is binary by git's own NUL rule.

    A `.gitattributes` setting such as `-diff` or `binary` makes git print `-` even for text
    with `--text`, so then the lines are counted from the blobs themselves.
    """
    old = contents.get(blobs.old, b"") if blobs.old is not None else b""
    new = contents.get(blobs.new, b"") if blobs.new is not None else b""
    if is_binary(old) or is_binary(new):
        return 0, 0
    if git_counts is not None:
        return git_counts
    return text_lines_changed(old, new)


def blob_lines(content: bytes) -> int:
    """The lines git counts in a text file: one per newline, plus an unfinished last line."""
    return content.count(b"\n") + (1 if content and not content.endswith(b"\n") else 0)


def old_file_lines(old: str | None, blobs: Blobs, contents: Mapping[str, bytes]) -> int:
    """Every line of a renamed file's old side; 0 when it is no rename or either side is binary."""
    if old is None or blobs.old is None:
        return 0
    before = contents.get(blobs.old, b"")
    after = contents.get(blobs.new, b"") if blobs.new is not None else b""
    return 0 if is_binary(before) or is_binary(after) else blob_lines(before)


def added_lines(old: bytes, new: bytes) -> list[str]:
    """The lines of `new` that `old` does not have, counting repeats (a moved line is not new)."""
    before = Counter(old.decode("utf-8", "replace").splitlines())
    after = Counter(new.decode("utf-8", "replace").splitlines())
    return list((after - before).elements())


def early_end_word(
    path: str, old: str | None, blobs: Blobs, contents: Mapping[str, bytes]
) -> str | None:
    """The first of EARLY_END_WORDS on a line added to a test file; None for other files.

    A file moved into a test path from a path that was not one adds every line it has.
    """
    if not is_test_file(path) or blobs.new is None:
        return None
    was_test = old is None or is_test_file(old)
    before = contents.get(blobs.old, b"") if blobs.old is not None and was_test else b""
    lines = added_lines(before, contents.get(blobs.new, b""))
    found = (word for word, _ in EARLY_END_WORDS if any(word in line for line in lines))
    return next(found, None)


def changed_files(root: Path, base: str, head: str) -> list[FileChange]:
    """The files changed from the merge base of `base` and `head` to `head`.

    No `.gitattributes` file (committed or not) can hide lines: see `counted_lines`.
    """
    span = f"{base}...{head}"
    options = ("-z", "--find-renames", "--no-ext-diff", "--no-textconv", "--no-color")
    numstat = git_text(root, "diff", "--numstat", "--text", *options, span, "--")
    raw = raw_entries(git_text(root, "diff", "--raw", "--no-abbrev", *options, span, "--"))
    shas = [sha for blobs in raw.values() for sha in (blobs.old, blobs.new) if sha is not None]
    contents = read_blobs(root, shas)
    changes: list[FileChange] = []
    for path, old, git_counts in numstat_entries(numstat):
        blobs = raw.get(path, Blobs(None, None, False))
        lines, removed = counted_lines(git_counts, blobs, contents)
        whole = old_file_lines(old, blobs, contents)
        stops = early_end_word(path, old, blobs, contents)
        deleted = old is None and blobs.deleted
        changes.append(FileChange(path, old, lines, deleted, removed, whole, stops))
    return changes


def touched(change: FileChange) -> tuple[str, ...]:
    """Both paths of a rename, so a move out of a careful folder still counts."""
    return (change.path,) if change.old_path is None else (change.path, change.old_path)


def first_match(changes: Sequence[FileChange], patterns: Sequence[str]) -> str | None:
    """The first changed path that matches any of `patterns`."""
    for change in changes:
        for path in touched(change):
            if any(matches(path, pattern) for pattern in patterns):
                return path
    return None


def lines_counted(change: FileChange) -> int:
    """The lines of one change that count towards the lane (rulings R35 and R37).

    Lines added to a test file do not count. Lines deleted from a test file do, and so does
    every line of a deleted test file. A file moved into a test path from a path that was not
    one counts every line it had before the move, as deleting it would; a binary file still
    counts 0. A file moved out of a test path counts only the lines changed in the move.
    """
    if not is_test_file(change.path):
        return change.lines
    if change.old_path is not None and not is_test_file(change.old_path):
        return change.old_lines
    return change.removed


def lines_by_area(changes: Sequence[FileChange]) -> dict[str, int]:
    """The changed lines per area, not counting lines added to tests."""
    found: dict[str, int] = {}
    for change in changes:
        count = lines_counted(change)
        if count or not is_test_file(change.path):
            name = area(change.path)
            found[name] = found.get(name, 0) + count
    return found


def merge_lanes(root: Path, base: str) -> tuple[list[tuple[str, str | None]], bool]:
    """((merge commit, its `Lane:` word or None) for the merges into `base`, newest first,
    and whether older merges were left out because there are more than MAX_MERGES)."""
    output = git_text(
        root,
        "log",
        "--first-parent",
        "--merges",
        f"--max-count={MAX_MERGES + 1}",
        "-z",
        "--no-show-signature",
        "--no-color",
        "--format=%H%x00%B",
        base,
        "--",
    )
    items = output.split("\0")
    merges: list[tuple[str, str | None]] = []
    for sha, message in zip(items[0::2], items[1::2], strict=False):
        found = LANE_LINE.findall(message)
        word = found[-1].lower() if found else None
        merges.append((sha, word if word in MERGE_LANES else None))
    return merges[:MAX_MERGES], len(merges) > MAX_MERGES


class QuickHistory(NamedTuple):
    """What the recent merges say about quick changes: the quick lines per area since that
    area's last review, the areas a review closed inside the window, and whether the window
    was cut (older merges than the last MAX_MERGES exist and were not read)."""

    totals: dict[str, int]
    closed: frozenset[str]
    cut: bool


def quick_lines_since_review(root: Path, base: str) -> QuickHistory:
    """The lines of quick changes per area since that area's last review, from merge commits.

    A `Lane: quick` merge adds its lines to the areas not yet closed. A normal or careful
    merge, or one with no `Lane:` line (Release 1 merges were all reviewed), closes the areas
    it touched. An emergency merge neither adds nor closes. Only the last MAX_MERGES merges are
    read; when there are more, `cut` is true and an area not in `closed` has no known review.
    """
    totals: dict[str, int] = {}
    closed: set[str] = set()
    merges, cut = merge_lanes(root, base)
    for sha, lane in merges:
        if lane == "emergency":
            continue
        changes = changed_files(root, f"{sha}^1", sha)
        if lane == "quick":
            for name, count in lines_by_area(changes).items():
                if name not in closed:
                    totals[name] = totals.get(name, 0) + count
        else:
            closed.update(area(path) for change in changes for path in touched(change))
    return QuickHistory(totals, frozenset(closed), cut)


def review_records(changes: Sequence[FileChange]) -> tuple[str, ...]:
    """The review records a change adds or edits: Markdown files under docs/reviews/."""
    return tuple(
        change.path
        for change in changes
        if not change.deleted
        and change.path.startswith(REVIEWS_FOLDER)
        and change.path.endswith(".md")
        and change.path.rsplit("/", 1)[-1] not in NOT_REVIEW_RECORDS
    )


def careful_items(lanes: Lanes) -> list[tuple[str, tuple[str, ...]]]:
    """(name in plain words, patterns) for each careful item, in the order sentences use."""
    items = [(key.replace("-", " "), patterns) for key, patterns in lanes.careful.items()]
    items.append(("guard rails", GUARD_RAILS + lanes.guard_rails))
    items.append(("new package", PACKAGE_FILES))
    return items


def early_end_use(changes: Sequence[FileChange]) -> str | None:
    """`<test file> uses <word>, which <what it can do>` for the first test file given a line
    with one of EARLY_END_WORDS (rulings R40 and R41), or None. The word is shown without a
    trailing `(` or `.`."""
    for change in changes:
        if change.stops_early is not None:
            word = change.stops_early
            what = dict(EARLY_END_WORDS)[word]
            return f"{change.path} uses {word.rstrip('(.')}, which {what}"
    return None


def careful_hits(changes: Sequence[FileChange], lanes: Lanes) -> list[str]:
    """`item (first matching path)` for every careful item the change touches. A test file
    given a line that can stop the test run early counts as a guard rail too."""
    hits: list[str] = []
    for name, patterns in careful_items(lanes):
        path = first_match(changes, patterns)
        if path is not None:
            hits.append(f"{name} ({path})")
        if name == "guard rails" and (use := early_end_use(changes)) is not None:
            hits.append(f"{name} ({use})")
    return hits


def area_label(name: str) -> str:
    return "the top folder" if name == "(root)" else f"{name}/"


def area_reasons(by_area: Mapping[str, int], history: QuickHistory) -> list[str]:
    """Why the areas a change touches are due a review, from the quick changes before it."""
    reasons: list[str] = []
    for name, count in sorted(by_area.items()):
        total = history.totals.get(name, 0) + count
        if total > AREA_REVIEW_LINES:
            reasons.append(
                f"{area_label(name)} has had {total} lines of quick changes since its last "
                f"review (more than {AREA_REVIEW_LINES})"
            )
        elif history.cut and name not in history.closed:
            reasons.append(
                f"{area_label(name)} has no review in the last {MAX_MERGES} merges, so its "
                "quick changes can't be added up"
            )
    return reasons


def normal_reasons(changes: Sequence[FileChange], lanes: Lanes, history: QuickHistory) -> list[str]:
    """Why a change with nothing on the careful list is normal; empty when it is quick."""
    by_area = lines_by_area(changes)
    lines = sum(by_area.values())
    reasons: list[str] = []
    if lines > QUICK_MAX_LINES:
        reasons.append(f"{lines} lines (more than {QUICK_MAX_LINES})")
    core = first_match(changes, lanes.core)
    if core is not None:
        reasons.append(f"touches the core ({core})")
    return reasons + area_reasons(by_area, history)


def classify(changes: Sequence[FileChange], lanes: Lanes, history: QuickHistory) -> Verdict:
    """The lane from the changed files alone: careful beats normal beats quick."""
    lines = sum(lines_by_area(changes).values())
    records = review_records(changes)
    hits = careful_hits(changes, lanes)
    if hits:
        return Verdict("careful", tuple(hits), lines, records, False, "careful")
    reasons = normal_reasons(changes, lanes, history)
    lane = "normal" if reasons else "quick"
    return Verdict(lane, tuple(reasons), lines, records, False, lane)


def apply_labels(verdict: Verdict, labels: Collection[str]) -> Verdict:
    """Move the lane by the pull request's labels; labels it does not know are ignored.

    `lane:normal` and `lane:careful` only move a change up. `lane:quick` moves a normal
    change down; it never moves a careful one. `emergency` lets the merge go ahead before the
    review record exists; it turns no check off.
    """
    lane = verdict.lane
    if "lane:quick" in labels and lane == "normal":
        lane = "quick"
    for higher in ("normal", "careful"):
        if f"lane:{higher}" in labels and rank(higher) > rank(lane):
            lane = higher
    emergency = verdict.emergency or "emergency" in labels
    found = verdict.found_lane or verdict.lane
    return replace(verdict, lane=lane, emergency=emergency, found_lane=found)


def rank(lane: str) -> int:
    return LANES_IN_ORDER.index(lane)


def lane_body(verdict: Verdict, found: str) -> str:
    if found == "quick" or not verdict.reasons:
        word = "line" if verdict.lines == 1 else "lines"
        return f"{verdict.lines} {word}, nothing on the careful list"
    if found == "careful" and verdict.reasons != (NO_CAREFUL_LIST,):
        return "touches " + ", ".join(verdict.reasons)
    return "; ".join(verdict.reasons)


def sentence(verdict: Verdict) -> str:
    """The lane and its reason in one plain sentence, with a note for each label used.

    The emergency note shows only when the emergency counts (ruling R16): the change is not
    quick and has no review record yet, so its review is still due.
    """
    found = verdict.found_lane or verdict.lane
    text = f"{verdict.lane.capitalize()}: {lane_body(verdict, found)}."
    if rank(verdict.lane) > rank(found):
        text += f" Moved up by the label lane:{verdict.lane}."
    elif rank(verdict.lane) < rank(found):
        text += " The owner moved it down to Quick (label lane:quick)."
    if verdict.emergency and verdict.lane != "quick" and not verdict.records:
        text += " Emergency: the review is due within one day."
    return text


def hint(which: str) -> str:
    """How to fix an unknown ref: only a missing base is fixed by fetching it."""
    return f" ({FETCH_HINT})" if which == "base" else ""


def resolve(root: Path, ref: str, which: str) -> str:
    """The commit a ref names; LaneUnknownError when this copy of the project lacks it."""
    if not ref or ref.startswith("-"):
        raise LaneUnknownError(f"the {which} {ref!r} is not a branch or commit name{hint(which)}")
    done = git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    if done.returncode != 0:
        what = f"the {which} {ref} is not a commit this copy of the project has{hint(which)}"
        raise LaneUnknownError(what)
    return done.stdout.decode("utf-8", "replace").strip()


def base_lanes(root: Path, base_sha: str, base: str) -> Lanes | None:
    """The careful list in the base commit's map, never the working tree's; None if it has none."""
    done = git(root, "cat-file", "blob", f"{base_sha}:{MAP_FILE}")
    if done.returncode != 0:
        raise LaneUnknownError(f"the base {base} has no {MAP_FILE}")
    try:
        return parse_lanes(done.stdout.decode("utf-8"))
    except NoLanesTableError:
        return None
    except (UnicodeDecodeError, ValueError) as error:
        what = f"the {MAP_FILE} in the base {base} is not valid: {error}"
        raise LaneUnknownError(what) from error


def lane_verdict(root: Path, base: str, head: str) -> Verdict:
    """The lane of the change from `base` to `head`, judged by the base commit's careful list."""
    base_sha = resolve(root, base, "base")
    head_sha = resolve(root, head, "head")
    if git_text(root, "rev-parse", "--is-shallow-repository").strip() == "true":
        raise LaneUnknownError(SHALLOW_HISTORY)
    if git(root, "merge-base", base_sha, head_sha).returncode != 0:
        raise LaneUnknownError(f"{base} and {head} have no commit in common")
    lanes = base_lanes(root, base_sha, base)
    changes = changed_files(root, base_sha, head_sha)
    if lanes is None:
        lines = sum(lines_by_area(changes).values())
        records = review_records(changes)
        return Verdict("careful", (NO_CAREFUL_LIST,), lines, records, False, "careful")
    return classify(changes, lanes, quick_lines_since_review(root, base_sha))


def run_lane(root: Path, base: str, head: str, labels: str, machine: bool) -> int:
    """`lane`: print the lane sentence (four lines with --machine); exit 2 if it cannot tell."""
    try:
        verdict = lane_verdict(root, base, head)
    except LaneUnknownError as error:
        print(f"lane: cannot tell the lane: {error}", file=sys.stderr)
        return 2
    names = {label.strip().lower() for label in labels.split(",") if label.strip()}
    verdict = apply_labels(verdict, names)
    if machine:
        print(verdict.lane)
        print(sentence(verdict))
        print(len(verdict.records))
        print("yes" if verdict.emergency else "no")
    else:
        print(sentence(verdict))
    return 0


def commit_texts(root: Path, base_sha: str, head_sha: str) -> list[tuple[str, str]]:
    """(SHA, message) of every non-merge commit in `base..head`, oldest first."""
    shas = git_text(root, "rev-list", "--reverse", "--no-merges", f"{base_sha}..{head_sha}")
    return [(sha, git_text(root, "log", "-1", "--format=%B", sha, "--")) for sha in shas.split()]


def run_commit_msgs(root: Path, base: str, head: str, exempt: Collection[str]) -> int:
    """`commit-msgs`: check every commit message in `base..head`; a base it cannot find fails."""
    try:
        base_sha = resolve(root, base, "base")
        head_sha = resolve(root, head, "head")
    except LaneUnknownError as error:
        print(f"commit messages: cannot check them: {error}")
        return 1
    bad = 0
    for sha, text in commit_texts(root, base_sha, head_sha):
        named = any(sha == n or (len(n) >= MIN_SHA and sha.startswith(n)) for n in exempt)
        subject = (message_lines(text) or [""])[0]
        for what, fix in message_problems(text, trailer=not named):
            print(f"{sha[:7]} {subject}: {what} {ARROW} {fix}")
            bad += 1
    return 1 if bad else 0


def base_guard_rails(root: Path, base_sha: str, base: str) -> tuple[str, ...]:
    """The map's `guard_rails` in the base commit; none if it has no map or no `[lanes]` table."""
    if git(root, "cat-file", "-e", f"{base_sha}:{MAP_FILE}").returncode != 0:
        return ()
    lanes = base_lanes(root, base_sha, base)
    return () if lanes is None else lanes.guard_rails


def must_run(root: Path, base: str, workdir: str) -> bool:
    """Whether the check in `workdir` must run: a change there, in a guard rail or a package file.

    Anything it cannot work out (a bad base, a shallow history, a bad map) means it must run.
    """
    folder = "/".join(part for part in workdir.strip().split("/") if part not in ("", "."))
    if not folder:
        return True
    base_sha = resolve(root, base, "base")
    head_sha = resolve(root, "HEAD", "head")
    if git_text(root, "rev-parse", "--is-shallow-repository").strip() == "true":
        raise LaneUnknownError(SHALLOW_HISTORY)
    if git(root, "merge-base", base_sha, head_sha).returncode != 0:
        raise LaneUnknownError(f"{base} and HEAD have no commit in common")
    extra = base_guard_rails(root, base_sha, base)
    patterns = (f"{folder}/", *GUARD_RAILS, *PACKAGE_FILES, *extra)
    return first_match(changed_files(root, base_sha, head_sha), patterns) is not None


def run_needs_run(root: Path, base: str, workdir: str) -> int:
    """`needs-run`: print `skip` only when nothing the check covers changed, else `run`.

    Both exit 0. A caller skips only on exit 0 with exactly `skip`; a crash, any other exit
    code or any other output means the check runs, so unknown never skips a check.
    """
    try:
        answer = "run" if must_run(root, base, workdir) else "skip"
    except Exception:  # Unknown never skips a check, whatever went wrong.
        answer = "run"
    print(answer)
    return 0


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", type=Path, default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    parser = argparse.ArgumentParser(
        prog="playbook_check.py", description="Check this project against the playbook."
    )
    parser.add_argument("--root", type=Path, default=None, help="The project folder (default: .)")
    parser.add_argument("--version", action="version", version=PLAYBOOK_VERSION)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("structure", parents=[common], help="Folders match the map.")
    commands.add_parser("adapters", parents=[common], help="AI tool files point at AGENTS.md.")
    commands.add_parser("workflows", parents=[common], help="CI actions are pinned.")
    msg = commands.add_parser("commit-msg", parents=[common], help="A commit message is in shape.")
    msg.add_argument("file", type=Path, help="The commit message file.")
    msg.add_argument(
        "--no-trailer", action="store_true", help="Check the first line only (Dependabot)."
    )
    commands.add_parser("pre-push", parents=[common], help="Refuse a push to main.")
    rec = commands.add_parser("record", parents=[common], help="Copy results into QUALITY.md.")
    rec.add_argument("report", type=Path, nargs="?", help="The report scripts/check wrote.")
    rec.add_argument(
        "--note", nargs=2, metavar=("ID", "TEXT"), help="Write one note for question ID instead."
    )
    msgs = commands.add_parser(
        "commit-msgs", parents=[common], help="Every commit message in BASE..HEAD is in shape."
    )
    msgs.add_argument("--base", required=True, help="The branch it merges into (origin/main).")
    msgs.add_argument("--head", default="HEAD", help="The change's last commit (default HEAD).")
    msgs.add_argument(
        "--exempt",
        action="append",
        default=[],
        metavar="SHA",
        help="Skip the trailer (Dependabot).",
    )
    need = commands.add_parser(
        "needs-run",
        parents=[common],
        help="Print skip if nothing a check covers changed, else run.",
    )
    need.add_argument("--base", required=True, help="The branch it merges into (origin/main).")
    need.add_argument("--workdir", required=True, help="The folder the check runs in.")
    results = commands.add_parser(
        "test-results", parents=[common], help="A test run finished and wrote its results."
    )
    results.add_argument("qid", help="The check's question ID, such as RE-2.")
    results.add_argument(
        "file", type=Path, help="The results file the run wrote: JUnit XML, or Playwright JSON."
    )
    results.add_argument(
        "--collected",
        type=Path,
        default=None,
        help="What `pytest --collect-only -q` printed before the run.",
    )
    lane = commands.add_parser("lane", parents=[common], help="Say which lane a change takes.")
    lane.add_argument("--base", required=True, help="The branch it merges into (origin/main).")
    lane.add_argument("--head", default="HEAD", help="The change's last commit (default HEAD).")
    lane.add_argument("--labels", default="", help="The pull request's labels, comma-separated.")
    lane.add_argument(
        "--machine", action="store_true", help="Print lane, sentence, records, emergency."
    )
    return parser


def record(root: Path, report: Path | None, note: list[str] | None) -> list[str]:
    """`record`: the results from a report, or one note; exactly one of the two."""
    if note is not None and report is None:
        return record_note(root, note[0], note[1])
    if report is not None and note is None:
        return record_results(root, report)
    what = "record needs either a report or --note ID TEXT, not both or neither"
    return [problem("record", what, "give one of them")]


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root: Path = args.root if args.root is not None else Path.cwd()
    if args.command == "lane":
        return run_lane(root, args.base, args.head, args.labels, args.machine)
    if args.command == "commit-msgs":
        return run_commit_msgs(root, args.base, args.head, args.exempt)
    if args.command == "needs-run":
        return run_needs_run(root, args.base, args.workdir)
    commands: dict[str, Callable[[], list[str]]] = {
        "structure": lambda: check_structure(root),
        "adapters": lambda: check_adapters(root),
        "workflows": lambda: check_workflows(root),
        "pre-push": lambda: check_pre_push(os.environ.get("PRE_COMMIT_REMOTE_BRANCH")),
        "record": lambda: record(root, args.report, args.note),
        "commit-msg": lambda: check_commit_msg(args.file, trailer=not args.no_trailer),
        "test-results": lambda: check_test_results(args.qid, args.file, args.collected),
    }
    found = commands[args.command]()
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
