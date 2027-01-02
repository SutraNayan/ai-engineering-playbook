"""The `playbook` command.

Each subcommand lives in its own module and offers a `register(subparsers)`
function. To add a command, import its `register` and append it to
`COMMAND_MODULES`. A command's handler is attached with
`parser.set_defaults(handler=...)`; it takes the parsed arguments and returns
the exit code.
"""

import argparse
import sys
from collections.abc import Callable
from pathlib import Path

from playbook_tools import audit, doccheck, generated, guide, init

type Subparsers = argparse._SubParsersAction[argparse.ArgumentParser]  # pyright: ignore[reportPrivateUsage]
type Registrar = Callable[[Subparsers], None]
type Handler = Callable[[argparse.Namespace], int]

# Later tasks add their `register` functions here.
COMMAND_MODULES: list[Registrar] = [
    generated.register,
    doccheck.register,
    init.register,
    audit.register,
    guide.register,
]


def read_version() -> str:
    """Return the playbook version, read from the VERSION file at the repo root."""
    version_file = Path(__file__).resolve().parents[2] / "VERSION"
    return version_file.read_text(encoding="utf-8").strip()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="playbook", description="Tools for the engineering playbook."
    )
    parser.add_argument("--version", action="version", version=read_version())
    subparsers = parser.add_subparsers(dest="command", required=True, metavar="command")
    for register in COMMAND_MODULES:
        register(subparsers)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the command line and return the exit code."""
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return stop.code if isinstance(stop.code, int) else 2
    handler: Handler = args.handler
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
