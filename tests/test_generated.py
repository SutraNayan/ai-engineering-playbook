"""Tests for generated blocks."""

import argparse
from pathlib import Path

import pytest

from playbook_tools import generated

DOC = "# T\n\nintro\n\n<!-- generated:list -->\nold\n<!-- /generated:list -->\n\noutro\n"


def write(tmp_path: Path, text: str = DOC) -> Path:
    path = tmp_path / "doc.md"
    path.write_text(text, encoding="utf-8")
    return path


def test_update_blocks_replaces_only_marked_text(tmp_path: Path) -> None:
    path = write(tmp_path)
    assert generated.update_blocks(path, {"list": lambda: "new"}) is True
    assert path.read_text(encoding="utf-8") == DOC.replace("old", "new")
    assert generated.update_blocks(path, {"list": lambda: "new"}) is False


def test_stale_blocks_names_the_stale_block(tmp_path: Path) -> None:
    path = write(tmp_path)
    renderers = {"list": lambda: "new"}
    assert generated.stale_blocks(path, renderers) == ["list"]
    assert path.read_text(encoding="utf-8") == DOC
    generated.update_blocks(path, renderers)
    assert generated.stale_blocks(path, renderers) == []


def test_missing_end_marker_is_an_error(tmp_path: Path) -> None:
    path = write(tmp_path, "<!-- generated:list -->\nold\n")
    with pytest.raises(ValueError, match="list"):
        generated.update_blocks(path, {"list": lambda: "new"})


def test_missing_start_marker_is_an_error(tmp_path: Path) -> None:
    path = write(tmp_path, "nothing here\n")
    with pytest.raises(ValueError, match="list"):
        generated.stale_blocks(path, {"list": lambda: "new"})


def test_empty_registry_succeeds_and_says_so(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(generated, "BLOCKS", {})
    for argv in ([], ["--check"]):
        args = argparse.Namespace(check=bool(argv))
        assert generated.run(args) == 0
    assert "no generated blocks" in capsys.readouterr().out.lower()


def test_run_check_lists_stale_and_exit_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write(tmp_path)
    monkeypatch.setattr(generated, "BLOCKS", {Path("doc.md"): {"list": lambda: "new"}})
    monkeypatch.setattr(generated, "find_root", lambda: tmp_path)
    assert generated.run(argparse.Namespace(check=True)) == 1
    assert "doc.md: list" in capsys.readouterr().out
    assert generated.run(argparse.Namespace(check=False)) == 0
    assert generated.run(argparse.Namespace(check=True)) == 0


def test_find_root_has_a_version_file() -> None:
    assert (generated.find_root() / "VERSION").is_file()
