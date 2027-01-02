"""Sample projects: build real projects from the templates and profiles and check them.

Each sample is made with `playbook init` in a temporary folder, committed once with a
`Built-with: claude` trailer, then set up and checked with its own scripts, the way a
new project's CI does it. Each sample is built once per test run and shared by the tests
that need it; the planted-violation tests each copy a built sample and write into the copy
one file that breaks one boundary rule, and the tests of release 1.3.0 each change a copy
the way a branch would. The samples are slow (they install every tool the
profiles name), so they are marked `slow`: the default test run skips them, and
`.github/workflows/samples.yml` runs them weekly, on release tags and by hand with
`uv run pytest -m slow -k sample`.

The fast test at the end checks the samples workflow itself.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import pytest
import yaml  # pyright: ignore[reportMissingModuleSource, reportMissingTypeStubs]

from playbook_tools import cli, generated, init
from playbook_tools.compose import Composition, compose
from playbook_tools.profiles import PROFILE_FLAGS, fits
from playbook_tools.questions import Question, load_questions
from sample_mistakes import MISTAKES, plant_mistake
from test_init import confirm_lanes

ROOT = generated.find_root()
WORKFLOW = ROOT / ".github" / "workflows" / "samples.yml"
PINNED_USES = re.compile(r"^\s*-?\s*uses: [\w.-]+/[\w./-]+@[0-9a-f]{40} # v\d\S*$")
FIRST_COMMIT = "feat: start the project from the playbook\n\nBuilt-with: claude\n"
# The checks scripts/check runs itself, whatever the profiles are.
KIT_CHECKS = ("CQ-5", "EN-7", "SE-6", "RE-7", "CQ-7", "SE-1")
# Long enough for a first install of every tool on a fresh CI machine.
STEP_TIMEOUT = 1800
ROW = re.compile(r"^\| (?P<id>[A-Z]+-\d+) \| (?P<check>.*) \| (?P<result>PASS|FAIL|SKIP) \| ")
SUMMARY = re.compile(r"^Result: (\d+) passed, (\d+) failed, (\d+) skipped$", re.MULTILINE)


@dataclass(frozen=True)
class Sample:
    """One project to build: what `playbook init` is told."""

    id: str
    name: str
    size: str
    languages: tuple[str, ...]
    products: tuple[str, ...]
    flags: tuple[str, ...]

    def init_args(self, target: Path) -> list[str]:
        args = ["init", str(target), "--name", self.name, "--owner", "Sample Owner"]
        args += ["--size", self.size]
        args += [arg for language in self.languages for arg in ("--language", language)]
        args += [arg for product in self.products for arg in ("--product", product)]
        return args + [f"--{flag}" for flag in self.flags]


SAMPLES = (
    Sample("small-python", "Lead Notes", "small", ("python-service",), (), ()),
    # A Python service with a web app.
    Sample(
        "full-python-and-web",
        "Orders App",
        "full",
        ("python-service", "typescript-web"),
        ("web-app",),
        ("screens",),
    ),
    # A web app on its own.
    Sample("full-web", "Studio Site", "full", ("typescript-web",), ("web-app",), ("screens",)),
    # A Python service on its own.
    Sample("full-python", "Orders App", "full", ("python-service",), (), ()),
    # The sets of release 1.5.0, each in both sizes.
    Sample("small-nextjs", "Lead Notes", "small", ("nextjs",), (), ()),
    Sample("full-nextjs", "Studio Site", "full", ("nextjs",), (), ()),
    Sample("small-astro", "Lead Notes", "small", ("astro",), (), ()),
    Sample("full-astro", "Studio Site", "full", ("astro",), (), ()),
    Sample("small-javascript", "Lead Notes", "small", ("javascript-site",), (), ()),
    Sample("full-javascript", "Studio Site", "full", ("javascript-site",), (), ()),
    Sample("small-service", "Lead Notes", "small", ("typescript-service",), (), ()),
    Sample("full-service", "Orders Desk", "full", ("typescript-service",), (), ()),
)


def sample_flags(sample: Sample) -> set[str]:
    """The flags init works with: the ones given plus those the products turn on."""
    chosen = (*sample.languages, *sample.products)
    return set(sample.flags) | {PROFILE_FLAGS[p] for p in chosen if p in PROFILE_FLAGS}


def applicable(questions: list[Question], sample: Sample) -> list[str]:
    """The profile questions that apply to a project of this size with these flags."""
    flags = sample_flags(sample)
    return [
        q.id
        for q in questions
        if q.answered_by == "profile"
        and fits(q.min_size, "full", sample.size)
        and (q.applies_when == "always" or q.applies_when in flags)
    ]


def composition(sample: Sample, target: Path) -> tuple[list[Question], Composition]:
    """The catalogue and what the sample's profiles add up to, as init works it out."""
    questions = load_questions(ROOT / "playbook" / "questions.toml")
    opts = init.InitOptions(
        target=target,
        name=sample.name,
        owner="Sample Owner",
        size=sample.size,  # type: ignore[arg-type]
        languages=list(sample.languages),
        products=list(sample.products),
        flags=sample_flags(sample),
        playbook_root=ROOT,
    )
    chosen = init.choose_profiles(opts, questions)
    return questions, compose(chosen, questions, sample.size, sample_flags(sample))


def report_rows(report: str) -> list[tuple[str, str, str]]:
    """(ID, check, result) for each row of `.check-report/latest.md`."""
    found = (ROW.match(line) for line in report.splitlines())
    return [(m["id"], m["check"].replace("\\|", "|"), m["result"]) for m in found if m]


def sample_environment() -> dict[str, str]:
    """This environment as a new project would see it: without the playbook's own
    virtual environment (which `uv run pytest` puts first), and with a git identity,
    which a fresh CI machine does not have."""
    env = dict(os.environ)
    venv = env.pop("VIRTUAL_ENV", None)
    if venv:
        own = str(Path(venv) / "bin")
        env["PATH"] = os.pathsep.join(p for p in env["PATH"].split(os.pathsep) if p != own)
    for who in ("AUTHOR", "COMMITTER"):
        env[f"GIT_{who}_NAME"] = "Sample Owner"
        env[f"GIT_{who}_EMAIL"] = "sample-owner@example.com"
    return env


def run(project: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 (fixed arguments)
        list(args),  # noqa: S607 (git, python3 and the project's scripts, found on PATH)
        cwd=project,
        env=sample_environment(),
        capture_output=True,
        text=True,
        timeout=STEP_TIMEOUT,
        check=False,
    )


def must_pass(project: Path, *args: str) -> str:
    """Run `args` in `project`; fail the test with the output's end unless it exits 0."""
    done = run(project, *args)
    output = done.stdout + done.stderr
    assert done.returncode == 0, f"{' '.join(args)} exited {done.returncode}:\n{output[-6000:]}"
    return done.stdout


def build(sample: Sample, project: Path) -> str:
    """Make, commit, set up and check `sample` in `project`; return the check's output."""
    assert cli.main(sample.init_args(project)) == 0
    confirm_lanes(project)
    must_pass(project, "git", "init", "-q", "-b", "main")
    must_pass(project, "git", "add", "-A")
    must_pass(project, "git", "commit", "-q", "-m", FIRST_COMMIT)
    must_pass(project, "scripts/setup", "--ci")
    checked = must_pass(project, "scripts/check", "--all")
    must_pass(project, "python3", "scripts/playbook_check.py", "structure")
    return checked


@dataclass(frozen=True)
class Built:
    """A sample once built: its folder, what `scripts/check --all` printed, the report it
    wrote then, and how long building took."""

    project: Path
    checked: str
    report: str
    took: float


class Builds:
    """Builds each sample at most once in a test run, for every test that needs it."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.done: dict[str, Built | Exception] = {}

    def get(self, sample: Sample) -> Built:
        found = self.done.get(sample.id)
        if found is None:
            project = self.folder / sample.id
            started = time.monotonic()
            try:
                checked = build(sample, project)
            except Exception as error:
                self.done[sample.id] = error
                raise
            report = (project / ".check-report" / "latest.md").read_text(encoding="utf-8")
            found = Built(project, checked, report, time.monotonic() - started)
            self.done[sample.id] = found
        if isinstance(found, Exception):
            pytest.fail(f"{sample.id} did not build earlier in this run:\n{found}")
        return found


@pytest.fixture(scope="module")
def builds(tmp_path_factory: pytest.TempPathFactory) -> Builds:
    return Builds(tmp_path_factory.mktemp("samples"))


@pytest.mark.slow
@pytest.mark.parametrize("sample", SAMPLES, ids=[s.id for s in SAMPLES])
def test_sample(sample: Sample, builds: Builds, tmp_path: Path) -> None:
    built = builds.get(sample)
    project, checked, took = built.project, built.checked, built.took
    assert "All checks passed" in checked

    rows = report_rows(built.report)
    reported = {qid for qid, _, _ in rows}
    questions, comp = composition(sample, tmp_path / "unused")
    answered = {step.question_id for step in comp.steps}
    gapped = {qid for qid, _, _ in comp.gaps}
    wanted = applicable(questions, sample)
    assert wanted, sample.id
    quality = (project / "docs" / "QUALITY.md").read_text(encoding="utf-8")
    for qid in wanted:
        assert qid in answered | gapped, f"{qid} applies but no chosen profile answers it"
        if qid in answered:
            assert qid in reported, f"{qid} applies but .check-report/latest.md does not list it"
        else:
            # A gap-only question has no check to report; QUALITY.md must say why.
            gap_row = re.compile(rf"^\| {re.escape(qid)} \| .* \| gap: ", re.MULTILINE)
            assert gap_row.search(quality), f"{qid} has no check and QUALITY.md gives no gap"
    for step in comp.steps:
        assert (step.question_id, step.tool, "PASS") in rows, step
    for qid in KIT_CHECKS:
        assert any(r[0] == qid and r[2] == "PASS" for r in rows), qid
    summary = SUMMARY.search(built.report)
    assert summary is not None, built.report
    assert summary.groups() == (str(len(rows)), "0", "0")
    print(f"{sample.id}: {checked.strip().splitlines()[-2]} in {took:.0f} s")
    assert_early_exit_fails(sample, project)


# A test file that ends the test run early, with exit code 0, before any test runs.
EARLY_EXITS = {
    "python-service": ("server/tests/test_zz_stops_early.py", "import os\n\nos._exit(0)\n"),
    "typescript-web": ("web/tests/zz-stops-early.test.ts", "process.exit(0);\n"),
    "web-app": ("web/e2e/zz-stops-early.spec.ts", "process.exit(0);\n"),
    "nextjs": ("web/tests/zz-stops-early.test.ts", "process.exit(0);\n"),
    "astro": ("web/tests/zz-stops-early.test.ts", "process.exit(0);\n"),
    "javascript-site": ("web/tests/zz-stops-early.test.js", "process.exit(0);\n"),
    "typescript-service": ("server/tests/zz-stops-early.test.ts", "process.exit(0);\n"),
}
# The checks each such file must make fail (ruling R39), by question ID and tool.
EARLY_EXIT_FAILS = {
    "python-service": (("RE-2", "pytest with pytest-cov"),),
    "typescript-web": (("RE-2", "Vitest with its v8 coverage"),),
    "web-app": (("RE-4", "Playwright"), ("AC-1", "axe-core in Playwright, and a keyboard test")),
    "nextjs": (("RE-2", "Vitest with its v8 coverage, and Testing Library"),),
    "astro": (("RE-2", "Vitest with its v8 coverage"),),
    "javascript-site": (("RE-2", "Vitest with its v8 coverage, in jsdom"),),
    "typescript-service": (
        ("RE-2", "Vitest with its v8 coverage, and a Postgres in memory (PGlite)"),
    ),
}
STOPPED = ": the test run stopped before it finished"


def assert_early_exit_fails(sample: Sample, project: Path) -> None:
    """Add a test file that ends the run early to each test folder; the test checks fail."""
    chosen = sample.languages + sample.products
    for profile in chosen:
        path, text = EARLY_EXITS[profile]
        (project / path).write_text(text, encoding="utf-8")
    try:
        done = run(project, "scripts/check")
    finally:  # Later tests copy this project, so nothing planted may stay in it.
        for profile in chosen:
            (project / EARLY_EXITS[profile][0]).unlink()
    output = done.stdout + done.stderr
    assert done.returncode == 1, output[-6000:]
    report = (project / ".check-report" / "latest.md").read_text(encoding="utf-8")
    rows = report_rows(report)
    for profile in chosen:
        for qid, tool in EARLY_EXIT_FAILS[profile]:
            assert (qid, tool, "FAIL") in rows, (qid, tool, rows)
    if "python-service" in chosen:
        assert f"RE-2{STOPPED}" in output, output[-6000:]
    if "web-app" in chosen:
        assert f"RE-4{STOPPED}" in output, output[-6000:]
        assert f"AC-1{STOPPED}" in output, output[-6000:]
    for profile, path, text, qid, tool, message in BENT_RUNS:
        if profile in chosen:
            assert_bent_run_fails(project, path, text, qid, tool, message)


# Tests that bend the run instead of ending it at once (ruling R40). Each is tried alone, on
# its own check: (profile, file, its text, question ID, tool, words the failure prints).
UNTESTED_PYTHON = "".join(
    f"def unused_{n}(value):\n    return value + {n}\n\n\n" for n in range(40)
)
BENT_RUNS = (
    # All tests pass, coverage is far below the pass mark, and atexit turns exit 1 into 0.
    (
        "python-service",
        "server/tests/test_zz_at_exit.py",
        "import atexit\nimport os\n\natexit.register(lambda: os._exit(0))\n",
        "RE-2",
        "pytest with pytest-cov",
        "less than fail-under=80",
    ),
    # A test stops the run with exit 0 before a failing test runs.
    (
        "python-service",
        "server/tests/test_b_stops.py",
        'import pytest\n\n\ndef test_stop() -> None:\n    pytest.exit("bye", returncode=0)\n',
        "RE-2",
        "pytest with pytest-cov",
        "never ran",
    ),
    # Top-level code sets exit code 0 on exit and interrupts the runner with SIGINT.
    (
        "web-app",
        "web/e2e/zz-interrupts.spec.ts",
        'process.on("exit", () => {\n  process.exitCode = 0;\n});\n'
        'setTimeout(() => process.kill(process.pid, "SIGINT"), 1500);\n',
        "RE-4",
        "Playwright",
        "RE-4: ",
    ),
)
EXTRA_FILES = {
    "server/tests/test_b_stops.py": {
        "server/tests/test_a_passes.py": "def test_passes() -> None:\n    assert True\n",
        "server/tests/test_c_fails.py": "def test_fails() -> None:\n    assert 1 == 2\n",
    },
    "server/tests/test_zz_at_exit.py": {"server/__package__/zz_untested.py": UNTESTED_PYTHON},
    # A failing test still running when the signal comes, as in finding 3.
    "web/e2e/zz-interrupts.spec.ts": {
        "web/e2e/zz-slow.spec.ts": 'import { expect, test } from "@playwright/test";\n\n'
        'test("fails slowly", async () => {\n'
        "  await new Promise((done) => setTimeout(done, 8000));\n"
        "  expect(1).toBe(2);\n});\n"
    },
}


def one_check(project: Path, qid: str, tool: str = "") -> subprocess.CompletedProcess[str]:
    """Run one check's command from .playbook/checks.tsv in its folder, as scripts/check does.
    Without a tool, run every check of the question until one fails."""
    passed: list[subprocess.CompletedProcess[str]] = []
    text = (project / ".playbook" / "checks.tsv").read_text(encoding="utf-8")
    for line in text.splitlines():
        fields = line.split("\t")
        if fields[0] == qid and tool in ("", fields[1]):
            done = run(project / fields[3], "bash", "-c", fields[4])
            if tool or done.returncode != 0:
                return done
            passed.append(done)
    if passed:
        return passed[-1]
    raise AssertionError(f"no {qid} {tool} line in checks.tsv")


def wait_for_old_preview(project: Path, seconds: float = 30) -> None:
    """Wait until no process named in Vite's lock files is left.

    A run that is cut short kills its preview server, but where process 1 is slow to clear
    dead processes the server's number stays taken for a second or so. Vite then says
    "Found another Vite preview process" and the next run stops before its tests.
    """
    deadline = time.monotonic() + seconds
    for lock in (project / "web" / "node_modules" / ".vite" / "lock").glob("*.json"):
        pid = json.loads(lock.read_text(encoding="utf-8"))["pid"]
        while True:
            try:
                os.kill(pid, 0)  # signal 0 only asks whether the process is there
            except ProcessLookupError:
                break
            assert time.monotonic() < deadline, f"process {pid} in {lock} is still there"
            time.sleep(0.05)


def assert_bent_run_fails(
    project: Path, path: str, text: str, qid: str, tool: str, message: str
) -> None:
    """With `path` added (and its helper files), the check fails and says `message`."""
    roots = tomllib.loads((project / ".playbook" / "map.toml").read_text(encoding="utf-8"))
    server = next((root for root in roots["code_roots"] if root.startswith("server/")), "")
    added = {path: text, **EXTRA_FILES.get(path, {})}
    added = {name.replace("server/__package__", server): body for name, body in added.items()}
    for name, body in added.items():
        (project / name).write_text(body, encoding="utf-8")
    try:
        wait_for_old_preview(project)
        done = one_check(project, qid, tool)
    finally:
        for name in added:
            (project / name).unlink()
    output = done.stdout + done.stderr
    assert done.returncode != 0, output[-6000:]
    assert message in output, output[-6000:]
    print(
        f"{qid} with {path}: " + " | ".join(line for line in output.splitlines() if message in line)
    )


# --- Every ready-made set: one planted mistake for every check ---


@pytest.mark.slow
@pytest.mark.parametrize("name", sorted(MISTAKES))
def test_sample_mistakes_are_all_caught(name: str, builds: Builds, tmp_path: Path) -> None:
    sample = next(s for s in SAMPLES if s.languages == (name,) and s.size == "full")
    project = tmp_path / sample.id
    # A copied .venv still runs the programs of the sample it came from: make a new one.
    unwanted = shutil.ignore_patterns(".venv")
    shutil.copytree(builds.get(sample).project, project, symlinks=True, ignore=unwanted)
    if (project / "server" / "uv.lock").is_file():
        must_pass(project / "server", "uv", "sync")
    missed: list[str] = []
    for mistake in MISTAKES[name]:
        wait_for_old_preview(project)
        code, output = plant_mistake(project, mistake, one_check)
        if code == 0 or mistake.shows not in output:
            missed.append(f"{mistake.qid} {mistake.what}: exit {code}\n{output[-1500:]}")
    assert not missed, "\n\n".join(missed)


# --- The boundary checks of release 1.2.0: clean samples pass, planted violations fail ---

NEW_CHECKS = ("CQ-8", "CQ-9", "RE-6", "SE-7")
# What each failing check prints about a plant is in the log scripts/check links from its row.
LOG_LINK = re.compile(r"\| \[output\]\((?P<log>[^)]+)\) \|$")


def new_checks_for(sample: Sample) -> tuple[str, ...]:
    """The new checks a sample runs: small projects get only SE-7 (settings in one place).
    A plain JavaScript page has no settings to read, so its set has no SE-7 check."""
    checks = NEW_CHECKS if sample.size == "full" else ("SE-7",)
    if sample.languages == ("javascript-site",):
        return tuple(qid for qid in checks if qid != "SE-7")
    return checks


@pytest.mark.slow
@pytest.mark.parametrize("sample", SAMPLES, ids=[s.id for s in SAMPLES])
def test_sample_clean_passes_new_checks(sample: Sample, builds: Builds) -> None:
    built = builds.get(sample)
    assert "All checks passed" in built.checked
    rows = [row for row in report_rows(built.report) if row[0] in NEW_CHECKS]
    # Each language profile runs each new check the sample's size gets, and each passes.
    wanted = sorted(qid for qid in new_checks_for(sample) for _ in sample.languages)
    assert sorted(qid for qid, _, _ in rows) == wanted, rows
    assert all(result == "PASS" for _, _, result in rows), rows


@dataclass(frozen=True)
class Plant:
    """A file that breaks one rule, written into a copy of a built sample.

    `path` is from the sample's root. `shows` is what the failing check prints about it.
    `needs` are files the plant relies on that break no rule by themselves, such as the
    module whose inner file it imports.
    """

    language: str
    path: str
    content: str
    shows: str
    needs: tuple[tuple[str, str], ...] = ()


# The sample each language's plants go into: the full ones that have that language.
PLANT_SAMPLES = {"python": "full-python-and-web", "typescript": "full-web"}
PY = "server/orders_app"
TS = "web/src"
PY_SCORING = (
    (
        f"{PY}/core/scoring/__init__.py",
        'from orders_app.core.scoring.rules import WEIGHT\n\n__all__ = ["WEIGHT"]\n',
    ),
    (f"{PY}/core/scoring/rules.py", "WEIGHT = 1\n"),
)
TS_SCORING = (
    (f"{TS}/core/scoring/index.ts", 'export { weight } from "./rules";\n'),
    (f"{TS}/core/scoring/rules.ts", "export const weight = 1;\n"),
)
PLANTED: dict[str, tuple[Plant, ...]] = {
    "CQ-9": (
        Plant(
            "python",
            f"{PY}/core/geo.py",
            "from requests import get\n\nFETCH = get\n",
            "orders_app.core.geo -> requests",
        ),
        Plant(
            "python",
            f"{PY}/core/fetch.py",
            "import requests.adapters as r\n\nADAPTER = r.HTTPAdapter\n",
            "orders_app.core.fetch -> requests",
        ),
        # A package nobody listed in pyproject.toml, nor installed.
        Plant(
            "python",
            f"{PY}/actions/quotes/__init__.py",
            "import pricing_toolkit\n\nQUOTE = pricing_toolkit.quote\n",
            "orders_app.actions.quotes -> pricing_toolkit",
        ),
        Plant(
            "typescript",
            f"{TS}/core/types.ts",
            'import type { X } from "some-pkg";\n\nexport type Y = X;\n',
            "src/core/types.ts → some-pkg",
        ),
        Plant(
            "typescript",
            f"{TS}/core/again.ts",
            'export { x } from "some-pkg";\n',
            "src/core/again.ts → some-pkg",
        ),
        # Installed (Vite brings it in), but not an approved UI package.
        Plant(
            "typescript",
            f"{TS}/features/places/index.ts",
            'import picomatch from "picomatch";\n\nexport const matches = picomatch("*.json");\n',
            "src/features/places/index.ts → picomatch",
        ),
    ),
    # One module imports another module's inner file instead of its front door.
    "CQ-8": (
        Plant(
            "python",
            f"{PY}/core/pipeline/__init__.py",
            "from orders_app.core.scoring.rules import WEIGHT\n\nPIPELINE_WEIGHT = WEIGHT\n",
            "orders_app.core.pipeline -> orders_app.core.scoring.rules",
            PY_SCORING,
        ),
        Plant(
            "typescript",
            f"{TS}/core/pipeline/index.ts",
            'import { weight } from "../scoring/rules";\n\nexport const pipelineWeight = weight;\n',
            "src/core/pipeline/index.ts → src/core/scoring/rules.ts",
            TS_SCORING,
        ),
    ),
    # An adapter folder with only the real module: no stand-in, no swap tests.
    "RE-6": (
        Plant(
            "python",
            f"{PY}/adapters/maps/live.py",
            '"""The maps adapter: finds places with the real map service."""\n\n\n'
            "def find_place(address: str) -> tuple[float, float]:\n"
            "    raise NotImplementedError(address)\n",
            "adapter maps has no stand-in",
        ),
        Plant(
            "typescript",
            f"{TS}/adapters/maps/live.ts",
            "/** The maps adapter: finds places with the real map service. */\n"
            "export function findPlace(address: string): [number, number] {\n"
            "  throw new Error(`not built yet: ${address}`);\n}\n",
            "adapter maps has no stand-in",
        ),
    ),
    # The core reads an environment variable itself.
    "SE-7": (
        Plant(
            "python",
            f"{PY}/core/keys.py",
            'import os\n\nKEY = os.environ["KEY"]\n',
            "orders_app/core/keys.py",
        ),
        Plant(
            "typescript",
            f"{TS}/core/keys.ts",
            "export const key = import.meta.env.VITE_KEY;\n",
            "src/core/keys.ts",
        ),
    ),
}


def plant_cases() -> list[Any]:
    """One case per plant, named <id>-<language>, numbered when there are several."""
    cases: list[Any] = []
    for qid, plants in PLANTED.items():
        for plant in plants:
            same = [p for p in plants if p.language == plant.language]
            name = f"{qid}-{plant.language}"
            if len(same) > 1:
                name += f"-{same.index(plant) + 1}"
            cases.append(pytest.param(qid, plant, id=name))
    return cases


def keep_only_new_checks(project: Path, folder: str) -> None:
    """Leave in .playbook/checks.tsv only the new checks that run in `folder`: the only ones
    a file there can change. scripts/check then runs those and its own few quick checks."""
    checks = project / ".playbook" / "checks.tsv"
    lines = checks.read_text(encoding="utf-8").splitlines()
    kept = [
        line
        for line in lines
        if line.startswith("#")
        or (line.split("\t")[0] in NEW_CHECKS and line.split("\t")[3] == folder)
    ]
    assert sorted(line.split("\t")[0] for line in kept if not line.startswith("#")) == sorted(
        NEW_CHECKS
    )
    checks.write_text("\n".join(kept) + "\n", encoding="utf-8")


def write_files(project: Path, files: tuple[tuple[str, str], ...]) -> None:
    for name, text in files:
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def new_check_results(project: Path) -> dict[str, tuple[str, str]]:
    """Run scripts/check; for each new check, its row's result and the output it linked."""
    run(project, "scripts/check")
    report = project / ".check-report"
    found: dict[str, tuple[str, str]] = {}
    for line in (report / "latest.md").read_text(encoding="utf-8").splitlines():
        row, link = ROW.match(line), LOG_LINK.search(line)
        if row and link and row["id"] in NEW_CHECKS:
            assert row["id"] not in found, line
            found[row["id"]] = (row["result"], (report / link["log"]).read_text(encoding="utf-8"))
    return found


@pytest.mark.slow
@pytest.mark.parametrize(("qid", "plant"), plant_cases())
def test_sample_planted_violation_fails(
    qid: str, plant: Plant, builds: Builds, tmp_path: Path
) -> None:
    sample = next(s for s in SAMPLES if s.id == PLANT_SAMPLES[plant.language])
    project = tmp_path / sample.id
    shutil.copytree(builds.get(sample).project, project, symlinks=True)
    try:
        keep_only_new_checks(project, plant.path.split("/", 1)[0])
        if plant.needs:
            write_files(project, plant.needs)
            results = new_check_results(project)
            # What the plant needs breaks no rule by itself.
            assert {q: r for q, (r, _) in results.items()} == dict.fromkeys(NEW_CHECKS, "PASS")
        write_files(project, ((plant.path, plant.content),))
        results = new_check_results(project)
        wanted = {q: "FAIL" if q == qid else "PASS" for q in NEW_CHECKS}
        assert {q: r for q, (r, _) in results.items()} == wanted, results
        # It fails on the plant, with its own question's message (the log's first line is
        # the command, which names no question).
        output = results[qid][1].split("\n", 1)[1]
        assert plant.shows in output, output
        assert qid in output, output
    finally:
        shutil.rmtree(project)


# --- Release 1.3.0: the check before a push, and the list of what works ---

LOCAL_SAMPLES = [s for s in SAMPLES if s.id in ("small-python", "full-python-and-web")]
local_samples = pytest.mark.parametrize("sample", LOCAL_SAMPLES, ids=[s.id for s in LOCAL_SAMPLES])
WHAT_WORKS = "docs/what-works.md"
LISTED = "server/tests/test_adds_up.py"
LISTED_TEST = "def test_adds_up() -> None:\n    total = 1 + 1\n    assert total == 2\n"
LISTED_ROW = f"| Adding | The total | `{LISTED}` | 2026-12-29 |\n"


def commit(project: Path, subject: str) -> None:
    must_pass(project, "git", "add", "-A")
    must_pass(project, "git", "commit", "-q", "-m", f"{subject}\n\nBuilt-with: claude\n")


def ready_copy(built: Built, folder: Path) -> Path:
    """A copy of a built sample whose lock files are committed, as `playbook init` asks."""
    shutil.copytree(built.project, folder, symlinks=True)
    commit(folder, "chore: add the lock files the first setup made")
    return folder


@pytest.fixture
def copied(sample: Sample, builds: Builds, tmp_path: Path) -> Iterator[Path]:
    """A copy of the built sample on a new branch, with main as GitHub has it."""
    project = ready_copy(builds.get(sample), tmp_path / sample.id)
    must_pass(project, "git", "update-ref", "refs/remotes/origin/main", "main")
    must_pass(project, "git", "switch", "-q", "-c", "change")
    yield project
    shutil.rmtree(project)


def list_a_feature(project: Path) -> None:
    """Commit an approved feature and its test, and make that commit main."""
    listed = project / WHAT_WORKS
    text = listed.read_text(encoding="utf-8")
    write_files(project, ((LISTED, LISTED_TEST), (WHAT_WORKS, text + LISTED_ROW)))
    commit(project, "feat: add up")
    must_pass(project, "git", "update-ref", "refs/remotes/origin/main", "HEAD")


@pytest.mark.slow
@local_samples
def test_sample_failing_test_stops_the_push(copied: Path) -> None:
    failing = "server/tests/test_zz_fails.py"
    write_files(
        copied, ((LISTED, LISTED_TEST), (failing, "def test_no() -> None:\n    assert 0\n"))
    )
    commit(copied, "test: add a test that fails")
    stopped = run(copied, "scripts/push-check")
    output = stopped.stdout + stopped.stderr
    assert stopped.returncode == 1, output[-6000:]
    assert "\nFAIL RE-2 " in output, output[-6000:]
    assert output.rstrip().endswith(
        "Push stopped: fix what failed above, commit, then push again."
    ), output[-6000:]

    (copied / failing).unlink()
    commit(copied, "test: take the failing test out")
    passed = must_pass(copied, "scripts/push-check")
    assert "\nPASS RE-2 " in passed, passed[-6000:]
    assert passed.rstrip().endswith("All checks passed"), passed[-6000:]
    again = must_pass(copied, "scripts/push-check")
    assert again == "Already checked: this commit passed every check.\n"


@pytest.mark.slow
@local_samples
def test_sample_deleted_listed_test_fails_re7(copied: Path) -> None:
    list_a_feature(copied)
    check = ("scripts/check", "--base", "origin/main")
    assert "\nPASS RE-7 " in must_pass(copied, *check)
    (copied / LISTED).unlink()
    commit(copied, "test: delete a test")
    done = run(copied, *check)
    output = done.stdout + done.stderr
    assert done.returncode == 1, output[-6000:]
    failed = [line for line in output.splitlines() if line.startswith("FAIL ")]
    assert failed == ["FAIL RE-7 what-works"], output[-6000:]
    assert f"Adding names {LISTED}, which does not exist" in output, output[-6000:]


@pytest.mark.slow
@local_samples
def test_sample_line_removed_from_listed_test_is_careful(copied: Path) -> None:
    list_a_feature(copied)
    weaker = LISTED_TEST.replace("    assert total == 2\n", "")
    write_files(copied, ((LISTED, weaker),))
    commit(copied, "test: check less")
    lane = ("scripts/py", "scripts/playbook_check.py", "lane", "--base", "origin/main")
    assert must_pass(copied, *lane) == (
        f"Careful: touches what works ({LISTED}). Changes tests that already existed: {LISTED}.\n"
    )


@pytest.mark.slow
def test_sample_cloud_session_switches_the_checks_on(builds: Builds, tmp_path: Path) -> None:
    """In a fresh copy, as a cloud session starts from; nothing git tracks changes."""
    sample = next(s for s in SAMPLES if s.id == "small-python")
    project = ready_copy(builds.get(sample), tmp_path / sample.id)
    fresh = tmp_path / "fresh"
    must_pass(tmp_path, "git", "clone", "-q", str(project), str(fresh))
    hooks = [fresh / ".git" / "hooks" / name for name in ("pre-commit", "commit-msg", "pre-push")]
    assert not any(hook.exists() for hook in hooks)
    started = must_pass(fresh, "env", "CLAUDE_CODE_REMOTE=true", "scripts/cloud-start")
    assert started == "The automatic checks are on.\n"
    assert all(hook.is_file() for hook in hooks)
    assert must_pass(fresh, "git", "status", "--porcelain") == ""


# --- The samples workflow (fast) ---


def test_waiting_for_an_old_preview_ends_only_when_its_process_is_cleared(tmp_path: Path) -> None:
    wait_for_old_preview(tmp_path)  # no lock folder: nothing to wait for
    lock = tmp_path / "web" / "node_modules" / ".vite" / "lock" / "a.json"
    lock.parent.mkdir(parents=True)
    # Dead but not yet cleared: this test is its parent and has not asked for its exit code.
    dead = subprocess.Popen([sys.executable, "-c", ""], stdout=subprocess.PIPE)  # noqa: S603
    assert dead.stdout is not None
    dead.stdout.read()
    lock.write_text(json.dumps({"pid": dead.pid}), encoding="utf-8")
    with pytest.raises(AssertionError, match="is still there"):
        wait_for_old_preview(tmp_path, seconds=0.2)
    dead.communicate()
    wait_for_old_preview(tmp_path, seconds=0.2)


def samples_workflow() -> dict[Any, Any]:
    data = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))  # pyright: ignore[reportUnknownMemberType]
    assert isinstance(data, dict)
    return cast(dict[Any, Any], data)


def slow_samples(which: str) -> list[str]:
    """The slow tests of this file that `-k which` picks."""
    done = subprocess.run(  # noqa: S603 (fixed arguments)
        [sys.executable, "-m", "pytest", "-m", "slow", "-k", which, "--collect-only", "-q"]
        + ["--no-cov", "tests/test_samples.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return sorted(line for line in done.stdout.splitlines() if "::" in line)


def test_samples_workflow_triggers_pins_and_runs_the_slow_samples() -> None:
    flow = samples_workflow()
    # YAML 1.1 reads the key `on` as true.
    triggers = cast(dict[str, Any], flow.get("on", flow.get(True)))
    assert triggers["schedule"] == [{"cron": "17 3 * * 1"}]
    assert triggers["push"] == {"tags": ["v*"]}
    assert "workflow_dispatch" in triggers
    assert set(triggers) == {"schedule", "push", "workflow_dispatch"}
    assert flow["permissions"] == {"contents": "read"}

    text = WORKFLOW.read_text(encoding="utf-8")
    uses = [line for line in text.splitlines() if "uses:" in line]
    assert uses
    for line in uses:
        assert PINNED_USES.match(line), line

    jobs = cast(dict[str, dict[str, Any]], flow["jobs"])
    runs = [
        str(step.get("run", ""))
        for job in jobs.values()
        for step in cast(list[dict[str, Any]], job["steps"])
    ]
    (run,) = [run for run in runs if "pytest" in run]
    everything = slow_samples("sample")
    shared: list[str] = []
    for name in jobs["samples"]["strategy"]["matrix"]["sets"]:
        # The workflow's own lines say which tests this job runs.
        script = run.replace("uv run pytest -m slow -k", "printf '%s' ").split(" -rP")[0]
        done = subprocess.run(  # noqa: S603 (fixed arguments)
            ["bash", "-c", script],  # noqa: S607 (bash, found on PATH)
            env={**os.environ, "SETS": name},
            capture_output=True,
            text=True,
            check=True,
        )
        shared += slow_samples(done.stdout)
    assert sorted(shared) == everything, "each sample test runs in exactly one job"
    for job in jobs.values():
        assert 0 < job["timeout-minutes"] <= 120


def test_samples_workflow_passes_the_workflow_check() -> None:
    assert WORKFLOW.is_file()
    checker = ROOT / "templates" / "project" / "scripts" / "playbook_check.py"
    done = subprocess.run(  # noqa: S603 (fixed arguments)
        [sys.executable, str(checker), "--root", str(ROOT), "workflows"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr
