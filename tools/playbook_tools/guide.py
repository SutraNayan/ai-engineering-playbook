"""The guide: what to check for each technology, which tool does it, and why.

`guide/technologies.toml` and `guide/tools.toml` hold it. `playbook suggest` reads a project,
finds what nobody has decided yet (the project checker's `libraries --undecided`), and prints
one page a person can approve. What the guide does not know is named too, never left out.
This module does not import `generated`; `generated` imports it to register its page.
"""

import argparse
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from playbook_tools.cli import Subparsers

ROOT = Path(__file__).resolve().parents[2]
CHECKER = Path("templates") / "project" / "scripts" / "playbook_check.py"
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
# The questions of playbook/01-questions.md the guide uses, in a few plain words.
ASKS = {
    "RE-2": "Does it still work?",
    "RE-4": "Do the screens work?",
    "SE-2": "Is the code safe?",
    "SE-3": "Are the packages safe?",
    "SE-6": "Is the automation safe?",
    "CQ-1": "Is the code tidy?",
    "CQ-3": "Is every value the right kind?",
    "CQ-4": "Is it simple enough?",
    "OP-4": "Is the data safe?",
    "PE-1": "Is it fast?",
    "AC-1": "Can everyone use it?",
    "AI-1": "Does the AI still answer well?",
}
AREAS = ("Languages", "Front end", "Back end", "Data", "Around it")


@dataclass(frozen=True)
class Tool:
    """A tool the guide can suggest, and who makes it."""

    name: str
    maker: str
    link: str
    packages: tuple[str, ...]
    looked_up: str
    note: str = ""


@dataclass(frozen=True)
class Check:
    """One thing to check: the question, the tool that answers it, and why it matters."""

    question: str
    tool: str
    why: str


@dataclass(frozen=True)
class Technology:
    """A language, framework, library or service, and how its use is checked."""

    name: str
    area: str
    found_by: tuple[str, ...]
    ready: str
    link: str
    looked_up: str
    gap: str
    checks: tuple[Check, ...]
    tried: str = ""


@dataclass(frozen=True)
class Guide:
    technologies: tuple[Technology, ...]
    tools: dict[str, Tool]


def _text(raw: dict[str, object], key: str) -> str:
    value = raw.get(key, "")
    return value if isinstance(value, str) else ""


def _texts(raw: dict[str, object], key: str) -> tuple[str, ...]:
    return tuple(str(item) for item in cast(list[object], raw.get(key, [])))


def _tables(path: Path, key: str) -> list[dict[str, object]]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return cast(list[dict[str, object]], data.get(key, []))


def load_guide(root: Path) -> Guide:
    """Read both files of the guide."""
    folder = root / "guide"
    tools = [
        Tool(
            _text(raw, "name"),
            _text(raw, "maker"),
            _text(raw, "link"),
            _texts(raw, "packages"),
            _text(raw, "looked_up"),
            _text(raw, "note"),
        )
        for raw in _tables(folder / "tools.toml", "tool")
    ]
    technologies = [
        Technology(
            _text(raw, "name"),
            _text(raw, "area"),
            _texts(raw, "found_by"),
            _text(raw, "ready"),
            _text(raw, "link"),
            _text(raw, "looked_up"),
            _text(raw, "gap"),
            tuple(
                Check(_text(c, "question"), _text(c, "tool"), _text(c, "why"))
                for c in cast(list[dict[str, object]], raw.get("check", []))
            ),
            _text(raw, "tried"),
        )
        for raw in _tables(folder / "technologies.toml", "technology")
    ]
    return Guide(tuple(technologies), {tool.name: tool for tool in tools})


def same_name(name: str) -> str:
    """As the project checker compares names: `Foo_Bar` and `foo-bar` are one package."""
    return re.sub(r"[-_.]+", "-", name.strip()).lower()


def _tool_problems(tool: Tool) -> list[str]:
    found = [
        f"{tool.name}: {key} is missing"
        for key, text in (("maker", tool.maker), ("link", tool.link))
        if not text
    ]
    if not tool.link.startswith("https://"):
        found.append(f"{tool.name}: link is not a web address")
    if not DATE.fullmatch(tool.looked_up):
        found.append(f"{tool.name}: looked_up is not a date")
    return found


def _check_problems(guide: Guide, where: str, check: Check) -> list[str]:
    found: list[str] = []
    if check.tool not in guide.tools:
        found.append(f"{where}: {check.tool} is not in tools.toml")
    if check.question not in ASKS:
        found.append(f"{where}: {check.question} has no plain words in the guide")
    if not check.why:
        found.append(f"{where}: {check.tool} does not say why")
    return found


def _technology_problems(guide: Guide, tech: Technology, profiles: set[str]) -> list[str]:
    where = tech.name or "a technology without a name"
    found: list[str] = []
    if tech.area not in AREAS:
        found.append(f"{where}: unknown area {tech.area!r}")
    if not tech.checks and not tech.gap:
        found.append(f"{where}: has neither a check nor a gap")
    if tech.ready and tech.ready not in profiles:
        found.append(f"{where}: there is no ready-made set named {tech.ready}")
    if not tech.link.startswith("https://") or not DATE.fullmatch(tech.looked_up):
        found.append(f"{where}: needs its official page and the date it was looked up")
    if not tech.found_by:
        found.append(f"{where}: found_by is missing")
    return found + [p for check in tech.checks for p in _check_problems(guide, where, check)]


def guide_problems(guide: Guide, profiles: set[str]) -> list[str]:
    """Every rule the guide breaks: nothing may be suggested without a maker, a link, a date
    and a reason, and one name leads to one technology."""
    found = [p for tool in guide.tools.values() for p in _tool_problems(tool)]
    names: dict[str, str] = {}
    for tech in guide.technologies:
        found += _technology_problems(guide, tech, profiles)
        for name in tech.found_by:
            if names.setdefault(same_name(name), tech.name) != tech.name:
                found.append(f"{tech.name}: {name} also belongs to {names[same_name(name)]}")
    return found


def check_table(guide: Guide, tech: Technology) -> list[str]:
    """The checks of one technology, as a table a person can read."""
    lines = ["| The question | Tool | Made by | Why |", "|---|---|---|---|"]
    for check in tech.checks:
        tool = guide.tools[check.tool]
        lines.append(
            f"| {ASKS[check.question]} | [{tool.name}]({tool.link}) | {tool.maker} | {check.why} |"
        )
    notes = {check.tool: guide.tools[check.tool].note for check in tech.checks}
    for name, note in notes.items():
        if note:
            lines += ["", f"**{name}:** {note}."]
    return lines


def _tested(tech: Technology) -> str:
    if tech.ready:
        return f"The ready-made set `{tech.ready}` has these, each tested with a planted mistake."
    if tech.tried:
        return f"{tech.tried}."
    return f"Looked up on {tech.looked_up}, not tested by the playbook yet."


def render(root: Path = ROOT) -> str:
    """The body of guide/README.md."""
    guide = load_guide(root)
    lines: list[str] = []
    for area in AREAS:
        lines += [f"## {area}", ""]
        for tech in (t for t in guide.technologies if t.area == area):
            lines += [f"### {tech.name}", "", f"{_tested(tech)} [Official page]({tech.link})."]
            lines += ["", *check_table(guide, tech), ""]
            if tech.gap:
                lines += [f"**No good tool:** {tech.gap}.", ""]
    return "\n".join(lines).rstrip() + "\n"


def undecided(root: Path, repo: Path) -> list[tuple[str, str]]:
    """Each name nobody has decided on in `repo`, with the first file that uses it."""
    argv = [sys.executable, "-B", str(root / CHECKER), "--root", str(repo)]
    done = subprocess.run(  # noqa: S603 (the playbook's own script)
        [*argv, "libraries", "--undecided"], capture_output=True, text=True, check=False
    )
    if done.returncode != 0:
        raise ValueError(done.stdout.strip() or done.stderr.strip() or "the check did not run")
    pairs = [line.partition("\t") for line in done.stdout.splitlines() if line]
    return [(name, path) for name, _, path in pairs]


def _to_look_up(name: str, path: str) -> str:
    """One line for a name the guide does not have. The checker names a file when it can't read
    the packages in it, or when somebody else's code was copied in."""
    if name == path.rsplit("/", 1)[-1]:
        if ".min." in name:
            return f"- `{name}` in {path}: somebody else's code, copied in. Find out what it is"
        return f"- {path} is a list of packages this page can't read: go through each one in it"
    if name.startswith("."):
        return f"- files that end in `{name}`, such as {path}: find out what they are"
    return f"- `{name}` in {path}"


def suggestion(guide: Guide, names: list[tuple[str, str]]) -> str:
    """One page for the owner: what to check for each name, and what the guide does not know."""
    if not names:
        return "Every language and library has its checks decided.\n"
    known: dict[str, Technology] = {
        same_name(name): tech for tech in guide.technologies for name in tech.found_by
    }
    groups: dict[str, list[tuple[str, str]]] = {}
    unknown: list[tuple[str, str]] = []
    helpers: list[tuple[str, str, str]] = []
    packages = {same_name(p): tool for tool in guide.tools.values() for p in tool.packages}
    for name, path in names:
        tech = known.get(same_name(name))
        if tech is not None:
            groups.setdefault(tech.name, []).append((name, path))
        elif same_name(name) in packages:
            helpers.append((name, path, packages[same_name(name)].name))
        else:
            unknown.append((name, path))
    lines = ["# What should check what this project uses", ""]
    lines += ["Nothing is installed until you say yes.", ""]
    for tech in (t for t in guide.technologies if t.name in groups):
        used = ", ".join(f"`{name}` in {path}" for name, path in groups[tech.name])
        lines += [f"## {tech.name}", "", f"Found: {used}. {_tested(tech)}", ""]
        lines += [*check_table(guide, tech), ""]
        if tech.gap:
            lines += [f"**No good tool:** {tech.gap}.", ""]
    if unknown:
        lines += ["## Not in the guide: look these up", ""]
        lines += [_to_look_up(name, path) for name, path in unknown]
        lines += [
            "",
            "Each one still needs an answer. It can be that it needs no check of its own, ",
        ]
        lines[-1] += "or that there is no good tool, with what is done instead."
        lines += [""]
    if helpers:
        lines += ["## Tools that do the checking", ""]
        lines += [f"- `{name}` in {path}: part of {tool}" for name, path, tool in helpers]
        lines += [""]
    return "\n".join(lines).rstrip() + "\n"


def run(args: argparse.Namespace) -> int:
    """Handler for `playbook suggest REPO`."""
    root: Path = args.playbook_root
    repo: Path = args.repo
    if not repo.is_dir():
        print(f"playbook suggest: there is no folder {repo}", file=sys.stderr)
        return 2
    try:
        names = undecided(root, repo)
    except ValueError as error:
        print(f"playbook suggest: {error}", file=sys.stderr)
        return 1
    print(suggestion(load_guide(root), names), end="")
    return 0


def register(subparsers: "Subparsers") -> None:
    parser = subparsers.add_parser(
        "suggest", help="Say what should check the languages and libraries a project uses."
    )
    parser.add_argument("repo", type=Path, help="The project folder. It is only read.")
    parser.add_argument("--playbook-root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    parser.set_defaults(handler=run)
