"""Tests for the document checker."""

import argparse
from pathlib import Path

import pytest

from playbook_tools import doccheck


def make(tmp_path: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return tmp_path


def messages(root: Path) -> list[str]:
    return [p.message for p in doccheck.check_docs(root)]


def test_clean_docs_have_no_problems(tmp_path: Path) -> None:
    make(
        tmp_path,
        {
            "a.md": "# A\n\n[b](b.md#hello-world) [s](#sub)\n\n## Sub\n",
            "b.md": "# B\n\n## Hello, World!\n",
        },
    )
    assert doccheck.check_docs(tmp_path) == []


def test_broken_relative_link_reported_with_line(tmp_path: Path) -> None:
    make(tmp_path, {"a.md": "# A\n\ntext\n[x](missing.md)\n"})
    [problem] = doccheck.check_docs(tmp_path)
    assert problem.path == tmp_path / "a.md"
    assert problem.line == 4
    assert "missing.md" in problem.message


def test_link_to_missing_anchor_reported(tmp_path: Path) -> None:
    make(tmp_path, {"a.md": "# A\n\n[x](b.md#nope) [y](#also-nope)\n", "b.md": "# B\n"})
    found = messages(tmp_path)
    assert len(found) == 2
    assert any("nope" in m for m in found)


def test_external_links_ignored(tmp_path: Path) -> None:
    make(
        tmp_path, {"a.md": "# A\n\n[x](https://example.com/zz) [m](mailto:a@b.c) [h](http://x.y)\n"}
    )
    assert doccheck.check_docs(tmp_path) == []


def test_two_h1_reported(tmp_path: Path) -> None:
    make(tmp_path, {"a.md": "# A\n\n# B\n"})
    assert any("heading" in m for m in messages(tmp_path))


def test_no_h1_reported(tmp_path: Path) -> None:
    make(tmp_path, {"a.md": "## A\n"})
    assert any("heading" in m for m in messages(tmp_path))


def test_whitespace_problems(tmp_path: Path) -> None:
    make(tmp_path, {"a.md": "# A \n", "b.md": "# B\n\n", "c.md": "# C"})
    found = messages(tmp_path)
    assert any("trailing space" in m for m in found)
    assert sum("newline" in m for m in found) == 2


def test_duplicate_headings_get_numbered_anchors(tmp_path: Path) -> None:
    make(tmp_path, {"a.md": "# A\n\n## Same\n\n## Same\n\n[x](#same-1) [y](#same-2)\n"})
    assert len(messages(tmp_path)) == 1


def test_code_is_ignored(tmp_path: Path) -> None:
    text = "# A\n\n```md\n# Not a heading\n[x](gone.md)\n```\n\n`[y](gone.md)` ok\n"
    make(tmp_path, {"a.md": text})
    assert doccheck.check_docs(tmp_path) == []


def test_link_with_title_and_directory_and_query(tmp_path: Path) -> None:
    make(
        tmp_path,
        {"a.md": '# A\n\n[x](sub/b.md "t") [d](sub) [e](<sub/b.md>)\n', "sub/b.md": "# B\n"},
    )
    assert doccheck.check_docs(tmp_path) == []


def test_skipped_directories(tmp_path: Path) -> None:
    make(
        tmp_path,
        {
            "a.md": "# A\n",
            ".venv/x.md": "bad",
            ".superpowers/y.md": "bad",
            "node_modules/z.md": "bad",
        },
    )
    assert doccheck.check_docs(tmp_path) == []


def test_run_reports_and_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    make(tmp_path, {"a.md": "# A\n"})
    assert doccheck.run(argparse.Namespace(root=tmp_path)) == 0
    make(tmp_path, {"b.md": "# B\n[x](no.md)\n"})
    assert doccheck.run(argparse.Namespace(root=tmp_path)) == 1
    assert "b.md:2" in capsys.readouterr().out


def test_pointer_file_needs_no_heading(tmp_path: Path) -> None:
    make(tmp_path, {"CLAUDE.md": "@AGENTS.md\n", "AGENTS.md": "# Rules\n"})
    assert doccheck.check_docs(tmp_path) == []


def test_pointer_file_with_prose_still_needs_h1(tmp_path: Path) -> None:
    make(tmp_path, {"CLAUDE.md": "@AGENTS.md\n\nsome notes\n", "AGENTS.md": "# Rules\n"})
    assert any("heading" in m for m in messages(tmp_path))


def test_heading_with_inline_code_anchor_resolves(tmp_path: Path) -> None:
    make(tmp_path, {"a.md": "# A\n\n## The `foo` flag\n\n[x](#the-foo-flag)\n"})
    assert doccheck.check_docs(tmp_path) == []
