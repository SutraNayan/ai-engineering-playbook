"""The fixed places: files every project has, in the same spot.

`playbook/fixed-places.toml` lists them. `load_fixed_places` checks every
rule and names the path in any error. This module does not import
`generated`; `generated` imports it to register the `fixed-places` block.
"""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast, get_args

type MinSize = Literal["small", "full"]
type AppliesWhen = Literal["always", "screens", "ai-agent", "runs-live"]

FIXED_PLACES = Path(__file__).resolve().parents[2] / "playbook" / "fixed-places.toml"


@dataclass(frozen=True)
class FixedPlace:
    """One file every project that meets `applies_when` must have."""

    path: str
    holds: str
    min_size: MinSize
    applies_when: AppliesWhen


def _text(label: str, raw: dict[str, object], field: str) -> str:
    value = raw.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}: {field} is missing")
    return value


def _choice(label: str, raw: dict[str, object], field: str, allowed: tuple[str, ...]) -> str:
    value = raw.get(field)
    if not isinstance(value, str) or value not in allowed:
        raise ValueError(f"{label}: unknown {field} {value!r}; use one of {', '.join(allowed)}")
    return value


def _build(raw: dict[str, object], seen: set[str]) -> FixedPlace:
    path = _text("place", raw, "path")
    if path in seen:
        raise ValueError(f"{path}: duplicate path")
    min_size = _choice(path, raw, "min_size", get_args(MinSize.__value__))
    applies_when = _choice(path, raw, "applies_when", get_args(AppliesWhen.__value__))
    return FixedPlace(
        path=path,
        holds=_text(path, raw, "holds"),
        min_size=cast(MinSize, min_size),
        applies_when=cast(AppliesWhen, applies_when),
    )


def load_fixed_places(path: Path) -> list[FixedPlace]:
    """Read the list at `path`; raise ValueError naming the path on any rule break."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    rows = cast(list[dict[str, object]], data.get("place", []))
    loaded: list[FixedPlace] = []
    seen: set[str] = set()
    for raw in rows:
        place = _build(raw, seen)
        seen.add(place.path)
        loaded.append(place)
    return loaded


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def render() -> str:
    """Render the table for the generated `fixed-places` block."""
    lines = ["| Place | What it holds | Size | Applies when |", "|---|---|---|---|"]
    for p in load_fixed_places(FIXED_PLACES):
        size = "small and full" if p.min_size == "small" else "full only"
        lines.append(f"| `{p.path}` | {_cell(p.holds)} | {size} | {p.applies_when} |")
    return "\n".join(lines)
