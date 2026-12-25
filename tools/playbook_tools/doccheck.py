"""Check the repo's Markdown documents.

Checks every `*.md` outside skipped directories: relative links and `#anchors`
resolve, there is exactly one `# ` heading, the file ends with one newline, and
no line has trailing spaces. Anchors follow GitHub's slug rule.
"""

import argparse
import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playbook_tools.cli import Subparsers

SKIP_DIRS = {".venv", "node_modules", ".git", ".superpowers", ".pytest_cache", ".ruff_cache"}
FENCE = re.compile(r"^\s*(```|~~~)")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
LINK = re.compile(r"\[[^\]]*\]\((<[^>]*>|[^)\s]*)(?:\s+[^)]*)?\)")
INLINE_CODE = re.compile(r"`[^`]*`")
IMPORT_LINE = re.compile(r"^@\S+$")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


@dataclass(frozen=True)
class Problem:
    path: Path
    line: int
    message: str


def slugify(heading: str) -> str:
    """GitHub's anchor rule: lowercase, drop punctuation except `-`, spaces to `-`."""
    kept = "".join(c for c in heading.lower() if c.isalnum() or c in "-_ ")
    return kept.replace(" ", "-")


def _prose_lines(text: str) -> list[tuple[int, str]]:
    """Return (line number, line) for lines outside fenced code."""
    lines: list[tuple[int, str]] = []
    fenced = False
    for number, line in enumerate(text.split("\n"), start=1):
        if FENCE.match(line):
            fenced = not fenced
        elif not fenced:
            lines.append((number, line))
    return lines


def _headings(text: str) -> list[tuple[int, int, str]]:
    """Return (line, level, text) for each heading."""
    found: list[tuple[int, int, str]] = []
    for number, line in _prose_lines(text):
        match = HEADING.match(line)
        if match:
            found.append((number, len(match.group(1)), match.group(2)))
    return found


def anchors(text: str) -> set[str]:
    """Return the anchors a document offers, numbering duplicates the GitHub way."""
    seen: dict[str, int] = {}
    result: set[str] = set()
    for _, _, title in _headings(text):
        slug = slugify(title)
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        result.add(slug if count == 0 else f"{slug}-{count}")
    return result


def _whitespace_problems(path: Path, text: str) -> list[Problem]:
    problems = [
        Problem(path, number, "trailing spaces")
        for number, line in enumerate(text.split("\n"), start=1)
        if line != line.rstrip(" \t")
    ]
    if not text.endswith("\n") or text.endswith("\n\n"):
        count = len(text.split("\n"))
        problems.append(Problem(path, count, "file must end with exactly one newline"))
    return problems


def _is_pointer_file(text: str) -> bool:
    """True if every non-blank line is an `@path` import (e.g. CLAUDE.md)."""
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    return bool(lines) and all(IMPORT_LINE.match(line) for line in lines)


def _heading_problems(path: Path, text: str) -> list[Problem]:
    if _is_pointer_file(text):
        return []
    h1s = [number for number, level, _ in _headings(text) if level == 1]
    if len(h1s) == 1:
        return []
    line = h1s[1] if h1s else 1
    return [Problem(path, line, f"expected exactly one '# ' heading, found {len(h1s)}")]


def _link_problem(path: Path, line: int, target: str, cache: dict[Path, set[str]]) -> str | None:
    target = target.strip("<>")
    if not target or SCHEME.match(target):
        return None
    file_part, _, fragment = target.partition("#")
    destination = (path.parent / file_part.partition("?")[0]).resolve() if file_part else path
    if not destination.exists():
        return f"broken link: {target}"
    if fragment and destination.suffix == ".md" and destination.is_file():
        if destination not in cache:
            cache[destination] = anchors(destination.read_text(encoding="utf-8"))
        if fragment.lower() not in cache[destination]:
            return f"missing anchor: {target}"
    return None


def _link_problems(path: Path, text: str, cache: dict[Path, set[str]]) -> list[Problem]:
    problems: list[Problem] = []
    for number, line in _prose_lines(text):
        for match in LINK.finditer(INLINE_CODE.sub("", line)):
            message = _link_problem(path, number, match.group(1), cache)
            if message:
                problems.append(Problem(path, number, message))
    return problems


def _markdown_files(root: Path) -> list[Path]:
    return sorted(
        p for p in root.rglob("*.md") if not SKIP_DIRS.intersection(p.relative_to(root).parts)
    )


def check_docs(root: Path) -> list[Problem]:
    """Return every problem found in the Markdown files under `root`."""
    cache: dict[Path, set[str]] = {}
    problems: list[Problem] = []
    for path in _markdown_files(root):
        text = path.read_text(encoding="utf-8")
        problems += _whitespace_problems(path, text)
        problems += _heading_problems(path, text)
        problems += _link_problems(path, text, cache)
    return problems


def run(args: argparse.Namespace) -> int:
    """Handler for `playbook doccheck [root]`."""
    root: Path = args.root
    problems = check_docs(root)
    for problem in problems:
        try:
            shown = problem.path.relative_to(root)
        except ValueError:
            shown = problem.path
        print(f"{shown}:{problem.line}: {problem.message}")
    return 1 if problems else 0


def register(subparsers: "Subparsers") -> None:
    parser = subparsers.add_parser("doccheck", help="Check links, headings and whitespace.")
    parser.add_argument("root", nargs="?", type=Path, default=Path("."), help="Folder to check.")
    parser.set_defaults(handler=run)
