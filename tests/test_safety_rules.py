"""The playbook's own semgrep rules (`.semgrep/safety.yml`), tried on real code.

`tests/fixtures/safety/bad.tsx` has one hole on each marked line, and every one must be found.
`good.tsx` has safe ways to write the same things, and none may be stopped. This needs no rules
from the internet, only semgrep itself, which the first run downloads, so it is a slow test.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "safety"
RULES = ROOT / "profiles" / "language" / "nextjs" / "files" / "full" / "web" / ".semgrep"
MARK = re.compile(r"(?://|<!--) ([a-z]+(?:-[a-z]+){2,})(?: -->)?$")
SEMGREP = ("uvx", "semgrep@1.188.0", "scan", "--metrics=off", "--json", "--quiet")


def marked(path: Path) -> set[tuple[str, int, str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return {(path.name, n, m[1]) for n, line in enumerate(lines, 1) if (m := MARK.search(line))}


def test_every_rule_has_a_hole_to_find() -> None:
    rules = set(re.findall(r"^  - id: (\S+)$", (RULES / "safety.yml").read_text("utf-8"), re.M))
    assert len(rules) == 7
    assert {rule for path in FIXTURES.glob("bad.*") for _, _, rule in marked(path)} == rules
    assert not any(marked(path) for path in FIXTURES.glob("good.*"))


@pytest.mark.slow
def test_sample_holes_are_found_and_safe_code_is_left_alone(tmp_path: Path) -> None:
    for path in FIXTURES.iterdir():  # semgrep skips a folder named tests.
        shutil.copy(path, tmp_path)
    done = subprocess.run(  # noqa: S603 (fixed arguments)
        [*SEMGREP, "--config", str(RULES / "safety.yml"), "."],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    data = json.loads(done.stdout)
    assert data["errors"] == []
    found = {
        (Path(hit["path"]).name, hit["start"]["line"], hit["check_id"].rsplit(".", 1)[-1])
        for hit in data["results"]
    }
    assert found == {mark for path in FIXTURES.glob("bad.*") for mark in marked(path)}
