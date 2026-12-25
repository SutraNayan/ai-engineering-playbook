"""Tests for the decision records in docs/adr."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADR_DIR = ROOT / "docs" / "adr"
INDEX_LINK = re.compile(r"\]\((ADR-[^)]+\.md)\)")


def _adr_files() -> list[Path]:
    return sorted(ADR_DIR.glob("ADR-*.md"))


def test_every_adr_is_in_the_index_and_back() -> None:
    index = (ADR_DIR / "README.md").read_text(encoding="utf-8")
    linked = sorted(INDEX_LINK.findall(index))
    on_disk = [path.name for path in _adr_files()]
    assert on_disk, "no decision records found"
    assert on_disk == linked


def test_every_adr_has_status_date_and_decider() -> None:
    files = _adr_files()
    assert files, "no decision records found"
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert re.search(r"^- \*\*Status:\*\* \S", text, re.MULTILINE), path.name
        assert re.search(r"^- \*\*Date:\*\* \d{4}-\d{2}-\d{2}$", text, re.MULTILINE), path.name
        assert re.search(r"^- \*\*Decided by:\*\* \S", text, re.MULTILINE), path.name
