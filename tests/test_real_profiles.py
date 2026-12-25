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
TS_LAYERS = ("core", "api", "features", "styles")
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
    contracts = cast(list[dict[str, Any]], linter["contracts"])
    assert len(contracts) == 1
    contract = contracts[0]
    assert contract["type"] == "forbidden"
    assert contract["source_modules"] == ["orders_app.core"]
    assert contract["forbidden_modules"] == [f"orders_app.{layer}" for layer in OUTER_LAYERS]


def test_python_skeleton_has_four_layers_each_with_a_readme() -> None:
    for layer in ("core", *OUTER_LAYERS):
        assert (SKELETON / layer / "__init__.py").is_file()
        readme = (SKELETON / layer / "README.md").read_text(encoding="utf-8")
        assert readme.startswith("# ") and readme.count("\n") == 1, layer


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
    assert sorted(p.name for p in package.iterdir()) == ["__init__.py", "rules.py"]
    for path in package.glob("*.py"):
        assert imported_modules(path) == [], path


def test_python_service_thresholds_schedule_and_hooks() -> None:
    python = real_profiles()["python-service"]
    assert python.answers["RE-2"].threshold == profiles.Threshold(80, "min", "% lines")
    assert "${RE-2}" in (python.answers["RE-2"].command or "")
    assert python.answers["RE-3"].schedule == "nightly"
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


def test_typescript_full_skeleton_has_four_folders_and_the_core_rule() -> None:
    for layer in TS_LAYERS:
        readme = (TS_FULL / "src" / layer / "README.md").read_text(encoding="utf-8")
        assert readme.startswith(f"# {layer}: ") and readme.count("\n") == 1, layer
    rules = json.loads((TS_FULL / ".dependency-cruiser.json").read_text(encoding="utf-8"))
    (rule,) = rules["forbidden"]
    assert rule["severity"] == "error"
    assert rule["from"] == {"path": "^src/core/"}
    assert rule["to"] == {"path": "^src/(api|features|styles)/"}
    stryker = json.loads((TS_FULL / "stryker.config.json").read_text(encoding="utf-8"))
    assert stryker["mutate"] == ["src/core/**/*.ts"]
    assert "json" in stryker["reporters"]


def test_typescript_small_skeleton_is_one_rules_module() -> None:
    assert sorted(p.name for p in (TS_SMALL / "src").iterdir()) == ["rules.ts"]
    text = (TS_SMALL / "src" / "rules.ts").read_text(encoding="utf-8")
    assert "import" not in text


def test_typescript_web_thresholds_schedule_and_hooks() -> None:
    ts = real_profiles()["typescript-web"]
    assert ts.answers["RE-2"].threshold == profiles.Threshold(80, "min", "% lines")
    assert "${RE-2}" in (ts.answers["RE-2"].command or "")
    assert ts.answers["CQ-4"].threshold == profiles.Threshold(10, "max", "complexity per function")
    assert "${CQ-4}" in (ts.answers["CQ-4"].command or "")
    assert ts.answers["RE-3"].schedule == "nightly"
    assert ts.answers["RE-3"].threshold == profiles.Threshold(60, "min", "% mutants killed")
    assert "${RE-3}" in (ts.answers["RE-3"].command or "")
    assert ts.answers["PE-1"].gap == "budgets are set per product type"
    assert "p/typescript" in (ts.answers["SE-2"].command or "")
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
    assert "RE-2: the test results record 1 test, but pytest found 4 before the run" in (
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
