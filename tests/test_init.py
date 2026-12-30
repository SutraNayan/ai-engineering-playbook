"""Tests for `playbook init` and the project templates."""

import json
import re
import shutil
import subprocess
import sys
import tomllib
from dataclasses import replace
from pathlib import Path

import pytest

from playbook_tools import cli, doccheck, fixed_places, generated, init, render

ROOT = generated.find_root()
FIXTURES = Path(__file__).parent / "fixtures" / "profiles"
TEMPLATES = ROOT / "templates" / "project"
PLACES = fixed_places.load_fixed_places(ROOT / "playbook" / "fixed-places.toml")
ALL_FLAGS = {"screens", "ai-agent", "runs-live"}
PUBLISHER = 'publisher = "Example Org; example.org/tool; checked 2026-12-07"'
GAPS = {
    "PE-1": "no speed budget tool is checked for this language yet",
    "SE-2": "no security pattern scanner is checked for this language yet",
}
# The profile questions release 1.2.0 added; fixture profiles answer them with a gap.
SHAPE_IDS = ("CQ-8", "CQ-9", "RE-6", "SE-7")
LANGUAGE_IDS = (
    *("CQ-1", "CQ-2", "CQ-3", "CQ-4", "CQ-6", "RE-2", "RE-3", "SE-2", "SE-3", "PE-1"),
    *SHAPE_IDS,
)


def confirm_lanes(project: Path, date: str = "2026-12-14") -> None:
    """Confirm the careful list in a new project's map, as the owner does at project start."""
    path = project / ".playbook" / "map.toml"
    text = path.read_text(encoding="utf-8")
    assert 'confirmed_by_owner = ""' in text
    path.write_text(text.replace('confirmed_by_owner = ""', f'confirmed_by_owner = "{date}"'))


def write_profile(folder: Path, name: str, kind: str, body: str) -> None:
    folder.mkdir(parents=True)
    head = f'name = "{name}"\nkind = "{kind}"\nsummary = "README.md"\n'
    (folder / "profile.toml").write_text(head + body, encoding="utf-8")
    (folder / "README.md").write_text(f"# {name}\n\nFixture profile.\n", encoding="utf-8")


def gap_profile_body() -> str:
    parts: list[str] = []
    for qid in LANGUAGE_IDS:
        if qid in GAPS:
            parts.append(f'[answers.{qid}]\ngap = "{GAPS[qid]}"\n')
        else:
            parts.append(f'[answers.{qid}]\ntool = "gap-{qid}"\ncommand = "true"\n{PUBLISHER}\n')
    return "\n".join(parts)


def make_root(tmp_path: Path, base: bool = True) -> Path:
    """A playbook root: the real templates, catalogue and VERSION, plus fixture profiles."""
    root = tmp_path / "playbook-root"
    root.mkdir(parents=True)
    for name in ("templates", "playbook", "VERSION"):
        (root / name).symlink_to(ROOT / name)
    shutil.copytree(FIXTURES, root / "profiles")
    if base:
        body = f"[tools.gitleaks]\n{PUBLISHER}\n"
        write_profile(root / "profiles" / "base" / "common", "common", "base", body)
    write_profile(
        root / "profiles" / "language" / "fake-gap", "fake-gap", "language", gap_profile_body()
    )
    return root


def options(
    tmp_path: Path,
    size: str = "full",
    flags: set[str] | None = None,
    languages: tuple[str, ...] = ("fake-lang",),
    products: tuple[str, ...] = (),
    root: Path | None = None,
) -> init.InitOptions:
    return init.InitOptions(
        target=tmp_path / "project",
        name="Orders App",
        owner="Sam",
        size=size,  # type: ignore[arg-type]
        languages=list(languages),
        products=list(products),
        flags=set() if flags is None else flags,
        playbook_root=root or make_root(tmp_path),
    )


def snapshot(folder: Path) -> dict[str, tuple[bytes, int] | None]:
    result: dict[str, tuple[bytes, int] | None] = {}
    for path in sorted(folder.rglob("*")):
        key = str(path.relative_to(folder))
        result[key] = (path.read_bytes(), path.stat().st_mode) if path.is_file() else None
    return result


def written(project: Path) -> set[str]:
    return {str(p.relative_to(project)) for p in project.rglob("*") if p.is_file()}


def applies(place: fixed_places.FixedPlace, size: str, flags: set[str]) -> bool:
    size_ok = place.min_size == "small" or size == "full"
    return size_ok and (place.applies_when == "always" or place.applies_when in flags)


# --- The tests the brief names ---


def test_refuses_folder_with_files_and_changes_nothing(tmp_path: Path) -> None:
    opts = options(tmp_path)
    target = opts.target
    (target / ".git").mkdir(parents=True)
    (target / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (target / "README.md").write_text("# Mine\n", encoding="utf-8")
    (target / "notes").mkdir()
    (target / "notes" / "todo.txt").write_text("keep me\n", encoding="utf-8")
    before = snapshot(target)
    with pytest.raises(init.TargetNotEmpty, match="audit"):
        init.init_project(opts)
    assert snapshot(target) == before


def test_git_only_folder_is_accepted(tmp_path: Path) -> None:
    opts = options(tmp_path)
    (opts.target / ".git").mkdir(parents=True)
    (opts.target / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    files = init.init_project(opts)
    assert opts.target / "AGENTS.md" in files
    assert (opts.target / ".git" / "HEAD").read_text(encoding="utf-8") == "ref: refs/heads/main\n"


def test_mac_and_claude_code_leftovers_count_as_empty(tmp_path: Path) -> None:
    """Finder's .DS_Store and Claude Code's local settings appear when the owner opens the
    empty folder first; both are in the project's .gitignore and are left as they were."""
    opts = options(tmp_path)
    (opts.target / ".claude").mkdir(parents=True)
    local = opts.target / ".claude" / "settings.local.json"
    local.write_text('{"permissions": {"allow": []}}\n', encoding="utf-8")
    (opts.target / ".DS_Store").write_bytes(b"\x00\x00\x00\x01Bud1")
    files = init.init_project(opts)
    assert opts.target / ".claude" / "settings.json" in files
    assert local.read_text(encoding="utf-8") == '{"permissions": {"allow": []}}\n'
    assert (opts.target / ".DS_Store").read_bytes() == b"\x00\x00\x00\x01Bud1"
    ignored = (opts.target / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".DS_Store" in ignored and ".claude/settings.local.json" in ignored


@pytest.mark.parametrize(
    ("folders", "files", "named"),
    [
        ((".claude",), (".claude/settings.json",), ".claude/settings.json"),
        ((".claude", ".claude/skills"), (), ".claude/skills"),
        ((".DS_Store",), (), ".DS_Store"),
        (("sub",), ("sub/.DS_Store",), "sub"),
        ((), (".claude",), ".claude"),
    ],
)
def test_nothing_else_counts_as_empty(
    tmp_path: Path, folders: tuple[str, ...], files: tuple[str, ...], named: str
) -> None:
    opts = options(tmp_path)
    opts.target.mkdir()
    for folder in folders:
        (opts.target / folder).mkdir()
    for file in files:
        (opts.target / file).write_text("x\n", encoding="utf-8")
    before = snapshot(opts.target)
    with pytest.raises(init.TargetNotEmpty, match=re.escape(named)):
        init.init_project(opts)
    assert snapshot(opts.target) == before


def test_a_language_or_product_given_twice_is_refused(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    twice = options(tmp_path, languages=("fake-lang", "fake-lang"), root=root)
    with pytest.raises(ValueError, match="--language fake-lang is given more than once"):
        init.init_project(twice)
    assert not twice.target.exists()


def test_quality_md_opens_with_a_statement_the_owner_can_say(tmp_path: Path) -> None:
    opts = options(tmp_path, languages=("fake-gap", "fake-lang"))
    init.init_project(opts)
    text = (opts.target / "docs" / "QUALITY.md").read_text(encoding="utf-8")
    statement = text.split("In short:\n\n", 1)[1].split("\n\n", 1)[0].splitlines()
    assert statement[0].endswith("on every pull request (EN-1, EN-2).")
    assert statement[1].startswith("- It checks ") and statement[1].endswith("SE-1).")
    assert any("(EN-3, EN-4)" in line and 'Sam says "merge"' in line for line in statement)
    assert any('marked "gap"' in line for line in statement)
    assert statement[-1].endswith("(EX-1).")
    small = options(tmp_path / "small", size="small")
    init.init_project(small)
    short = (small.target / "docs" / "QUALITY.md").read_text(encoding="utf-8")
    assert "(EN-3, EN-4)" not in short  # those rows are for full projects only
    assert "(RE-3)" not in short


def test_quality_md_says_what_enforces_en_3_and_en_6(tmp_path: Path) -> None:
    opts = options(tmp_path)
    init.init_project(opts)
    text = (opts.target / "docs" / "QUALITY.md").read_text(encoding="utf-8")
    rows = {line.split(" | ")[0].strip("| "): line for line in text.splitlines() if "| " in line}
    assert "pre-push hook" in rows["EN-3"] and "built into the kit" not in rows["EN-3"]
    assert "where GitHub allows it" in rows["EN-6"] and "Notes from setup" in rows["EN-6"]
    assert "update requests for packages are off" in rows["SE-3"]
    assert text.index("## Notes from setup") < text.index("<!-- notes -->\n<!-- /notes -->")
    assert text.index("<!-- /notes -->") < text.index("<!-- results -->")


def test_full_project_has_every_fixed_place_for_its_flags(tmp_path: Path) -> None:
    opts = options(tmp_path, flags=set(ALL_FLAGS), products=("web-app",))
    init.init_project(opts)
    for place in PLACES:
        assert (opts.target / place.path).is_file(), place.path


def test_init_full_writes_the_shape_sections(tmp_path: Path) -> None:
    opts = options(tmp_path, root=make_root(tmp_path))
    init.init_project(opts)
    text = (opts.target / "docs" / "03-architecture.md").read_text(encoding="utf-8")
    assert "## Overall shape" in text.splitlines()


def test_small_project_has_only_small_places(tmp_path: Path) -> None:
    opts = options(tmp_path, size="small", flags=set(ALL_FLAGS))
    init.init_project(opts)
    files = written(opts.target)
    manifest = fixed_places.load_fixed_places(TEMPLATES / "manifest.toml")
    small = {p.path for p in (*PLACES, *manifest) if p.min_size == "small"}
    full_only = {p.path for p in PLACES if p.min_size == "full"}
    assert small <= files
    assert not full_only & files
    assert not any(f.startswith("docs/") and f not in small for f in files)


def test_no_screens_means_no_step_4_or_design_folder(tmp_path: Path) -> None:
    opts = options(tmp_path, flags={"runs-live"})
    init.init_project(opts)
    assert not (opts.target / "docs" / "04-ux-and-ui-design.md").exists()
    assert not (opts.target / "docs" / "design").exists()
    assert (opts.target / "docs" / "operations.md").is_file()
    allowed = json.loads((opts.target / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert "Skill(frontend-design)" not in allowed["permissions"]["allow"]


def test_claude_md_is_exactly_the_pointer(tmp_path: Path) -> None:
    opts = options(tmp_path)
    init.init_project(opts)
    assert (opts.target / "CLAUDE.md").read_text(encoding="utf-8") == "@AGENTS.md\n"


def test_gemini_settings_name_agents_md(tmp_path: Path) -> None:
    opts = options(tmp_path, size="small")
    init.init_project(opts)
    settings = json.loads((opts.target / ".gemini" / "settings.json").read_text(encoding="utf-8"))
    assert settings == {"context": {"fileName": ["AGENTS.md"]}}


def tools_block() -> str:
    """The "Before any task" block, copied from the playbook's own AGENTS.md."""
    lines = (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()
    block = [line for line in lines if line.startswith(">")]
    assert block[0] == "> **Before any task:**"
    return "\n".join(block) + "\n"


def test_agents_md_starts_with_tools_block(tmp_path: Path) -> None:
    opts = options(tmp_path)
    init.init_project(opts)
    text = (opts.target / "AGENTS.md").read_text(encoding="utf-8")
    title, rest = text.split("\n\n", 1)
    assert title.startswith("# Orders App")
    assert rest.startswith(tools_block())
    for needed in (
        "Sam",
        "never push to `main`",
        '"merge"',
        "Built-with: claude|codex|gemini|antigravity|human",
        ".playbook/map.toml",
        "docs/03-architecture.md",
        "scripts/check",
        "scripts/setup",
        "scripts/merge",
    ):
        assert needed in text, needed


def test_quality_md_lists_each_gap_with_reason(tmp_path: Path) -> None:
    opts = options(tmp_path, languages=("fake-gap", "fake-lang"))
    init.init_project(opts)
    text = (opts.target / "docs" / "QUALITY.md").read_text(encoding="utf-8")
    rows = {line.split(" | ")[0].strip("| "): line for line in text.splitlines() if "| " in line}
    for qid, reason in GAPS.items():
        assert f"gap: {reason}" in rows[qid], qid
        assert "fake-lang" in rows[qid]
    assert "at least 80 % lines" in rows["RE-2"]
    assert "built into the kit" in rows["SE-1"]
    assert "docs/security/threat-model.md" in rows["SE-5"]
    assert "checked in review" in rows["RE-1"]
    assert "AC-1" not in rows  # screens is off
    assert "<!-- results -->\n<!-- /results -->\n" in text
    assert text.index("How each question is checked") < text.index("<!-- results -->")


def test_playbook_version_written(tmp_path: Path) -> None:
    opts = options(tmp_path, size="small")
    init.init_project(opts)
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert (opts.target / ".playbook-version").read_text(encoding="utf-8") == version + "\n"


def test_missing_template_value_fails_loudly(tmp_path: Path) -> None:
    src = tmp_path / "src"
    src.mkdir()
    (src / "a.md.tmpl").write_text("# $name\n", encoding="utf-8")
    (src / "b.md.tmpl").write_text("# $nobody_set_this\n", encoding="utf-8")
    dest = tmp_path / "dest"
    with pytest.raises(KeyError, match="nobody_set_this"):
        render.render_tree(src, dest, {"name": "x"}, lambda _p: True)
    assert not dest.exists() or not any(dest.iterdir())


# --- More checks on the same rules ---


def test_render_tree_copies_plain_files_and_drops_tmpl(tmp_path: Path) -> None:
    src = tmp_path / "src"
    (src / "sub").mkdir(parents=True)
    plain = b'#!/usr/bin/env bash\necho "${HOME}" $name\n'
    (src / "sub" / "run").write_bytes(plain)
    (src / "sub" / "run").chmod(0o755)
    (src / "a.txt.tmpl").write_text("hi $name, $$5\n", encoding="utf-8")
    (src / "skip.txt").write_text("no\n", encoding="utf-8")
    dest = tmp_path / "dest"
    out = render.render_tree(src, dest, {"name": "Ann"}, lambda p: p != Path("skip.txt"))
    assert out == [dest / "a.txt", dest / "sub" / "run"]
    assert (dest / "a.txt").read_text(encoding="utf-8") == "hi Ann, $5\n"
    assert (dest / "sub" / "run").read_bytes() == plain
    assert (dest / "sub" / "run").stat().st_mode & 0o111
    assert not (dest / "skip.txt").exists()


def test_every_template_file_has_exactly_one_rule() -> None:
    manifest = fixed_places.load_fixed_places(TEMPLATES / "manifest.toml")
    place_paths = {p.path for p in PLACES}
    manifest_paths = [p.path for p in manifest]
    assert len(manifest_paths) == len(set(manifest_paths))
    assert not place_paths & set(manifest_paths)
    for path in TEMPLATES.rglob("*"):
        if path.is_dir() or path.name == "manifest.toml":
            continue
        out = render.output_path(path.relative_to(TEMPLATES)).as_posix()
        assert (out in place_paths) != (out in manifest_paths), out
    templates = {
        render.output_path(p.relative_to(TEMPLATES)).as_posix()
        for p in TEMPLATES.rglob("*")
        if p.is_file()
    }
    assert set(manifest_paths) <= templates
    assert place_paths <= templates


def test_missing_base_common_is_named(tmp_path: Path) -> None:
    root = make_root(tmp_path, base=False)
    opts = options(tmp_path, root=root)
    with pytest.raises(ValueError, match="base/common"):
        init.init_project(opts)
    assert not opts.target.exists()


def test_invalid_profile_lists_problems(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    write_profile(root / "profiles" / "language" / "broken", "broken", "language", "")
    opts = options(tmp_path, languages=("broken",), root=root)
    with pytest.raises(ValueError, match="broken CQ-1: needs an answer or a gap"):
        init.init_project(opts)
    assert not opts.target.exists()


def test_unknown_profile_or_flag_fails(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    with pytest.raises(ValueError, match="no-such-lang"):
        init.init_project(options(tmp_path, languages=("no-such-lang",), root=root))
    with pytest.raises(ValueError, match="language"):
        init.init_project(options(tmp_path, products=("fake-lang",), root=root))
    with pytest.raises(ValueError, match="flag"):
        init.init_project(options(tmp_path, flags={"sparkles"}, root=root))


def test_target_that_is_a_file_is_refused(tmp_path: Path) -> None:
    opts = options(tmp_path)
    opts.target.write_text("x\n", encoding="utf-8")
    with pytest.raises(init.TargetNotEmpty):
        init.init_project(opts)
    assert opts.target.read_text(encoding="utf-8") == "x\n"


def test_claude_settings_allow_only_skills_in_the_skills_map(tmp_path: Path) -> None:
    opts = options(tmp_path, flags=set(ALL_FLAGS), products=("web-app",))
    init.init_project(opts)
    settings = json.loads((opts.target / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert settings["$schema"] == "https://json.schemastore.org/claude-code-settings.json"
    allowed: list[str] = settings["permissions"]["allow"]
    assert "Skill(frontend-design)" in allowed
    assert "Skill(superpowers:test-driven-development)" in allowed
    skills_map = (ROOT / "playbook" / "05-skills-map.md").read_text(encoding="utf-8")
    for rule in allowed:
        name = re.fullmatch(r"Skill\(([a-z:-]+)\)", rule)
        assert name, rule
        assert re.search(rf"`/?{re.escape(name.group(1))}`", skills_map), rule


def test_map_lists_each_top_level_folder_written(tmp_path: Path) -> None:
    for size in ("small", "full"):
        opts = options(tmp_path / size, size=size)
        init.init_project(opts)
        data = tomllib.loads((opts.target / ".playbook" / "map.toml").read_text(encoding="utf-8"))
        assert data["code_roots"] == []
        assert data["ignore"][:4] == [".git", ".venv", "node_modules", ".check-report"]
        assert {".pytest_cache", ".ruff_cache", "__pycache__"} <= set(data["ignore"])
        folders = {f["path"] for f in data["folder"]}
        tops = {p.name for p in opts.target.iterdir() if p.is_dir()}
        assert folders == tops
        assert all(f["holds"].strip() for f in data["folder"])


@pytest.mark.parametrize(
    ("size", "flags"), [("small", set[str]()), ("full", set[str]()), ("full", ALL_FLAGS)]
)
def test_rendered_project_passes_doccheck(tmp_path: Path, size: str, flags: set[str]) -> None:
    opts = options(tmp_path, size=size, flags=set(flags))
    init.init_project(opts)
    assert doccheck.check_docs(opts.target) == []
    agents = (opts.target / ".agents" / "rules" / "agents-md.md").read_text(encoding="utf-8")
    assert agents.startswith("---\ntrigger: always_on\n---\n")
    assert "AGENTS.md" in agents


def test_cli_init_prints_files_and_next_steps(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = make_root(tmp_path)
    target = tmp_path / "new"
    args = ["init", str(target), "--name", "Tool", "--owner", "Sam", "--size", "small"]
    args += ["--language", "fake-lang", "--playbook-root", str(root)]
    assert cli.main(args) == 0
    out = capsys.readouterr().out
    assert "AGENTS.md" in out
    assert "Next steps" in out
    assert "scripts/check" in out


@pytest.mark.parametrize("size", ["small", "full"])
def test_next_steps_are_short_and_in_the_order_that_works(tmp_path: Path, size: str) -> None:
    opts = options(tmp_path, size=size)
    init.init_project(opts)
    text = init.next_steps(opts.target)
    steps = [line for line in text.splitlines() if re.match(r"\d+\. ", line)]
    assert len(steps) == 8
    assert all(len(line) <= 220 for line in steps), max(steps, key=len)
    # All of it is printed, so nothing but one line of introduction stands around the steps.
    assert len([line for line in text.splitlines() if line.strip()]) == 9
    assert "docs/setup/README.md" in text
    # The quotes are needed. A real date here could be copied, and the check would believe it.
    assert 'confirmed_by_owner = "YYYY-MM-DD"' in text
    # The first check fails until the careful list is confirmed, so that comes before it.
    order = ["scripts/doctor", "scripts/setup", "confirmed_by_owner", "scripts/check", "Built-with"]
    order.append("git push")
    places = [text.index(word) for word in order]
    assert places == sorted(places)


def test_cli_init_refuses_full_folder(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = make_root(tmp_path)
    target = tmp_path / "old"
    target.mkdir()
    (target / "main.py").write_text("print(1)\n", encoding="utf-8")
    args = ["init", str(target), "--name", "Old", "--owner", "Sam", "--size", "full"]
    args += ["--language", "fake-lang", "--screens", "--playbook-root", str(root)]
    assert cli.main(args) == 1
    assert "audit" in capsys.readouterr().err
    assert sorted(p.name for p in target.iterdir()) == ["main.py"]


def test_cli_init_reports_bad_profile(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = make_root(tmp_path, base=False)
    args = ["init", str(tmp_path / "x"), "--name", "X", "--owner", "N", "--size", "small"]
    assert cli.main([*args, "--playbook-root", str(root)]) == 1
    assert "base/common" in capsys.readouterr().err


def test_adr_template_is_the_playbooks_own() -> None:
    project = (TEMPLATES / "docs" / "adr" / "template.md").read_bytes()
    assert project == (ROOT / "docs" / "adr" / "template.md").read_bytes()


def test_agents_md_holds_status_and_the_map(tmp_path: Path) -> None:
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    for size, built in (
        ("small", "nothing built yet"),
        ("full", "Slice 0 (Foundations) not built"),
    ):
        opts = options(tmp_path / size, size=size)
        init.init_project(opts)
        text = (opts.target / "AGENTS.md").read_text(encoding="utf-8")
        assert f"Status: just started from playbook {version}; {built}" in text
        data = tomllib.loads((opts.target / ".playbook" / "map.toml").read_text(encoding="utf-8"))
        for folder in data["folder"]:
            assert f"- `{folder['path']}/`: {folder['holds']}" in text, folder["path"]
        assert ".playbook/map.toml" in text
        assert ("docs/03-architecture.md" in text) == (size == "full")


def test_product_turns_on_its_flag(tmp_path: Path) -> None:
    opts = options(tmp_path, products=("web-app",))
    init.init_project(opts)
    assert (opts.target / "docs" / "04-ux-and-ui-design.md").is_file()
    assert (opts.target / "docs" / "design" / "design-system.md").is_file()
    assert (opts.target / "docs" / "design" / "anti-slop-checklist.md").is_file()
    quality = (opts.target / "docs" / "QUALITY.md").read_text(encoding="utf-8")
    assert "| AC-1 | " in quality
    assert "echo-RE-4 (web-app)" in quality
    settings = json.loads((opts.target / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert "Skill(frontend-design)" in settings["permissions"]["allow"]


# --- Profile files, the package name and profile folders (Task 12) ---


@pytest.mark.parametrize(
    ("name", "package"),
    [
        ("Orders App", "orders_app"),
        ("price-bot", "price_bot"),
        ("My  App!!", "my_app"),
        ("2nd Brain", "p_2nd_brain"),
        ("CRM", "crm"),
    ],
)
def test_package_name_comes_from_the_project_name(name: str, package: str) -> None:
    assert init.package_name(name) == package


@pytest.mark.parametrize("name", ["!!!", "class", ""])
def test_package_name_refuses_a_name_with_no_usable_package(name: str) -> None:
    with pytest.raises(ValueError, match="package name"):
        init.package_name(name)


@pytest.mark.parametrize(
    "name", ["Tests", "mutants", "Boundaries", "Email", "json", "Site", "class", "Import"]
)
def test_package_name_refuses_a_name_that_collides(name: str) -> None:
    with pytest.raises(ValueError, match="choose a different --name"):
        init.package_name(name)


def test_package_name_refuses_the_boundary_contracts_module() -> None:
    # server/boundaries.py holds the import-linter contracts; a package of that name would hide it.
    with pytest.raises(ValueError, match="boundaries is already the name of a file or folder"):
        init.package_name("Boundaries")


FILES_PROFILE = f"""code_roots = ["app/__package__"]

[[folder]]
path = "app"
holds = "The app"

[[folder]]
path = "app/__package__"
holds = "The app's code"

[[folder]]
path = "app/__package__/core"
holds = "The rules"

{gap_profile_body()}"""


def files_root(tmp_path: Path, body: str = FILES_PROFILE) -> Path:
    root = make_root(tmp_path)
    folder = root / "profiles" / "language" / "with-files"
    write_profile(folder, "with-files", "language", body)
    files = folder / "files" / "app"
    (files / "__package__" / "core").mkdir(parents=True)
    (files / "__package__" / "core" / "__init__.py").write_bytes(b"")
    (files / "__package__" / "core" / "rules.py").write_bytes(b"VALUE = '$name'\n")
    (files / "settings.toml.tmpl").write_text(
        'package = "$package"\nname = "$name"\ncost = "$$5"\n', encoding="utf-8"
    )
    return root


def test_profile_files_are_copied_with_the_package_name(tmp_path: Path) -> None:
    root = files_root(tmp_path)
    opts = options(tmp_path, languages=("with-files",), root=root)
    init.init_project(opts)
    code = opts.target / "app" / "orders_app" / "core"
    assert (code / "__init__.py").read_bytes() == b""
    assert (code / "rules.py").read_bytes() == b"VALUE = '$name'\n"
    settings = (opts.target / "app" / "settings.toml").read_text(encoding="utf-8")
    assert settings == 'package = "orders_app"\nname = "Orders App"\ncost = "$5"\n'
    assert not (opts.target / "app" / "__package__").exists()


def test_profile_folders_join_the_map_agents_md_and_architecture(tmp_path: Path) -> None:
    root = files_root(tmp_path)
    opts = options(tmp_path, languages=("with-files",), root=root)
    init.init_project(opts)
    confirm_lanes(opts.target)
    data = tomllib.loads((opts.target / ".playbook" / "map.toml").read_text(encoding="utf-8"))
    assert data["code_roots"] == ["app/orders_app"]
    holds = {f["path"]: f["holds"] for f in data["folder"]}
    assert holds["app"] == "The app"
    assert holds["app/orders_app/core"] == "The rules"
    agents = (opts.target / "AGENTS.md").read_text(encoding="utf-8")
    assert "- `app/orders_app/core/`: The rules" in agents
    architecture = (opts.target / "docs" / "03-architecture.md").read_text(encoding="utf-8")
    assert "| `app/orders_app/core/` | The rules |" in architecture
    result = subprocess.run(  # noqa: S603 (fixed arguments)
        [sys.executable, "scripts/playbook_check.py", "structure"],
        cwd=opts.target,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_profile_file_that_clashes_with_a_template_writes_nothing(tmp_path: Path) -> None:
    root = files_root(tmp_path)
    clash = root / "profiles" / "language" / "with-files" / "files" / "README.md"
    clash.write_text("# Clash\n", encoding="utf-8")
    opts = options(tmp_path, languages=("with-files",), root=root)
    with pytest.raises(ValueError, match="README.md"):
        init.init_project(opts)
    assert not opts.target.exists()


def test_profile_file_folder_without_a_map_entry_is_refused(tmp_path: Path) -> None:
    root = files_root(tmp_path, body=gap_profile_body())
    opts = options(tmp_path, languages=("with-files",), root=root)
    with pytest.raises(ValueError, match="no map description for folder app"):
        init.init_project(opts)
    assert not opts.target.exists()


def test_profile_folder_that_would_stay_empty_is_refused(tmp_path: Path) -> None:
    body = FILES_PROFILE.replace('path = "app/__package__/core"', 'path = "app/__package__/web"')
    root = files_root(tmp_path, body=body)
    opts = options(tmp_path, languages=("with-files",), root=root)
    with pytest.raises(ValueError, match="app/orders_app/web would hold no file"):
        init.init_project(opts)
    assert not opts.target.exists()


def test_project_name_without_a_package_name_fails_only_when_a_profile_needs_one(
    tmp_path: Path,
) -> None:
    plain = replace(options(tmp_path / "plain"), name="!!!")
    init.init_project(plain)
    assert (plain.target / "AGENTS.md").is_file()
    root = files_root(tmp_path / "files")
    needs = replace(options(tmp_path / "files", languages=("with-files",), root=root), name="!!!")
    with pytest.raises(ValueError, match="package name"):
        init.init_project(needs)
    assert not needs.target.exists()


SIZED_PROFILE = f"""code_roots = ["app/__package__"]

[[files]]
path = "files/small"
max_size = "small"

[[files]]
path = "files/full"
min_size = "full"

[[folder]]
path = "app"
holds = "The app"

[[folder]]
path = "app/__package__"
holds = "The app's code, one rules module"
max_size = "small"

[[folder]]
path = "app/__package__"
holds = "The app's code, in layers"
min_size = "full"

[[folder]]
path = "app/__package__/core"
holds = "The rules"
min_size = "full"

{gap_profile_body()}"""


def sized_root(tmp_path: Path) -> Path:
    root = make_root(tmp_path)
    folder = root / "profiles" / "language" / "sized"
    write_profile(folder, "sized", "language", SIZED_PROFILE)
    small = folder / "files" / "small" / "app" / "__package__"
    small.mkdir(parents=True)
    (small / "rules.py").write_bytes(b"")
    full = folder / "files" / "full" / "app" / "__package__" / "core"
    full.mkdir(parents=True)
    (full / "__init__.py").write_bytes(b"")
    return root


@pytest.mark.parametrize("size", ["small", "full"])
def test_profile_files_and_folders_follow_the_size(tmp_path: Path, size: str) -> None:
    opts = options(tmp_path, size=size, languages=("sized",), root=sized_root(tmp_path))
    init.init_project(opts)
    confirm_lanes(opts.target)
    code = opts.target / "app" / "orders_app"
    assert (code / "rules.py").is_file() == (size == "small")
    assert (code / "core" / "__init__.py").is_file() == (size == "full")
    data = tomllib.loads((opts.target / ".playbook" / "map.toml").read_text(encoding="utf-8"))
    holds = {f["path"]: f["holds"] for f in data["folder"]}
    expected = (
        "The app's code, one rules module" if size == "small" else "The app's code, in layers"
    )
    assert holds["app/orders_app"] == expected
    assert ("app/orders_app/core" in holds) == (size == "full")
    agents = (opts.target / "AGENTS.md").read_text(encoding="utf-8")
    assert ("core" in agents) == (size == "full")
    result = subprocess.run(  # noqa: S603 (fixed arguments)
        [sys.executable, "scripts/playbook_check.py", "structure"],
        cwd=opts.target,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


CAREFUL_KEYS = {
    "money",
    "private-data",
    "deleting-data",
    "logins",
    "messages",
    "ai-instructions",
    "fair-housing",
    "paid-services",
    "hosting",
}


def test_init_writes_lanes_with_profile_guard_rails(tmp_path: Path) -> None:
    opts = options(tmp_path, size="small", languages=("python-service",), root=ROOT)
    init.init_project(opts)
    data = tomllib.loads((opts.target / ".playbook" / "map.toml").read_text(encoding="utf-8"))
    lanes = data["lanes"]
    assert lanes["confirmed_by_owner"] == ""
    assert lanes["core"] == []
    assert lanes["guard_rails"] == ["server/pyproject.toml", "server/.semgrep/settings.yml"]
    assert set(lanes["careful"]) == CAREFUL_KEYS
    assert all(value == [] for value in lanes["careful"].values())


def test_init_writes_review_notes_and_checklist_for_small_projects(tmp_path: Path) -> None:
    opts = options(tmp_path, size="small")
    init.init_project(opts)
    notes = opts.target / "docs" / "review-notes.md"
    text = notes.read_text(encoding="utf-8")
    assert "## Decided already" in text
    assert "## Don't raise again" in text
    assert "careful change" in text
    checklist = opts.target / "docs" / "reviews" / "checklist.md"
    assert checklist.read_bytes() == (ROOT / "playbook" / "review-checklist.md").read_bytes()


def test_new_project_agents_md_teaches_the_lanes(tmp_path: Path) -> None:
    opts = options(tmp_path)
    init.init_project(opts)
    text = (opts.target / "AGENTS.md").read_text(encoding="utf-8")
    assert text.index("## Rules") < text.index("## Lanes") < text.index("## Map")
    for needed in ("lane:careful", "git revert -m 1 <merge commit>", "scripts/merge a b c"):
        assert needed in text, needed


def agents_md(tmp_path: Path, size: str) -> tuple[Path, str]:
    """A new project of this size, and the text of its AGENTS.md."""
    opts = options(tmp_path / size, size=size)
    init.init_project(opts)
    return opts.target, (opts.target / "AGENTS.md").read_text(encoding="utf-8")


READ_WHAT_WORKS = "1. `docs/what-works.md`: what is approved and must keep working."
READ_MORE = """
2. `docs/adr/README.md`: what was already decided, and why.
3. `docs/07-build-plan.md`: what is being built now."""


@pytest.mark.parametrize("size", ["small", "full"])
def test_agents_md_says_what_to_read_first(tmp_path: Path, size: str) -> None:
    project, text = agents_md(tmp_path, size)
    more = READ_MORE if size == "full" else ""
    section = f"\n\n## Read first\n\n{READ_WHAT_WORKS}{more}\n\n## Protect what works\n"
    assert section in text
    assert text.index("## What this project is") < text.index("## Read first")
    named = set(re.findall(r"docs/[\w./-]+\.md", text))
    assert [path for path in sorted(named) if not (project / path).is_file()] == []


@pytest.mark.parametrize("size", ["small", "full"])
def test_agents_md_protects_what_works(tmp_path: Path, size: str) -> None:
    _, text = agents_md(tmp_path, size)
    problem = (
        "Write it in `docs/backlog.md` and tell the owner." if size == "full" else "Tell the owner."
    )
    assert (
        f"""
## Protect what works

- Change only what the task needs.
- If the task would change how something in `docs/what-works.md` behaves, stop and ask the owner \
first. Say what would change, and why.
- Editing a line of code near an approved feature is fine, if it still behaves the same.
- Noticed another problem? {problem} Don't fix it in this change.
- For a bug: first write a test that fails because of the bug, then fix it, then run the full check.
- Never change or delete a test just to make it pass.
- After the owner has seen a feature work and said so, add its line to `docs/what-works.md` in the \
same pull request.

## Rules
"""
        in text
    )


@pytest.mark.parametrize("size", ["small", "full"])
def test_agents_md_says_when_to_switch_the_checks_on_and_when_to_push(
    tmp_path: Path, size: str
) -> None:
    _, text = agents_md(tmp_path, size)
    rules = text.split("## Rules", 1)[1].split("\n## ", 1)[0]
    for needed in (
        "- Before your first commit in a new copy of the project, run `scripts/doctor`. If it says "
        "the automatic checks are off, run `scripts/setup`.",
        "- In a Claude Code cloud session, open one project at a time, so its checks switch on by "
        "themselves. In any other cloud session, run `scripts/setup` first.",
        "- Push only finished work, and open the pull request when it is ready: the full check has "
        "passed and, for a normal or careful change, a local review is done. Each push to an open "
        "pull request uses GitHub minutes. Work that is committed and passes the full check may "
        "be pushed before its pull request is ready, to keep it safe.",
        "- A push runs the full check first and prints nothing until it ends, which can take "
        "minutes. To see it work, commit, run `scripts/check --base origin/main`, then push: a "
        "commit that passed is not checked again, unless `origin/main` has moved since.",
    ):
        assert needed in rules, needed
