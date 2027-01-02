"""Tests for the ready-made sets proven in release 1.5.0. They need no network and install nothing;
`test_samples.py` builds real projects from the sets and proves every check."""

import json
import re
import tomllib
from pathlib import Path

import pytest

from playbook_tools import cli, init
from playbook_tools.profiles import PROFILE_FLAGS, Profile, find_profiles, load_profile
from playbook_tools.questions import load_questions
from sample_mistakes import MISTAKES
from test_init import confirm_lanes
from test_playbook_check import run_check

ROOT = Path(__file__).resolve().parent.parent
LANGUAGES = ROOT / "profiles" / "language"
QUESTIONS = load_questions(ROOT / "playbook" / "questions.toml")
SETS = sorted(MISTAKES)
WEB = ("astro", "javascript-site", "nextjs")
FOLDER = {**dict.fromkeys([*WEB, "typescript-web"], "web"), "typescript-service": "server"}
WITH_NPM = sorted(FOLDER)
TYPESCRIPT = load_profile(LANGUAGES / "typescript-web")
# Files that say the same in every set that has them: change one, change them all.
SAME = (
    "full/web/src/core/index.ts",
    "full/web/src/core/ports/index.ts",
    "full/web/tests/core.test.ts",
    "full/web/tests/settings.test.ts",
    "small/web/tests/rules.test.ts",
    "small/web/tests/settings.test.ts",
)
PINNED = re.compile(r"\d+\.\d+\.\d+")


def profile(name: str) -> Profile:
    return load_profile(LANGUAGES / name)


def files(name: str) -> Path:
    return LANGUAGES / name / "files"


@pytest.mark.parametrize("name", SETS)
def test_every_check_has_a_planted_mistake(name: str) -> None:
    sets = [profile(name)]
    if name == "typescript-web":  # Its mistakes include those of the set on top of it.
        sets.append(load_profile(ROOT / "profiles" / "product" / "web-app"))
    answered = {q for one in sets for q, answer in one.answers.items() if answer.gap is None}
    assert {m.qid for m in MISTAKES[name]} == answered


def test_every_ready_set_has_planted_mistakes() -> None:
    found = find_profiles(ROOT / "profiles")
    assert set(MISTAKES) == {name for name, one in found.items() if one.kind == "language"}


@pytest.mark.parametrize("name", sorted(find_profiles(ROOT / "profiles")))
def test_setup_looks_for_files_the_set_has(name: str) -> None:
    """`if [ -f web/x ]` on a name the set never writes would skip that step in silence."""
    (folder,) = (ROOT / "profiles").glob(f"*/{name}")
    for path in re.findall(r"\[ -f ([\w./-]+)", "\n".join(load_profile(folder).setup)):
        if not path.endswith(("package-lock.json", "uv.lock")):  # Setup itself writes those.
            assert list(folder.glob(f"files/*/{path}*")), path


@pytest.mark.parametrize("name", WEB)
def test_a_web_set_answers_the_screen_questions(name: str) -> None:
    assert PROFILE_FLAGS[name] == "screens"
    assert {"RE-4", "AC-1", "PE-1"} <= set(profile(name).answers)


@pytest.mark.parametrize("name", WITH_NPM)
def test_shared_files_are_the_same_in_every_set(name: str) -> None:
    for path in SAME:
        own = files(name) / path
        if own.exists():
            assert own.read_bytes() == (files("typescript-web") / path).read_bytes(), own


def test_the_safety_rules_are_the_same_in_every_set() -> None:
    found = list(LANGUAGES.glob("*/files/full/*/.semgrep/safety.yml"))
    assert {path.parents[4].name for path in found} == set(WITH_NPM)
    assert len({path.read_bytes() for path in found}) == 1


@pytest.mark.parametrize("name", WITH_NPM)
def test_shared_tools_have_the_same_versions(name: str) -> None:
    def packages(path: Path) -> dict[str, str]:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {**data.get("dependencies", {}), **data.get("devDependencies", {})}

    known = packages(files("typescript-web") / "full/web/package.json.tmpl")
    own = packages(files(name) / f"full/{FOLDER[name]}/package.json.tmpl")
    small = packages(files(name) / f"small/{FOLDER[name]}/package.json.tmpl")
    assert all(PINNED.fullmatch(version) for version in own.values()), own
    assert small.items() <= own.items()
    assert {n: v for n, v in own.items() if n in known}.items() <= known.items()


@pytest.mark.parametrize("name", SETS)
def test_the_summary_has_a_row_for_every_check(name: str) -> None:
    text = (LANGUAGES / name / "README.md").read_text(encoding="utf-8")
    rows = set(re.findall(r"^\| ([A-Z]{2}-\d+) ", text, re.MULTILINE))
    assert rows == set(profile(name).answers)


@pytest.mark.parametrize("size", ["small", "full"])
@pytest.mark.parametrize("name", SETS)
def test_a_new_project_starts_in_order(name: str, size: str, tmp_path: Path) -> None:
    project = tmp_path / "new"
    args = ["init", str(project), "--name", "Lead Notes", "--owner", "Sample Owner"]
    assert cli.main([*args, "--size", size, "--language", name]) == 0
    confirm_lanes(project)
    for command in ("structure", "libraries"):
        done = run_check(project, command)
        assert done.returncode == 0, done.stdout + done.stderr
    lanes = tomllib.loads((project / ".playbook" / "map.toml").read_text("utf-8"))["lanes"]
    for path in lanes["guard_rails"]:
        assert (project / path).is_file(), path
    flags = set[str]()
    wanted = PROFILE_FLAGS.get(name)
    if wanted:
        flags.add(wanted)
    quality = (project / "docs" / "QUALITY.md").read_text(encoding="utf-8")
    for question in QUESTIONS:
        if question.applies_when in flags and init.fits(question.min_size, "full", size):
            assert f"| {question.id} |" in quality, question.id


def test_every_ready_set_is_in_the_guide() -> None:
    guide = tomllib.loads((ROOT / "guide" / "technologies.toml").read_text(encoding="utf-8"))
    ready = {entry["ready"] for entry in guide["technology"] if entry["ready"]}
    assert set(SETS) <= ready <= set(find_profiles(ROOT / "profiles"))
