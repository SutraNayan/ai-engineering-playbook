"""Turn a folder of templates into a folder of files.

A template file whose name ends `.tmpl` is filled in with
`string.Template.substitute`, and the `.tmpl` ending is dropped. Any other file
is copied byte for byte. A `$name` with no value raises KeyError. Every file is
rendered in memory first, so a missing value writes nothing at all.

`plan_tree` renders without writing, so a caller can plan several trees, check
them together and only then `write_tree`. Its `rename` callback changes each
output path, for example to swap a placeholder folder name for a real one.
"""

import shutil
from collections.abc import Callable, Mapping
from pathlib import Path
from string import Template

SUFFIX = ".tmpl"


def output_path(relative: Path) -> Path:
    """The path a template writes to: the same path without a `.tmpl` ending."""
    if relative.name.endswith(SUFFIX):
        return relative.with_name(relative.name.removesuffix(SUFFIX))
    return relative


def template_files(src: Path) -> list[Path]:
    """Every file under `src`, as paths relative to it, in sorted order."""
    return sorted(p.relative_to(src) for p in src.rglob("*") if p.is_file())


def _content(path: Path, values: Mapping[str, str]) -> bytes:
    if not path.name.endswith(SUFFIX):
        return path.read_bytes()
    text = Template(path.read_text(encoding="utf-8")).substitute(values)
    return text.encode("utf-8")


type Planned = tuple[Path, Path, bytes]


def _same(path: Path) -> Path:
    return path


def plan_tree(
    src: Path,
    values: Mapping[str, str],
    include: Callable[[Path], bool],
    rename: Callable[[Path], Path] = _same,
) -> list[Planned]:
    """Render every file under `src` that `include` accepts, without writing anything.

    `include` gets each template's path relative to `src`. Returns (output path
    relative to the destination, source file, content) for each file.
    """
    return [
        (rename(output_path(relative)), src / relative, _content(src / relative, values))
        for relative in template_files(src)
        if include(relative)
    ]


def write_tree(dest: Path, planned: list[Planned]) -> list[Path]:
    """Write planned files under `dest`; return them in sorted order of their paths."""
    ordered = sorted(planned, key=lambda item: item[0])
    for relative, source, content in ordered:
        target = dest / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        shutil.copymode(source, target)
    return [dest / relative for relative, _, _ in ordered]


def render_tree(
    src: Path, dest: Path, values: Mapping[str, str], include: Callable[[Path], bool]
) -> list[Path]:
    """Render every file under `src` that `include` accepts into `dest`.

    `include` gets each template's path relative to `src`. Returns the files
    written, in sorted order of their output paths.
    """
    return write_tree(dest, plan_tree(src, values, include))
