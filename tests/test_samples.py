"""Sample projects: build real projects from the templates and profiles and check them.

Each sample is made with `playbook init` in a temporary folder, committed once with a
`Built-with: claude` trailer, then set up and checked with its own scripts, the way a
new project's CI does it. The samples are slow (they install every tool the profiles
name), so they are marked `slow`: the default test run skips them, and
`.github/workflows/samples.yml` runs them nightly, on release tags and by hand with
`uv run pytest -m slow -k sample`.

The fast test at the end checks the samples workflow itself.
"""

import json
import os
import re
import subprocess
import sys
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import pytest
import yaml  # pyright: ignore[reportMissingModuleSource, reportMissingTypeStubs]

from playbook_tools import cli, generated, init
from playbook_tools.compose import Composition, compose
from playbook_tools.profiles import PRODUCT_FLAGS, fits
from playbook_tools.questions import Question, load_questions
from test_init import confirm_lanes

ROOT = generated.find_root()
WORKFLOW = ROOT / ".github" / "workflows" / "samples.yml"
PINNED_USES = re.compile(r"^\s*-?\s*uses: [\w.-]+/[\w./-]+@[0-9a-f]{40} # v\d\S*$")
SAMPLES_COMMAND = "uv run pytest -m slow -k sample"
FIRST_COMMIT = "feat: start the project from the playbook\n\nBuilt-with: claude\n"
# The checks scripts/check runs itself, whatever the profiles are.
KIT_CHECKS = ("CQ-5", "EN-7", "SE-6", "CQ-7", "SE-1")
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
)


def sample_flags(sample: Sample) -> set[str]:
    """The flags init works with: the ones given plus those the products turn on."""
    return set(sample.flags) | {PRODUCT_FLAGS[p] for p in sample.products if p in PRODUCT_FLAGS}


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


@pytest.mark.slow
@pytest.mark.parametrize("sample", SAMPLES, ids=[s.id for s in SAMPLES])
def test_sample(sample: Sample, tmp_path: Path) -> None:
    project = tmp_path / sample.id
    started = time.monotonic()
    checked = build(sample, project)
    took = time.monotonic() - started
    assert "All checks passed" in checked

    report = (project / ".check-report" / "latest.md").read_text(encoding="utf-8")
    rows = report_rows(report)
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
    summary = SUMMARY.search(report)
    assert summary is not None, report
    assert summary.groups() == (str(len(rows)), "0", "0")
    print(f"{sample.id}: {checked.strip().splitlines()[-2]} in {took:.0f} s")
    assert_early_exit_fails(sample, project)


# A test file that ends the test run early, with exit code 0, before any test runs.
EARLY_EXITS = {
    "python-service": ("server/tests/test_zz_stops_early.py", "import os\n\nos._exit(0)\n"),
    "typescript-web": ("web/tests/zz-stops-early.test.ts", "process.exit(0);\n"),
    "web-app": ("web/e2e/zz-stops-early.spec.ts", "process.exit(0);\n"),
}
# The checks each such file must make fail (ruling R39), by question ID and tool.
EARLY_EXIT_FAILS = {
    "python-service": (("RE-2", "pytest with pytest-cov"),),
    "typescript-web": (("RE-2", "Vitest with its v8 coverage"),),
    "web-app": (("RE-4", "Playwright"), ("AC-1", "axe-core in Playwright, and a keyboard test")),
}
STOPPED = ": the test run stopped before it finished"


def assert_early_exit_fails(sample: Sample, project: Path) -> None:
    """Add a test file that ends the run early to each test folder; the test checks fail."""
    chosen = sample.languages + sample.products
    for profile in chosen:
        path, text = EARLY_EXITS[profile]
        (project / path).write_text(text, encoding="utf-8")
    done = run(project, "scripts/check")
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
    for profile in chosen:
        (project / EARLY_EXITS[profile][0]).unlink()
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


def one_check(project: Path, qid: str, tool: str) -> subprocess.CompletedProcess[str]:
    """Run one check's command from .playbook/checks.tsv in its folder, as scripts/check does."""
    text = (project / ".playbook" / "checks.tsv").read_text(encoding="utf-8")
    for line in text.splitlines():
        fields = line.split("\t")
        if fields[0] == qid and fields[1] == tool:
            return run(project / fields[3], "bash", "-c", fields[4])
    raise AssertionError(f"no {qid} {tool} line in checks.tsv")


def stop_leftover_preview(project: Path) -> None:
    """Stop a Vite preview that an interrupted Playwright run left on the port."""
    run(project, "pkill", "-f", "vite preview --port 4173 --strictPort")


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
    stop_leftover_preview(project)
    wait_for_old_preview(project)
    done = one_check(project, qid, tool)
    output = done.stdout + done.stderr
    for name in added:
        (project / name).unlink()
    assert done.returncode != 0, output[-6000:]
    assert message in output, output[-6000:]
    print(
        f"{qid} with {path}: " + " | ".join(line for line in output.splitlines() if message in line)
    )


# --- The samples workflow (fast) ---


def samples_workflow() -> dict[Any, Any]:
    data = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))  # pyright: ignore[reportUnknownMemberType]
    assert isinstance(data, dict)
    return cast(dict[Any, Any], data)


def test_samples_workflow_triggers_pins_and_runs_the_slow_samples() -> None:
    flow = samples_workflow()
    # YAML 1.1 reads the key `on` as true.
    triggers = cast(dict[str, Any], flow.get("on", flow.get(True)))
    assert triggers["schedule"] == [{"cron": "17 3 * * *"}]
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
    assert any(run.startswith(SAMPLES_COMMAND) for run in runs), runs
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
