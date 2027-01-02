"""Keep marked blocks in documents in step with their data sources.

A block sits between `<!-- generated:NAME -->` and `<!-- /generated:NAME -->`.
`BLOCKS` maps each document, as a path relative to the repo root, to the
renderers that produce its blocks. The repo root is found from the package
location (`tools/playbook_tools/` sits two levels below it), not from the
working directory, so the command gives the same answer wherever it is run.
"""

import argparse
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING

from playbook_tools import fixed_places, guide, questions

if TYPE_CHECKING:
    from playbook_tools.cli import Subparsers

type Renderers = Mapping[str, Callable[[], str]]

# These modules do not import this one, so registering here causes no import cycle.
BLOCKS: dict[Path, Renderers] = {
    Path("playbook/01-questions.md"): {"questions": questions.render},
    Path("playbook/03-structure.md"): {"fixed-places": fixed_places.render},
    Path("guide/README.md"): {"technologies": guide.render},
}


def find_root() -> Path:
    """Return the repo root, found from this package's location."""
    return Path(__file__).resolve().parents[2]


def _pattern(name: str) -> re.Pattern[str]:
    start = re.escape(f"<!-- generated:{name} -->")
    end = re.escape(f"<!-- /generated:{name} -->")
    return re.compile(rf"(?P<head>{start}\n)(?P<body>.*?)(?P<tail>{end})", re.DOTALL)


def _replace(text: str, name: str, body: str) -> str:
    match = _pattern(name).search(text)
    if match is None:
        raise ValueError(f"block '{name}': start marker or end marker is missing")
    fresh = body.rstrip("\n") + "\n"
    return text[: match.start("body")] + fresh + text[match.end("body") :]


def _render_all(text: str, renderers: Renderers) -> str:
    for name, render in renderers.items():
        text = _replace(text, name, render())
    return text


def update_blocks(path: Path, renderers: Renderers) -> bool:
    """Rewrite the marked blocks in `path`; return True if anything changed."""
    text = path.read_text(encoding="utf-8")
    new = _render_all(text, renderers)
    if new == text:
        return False
    path.write_text(new, encoding="utf-8")
    return True


def stale_blocks(path: Path, renderers: Renderers) -> list[str]:
    """Return the names of blocks in `path` that differ from their renderers."""
    text = path.read_text(encoding="utf-8")
    return [name for name, render in renderers.items() if _replace(text, name, render()) != text]


def run(args: argparse.Namespace) -> int:
    """Handler for `playbook generate [--check]`."""
    if not BLOCKS:
        print("No generated blocks are registered; nothing to do.")
        return 0
    root = find_root()
    stale: list[str] = []
    for relative, renderers in BLOCKS.items():
        path = root / relative
        if args.check:
            stale.extend(f"{relative}: {name}" for name in stale_blocks(path, renderers))
        elif update_blocks(path, renderers):
            print(f"updated {relative}")
    if stale:
        print("Stale generated blocks (run `playbook generate`):")
        print("\n".join(stale))
        return 1
    return 0


def register(subparsers: "Subparsers") -> None:
    parser = subparsers.add_parser("generate", help="Refresh generated blocks in documents.")
    parser.add_argument("--check", action="store_true", help="Exit 1 if any block is stale.")
    parser.set_defaults(handler=run)
