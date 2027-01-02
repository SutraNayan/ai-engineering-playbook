"""Tests for the real profiles under `profiles/`: base/common, python-service,
typescript-web and web-app."""

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from string import Template
from typing import Any, cast

import pytest

from playbook_tools import generated, init, profiles
from playbook_tools.questions import load_questions
from test_init import confirm_lanes

ROOT = generated.find_root()
PROFILES = ROOT / "profiles"
PYTHON = PROFILES / "language" / "python-service"
FULL_FILES = PYTHON / "files" / "full"
SMALL_FILES = PYTHON / "files" / "small"
SKELETON = FULL_FILES / "server" / "__package__"
OUTER_LAYERS = ("actions", "adapters", "api")
LAYERS = ("core", *OUTER_LAYERS)
DATED = re.compile(r"; checked \d{4}-\d{2}-\d{2}$")
TS = PROFILES / "language" / "typescript-web"
TS_SMALL = TS / "files" / "small" / "web"
TS_FULL = TS / "files" / "full" / "web"
WEB_APP = PROFILES / "product" / "web-app" / "files" / "full" / "web"
TS_LAYERS = ("core", "adapters", "api", "features", "styles")
EXACT = re.compile(r"\d+\.\d+\.\d+")


def real_profiles() -> dict[str, profiles.Profile]:
    return profiles.find_profiles(PROFILES)


def test_real_profiles_validate() -> None:
    found = real_profiles()
    assert {"common", "python-service", "typescript-web", "web-app"} <= set(found)
    catalogue = load_questions(ROOT / "playbook" / "questions.toml")
    for profile in found.values():
        assert profiles.validate_profile(profile, catalogue) == [], profile.name


def test_every_answer_has_dated_publisher_record() -> None:
    found = real_profiles()
    assert {"common", "python-service", "typescript-web", "web-app"} <= set(found)
    for profile in found.values():
        for qid, answer in profile.answers.items():
            if answer.gap is not None:
                assert answer.gap.strip(), f"{profile.name} {qid}"
                continue
            assert answer.publisher, f"{profile.name} {qid}"
            assert DATED.search(answer.publisher), f"{profile.name} {qid}: {answer.publisher}"
        for tool, publisher in profile.tools.items():
            assert DATED.search(publisher), f"{profile.name} {tool}: {publisher}"


def test_base_common_names_gitleaks_and_pre_commit() -> None:
    common = real_profiles()["common"]
    assert common.kind == "base"
    assert common.answers == {}
    assert common.precommit == ()
    assert {"gitleaks", "pre-commit"} <= set(common.tools)


def imported_modules(path: Path) -> list[str]:
    """Every module `path` imports, as written (relative imports keep their dots)."""
    names: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names.append("." * node.level + (node.module or ""))
    return names


def pyproject_text(files: Path = FULL_FILES, package: str = "orders_app") -> str:
    fragment = files / "server" / "pyproject.toml.tmpl"
    return Template(fragment.read_text(encoding="utf-8")).substitute(
        package=package, name="Orders App"
    )


def pyproject(files: Path = FULL_FILES, package: str = "orders_app") -> dict[str, Any]:
    return tomllib.loads(pyproject_text(files, package))


def test_python_skeleton_core_has_no_outer_imports() -> None:
    core_files = sorted((SKELETON / "core").rglob("*.py"))
    assert core_files
    for path in core_files:
        for name in imported_modules(path):
            parts = name.lstrip(".").split(".")
            assert not set(parts) & set(OUTER_LAYERS), f"{path} imports {name}"
    linter = cast(dict[str, Any], pyproject()["tool"]["importlinter"])
    assert linter["root_package"] == "orders_app"
    contracts = {c["id"]: c for c in cast(list[dict[str, Any]], linter["contracts"])}
    assert set(contracts) == {"core-inward", "front-doors", "outside-libraries"}
    contract = contracts["core-inward"]
    assert contract["type"] == "forbidden"
    assert contract["source_modules"] == ["orders_app.core"]
    assert contract["forbidden_modules"] == [f"orders_app.{layer}" for layer in OUTER_LAYERS]


def test_python_skeleton_has_four_layers_each_with_a_readme() -> None:
    for layer in ("core", *OUTER_LAYERS):
        assert (SKELETON / layer / "__init__.py").is_file()
        readme = (SKELETON / layer / "README.md").read_text(encoding="utf-8")
        assert readme.startswith(f"# {layer}: "), layer
        # The adapters README also holds the worked swap-test example (RE-6).
        assert readme.count("\n") == 1 or layer == "adapters", layer


@pytest.mark.parametrize("files", [SMALL_FILES, FULL_FILES])
def test_python_pyproject_holds_the_quality_floors(files: Path) -> None:
    tool = cast(dict[str, Any], pyproject(files)["tool"])
    lint = tool["ruff"]["lint"]
    if files == SMALL_FILES:
        # Small projects run CQ-1 only: no naming (N) or complexity (C90) rules to set.
        assert lint["select"] == ["E", "F", "I", "B", "UP", "S"]
        assert "mccabe" not in lint
        assert re.findall(r"[A-Z]{2}-\d", pyproject_text(SMALL_FILES)) == ["CQ-1", "CQ-3", "RE-2"]
    else:
        assert lint["select"] == ["E", "F", "I", "B", "UP", "S", "C90", "N"]
        assert lint["mccabe"]["max-complexity"] == 10
    assert tool["pyright"]["typeCheckingMode"] == "strict"
    assert tool["coverage"]["run"]["source"] == ["orders_app"]


def test_full_pyproject_sets_the_layer_tools() -> None:
    data = pyproject()
    assert "mutants" in data["tool"]["ruff"]["extend-exclude"]
    assert data["tool"]["mutmut"]["only_mutate"] == ["orders_app/core/*"]
    dev = " ".join(data["dependency-groups"]["dev"])
    assert "import-linter" in dev and "mutmut" in dev


def test_small_pyproject_sets_only_what_small_projects_run() -> None:
    data = pyproject(SMALL_FILES)
    assert "importlinter" not in data["tool"]
    assert "mutmut" not in data["tool"]
    dev = " ".join(data["dependency-groups"]["dev"])
    assert "import-linter" not in dev and "mutmut" not in dev and "pip-audit" not in dev
    text = pyproject_text(SMALL_FILES)
    assert not any(layer in text for layer in LAYERS)


def test_small_skeleton_is_one_package_with_one_rules_module() -> None:
    package = SMALL_FILES / "server" / "__package__"
    assert sorted(p.name for p in package.iterdir()) == ["__init__.py", "rules.py", "settings.py"]
    for name in ("__init__.py", "rules.py"):
        assert imported_modules(package / name) == [], name
    # The settings module (SE-7) is the one place that reads the environment.
    assert set(imported_modules(package / "settings.py")) <= {
        "collections.abc",
        "dataclasses",
        "os",
    }


def test_python_service_thresholds_schedule_and_hooks() -> None:
    python = real_profiles()["python-service"]
    assert python.answers["RE-2"].threshold == profiles.Threshold(80, "min", "% lines")
    assert "${RE-2}" in (python.answers["RE-2"].command or "")
    assert python.answers["RE-3"].schedule == "weekly"
    assert python.answers["PE-1"].gap == "budgets are set per product type"
    assert {"CQ-1", "CQ-3"} <= set(python.precommit)
    assert all(a.workdir == "server" for a in python.answers.values() if a.gap is None)
    assert python.code_roots == ("server/__package__",)
    assert any(entry.uses.startswith("astral-sh/setup-uv@") for entry in python.ci_setup)


def options(tmp_path: Path, size: str) -> init.InitOptions:
    return init.InitOptions(
        target=tmp_path / size,
        name="Orders App",
        owner="Sam",
        size=size,  # type: ignore[arg-type]
        languages=["python-service"],
        products=[],
        flags=set(),
        playbook_root=ROOT,
    )


@pytest.mark.parametrize("size", ["small", "full"])
def test_init_with_python_service_passes_the_structure_check(tmp_path: Path, size: str) -> None:
    opts = options(tmp_path, size)
    init.init_project(opts)
    confirm_lanes(opts.target)
    project = opts.target
    package = project / "server" / "orders_app"
    for layer in LAYERS:
        assert (package / layer / "__init__.py").is_file() == (size == "full"), layer
    assert (package / "rules.py").is_file() == (size == "small")
    assert (project / "server" / "tests").is_dir()
    assert "orders_app" in (project / "server" / "pyproject.toml").read_text(encoding="utf-8")
    data = tomllib.loads((project / ".playbook" / "map.toml").read_text(encoding="utf-8"))
    assert data["code_roots"] == ["server/orders_app"]
    paths = {f["path"] for f in data["folder"]}
    assert ("server/orders_app/core" in paths) == (size == "full")
    assert "server/orders_app" in paths
    checks = (project / ".playbook" / "checks.tsv").read_text(encoding="utf-8")
    assert "__package__" not in checks
    assert "coverage report --show-missing --fail-under=80" in checks
    result = subprocess.run(  # noqa: S603 (fixed arguments)
        [sys.executable, "scripts/playbook_check.py", "structure"],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_small_python_project_never_mentions_the_layers(tmp_path: Path) -> None:
    opts = options(tmp_path, "small")
    init.init_project(opts)
    project = opts.target
    assert not [p for p in project.rglob("*") if p.is_dir() and p.name in LAYERS]
    mentions = [f"orders_app{sep}{layer}" for sep in "./" for layer in LAYERS]
    for path in (p for p in project.rglob("*") if p.is_file()):
        text = path.read_text(encoding="utf-8")
        found = [m for m in mentions if m in text]
        assert not found, f"{path.relative_to(project)} mentions {found}"
    pyproject_file = (project / "server" / "pyproject.toml").read_text(encoding="utf-8")
    assert "importlinter" not in pyproject_file and "mutmut" not in pyproject_file
    holds = tomllib.loads((project / ".playbook" / "map.toml").read_text(encoding="utf-8"))
    assert not any("layer" in f["holds"] for f in holds["folder"])
    assert (project / "server" / "tests" / "test_rules.py").is_file()


def test_web_app_requires_typescript_web() -> None:
    web_app = real_profiles()["web-app"]
    assert web_app.kind == "product"
    assert web_app.requires == ("typescript-web",)
    assert real_profiles()["typescript-web"].kind == "language"


def test_web_app_answers_RE4_AC1_PE1() -> None:  # noqa: N802 (name fixed by the plan)
    answers = real_profiles()["web-app"].answers
    for qid in ("RE-4", "AC-1", "PE-1"):
        answer = answers[qid]
        assert answer.gap is None, qid
        assert answer.tool and answer.command and answer.publisher, qid
        assert answer.workdir == "web", qid
    assert "playwright" in (answers["RE-4"].command or "")
    assert "@a11y" in (answers["AC-1"].command or "")
    assert "lhci" in (answers["PE-1"].command or "")


def package_json(folder: Path) -> dict[str, Any]:
    text = (folder / "package.json.tmpl").read_text(encoding="utf-8")
    return json.loads(Template(text).substitute(package="orders_app"))


@pytest.mark.parametrize("folder", [TS_SMALL, TS_FULL])
def test_typescript_package_pins_every_tool_exactly(folder: Path) -> None:
    data = package_json(folder)
    assert data["name"] == "orders_app"
    assert data["private"] is True
    assert data["type"] == "module"
    assert data["engines"]["node"] == "^22.22.2 || ^24.15.0 || >=26.0.0"
    dev = cast(dict[str, str], data["devDependencies"])
    assert {"eslint", "typescript", "typescript-eslint", "prettier", "vitest"} <= set(dev)
    assert all(EXACT.fullmatch(version) for version in dev.values()), dev
    full_only = {"@stryker-mutator/core", "dependency-cruiser"}
    assert (full_only <= set(dev)) == (folder == TS_FULL)


@pytest.mark.parametrize("folder", [TS_SMALL, TS_FULL])
def test_typescript_eslint_config_holds_the_floors(folder: Path) -> None:
    text = (folder / "eslint.config.js").read_text(encoding="utf-8")
    if folder == TS_SMALL:
        # Small projects run CQ-1 only, so their settings name no other check.
        assert "complexity" not in text and "naming" not in text
        assert re.findall(r"[A-Z]{2}-\d", text) == ["CQ-1"]
    else:
        assert 'complexity: ["error", 10]' in text
        assert '"@typescript-eslint/naming-convention": [' in text
    tsconfig = json.loads((TS / "files" / "shared" / "web" / "tsconfig.json").read_text())
    assert tsconfig["compilerOptions"]["strict"] is True


def test_typescript_full_skeleton_has_five_folders_and_the_core_rule() -> None:
    for layer in TS_LAYERS:
        readme = (TS_FULL / "src" / layer / "README.md").read_text(encoding="utf-8")
        assert readme.startswith(f"# {layer}: "), layer
        # The adapters README also holds the worked swap-test example (RE-6).
        assert readme.count("\n") == 1 or layer == "adapters", layer
    rules = json.loads((TS_FULL / ".dependency-cruiser.json").read_text(encoding="utf-8"))
    (rule,) = rules["forbidden"]
    assert rule["severity"] == "error"
    assert rule["from"] == {"path": "^src/core/"}
    assert rule["to"] == {"path": "^src/(adapters|api|features|styles)/"}
    # A type-only import (import type) counts too.
    assert rules["options"]["tsPreCompilationDeps"] is True
    stryker = json.loads((TS_FULL / "stryker.config.json").read_text(encoding="utf-8"))
    assert stryker["mutate"] == ["src/core/**/*.ts"]
    assert "json" in stryker["reporters"]


def test_typescript_small_skeleton_is_one_rules_module() -> None:
    assert sorted(p.name for p in (TS_SMALL / "src").iterdir()) == ["rules.ts", "settings.ts"]
    text = (TS_SMALL / "src" / "rules.ts").read_text(encoding="utf-8")
    assert "import" not in text
    # The settings module (SE-7) is the one place that reads the environment.
    settings = (TS_SMALL / "src" / "settings.ts").read_text(encoding="utf-8")
    assert not re.search(r"^import ", settings, re.M)


def test_typescript_web_thresholds_schedule_and_hooks() -> None:
    ts = real_profiles()["typescript-web"]
    assert ts.answers["RE-2"].threshold == profiles.Threshold(80, "min", "% lines")
    assert "${RE-2}" in (ts.answers["RE-2"].command or "")
    assert ts.answers["CQ-4"].threshold == profiles.Threshold(10, "max", "complexity per function")
    assert "${CQ-4}" in (ts.answers["CQ-4"].command or "")
    assert ts.answers["RE-3"].schedule == "weekly"
    assert ts.answers["RE-3"].threshold == profiles.Threshold(60, "min", "% mutants killed")
    assert "${RE-3}" in (ts.answers["RE-3"].command or "")
    assert ts.answers["PE-1"].gap == "budgets are set per product type"
    assert "p/default --config .semgrep/safety.yml" in (ts.answers["SE-2"].command or "")
    assert {"CQ-1", "CQ-3"} <= set(ts.precommit)
    assert all(a.workdir == "web" for a in ts.answers.values() if a.gap is None)
    assert ts.code_roots == ("web/src",)
    node = next(s for s in ts.ci_setup if s.uses.startswith("actions/setup-node@"))
    assert node.inputs == (("node-version", "26"),)
    assert any(s.uses.startswith("astral-sh/setup-uv@") for s in ts.ci_setup)


def test_web_app_files_and_answers_are_for_full_projects_only() -> None:
    web_app = real_profiles()["web-app"]
    assert all(s.min_size == "full" for s in web_app.file_sets)
    assert all(f.min_size == "full" for f in web_app.folders)
    assert web_app.answers["CQ-1"].min_size == "full"
    assert web_app.precommit == ("CQ-1",)


def test_web_app_playwright_runs_a_desktop_and_a_phone_screen() -> None:
    text = (WEB_APP / "playwright.config.ts").read_text(encoding="utf-8")
    assert 'name: "desktop"' in text and "viewport: { width: 1280, height: 800 }" in text
    assert 'name: "phone"' in text and "viewport: { width: 390, height: 844 }" in text
    spec = (WEB_APP / "e2e" / "home.spec.ts").read_text(encoding="utf-8")
    assert "new AxeBuilder" in spec and 'tag: "@a11y"' in spec
    assert 'page.keyboard.press("Tab")' in spec


def test_web_app_budget_and_token_rule() -> None:
    lhci = json.loads((WEB_APP / "lighthouserc.json").read_text(encoding="utf-8"))
    assert lhci["ci"]["assert"] == {"budgetsFile": "budget.json"}
    assert lhci["ci"]["collect"]["staticDistDir"] == "./dist"
    (budget,) = json.loads((WEB_APP / "budget.json").read_text(encoding="utf-8"))
    timings = {t["metric"]: t["budget"] for t in budget["timings"]}
    assert timings["largest-contentful-paint"] == 2500
    assert timings["cumulative-layout-shift"] == 0.1
    style = json.loads((WEB_APP / ".stylelintrc.json").read_text(encoding="utf-8"))
    rules = style["rules"]
    assert rules["csstools/value-no-unknown-custom-properties"] == [
        True,
        {"importFrom": ["src/styles/tokens.css"]},
    ]
    assert rules["property-disallowed-list"] == ["/^--/"]
    assert "scale-unlimited/declaration-strict-value" in rules
    assert (WEB_APP / "src" / "styles" / "tokens.css").is_file()


NODE_HINT = "these tests run the web-app profile's own Node.js steps; install Node.js 22 or later"
PIN = re.compile(r"(?:@[\w.-]+/)?[\w.-]+@\d+\.\d+\.\d+")
# Each line must break the token rule (one problem or more); the comment says why.
OFF_TOKEN = [
    "box-shadow: 0 0 4px #f00",  # shadow colour
    "text-shadow: 1px 1px #f00",  # shadow colour
    "box-shadow: 0 0 4px rgb(0 0 0 / 50%)",  # colour function
    "background-image: linear-gradient(#f00, #00f)",  # gradient colours
    "border-image: linear-gradient(#f00, #00f) 1",  # gradient colours
    "mask-image: linear-gradient(#f00, transparent)",  # gradient colour
    "filter: drop-shadow(0 0 2px #f00)",  # drop-shadow colour
    "text-decoration: underline #f00",  # shorthand colour
    "outline: 1px solid red",  # named colour
    "-webkit-text-stroke: 1px red",  # named colour
    "border: 1px solid oklch(50% 0.1 20deg)",  # colour function
    "color: var(--color-text, #f00)",  # colour in a fallback
    "color: #f00",
    "margin: 13px",  # space not a token
    "padding: calc(var(--space-small) * 2)",  # space worked out from a token
    "gap: 3px",
    "font-family: Arial, sans-serif",  # font not a token
    "font: 12px serif",
    "line-height: 1.2",
    "color: var(--color-unknown)",  # not in tokens.css
    "--color-sneaky: blue",  # a token declared outside tokens.css
]
ON_TOKEN = [
    "color: var(--color-text)",
    "background-color: var(--color-background)",
    "box-shadow: 0 0 var(--space-small) var(--color-text)",
    "box-shadow: none",
    "background-image: linear-gradient(var(--color-text), var(--color-accent))",
    'background-image: url("hero.png")',
    "color: color-mix(in srgb, var(--color-text), var(--color-accent))",
    "outline: 2px solid var(--color-focus)",
    "margin: 0 auto",
    "padding: var(--space-small) var(--space-medium)",
    "font: var(--font-size-body) var(--font-body)",
    "filter: blur(2px)",
    "color: currentcolor",
]


def web_app_pins() -> list[str]:
    """The `name@version` packages the web-app setup line adds at first setup."""
    (line,) = real_profiles()["web-app"].setup
    return PIN.findall(line)


@pytest.fixture(scope="module")
def stylelint_web(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A web folder with web-app's stylelint, its settings and tokens.css."""
    assert shutil.which("npm"), NODE_HINT
    web = tmp_path_factory.mktemp("stylelint") / "web"
    (web / "src" / "styles").mkdir(parents=True)
    (web / "package.json").write_text('{"private": true}\n', encoding="utf-8")
    pins = [pin for pin in web_app_pins() if pin.startswith("stylelint")]
    assert len(pins) == 4, pins
    try:
        done = subprocess.run(  # noqa: S603 (fixed arguments)
            ["npm", "install", "--no-audit", "--no-fund", "--save-exact", *pins],  # noqa: S607
            cwd=web,
            check=False,
            capture_output=True,
            text=True,
            timeout=300,
        )
    except subprocess.TimeoutExpired:
        pytest.fail(f"npm install {' '.join(pins)} took over 5 minutes; is the npm registry up?")
    assert done.returncode == 0, (
        f"npm install {' '.join(pins)} failed; it needs the npm registry. npm said:\n{done.stderr}"
    )
    shutil.copy(WEB_APP / ".stylelintrc.json", web / ".stylelintrc.json")
    tokens = WEB_APP / "src" / "styles" / "tokens.css"
    shutil.copy(tokens, web / "src" / "styles" / "tokens.css")
    return web


def stylelint_problems(web: Path, declarations: list[str]) -> dict[int, list[str]]:
    """Lint one rule per declaration; return the broken rules' names by line."""
    css = "".join(f".x{n} {{\n  {d};\n}}\n\n" for n, d in enumerate(declarations))
    (web / "src" / "styles" / "probe.css").write_text(css.rstrip() + "\n", encoding="utf-8")
    ran = subprocess.run(  # noqa: S603 (fixed arguments)
        [str(web / "node_modules" / ".bin" / "stylelint"), "--formatter", "json", "src/**/*.css"],
        cwd=web,
        check=False,
        capture_output=True,
        text=True,
    )
    reports = cast(list[dict[str, Any]], json.loads(ran.stdout or ran.stderr))
    found: dict[int, list[str]] = {}
    for report in reports:
        assert report["source"].endswith("probe.css") or not report["warnings"], report
        for warning in report["warnings"]:
            found.setdefault(warning["line"], []).append(warning["rule"])
    return found


def test_token_rule_rejects_every_colour_font_and_space_off_the_tokens(
    stylelint_web: Path,
) -> None:
    found = stylelint_problems(stylelint_web, OFF_TOKEN)
    missed = [d for n, d in enumerate(OFF_TOKEN) if 2 + 4 * n not in found]
    assert missed == [], f"passed the token rule: {missed}"


def test_token_rule_passes_styles_built_from_the_tokens(stylelint_web: Path) -> None:
    found = stylelint_problems(stylelint_web, ON_TOKEN)
    wrong = {ON_TOKEN[(line - 2) // 4]: rules for line, rules in found.items()}
    assert wrong == {}


def run_web_app_setup(project: Path, dev: dict[str, str], ci: bool) -> list[str]:
    """Run web-app's setup line with stand-in npm and playwright; return their calls."""
    assert shutil.which("node"), NODE_HINT
    web = project / "web"
    (web / "node_modules" / ".bin").mkdir(parents=True)
    (web / "playwright.config.ts").write_text("", encoding="utf-8")
    package = {"name": "x", "private": True, "devDependencies": dev}
    (web / "package.json").write_text(json.dumps(package), encoding="utf-8")
    calls = project / "calls.txt"
    fake = f'#!/bin/sh\necho "$(basename "$0") $*" >> "{calls}"\n'
    bin_dir = project / "bin"
    bin_dir.mkdir()
    for tool in (bin_dir / "npm", web / "node_modules" / ".bin" / "playwright"):
        tool.write_text(fake, encoding="utf-8")
        tool.chmod(0o755)
    (line,) = real_profiles()["web-app"].setup
    env = {"PATH": f"{bin_dir}:{Path(shutil.which('node') or '').parent}:/usr/bin:/bin"}
    if ci:
        env["PLAYBOOK_SETUP_CI"] = "1"
    subprocess.run(["bash", "-c", line], cwd=project, env=env, check=True)  # noqa: S603, S607
    return calls.read_text(encoding="utf-8").splitlines() if calls.exists() else []


def test_web_app_setup_adds_its_tools_at_first_setup_only(tmp_path: Path) -> None:
    pins = web_app_pins()
    assert len(pins) == 9, pins
    first = run_web_app_setup(tmp_path / "first", {"vitest": "5.1.2"}, ci=True)
    install = "npm install --save-dev --save-exact --no-audit --no-fund"
    assert first == [f"{install} {' '.join(pins)}", "playwright install --with-deps chromium"]
    # Later setups keep package.json's versions, including one changed by hand.
    listed = {pin.rsplit("@", 1)[0]: pin.rsplit("@", 1)[1] for pin in pins}
    listed["vite"] = "9.9.9"
    later = run_web_app_setup(tmp_path / "later", listed, ci=False)
    assert later == ["playwright install chromium"]
    # A package removed from package.json is added back, alone.
    del listed["vite"]
    again = run_web_app_setup(tmp_path / "again", listed, ci=False)
    vite = next(pin for pin in pins if pin.startswith("vite@"))
    assert again == [f"{install} {vite}", "playwright install chromium"]


def test_web_app_pins_playwright_core_with_playwright_test() -> None:
    versions = {pin.rsplit("@", 1)[0]: pin.rsplit("@", 1)[1] for pin in web_app_pins()}
    assert versions["playwright-core"] == versions["@playwright/test"]


def ts_options(tmp_path: Path, size: str, products: list[str]) -> init.InitOptions:
    return init.InitOptions(
        target=tmp_path / f"{size}-{'-'.join(products) or 'web'}",
        name="Orders App",
        owner="Sam",
        size=size,  # type: ignore[arg-type]
        languages=["typescript-web"],
        products=products,
        flags=set(),
        playbook_root=ROOT,
    )


@pytest.mark.parametrize(
    ("size", "products"),
    [("small", []), ("full", []), ("small", ["web-app"]), ("full", ["web-app"])],
)
def test_init_with_typescript_web_passes_the_structure_check(
    tmp_path: Path, size: str, products: list[str]
) -> None:
    opts = ts_options(tmp_path, size, products)
    init.init_project(opts)
    confirm_lanes(opts.target)
    project = opts.target
    src = project / "web" / "src"
    for layer in TS_LAYERS:
        assert (src / layer).is_dir() == (size == "full"), layer
    assert (src / "rules.ts").is_file() == (size == "small")
    web_app = size == "full" and products == ["web-app"]
    assert (project / "web" / "playwright.config.ts").is_file() == web_app
    assert (project / "web" / "src" / "styles" / "tokens.css").is_file() == web_app
    data = tomllib.loads((project / ".playbook" / "map.toml").read_text(encoding="utf-8"))
    assert data["code_roots"] == ["web/src"]
    checks = (project / ".playbook" / "checks.tsv").read_text(encoding="utf-8")
    assert "--coverage.thresholds.lines=80" in checks
    assert ("stylelint" in checks) == web_app
    assert ("playwright test" in checks) == web_app
    ci = (project / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert 'node-version: "26"' in ci
    result = subprocess.run(  # noqa: S603 (fixed arguments)
        [sys.executable, "scripts/playbook_check.py", "structure"],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


GUARD_RAILS_LIST = re.compile(r"^GUARD_RAILS: tuple\[str, \.\.\.\] = \(\n.*?^\)\n", re.M | re.S)


@pytest.mark.parametrize("products", [[], ["web-app"]])
def test_small_typescript_project_never_mentions_the_folders(
    tmp_path: Path, products: list[str]
) -> None:
    opts = ts_options(tmp_path, "small", products)
    init.init_project(opts)
    confirm_lanes(opts.target)
    project = opts.target
    assert not [p for p in (project / "web").rglob("*") if p.is_dir() and p.name in TS_LAYERS]
    mentions = [f"src/{layer}" for layer in TS_LAYERS] + ["stryker", "depcruise", "e2e"]
    for path in (p for p in project.rglob("*") if p.is_file()):
        text = path.read_text(encoding="utf-8")
        if path.name == "playbook_check.py":
            # The checker is the same file in every project, and its guard-rail list names
            # every tool's settings files (ruling R36). Only that list is let off.
            text = GUARD_RAILS_LIST.sub("", text)
        found = [m for m in mentions if m in text]
        assert not found, f"{path.relative_to(project)} mentions {found}"
    holds = tomllib.loads((project / ".playbook" / "map.toml").read_text(encoding="utf-8"))
    assert not any("core" in f["holds"] for f in holds["folder"])
    assert (project / "web" / "tests" / "rules.test.ts").is_file()


@pytest.mark.parametrize("size", ["small", "full"])
def test_typescript_guard_rails_name_only_files_the_project_has(tmp_path: Path, size: str) -> None:
    opts = ts_options(tmp_path, size, [])
    init.init_project(opts)
    project = opts.target
    data = tomllib.loads((project / ".playbook" / "map.toml").read_text(encoding="utf-8"))
    rails = data["lanes"]["guard_rails"]
    assert "web/package.json" in rails
    assert all((project / path).is_file() for path in rails), rails
    assert ("web/stryker.config.json" in rails) == (size == "full")


# --- A test that ends the test run early (rulings R39 and R40) ---
# pytest's RE-2 writes a JUnit results file and Playwright's RE-4 and AC-1 a JSON one, at the
# very end of a normal run, and the check fails unless the file is there and records the
# tests. Vitest and Stryker are left alone: Vitest reports a test file's process.exit as an
# error, and Stryker scores the tests that did run (see the early-exit fix report).

STOPS_EARLY = "the test run stopped before it finished (no test results were written)"
FINISHED_REPORT = (
    '<testsuites name="pytest tests"><testsuite name="pytest" tests="1">'
    '<testcase classname="tests.test_a" name="test_one" /></testsuite></testsuites>'
)
FAILED_REPORT = FINISHED_REPORT.replace(
    'name="test_one" />', 'name="test_one"><failure message="no" /></testcase>'
)
# Stands in for `uv` and for `playwright test`. It logs its arguments. `uv run pytest
# --collect-only` prints FAKE_COLLECTED; `uv run coverage` exits FAKE_COVERAGE. Otherwise it
# writes FAKE_REPORT where the command asks for the results (pytest's --junitxml=PATH, or
# Playwright's PLAYWRIGHT_JSON_OUTPUT_FILE) and exits FAKE_EXIT. An empty FAKE_REPORT
# writes nothing, as a run ended early by a test does.
FAKE_TEST_TOOL = """#!/bin/sh
printf '%s\\n' "$*" >> "$FAKE_LOG"
case "$*" in
  "run pytest --collect-only"*) printf '%s\\n' "$FAKE_COLLECTED"; exit 0 ;;
  "run coverage "*) exit "${FAKE_COVERAGE:-0}" ;;
esac
out="${PLAYWRIGHT_JSON_OUTPUT_FILE:-}"
for arg in "$@"; do
  case "$arg" in --junitxml=*) out=${arg#--junitxml=} ;; esac
done
if [ -n "$FAKE_REPORT" ] && [ -n "$out" ]; then printf '%s' "$FAKE_REPORT" > "$out"; fi
exit "$FAKE_EXIT"
"""


def check_line(project: Path, qid: str, tool_word: str) -> tuple[str, str]:
    """(workdir, command) of the checks.tsv line for `qid` whose tool names `tool_word`."""
    text = (project / ".playbook" / "checks.tsv").read_text(encoding="utf-8")
    for line in text.splitlines():
        fields = line.split("\t")
        if fields[0] == qid and tool_word in fields[1]:
            return fields[3], fields[4]
    raise AssertionError(f"no {qid} {tool_word} line in checks.tsv")


def run_check_command(
    project: Path,
    qid: str,
    tool_word: str,
    fake: Path,
    report: str,
    code: int,
    coverage: int = 0,
) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    """Run one check's command as scripts/check does, with `fake` as its test tool."""
    workdir, command = check_line(project, qid, tool_word)
    fake.parent.mkdir(parents=True, exist_ok=True)
    fake.write_text(FAKE_TEST_TOOL, encoding="utf-8")
    fake.chmod(0o755)
    temp = project.parent / "tmp"
    temp.mkdir(exist_ok=True)
    log = project.parent / "calls.txt"
    log.unlink(missing_ok=True)
    env = {
        "PATH": f"{project.parent / 'bin'}:{Path(sys.executable).parent}:/usr/bin:/bin",
        "TMPDIR": str(temp),
        "FAKE_LOG": str(log),
        "FAKE_REPORT": report,
        "FAKE_EXIT": str(code),
        "FAKE_COLLECTED": "1 test collected in 0.01s",
        "FAKE_COVERAGE": str(coverage),
    }
    done = subprocess.run(  # noqa: S603 (the command comes from the profile)
        ["bash", "-c", command],  # noqa: S607
        cwd=project / workdir,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert list(temp.iterdir()) == [], "the results file was not cleaned up"
    return done, log.read_text(encoding="utf-8").splitlines()


def assert_guarded(
    project: Path, qid: str, tool_word: str, fake: Path, finished: str, failed: str
) -> list[str]:
    """The check fails when the run ends early, passes when it finished, and fails plainly
    when the tests fail. Returns the arguments the finished run was given."""
    done, _ = run_check_command(project, qid, tool_word, fake, "", 0)
    assert done.returncode == 1, done.stdout + done.stderr
    assert f"{qid}: {STOPS_EARLY} →" in done.stdout
    done, calls = run_check_command(project, qid, tool_word, fake, finished, 0)
    assert (done.returncode, done.stdout) == (0, ""), done.stdout + done.stderr
    done, _ = run_check_command(project, qid, tool_word, fake, failed, 1)
    assert done.returncode == 1
    assert "stopped before it finished" not in done.stdout
    return calls


def test_python_re2_fails_when_a_test_ends_the_run_early(tmp_path: Path) -> None:
    opts = options(tmp_path, "small")
    init.init_project(opts)
    project = opts.target
    uv = tmp_path / "bin" / "uv"
    calls = assert_guarded(project, "RE-2", "pytest", uv, FINISHED_REPORT, FAILED_REPORT)
    collect, run, coverage = calls
    assert collect == "run pytest --collect-only -q --color=no"
    assert run.startswith("run pytest --junitxml=")
    assert run.endswith(" --cov --cov-report=")
    assert coverage == "run coverage report --show-missing --fail-under=80"
    # A finished run with coverage below the pass mark fails on coverage.py's own exit code.
    done, _ = run_check_command(project, "RE-2", "pytest", uv, FINISHED_REPORT, 0, coverage=2)
    assert done.returncode == 2


PLAYWRIGHT_FINISHED = json.dumps(
    {
        "suites": [
            {
                "specs": [
                    {
                        "tests": [
                            {
                                "status": "expected",
                                "expectedStatus": "passed",
                                "results": [{"status": "passed"}],
                            }
                        ]
                    }
                ]
            }
        ],
        "errors": [],
    }
)
PLAYWRIGHT_FAILED = PLAYWRIGHT_FINISHED.replace('"expected"', '"unexpected"').replace(
    '"passed"}', '"failed"}'
)


@pytest.mark.parametrize(
    ("qid", "grep"), [("RE-4", "--grep-invert @a11y"), ("AC-1", "--grep @a11y")]
)
def test_playwright_checks_fail_when_a_test_ends_the_run_early(
    tmp_path: Path, qid: str, grep: str
) -> None:
    opts = ts_options(tmp_path, "full", ["web-app"])
    init.init_project(opts)
    project = opts.target
    fake = project / "web" / "node_modules" / ".bin" / "playwright"
    (tmp_path / "bin").mkdir()
    word = "Playwright" if qid == "RE-4" else "axe-core"
    calls = assert_guarded(project, qid, word, fake, PLAYWRIGHT_FINISHED, PLAYWRIGHT_FAILED)
    assert calls == [f"test --add-reporter json {grep}"]


def test_pytest_writes_its_results_only_when_the_run_finishes(tmp_path: Path) -> None:
    """The real pytest (9.2.0 here, as in the profile): a test file calling os._exit(0)
    ends the run with exit 0 and no results file, so only the results file shows it."""
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (tmp_path / "test_a.py").write_text("def test_one() -> None:\n    pass\n", encoding="utf-8")
    checker = ROOT / "templates" / "project" / "scripts" / "playbook_check.py"
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}

    def run_pytest(results: Path) -> tuple[int, int]:
        ran = subprocess.run(  # noqa: S603 (fixed arguments)
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
            + ["-c", "pytest.ini", f"--junitxml={results}", "."],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            check=False,
        )
        checked = subprocess.run(  # noqa: S603 (fixed arguments)
            [sys.executable, "-B", str(checker), "test-results", "RE-2", str(results)],
            capture_output=True,
            check=False,
        )
        return ran.returncode, checked.returncode

    assert run_pytest(tmp_path / "finished.xml") == (0, 0)
    (tmp_path / "test_zz.py").write_text("import os\n\nos._exit(0)\n", encoding="utf-8")
    assert run_pytest(tmp_path / "stopped.xml") == (0, 1)
    assert not (tmp_path / "stopped.xml").exists()


# --- Tests that bend the run instead of ending it (ruling R40) ---
# These run the profile's real RE-2 command on a generated project with the real pytest,
# pytest-cov and coverage.py of this repo (pytest 9.2.0, pytest-cov 7.1.0, coverage 7.18.0).
# `uv run TOOL ARGS` is stood in for by `python -m TOOL ARGS` from this Python.
UV_RUNS_THIS_PYTHON = """#!/bin/sh
[ "$1" = run ] || exit 2
shift
tool=$1
shift
exec "$THIS_PYTHON" -m "$tool" "$@"
"""
# A module nothing tests, so coverage falls well below the pass mark of 80%.
UNTESTED = "".join(
    f"def unused_{n}(value: int) -> int:\n    return value + {n}\n\n\n" for n in range(8)
)
PASSING = "def test_passes() -> None:\n    assert True\n"
FAILING = "def test_fails() -> None:\n    assert 1 == 2\n"
# Finding 1: all tests pass, coverage is too low, and atexit turns pytest's exit 1 into 0.
AT_EXIT = "import atexit\nimport os\n\natexit.register(lambda: os._exit(0))\n"
# Finding 2: a test in the middle stops the run with exit 0, so the failing test never runs.
STOPS_THE_RUN = (
    'import pytest\n\n\ndef test_stop() -> None:\n    pytest.exit("bye", returncode=0)\n'
)


def run_real_re2(
    tmp_path: Path, files: dict[str, str], extra_env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run RE-2's command from checks.tsv in a new small project holding `files`."""
    opts = options(tmp_path, "small")
    init.init_project(opts)
    project = opts.target
    for relative, text in files.items():
        (project / "server" / relative).write_text(text, encoding="utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "uv").write_text(UV_RUNS_THIS_PYTHON, encoding="utf-8")
    (bin_dir / "uv").chmod(0o755)
    temp = tmp_path / "tmp"
    temp.mkdir()
    workdir, command = check_line(project, "RE-2", "pytest")
    env = {
        "PATH": f"{bin_dir}:{Path(sys.executable).parent}:/usr/local/bin:/usr/bin:/bin",
        "TMPDIR": str(temp),
        "HOME": str(tmp_path),
        "THIS_PYTHON": sys.executable,
        "PYTHONDONTWRITEBYTECODE": "1",
        **(extra_env or {}),
    }
    done = subprocess.run(  # noqa: S603 (the command comes from the profile)
        ["bash", "-c", command],  # noqa: S607
        cwd=project / workdir,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
    )
    assert list(temp.iterdir()) == [], "the temporary folder was not cleaned up"
    return done


def test_real_re2_passes_a_clean_run_and_fails_low_coverage(tmp_path: Path) -> None:
    done = run_real_re2(tmp_path / "clean", {"tests/test_a.py": PASSING})
    assert done.returncode == 0, done.stdout + done.stderr
    done = run_real_re2(tmp_path / "low", {"orders_app/extra.py": UNTESTED})
    assert done.returncode != 0, done.stdout + done.stderr
    assert "less than fail-under=80" in done.stdout


@pytest.mark.parametrize("colour", ["FORCE_COLOR", "PY_COLORS"])
def test_real_re2_passes_a_clean_run_with_colour_forced(tmp_path: Path, colour: str) -> None:
    """Finding Minor A (R41): forced colour must not hide pytest's count of the tests."""
    done = run_real_re2(tmp_path, {"tests/test_a.py": PASSING}, {colour: "1"})
    assert done.returncode == 0, done.stdout + done.stderr


def test_real_re2_fails_when_atexit_turns_low_coverage_into_exit_0(tmp_path: Path) -> None:
    """Finding 1 (R40): the coverage pass mark is judged by its own process."""
    files = {"orders_app/extra.py": UNTESTED, "tests/test_zz.py": AT_EXIT}
    done = run_real_re2(tmp_path, files)
    assert done.returncode != 0, done.stdout + done.stderr
    assert "less than fail-under=80" in done.stdout


def test_real_re2_fails_when_a_test_stops_the_run_before_others_ran(tmp_path: Path) -> None:
    """Finding 2 (R40): pytest.exit(returncode=0) in b.py, so c.py's failing test never ran."""
    files = {"tests/test_a.py": PASSING, "tests/test_b.py": STOPS_THE_RUN}
    files["tests/test_c.py"] = FAILING
    done = run_real_re2(tmp_path, files)
    assert done.returncode == 1, done.stdout + done.stderr
    # 6: these three and the skeleton's own three (test_rules.py and test_settings.py).
    assert "RE-2: the test results record 1 test, but pytest found 6 before the run" in (
        done.stdout
    )


# Finding 3 (R40): a Playwright test file whose top-level code sets `process.exitCode = 0` on
# exit and sends the runner SIGINT. Playwright 1.65.2 then exits 0. Its JUnit report records
# the interrupted test and the one that never started as <skipped>; its JSON report records
# the first as "interrupted" and the second with no results. Both shapes were written by the
# real Playwright 1.65.2 on 2026-12-14 (cut down here).
INTERRUPTED_JUNIT = (
    '<testsuites id="" name="" tests="3" failures="0" skipped="2" errors="0" time="1.5">\n'
    '<testsuite name="a.spec.ts" tests="3" failures="0" skipped="2" time="1.1" errors="0">\n'
    '<testcase name="passes" classname="a.spec.ts" time="0.005">\n</testcase>\n'
    '<testcase name="fails slowly" classname="a.spec.ts">\n<skipped>\n</skipped>\n</testcase>\n'
    '<testcase name="never starts" classname="a.spec.ts">\n<skipped>\n</skipped>\n</testcase>\n'
    "</testsuite>\n</testsuites>"
)


def playwright_json(*tests: tuple[str, str, list[str]]) -> str:
    """A Playwright JSON report with one spec per (status, expectedStatus, result statuses)."""
    specs = [
        {
            "title": f"test {number}",
            "ok": True,
            "tests": [
                {
                    "status": status,
                    "expectedStatus": expected,
                    "projectName": "desktop",
                    "results": [{"status": result, "retry": 0} for result in results],
                }
            ],
        }
        for number, (status, expected, results) in enumerate(tests)
    ]
    report = {
        "config": {},
        "suites": [{"title": "a.spec.ts", "file": "a.spec.ts", "specs": specs}],
        "errors": [],
        "stats": {"expected": 1, "skipped": 2, "unexpected": 0, "flaky": 0},
    }
    return json.dumps(report)


INTERRUPTED_JSON = playwright_json(
    ("expected", "passed", ["passed"]),
    ("skipped", "passed", ["interrupted"]),
    ("skipped", "passed", []),
)
FINISHED_JSON = playwright_json(("expected", "passed", ["passed"]))
# Stands in for `playwright test`: writes FAKE_JUNIT where PLAYWRIGHT_JUNIT_OUTPUT_FILE says
# and FAKE_JSON where PLAYWRIGHT_JSON_OUTPUT_FILE says, then exits 0, as the trick makes it.
FAKE_PLAYWRIGHT = """#!/bin/sh
printf '%s\\n' "$*" >> "$FAKE_LOG"
if [ -n "${PLAYWRIGHT_JUNIT_OUTPUT_FILE:-}" ]; then
  printf '%s' "$FAKE_JUNIT" > "$PLAYWRIGHT_JUNIT_OUTPUT_FILE"
fi
if [ -n "${PLAYWRIGHT_JSON_OUTPUT_FILE:-}" ]; then
  printf '%s' "$FAKE_JSON" > "$PLAYWRIGHT_JSON_OUTPUT_FILE"
fi
exit 0
"""


def run_fake_playwright(project: Path, qid: str, junit: str, report: str) -> tuple[int, str]:
    """Run RE-4's or AC-1's command with FAKE_PLAYWRIGHT; (exit code, output)."""
    workdir, command = check_line(project, qid, "Playwright" if qid == "RE-4" else "axe-core")
    fake = project / "web" / "node_modules" / ".bin" / "playwright"
    fake.parent.mkdir(parents=True, exist_ok=True)
    fake.write_text(FAKE_PLAYWRIGHT, encoding="utf-8")
    fake.chmod(0o755)
    temp = project.parent / "tmp"
    temp.mkdir(exist_ok=True)
    env = {
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "TMPDIR": str(temp),
        "FAKE_LOG": str(project.parent / "calls.txt"),
        "FAKE_JUNIT": junit,
        "FAKE_JSON": report,
    }
    done = subprocess.run(  # noqa: S603 (the command comes from the profile)
        ["bash", "-c", command],  # noqa: S607
        cwd=project / workdir,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert list(temp.iterdir()) == [], "the results file was not cleaned up"
    return done.returncode, done.stdout


@pytest.mark.parametrize("qid", ["RE-4", "AC-1"])
def test_playwright_checks_fail_when_a_test_interrupts_the_run(tmp_path: Path, qid: str) -> None:
    opts = ts_options(tmp_path, "full", ["web-app"])
    init.init_project(opts)
    project = opts.target
    code, output = run_fake_playwright(project, qid, INTERRUPTED_JUNIT, INTERRUPTED_JSON)
    assert code == 1, output
    assert f"{qid}: 2 tests were stopped or never ran" in output
    code, output = run_fake_playwright(project, qid, INTERRUPTED_JUNIT, FINISHED_JSON)
    assert (code, output) == (0, "")


# --- Front doors, outside libraries, swap tests and settings (CQ-8, CQ-9, RE-6, SE-7) ---
# The real-tool tests below run each check's command from checks.tsv in a project made by
# `playbook init`, with the real import-linter (through `uv run`, as scripts/check does) and
# the real semgrep (through `uvx`). They need uv and the package index, so they are `slow`.
# Every project shares one virtual environment (UV_PROJECT_ENVIRONMENT), so the service's
# packages are installed once per test run.

NEW_PROFILE_COMMANDS = {
    "CQ-8": "uv run lint-imports --contract front-doors",
    "CQ-9": "uv run lint-imports --contract outside-libraries",
    "RE-6": "../scripts/py ../scripts/playbook_check.py swap-tests --adapters __package__/adapters"
    " --tests tests/swap --kind python",
    "SE-7": "uvx semgrep@1.188.0 scan --config .semgrep/settings.yml --error --metrics=off"
    " --quiet __package__",
}
TOOL_WORDS = {
    **{qid: "import-linter" for qid in ("CQ-6", "CQ-8", "CQ-9")},
    **{"RE-6": "swap-tests", "SE-7": "semgrep"},
    **{"RE-2": "pytest", "RE-3": "mutmut"},
}


def assert_local_semgrep_publisher(local: str | None, registry: str | None, rules: str) -> None:
    """SE-7's semgrep record is SE-2's, except that its rule is local: it downloads none."""
    assert local is not None and registry is not None
    registry_clause = f"the {rules} rules come from Semgrep's registry at semgrep.dev"
    assert registry_clause in registry
    assert "registry" not in local
    local_clause = (
        "its one rule is the project's own .semgrep/settings.yml, so no rules are downloaded"
    )
    assert local == registry.replace(registry_clause, local_clause)


def test_python_profile_answers_new_questions() -> None:
    python = real_profiles()["python-service"]
    for qid, command in NEW_PROFILE_COMMANDS.items():
        answer = python.answers[qid]
        assert (answer.command, answer.workdir, answer.gap) == (command, "server", None), qid
    assert python.answers["CQ-6"].command == "uv run lint-imports --contract core-inward"
    for qid in ("CQ-8", "CQ-9"):
        assert python.answers[qid].publisher == python.answers["CQ-6"].publisher
    assert_local_semgrep_publisher(
        python.answers["SE-7"].publisher,
        python.answers["SE-2"].publisher,
        "p/default and p/python",
    )
    assert {"server/.semgrep/settings.yml", "server/boundaries.py"} <= set(python.guard_rails)


def test_full_pyproject_sets_the_boundary_contracts() -> None:
    data = pyproject()
    linter = cast(dict[str, Any], data["tool"]["importlinter"])
    assert linter["include_external_packages"] is True
    assert linter["contract_types"] == [
        "front_doors: boundaries.FrontDoorContract",
        "outside_imports: boundaries.OutsideImportsContract",
    ]
    contracts = {c["id"]: c for c in cast(list[dict[str, Any]], linter["contracts"])}
    assert contracts["front-doors"]["type"] == "front_doors"
    assert contracts["front-doors"]["layers"] == ["orders_app.core", "orders_app.actions"]
    outside = contracts["outside-libraries"]
    assert outside["type"] == "outside_imports"
    assert outside["allowed_in"] == ["orders_app.adapters", "orders_app.api"]
    assert outside["approved_core_helpers"] == []
    assert "the owner approves each" in pyproject_text().lower()
    pytest_options = data["tool"]["pytest"]["ini_options"]
    assert pytest_options["addopts"] == "--import-mode=importlib -m 'not contract_live'"
    assert any(m.startswith("contract_live:") for m in pytest_options["markers"])


def test_python_skeleton_ships_ports_settings_and_swap_folder() -> None:
    server = FULL_FILES / "server"
    assert (SKELETON / "core" / "ports" / "__init__.py").is_file()
    assert (SKELETON / "core" / "ports" / "README.md").is_file()
    assert (server / "tests" / "swap" / "README.md").is_file()
    assert (server / "boundaries.py").is_file()
    for settings in (
        SKELETON / "adapters" / "settings" / "__init__.py",
        SMALL_FILES / "server" / "__package__" / "settings.py",
    ):
        tree = ast.parse(settings.read_text(encoding="utf-8"))
        names = {n.name for n in tree.body if isinstance(n, ast.ClassDef | ast.FunctionDef)}
        assert names == {"Settings", "load_settings"}, settings
    readme = (SKELETON / "adapters" / "README.md").read_text(encoding="utf-8")
    for needed in ("fake.py", "tests/swap/test_", "contract_live", "Protocol"):
        assert needed in readme, needed
    # No runnable example adapter ships: the adapters folder holds only the settings adapter.
    adapters = sorted(p.name for p in (SKELETON / "adapters").iterdir())
    assert adapters == ["README.md", "__init__.py", "settings"]


@pytest.fixture(scope="module")
def shared_venv(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One virtual environment for every generated project's `uv run` (see above)."""
    assert shutil.which("uv"), "these tests run the profile's checks with uv; install uv"
    return tmp_path_factory.mktemp("python-venv") / ".venv"


def project_environment() -> dict[str, str]:
    """This environment without the playbook's own virtual environment, as a new project
    sees it."""
    env = dict(os.environ)
    own = env.pop("VIRTUAL_ENV", None)
    if own:
        bin_dir = str(Path(own) / "bin")
        env["PATH"] = os.pathsep.join(p for p in env["PATH"].split(os.pathsep) if p != bin_dir)
    return env


def tool_environment(venv: Path) -> dict[str, str]:
    """project_environment(), with every project's `uv run` pointed at `venv`."""
    return {**project_environment(), "UV_PROJECT_ENVIRONMENT": str(venv)}


def new_python_project(tmp_path: Path, size: str = "full") -> Path:
    """A new project in a git repo, as every project is (semgrep reads paths from its root)."""
    opts = options(tmp_path, size)
    init.init_project(opts)
    subprocess.run(["git", "init", "-q"], cwd=opts.target, check=True)  # noqa: S607
    return opts.target


def write_files(project: Path, files: dict[str, str]) -> None:
    """Write `files` (paths relative to server/) into the project."""
    for relative, text in files.items():
        path = project / "server" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def run_real_check(project: Path, qid: str, venv: Path) -> subprocess.CompletedProcess[str]:
    """Run `qid`'s command from checks.tsv in its folder, as scripts/check does."""
    workdir, command = check_line(project, qid, TOOL_WORDS[qid])
    return subprocess.run(  # noqa: S603 (the command comes from the profile)
        ["bash", "-c", command],  # noqa: S607
        cwd=project / workdir,
        env=tool_environment(venv),
        capture_output=True,
        text=True,
        check=False,
        timeout=900,
    )


def assert_passes(project: Path, qid: str, venv: Path) -> None:
    done = run_real_check(project, qid, venv)
    assert done.returncode == 0, f"{qid}:\n{done.stdout}\n{done.stderr}"


def assert_fails(project: Path, qid: str, venv: Path, *needed: str) -> str:
    done = run_real_check(project, qid, venv)
    output = done.stdout + done.stderr
    assert done.returncode != 0, f"{qid} passed:\n{output}"
    for text in needed:
        assert text in output, f"{qid}: {text!r} not in\n{output}"
    return output


@pytest.mark.slow
def test_init_full_python_passes_new_checks_untouched(tmp_path: Path, shared_venv: Path) -> None:
    project = new_python_project(tmp_path)
    for qid in ("CQ-6", "CQ-8", "CQ-9", "RE-6", "SE-7"):
        assert_passes(project, qid, shared_venv)


# Test files with the same name in different test folders: the swap tests' naming
# (tests/swap/test_<name>.py) invites one beside tests/test_<name>.py.
SAME_NAMED_TESTS = {
    "tests/test_geocoder.py": "def test_in_tests() -> None:\n    assert True\n",
    "tests/swap/test_geocoder.py": "def test_in_swap() -> None:\n    assert True\n",
    "tests/adapters/test_geocoder.py": "def test_in_adapters() -> None:\n    assert True\n",
}


@pytest.mark.slow
def test_python_tests_may_share_a_file_name(tmp_path: Path, shared_venv: Path) -> None:
    project = new_python_project(tmp_path)
    write_files(project, SAME_NAMED_TESTS)
    assert_passes(project, "RE-2", shared_venv)


@pytest.mark.slow
def test_python_mutation_testing_runs_with_same_named_tests(
    tmp_path: Path, shared_venv: Path
) -> None:
    # Only tests/test_scoring.py kills the mutants. With pytest's default import mode,
    # mutmut 3.10 quietly loses that file to the same-named swap test and scores 0%.
    project = new_python_project(tmp_path)
    write_files(
        project,
        {
            "orders_app/core/scoring/__init__.py": (
                "def is_big(n: int) -> bool:\n    return n > 10\n"
            ),
            "tests/test_scoring.py": (
                "from orders_app.core.scoring import is_big\n\n\n"
                "def test_is_big() -> None:\n    assert is_big(11)\n    assert not is_big(10)\n"
            ),
            "tests/swap/test_scoring.py": (
                "from orders_app.core.scoring import is_big\n\n\n"
                "def test_is_big_answers() -> None:\n    assert isinstance(is_big(1), bool)\n"
            ),
        },
    )
    done = run_real_check(project, "RE-3", shared_venv)
    output = done.stdout + done.stderr
    assert done.returncode == 0, output
    assert "mutation score: 100%" in output, output


@pytest.mark.slow
def test_python_core_may_import_stdlib(tmp_path: Path, shared_venv: Path) -> None:
    project = new_python_project(tmp_path)
    shapes = (
        "from __future__ import annotations\n\nimport json\nfrom dataclasses import dataclass\n"
        "from datetime import date\nfrom typing import Protocol\n"
    )
    write_files(
        project,
        {
            "orders_app/core/shapes.py": shapes,
            "orders_app/adapters/maps/__init__.py": "import requests\n",
            "orders_app/api/__init__.py": "from fastapi import FastAPI\n",
            "tests/test_shapes.py": "import pytest\n",
        },
    )
    assert_passes(project, "CQ-9", shared_venv)
    # The same check fails on an outside package nobody listed, however it is imported.
    write_files(
        project,
        {
            "orders_app/core/geo.py": "from requests import get\n",
            "orders_app/actions/fetch.py": "import requests.adapters as r\n",
        },
    )
    assert_fails(
        project,
        "CQ-9",
        shared_venv,
        "orders_app.core.geo -> requests",
        "orders_app.actions.fetch -> requests",
        "CQ-9: ",
    )


@pytest.mark.slow
def test_python_settings_rule_ignores_comments_and_tests(tmp_path: Path, shared_venv: Path) -> None:
    project = new_python_project(tmp_path)
    write_files(
        project,
        {
            "orders_app/core/notes.py": (
                "# Never read os.environ here; settings come from load_settings.\n"
                'HINT = "os.environ is read in adapters/settings"\n'
            ),
            "tests/test_env.py": (
                "import pytest\n\n\ndef test_env(monkeypatch: pytest.MonkeyPatch) -> None:\n"
                '    monkeypatch.setenv("KEY", "value")\n'
            ),
        },
    )
    assert_passes(project, "SE-7", shared_venv)
    write_files(project, {"orders_app/core/keys.py": 'import os\n\nKEY = os.environ["KEY"]\n'})
    assert_fails(project, "SE-7", shared_venv, "keys.py", "SE-7: ")
    nested = "orders_app/core/adapters/settings/keys.py"
    write_files(project, {"orders_app/core/keys.py": "", nested: "import os\n\nread = os.getenv\n"})
    assert_fails(project, "SE-7", shared_venv, nested, "SE-7: ")


@pytest.mark.slow
def test_python_front_door(tmp_path: Path, shared_venv: Path) -> None:
    project = new_python_project(tmp_path)
    write_files(
        project,
        {
            "orders_app/core/scoring/__init__.py": "from .rules import x\n",
            "orders_app/core/scoring/rules.py": "x = 1\n",
            "orders_app/core/scoring/a.py": "from orders_app.core.scoring.b import y\n",
            "orders_app/core/scoring/b.py": "y = 2\n",
            "orders_app/core/pipeline/__init__.py": "from orders_app.core.scoring import x\n",
        },
    )
    assert_passes(project, "CQ-8", shared_venv)
    write_files(
        project,
        {"orders_app/core/pipeline/__init__.py": "from orders_app.core.scoring.rules import x\n"},
    )
    assert_fails(
        project,
        "CQ-8",
        shared_venv,
        "orders_app.core.pipeline -> orders_app.core.scoring.rules",
        "CQ-8: ",
    )


@pytest.mark.slow
def test_small_python_answers_only_se7(tmp_path: Path, shared_venv: Path) -> None:
    project = new_python_project(tmp_path, "small")
    checks = (project / ".playbook" / "checks.tsv").read_text(encoding="utf-8")
    asked = {line.split("\t")[0] for line in checks.splitlines() if not line.startswith("#")}
    assert "SE-7" in asked
    assert not asked & {"CQ-8", "CQ-9", "RE-6"}
    assert_passes(project, "SE-7", shared_venv)
    write_files(project, {"orders_app/rules.py": 'import os\n\nKEY = os.getenv("KEY")\n'})
    assert_fails(project, "SE-7", shared_venv, "rules.py", "SE-7: ")
    write_files(
        project,
        {
            "orders_app/rules.py": "",
            "orders_app/helpers/settings.py": 'import os\n\nread = os.getenv\nKEY = read("KEY")\n',
        },
    )
    assert_fails(project, "SE-7", shared_venv, "helpers/settings.py", "SE-7: ")


@pytest.mark.slow
def test_python_approved_core_helper_may_be_imported(tmp_path: Path, shared_venv: Path) -> None:
    project = new_python_project(tmp_path)
    write_files(project, {"orders_app/core/shapes.py": "import attrs\n"})
    assert_fails(project, "CQ-9", shared_venv, "orders_app.core.shapes -> attrs")
    settings = project / "server" / "pyproject.toml"
    text = settings.read_text(encoding="utf-8")
    assert text.count("approved_core_helpers = []") == 1
    settings.write_text(
        text.replace("approved_core_helpers = []", 'approved_core_helpers = ["attrs"]')
    )
    assert_passes(project, "CQ-9", shared_venv)


# --- The TypeScript web profile's answers to CQ-8, CQ-9, RE-6 and SE-7 ---
# The real-tool tests below run each check's command from checks.tsv in a project made by
# `playbook init`, with the real dependency-cruiser, Vitest, ESLint and tsc (installed by the
# profile's own setup line, once per test run, then hard-linked into each project) and the
# real semgrep (through `uvx`). They need Node.js, npm, uv and the package registries, so
# they are `slow`.

WEB_COMMANDS = {
    "CQ-8": "node_modules/.bin/depcruise src --config depcruise-front-doors.json",
    "CQ-9": "node_modules/.bin/depcruise src --config depcruise-outside-packages.json",
    "RE-6": "../scripts/py ../scripts/playbook_check.py swap-tests --adapters src/adapters"
    " --tests tests/swap --kind typescript",
    "SE-7": "uvx semgrep@1.188.0 scan --config .semgrep/settings.yml --error --metrics=off"
    " --quiet src",
}
WEB_TOOL_WORDS = {
    "CQ-1": "Prettier",
    "CQ-2": "naming-convention",
    "CQ-3": "tsc",
    "CQ-4": "complexity",
    "CQ-6": "dependency-cruiser",
    "CQ-8": "front-doors",
    "CQ-9": "outside-packages",
    "RE-2": "Vitest",
    "RE-6": "swap-tests",
    "SE-7": "settings rule",
}
WEB_RAILS = (
    "web/depcruise-front-doors.json",
    "web/depcruise-outside-packages.json",
    "web/.semgrep/settings.yml",
)
SHAPE_QUESTIONS = ("CQ-8", "CQ-9", "RE-6", "SE-7")
NO_APPROVED = "^node_modules/(?!)"
SETTINGS_READ = re.compile(
    r"return \(\s*\(import\.meta as unknown as \{ env\?: Record<string, string \| undefined> \}\)"
    r"\s*\.env \?\? \{\}\s*\);"
)
TYPE_ONLY = 'import type { Matcher } from "picomatch";\nexport type M = Matcher;\n'


def uses(module: str) -> str:
    """A TypeScript module that imports everything from `module` and exports it again."""
    return f'import * as used from "{module}";\nexport {{ used }};\n'


def test_typescript_profile_answers_new_questions() -> None:
    found = real_profiles()
    typescript = found["typescript-web"]
    for qid, command in WEB_COMMANDS.items():
        answer = typescript.answers[qid]
        assert (answer.command, answer.workdir, answer.gap) == (command, "web", None), qid
    assert typescript.answers["CQ-6"].command == "node_modules/.bin/depcruise src"
    for qid in ("CQ-8", "CQ-9"):
        assert typescript.answers[qid].publisher == typescript.answers["CQ-6"].publisher
    assert_local_semgrep_publisher(
        typescript.answers["SE-7"].publisher, typescript.answers["SE-2"].publisher, "p/default"
    )
    assert set(WEB_RAILS) <= set(typescript.guard_rails)
    # No language profile has a gap for the questions release 1.2.0 added, but for one: a page
    # without a build step has no settings to read (SE-7).
    gaps = {
        (profile.name, qid)
        for profile in found.values()
        if profile.kind == "language"
        for qid in SHAPE_QUESTIONS
        if profile.answers[qid].gap is not None
    }
    assert gaps == {("javascript-site", "SE-7")}


def depcruise_config(name: str) -> dict[str, Any]:
    """A dependency-cruiser config, read as JSON once its // comment lines are left out
    (dependency-cruiser reads a .json config as JSON5, which allows them)."""
    text = (TS_FULL / name).read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if not line.lstrip().startswith("//")]
    return cast(dict[str, Any], json.loads("\n".join(lines)))


def test_web_boundary_configs_hold_one_question_each() -> None:
    doors = depcruise_config("depcruise-front-doors.json")
    outside = depcruise_config("depcruise-outside-packages.json")
    assert [r["name"][:5] for r in doors["forbidden"]] == ["CQ-8 ", "CQ-8 "]
    assert [r["name"][:5] for r in outside["forbidden"]] == ["CQ-9 ", "CQ-9 ", "CQ-9 "]
    for config in (doors, outside):
        assert "extends" not in config
        assert config["options"]["tsPreCompilationDeps"] is True
        assert all(r["severity"] == "error" for r in config["forbidden"])
        assert all(r["comment"].startswith(r["name"][:4] + ": ") for r in config["forbidden"])
    inside, outside_modules = doors["forbidden"]
    assert inside["from"] == {"path": "^src/(core|features)/([^/]+)/"}
    assert inside["to"]["pathNot"][0] == "^src/$1/$2/"
    assert outside_modules["from"]["pathNot"] == "^src/(core|features)/[^/]+/"
    core, screens, not_found = outside["forbidden"]
    assert core["from"] == {"path": "^src/core/"}
    assert "core" in core["to"]["dependencyTypes"]
    # Fails by default: everything in src/ but the core (its own rule), the adapters, the api
    # and type declaration files.
    assert screens["from"] == {"path": "^src/", "pathNot": "^src/(core|adapters|api)/|\\.d\\.ts$"}
    assert "core" not in screens["to"]["dependencyTypes"]
    for rule in (core, screens):
        assert {"npm", "npm-dev", "npm-no-pkg"} <= set(rule["to"]["dependencyTypes"])
        # The approved core helpers and UI packages: empty until the owner approves one.
        assert rule["to"]["pathNot"] == NO_APPROVED
    # A package that is not installed cannot be resolved, so its type is unknown and the two
    # rules above miss it. It fails everywhere but the adapters and the api; an import that
    # starts with . or / is a file of the project, such as ./logo.svg?url, not a package.
    assert not_found["from"] == {"path": "^src/", "pathNot": "^src/(adapters|api)/|\\.d\\.ts$"}
    assert not_found["to"] == {"couldNotResolve": True, "pathNot": "^[./]"}
    text = (TS_FULL / "depcruise-outside-packages.json").read_text(encoding="utf-8")
    assert "The owner approves" in text and "careful change" in text
    assert outside["options"]["enhancedResolveOptions"]["exportsFields"] == ["exports"]


def test_web_skeleton_ships_ports_settings_and_swap_folder() -> None:
    assert (TS_FULL / "src" / "core" / "ports" / "index.ts").is_file()
    assert (TS_FULL / "tests" / "swap" / "README.md").is_file()
    exports = re.compile(r"^export (?:interface|function) (\w+)", re.M)
    for settings in (
        TS_FULL / "src" / "adapters" / "settings" / "index.ts",
        TS_SMALL / "src" / "settings.ts",
    ):
        text = settings.read_text(encoding="utf-8")
        assert exports.findall(text) == ["Settings", "loadSettings"], settings
        assert "export function loadSettings(\n  env: Record<string, string | undefined>" in text
        # Vite swaps in the values only where the code says import.meta.env itself, so the
        # default must read it in one expression, never through a copy of import.meta.
        assert SETTINGS_READ.search(text), settings
        assert "meta.env" not in text.replace("import.meta.env", ""), settings
    for folder in (TS_FULL, TS_SMALL):
        assert (folder / "tests" / "settings.test.ts").is_file(), folder
    readme = (TS_FULL / "src" / "adapters" / "README.md").read_text(encoding="utf-8")
    for needed in ("fake.ts", "tests/swap/", "--mode contract-live", "describe.runIf", "interface"):
        assert needed in readme, needed
    # No runnable example adapter ships: the adapters folder holds only the settings adapter.
    adapters = sorted(p.name for p in (TS_FULL / "src" / "adapters").iterdir())
    assert adapters == ["README.md", "settings"]


@pytest.fixture(scope="module")
def web_node_modules(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A full web project's node_modules, installed once by the profile's own setup line."""
    assert shutil.which("npm"), NODE_HINT
    opts = ts_options(tmp_path_factory.mktemp("web-packages"), "full", [])
    init.init_project(opts)
    (line,) = real_profiles()["typescript-web"].setup
    done = subprocess.run(  # noqa: S603 (the setup line comes from the profile)
        ["bash", "-c", line],  # noqa: S607
        cwd=opts.target,
        env=project_environment(),
        capture_output=True,
        text=True,
        check=False,
        timeout=600,
    )
    assert done.returncode == 0, f"the setup line failed; it needs the npm registry:\n{done.stderr}"
    return opts.target / "web" / "node_modules"


def new_web_project(
    tmp_path: Path, node_modules: Path | None, size: str = "full", products: list[str] | None = None
) -> Path:
    """A new web project in a git repo (semgrep reads paths from its root), with
    `node_modules` hard-linked in, so no test changes another's packages."""
    opts = ts_options(tmp_path, size, products or [])
    init.init_project(opts)
    subprocess.run(["git", "init", "-q"], cwd=opts.target, check=True)  # noqa: S607
    if node_modules is not None:
        shutil.copytree(
            node_modules, opts.target / "web" / "node_modules", copy_function=os.link, symlinks=True
        )
    return opts.target


def write_web_files(project: Path, files: dict[str, str]) -> None:
    """Write `files` (paths relative to web/) into the project."""
    for relative, text in files.items():
        path = project / "web" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def run_web_check(project: Path, qid: str) -> subprocess.CompletedProcess[str]:
    """Run `qid`'s command from checks.tsv in its folder, as scripts/check does."""
    workdir, command = check_line(project, qid, WEB_TOOL_WORDS[qid])
    return subprocess.run(  # noqa: S603 (the command comes from the profile)
        ["bash", "-c", command],  # noqa: S607
        cwd=project / workdir,
        env=project_environment(),
        capture_output=True,
        text=True,
        check=False,
        timeout=900,
    )


def web_passes(project: Path, qid: str) -> None:
    done = run_web_check(project, qid)
    assert done.returncode == 0, f"{qid}:\n{done.stdout}\n{done.stderr}"


def web_fails(project: Path, qid: str, *needed: str) -> str:
    done = run_web_check(project, qid)
    output = done.stdout + done.stderr
    assert done.returncode != 0, f"{qid} passed:\n{output}"
    for text in needed:
        assert text in output, f"{qid}: {text!r} not in\n{output}"
    return output


@pytest.mark.slow
@pytest.mark.parametrize("products", [[], ["web-app"]])
def test_init_full_web_passes_new_checks_untouched(
    tmp_path: Path, web_node_modules: Path, products: list[str]
) -> None:
    project = new_web_project(tmp_path, web_node_modules, products=products)
    for qid in ("CQ-6", *SHAPE_QUESTIONS):
        web_passes(project, qid)
    if not products:
        # The new files keep the other checks clean too, the coverage floor among them.
        for qid in ("CQ-1", "CQ-2", "CQ-3", "CQ-4", "RE-2"):
            web_passes(project, qid)


@pytest.mark.slow
def test_web_feature_may_import_approved_ui_package(tmp_path: Path, web_node_modules: Path) -> None:
    project = new_web_project(tmp_path, web_node_modules)
    write_web_files(
        project,
        {
            "src/features/home/index.ts": uses("picomatch"),
            "src/adapters/maps/index.ts": uses("vitest"),
            "src/api/index.ts": TYPE_ONLY,
        },
    )
    web_fails(
        project,
        "CQ-9",
        "CQ-9 only src/adapters and src/api import",
        "src/features/home/index.ts → picomatch",
    )
    config = project / "web" / "depcruise-outside-packages.json"
    text = config.read_text(encoding="utf-8")
    assert text.count(NO_APPROVED) == 2
    # The second rule's list is the approved UI packages.
    first = text.index(NO_APPROVED) + len(NO_APPROVED)
    config.write_text(
        text[:first] + text[first:].replace(NO_APPROVED, "^node_modules/(picomatch)/"),
        encoding="utf-8",
    )
    web_passes(project, "CQ-9")
    # The core is not let off by the UI list.
    write_web_files(
        project,
        {"src/core/match.ts": uses("picomatch")},
    )
    web_fails(
        project, "CQ-9", "CQ-9 the core imports no npm package", "src/core/match.ts → picomatch"
    )


@pytest.mark.slow
def test_web_core_imports_no_outside_package(tmp_path: Path, web_node_modules: Path) -> None:
    project = new_web_project(tmp_path, web_node_modules)
    write_web_files(
        project,
        {
            "src/core/shapes.ts": "export interface Place {\n  readonly lat: number;\n}\n",
            "src/core/types.ts": TYPE_ONLY,
            "src/core/again.ts": 'export { describe } from "vitest";\n',
            "src/core/files.ts": uses("node:fs"),
            "src/main.ts": uses("vite"),
        },
    )
    output = web_fails(
        project,
        "CQ-9",
        "src/core/types.ts → picomatch",
        "src/core/again.ts → vitest",
        "src/core/files.ts → fs",
        "src/main.ts → vite",
    )
    assert "shapes.ts" not in output
    # Each check reports under its own question: CQ-6 and CQ-8 see nothing wrong here.
    web_passes(project, "CQ-6")
    web_passes(project, "CQ-8")


@pytest.mark.slow
def test_web_front_door(tmp_path: Path, web_node_modules: Path) -> None:
    project = new_web_project(tmp_path, web_node_modules)
    write_web_files(
        project,
        {
            "src/core/scoring/index.ts": 'export { x } from "./rules";\n',
            "src/core/scoring/rules.ts": "export const x = 1;\n",
            "src/core/scoring/a.ts": 'import { y } from "./b";\nexport const a = y;\n',
            "src/core/scoring/b.ts": "export const y = 2;\n",
            "src/core/pipeline/index.ts": uses("../scoring"),
            "src/features/scoring/index.ts": uses("../../core/scoring"),
        },
    )
    web_passes(project, "CQ-8")
    write_web_files(
        project,
        {
            # The same feature name in another layer is another module.
            "src/features/scoring/index.ts": uses("../../core/scoring/rules"),
            "src/core/pipeline/index.ts": 'import type { y } from "../scoring/b";\n',
            "src/main.ts": uses("./core/scoring/a"),
        },
    )
    web_fails(
        project,
        "CQ-8",
        "src/features/scoring/index.ts → src/core/scoring/rules.ts",
        "src/core/pipeline/index.ts → src/core/scoring/b.ts",
        "src/main.ts → src/core/scoring/a.ts",
        "CQ-8 import",
    )
    web_passes(project, "CQ-6")


@pytest.mark.slow
def test_web_settings_rule_ignores_comments(tmp_path: Path) -> None:
    project = new_web_project(tmp_path, None)
    write_web_files(
        project,
        {
            "src/core/notes.ts": (
                "// Never read process.env or import.meta.env here; use loadSettings.\n"
                'export const hint = "import.meta.env is read in adapters/settings";\n'
            ),
            "tests/env.test.ts": "export const live = import.meta.env;\n",
        },
    )
    web_passes(project, "SE-7")
    write_web_files(
        project, {"src/features/keys.ts": "export const key = import.meta.env.VITE_KEY;\n"}
    )
    web_fails(project, "SE-7", "keys.ts", "SE-7: ")
    write_web_files(project, {"src/features/keys.ts": 'export const key = process.env["KEY"];\n'})
    web_fails(project, "SE-7", "keys.ts", "SE-7: ")
    nested = "src/features/home/adapters/settings/read.ts"
    write_web_files(
        project,
        {
            "src/features/keys.ts": "export const key = 1;\n",
            nested: "export const key = import.meta.env.VITE_KEY;\n",
        },
    )
    web_fails(project, "SE-7", nested, "SE-7: ")


@pytest.mark.slow
def test_small_web_answers_only_se7(tmp_path: Path) -> None:
    project = new_web_project(tmp_path, None, "small")
    checks = (project / ".playbook" / "checks.tsv").read_text(encoding="utf-8")
    asked = {line.split("\t")[0] for line in checks.splitlines() if not line.startswith("#")}
    assert "SE-7" in asked
    assert not asked & {"CQ-8", "CQ-9", "RE-6"}
    web_passes(project, "SE-7")
    write_web_files(project, {"src/rules.ts": "export const key = process.env.KEY;\n"})
    web_fails(project, "SE-7", "rules.ts", "SE-7: ")
    nested = "src/helpers/settings.ts"
    write_web_files(
        project,
        {
            "src/rules.ts": "export const key = 1;\n",
            nested: "export const key = process.env.KEY;\n",
        },
    )
    web_fails(project, "SE-7", nested, "SE-7: ")


@pytest.mark.slow
def test_web_outside_packages_fail_by_default(tmp_path: Path, web_node_modules: Path) -> None:
    project = new_web_project(tmp_path, web_node_modules)
    write_web_files(
        project,
        {
            # web-app's declaration file loads Vite's types; it holds no code that runs.
            "src/vite-env.d.ts": '/// <reference types="vite/client" />\n',
            # A file of the project that cannot be found (an asset Vite serves) is no package.
            "src/features/logo/index.ts": uses("./logo.svg?url"),
            # An adapter may import a package that is not installed yet.
            "src/adapters/maps/live.ts": uses("not-installed-pkg"),
        },
    )
    web_passes(project, "CQ-9")
    # A loose file or a new folder nobody named is checked too, and so is a package that is
    # not installed.
    write_web_files(
        project,
        {
            "src/App.ts": uses("picomatch"),
            "src/lib/route.ts": uses("vitest"),
            "src/lib/missing.ts": uses("not-installed-pkg"),
        },
    )
    web_fails(
        project,
        "CQ-9",
        "src/App.ts → picomatch",
        "src/lib/route.ts → vitest",
        "src/lib/missing.ts → not-installed-pkg",
        "CQ-9 ",
    )
