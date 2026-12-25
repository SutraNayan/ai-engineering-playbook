"""Tests for the playbook command line."""

import argparse
from pathlib import Path

import pytest

from playbook_tools import cli

ROOT = Path(__file__).resolve().parent.parent


def test_version_prints_version_file(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["--version"]) == 0
    expected = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert capsys.readouterr().out.strip() == expected


def test_unknown_command_returns_2(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["no-such-command"]) == 2
    assert "no-such-command" in capsys.readouterr().err


def test_no_command_returns_2(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main([]) == 2
    assert "usage" in capsys.readouterr().err.lower()


def test_registered_module_runs_its_handler(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(_args: argparse.Namespace) -> int:
        return 7

    def register(subparsers: cli.Subparsers) -> None:
        parser = subparsers.add_parser("hello", help="say hello")
        parser.set_defaults(handler=handler)

    monkeypatch.setattr(cli, "COMMAND_MODULES", [register])
    assert cli.main(["hello"]) == 7
