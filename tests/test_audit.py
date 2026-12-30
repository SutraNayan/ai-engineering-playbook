"""Tests for `playbook audit`."""

import hashlib
import subprocess
from pathlib import Path

import pytest

from playbook_tools import audit, cli, doccheck, generated, init
from test_init import confirm_lanes, make_root, options

ROOT = generated.find_root()


def fresh(tmp_path: Path, size: str = "full", flags: set[str] | None = None) -> tuple[Path, Path]:
    """A project made by `init`, and the playbook root it came from."""
    opts = options(tmp_path, size=size, flags=flags)

    init.init_project(opts)
    confirm_lanes(opts.target)
    return opts.target, opts.playbook_root


def tree_hash(folder: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        digest.update(str(path.relative_to(folder)).encode())
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()


def areas(result: audit.AuditResult) -> list[str]:
    return [gap.area for gap in result.gaps]


def test_fresh_project_has_no_gaps(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    result = audit.audit_repo(project, root)
    assert result.gaps == []
    assert result.version == result.latest


def test_fresh_small_project_has_no_gaps(tmp_path: Path) -> None:
    project, root = fresh(tmp_path, size="small")
    assert audit.audit_repo(project, root).gaps == []


def test_repo_without_version_reported_never_adopted(tmp_path: Path) -> None:
    repo = tmp_path / "old"
    repo.mkdir()
    (repo / "README.md").write_text("# Old\n", encoding="utf-8")
    result = audit.audit_repo(repo, make_root(tmp_path))
    assert result.version is None
    assert "never adopted" in audit.render_audit(result)
    assert audit.VERSION_FILE in areas(result)
    assert "scripts/check" in areas(result)
    assert "AGENTS.md" in areas(result)


def test_deleted_quality_md_is_a_gap_with_fix(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    (project / "docs" / "QUALITY.md").unlink()
    (gap,) = audit.audit_repo(project, root).gaps
    assert gap.area == "docs/QUALITY.md"
    assert "playbook init" in gap.fix
    assert "docs/QUALITY.md" in gap.fix


def test_project_without_what_works_gets_one_re7_gap(tmp_path: Path) -> None:
    project, root = fresh(tmp_path, size="small")
    (project / "docs" / "what-works.md").unlink()
    (gap,) = audit.audit_repo(project, root).gaps
    assert gap.area == "docs/what-works.md"
    assert "RE-7" in gap.expected
    assert gap.found == "docs/what-works.md is missing"
    assert gap.fix == "add it (copy the one playbook init writes)"


def test_a_listed_test_that_is_missing_is_an_re7_gap(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    listed = project / "docs" / "what-works.md"
    text = listed.read_text(encoding="utf-8")
    listed.write_text(f"{text}| Map | Pins | none yet | 2027-01-20 |\n", encoding="utf-8")
    assert audit.audit_repo(project, root).gaps == []
    listed.write_text(f"{text}| Map | Pins | `tests/test_map.py` | 2027-01-20 |\n")
    (gap,) = audit.audit_repo(project, root).gaps
    assert "RE-7" in gap.expected
    assert gap.found == "Map names tests/test_map.py, which does not exist"


def test_old_version_reports_behind(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    (project / ".playbook-version").write_text("0.9.0\n", encoding="utf-8")
    result = audit.audit_repo(project, root)
    (gap,) = result.gaps
    assert result.version == "0.9.0"
    assert "behind" in gap.found
    assert "CHANGELOG.md" in gap.fix


def drop_shape_section(project: Path) -> None:
    """Write the architecture doc as a project from before 1.2.0 had it: no shape section."""
    doc = project / "docs" / "03-architecture.md"
    text = doc.read_text(encoding="utf-8").replace("## Overall shape\n", "## The shape\n")
    doc.write_text(text, encoding="utf-8")


def test_full_project_without_overall_shape_is_a_gap(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    drop_shape_section(project)
    (gap,) = audit.audit_repo(project, root).gaps
    assert gap.area == "docs/03-architecture.md"
    assert "Overall shape" in gap.expected and "EX-5" in gap.expected
    assert gap.found == "the file has no `## Overall shape` heading"
    assert "playbook init" in gap.fix and "split triggers" in gap.fix


def test_overall_shape_gap_only_for_a_full_project_with_the_file(tmp_path: Path) -> None:
    small, root = fresh(tmp_path / "small", size="small")
    (small / "docs" / "03-architecture.md").write_text("# Architecture\n", encoding="utf-8")
    assert audit.audit_repo(small, root).gaps == []
    full, root = fresh(tmp_path / "full")
    (full / "docs" / "03-architecture.md").unlink()
    (gap,) = audit.audit_repo(full, root).gaps
    assert gap.found.startswith("missing")


@pytest.mark.parametrize(
    ("version", "latest", "behind"),
    [
        ("0.9.0", "1.0.0-dev", True),
        ("1.0.0-dev", "1.0.0-dev", False),
        ("1.0.0-dev", "1.0.0", True),
        ("1.0.1", "1.0.0", False),
        ("1.2", "1.10.0", True),
        ("garbage", "1.0.0", True),
    ],
)
def test_version_compare(version: str, latest: str, behind: bool) -> None:
    assert audit.is_behind(version, latest) is behind


def test_audit_never_writes_to_target(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    (project / "docs" / "QUALITY.md").unlink()
    (project / "stray").mkdir()
    before = tree_hash(project)
    audit.audit_repo(project, root)
    audit.render_audit(audit.audit_repo(project, root))
    assert tree_hash(project) == before
    assert not list(project.rglob("__pycache__"))
    assert not list(project.rglob(".check-report"))


def test_strict_exit_code(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    project, root = fresh(tmp_path)
    args = ["audit", str(project), "--playbook-root", str(root)]
    assert cli.main([*args, "--strict"]) == 0
    (project / "docs" / "QUALITY.md").unlink()
    assert cli.main(args) == 0
    assert cli.main([*args, "--strict"]) == 1
    assert "docs/QUALITY.md" in capsys.readouterr().out


def test_missing_repo_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["audit", str(tmp_path / "nope")]) == 2
    assert "not a folder" in capsys.readouterr().err


def test_output_file_and_refusal_inside_repo(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    out = tmp_path / "reports" / "r.md"
    assert (
        cli.main(["audit", str(project), "--output", str(out), "--playbook-root", str(root)]) == 0
    )
    assert out.read_text(encoding="utf-8").startswith("# Playbook audit")
    inside = project / "report.md"
    assert cli.main(["audit", str(project), "--output", str(inside)]) == 2
    assert not inside.exists()


def test_missing_ci_and_precommit_are_enforcement_gaps_first(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    (project / ".github" / "workflows" / "ci.yml").unlink()
    (project / ".pre-commit-config.yaml").unlink()
    (project / "docs" / "glossary.md").unlink()
    (project / "docs" / "security" / "threat-model.md").unlink()
    got = areas(audit.audit_repo(project, root))
    assert got[:2] == [audit.CI_WORKFLOW, audit.PRE_COMMIT]
    assert got.index("docs/security/threat-model.md") < got.index("docs/glossary.md")


def test_ci_not_running_scripts_check(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    ci = project / ".github" / "workflows" / "ci.yml"
    ci.write_text(
        ci.read_text(encoding="utf-8").replace("scripts/check", "make test"), encoding="utf-8"
    )
    result = audit.audit_repo(project, root)
    assert audit.CI_WORKFLOW in areas(result)


def test_precommit_without_gitleaks_or_commit_msg(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    (project / ".pre-commit-config.yaml").write_text("repos: []\n", encoding="utf-8")
    got = areas(audit.audit_repo(project, root))
    assert audit.SECRET_SCANNING in got
    assert audit.PRE_COMMIT in got


def test_no_scanner_anywhere_is_a_security_gap(tmp_path: Path) -> None:
    repo = tmp_path / "bare"
    repo.mkdir()
    assert audit.SECRET_SCANNING in areas(audit.audit_repo(repo, make_root(tmp_path)))


def test_checker_findings_become_gaps(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    (project / "newdir").mkdir()
    (project / "CLAUDE.md").write_text("my own rules\n", encoding="utf-8")
    got = areas(audit.audit_repo(project, root))
    assert "newdir/" in got
    assert "CLAUDE.md" in got


def test_flags_inferred_and_unknown_flags_not_checked(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    result = audit.audit_repo(project, root)
    assert result.size == "full"
    assert result.flags == ()
    assert "can't tell whether the project has screens" in audit.render_audit(result)
    (project / "docs" / "operations.md").write_text("# Ops\n", encoding="utf-8")
    again = audit.audit_repo(project, root)
    assert again.flags == ("runs-live",)
    assert any("runs-live" in note for note in again.inferred)


def test_similar_file_is_named(tmp_path: Path) -> None:
    repo = tmp_path / "r"
    (repo / "scripts").mkdir(parents=True)
    (repo / "scripts" / "check.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    result = audit.audit_repo(repo, make_root(tmp_path))
    gap = next(g for g in result.gaps if g.area == "scripts/check")
    assert "scripts/check.sh" in gap.found


def test_rendered_report_passes_doccheck(tmp_path: Path) -> None:
    repo = tmp_path / "r"
    repo.mkdir()
    (repo / "AGENTS.md").write_text("# A\n", encoding="utf-8")
    text = audit.render_audit(audit.audit_repo(repo, make_root(tmp_path)))
    clean = tmp_path / "out"
    clean.mkdir()
    (clean / "report.md").write_text(text, encoding="utf-8")
    assert doccheck.check_docs(clean) == []
    assert text.endswith("\n") and not text.endswith("\n\n")
    assert "1. " in text and "Catch-up plan" in text


def test_clean_report_has_no_plan(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    text = audit.render_audit(audit.audit_repo(project, root))
    assert "no gaps" in text
    assert "Catch-up plan" not in text


def test_checker_crash_is_reported(tmp_path: Path) -> None:
    repo = tmp_path / "r"
    repo.mkdir()
    bad = tmp_path / "root"
    (bad / "templates" / "project" / "scripts").mkdir(parents=True)
    (bad / "templates" / "project" / "scripts" / "playbook_check.py").write_text(
        "import sys\nsys.exit(3)\n", encoding="utf-8"
    )
    (gap,) = audit.run_checker(bad, repo, "adapters")
    assert gap.area == "adapters check"


def test_a_checker_that_fails_without_saying_why_is_reported(tmp_path: Path) -> None:
    """An uncaught error in Python also ends with exit code 1, and prints nothing to stdout."""
    repo = tmp_path / "r"
    repo.mkdir()
    bad = tmp_path / "root"
    (bad / "templates" / "project" / "scripts").mkdir(parents=True)
    (bad / "templates" / "project" / "scripts" / "playbook_check.py").write_text(
        "raise PermissionError('no access')\n", encoding="utf-8"
    )
    (gap,) = audit.run_checker(bad, repo, "what-works")
    assert gap.area == "what-works check"
    assert gap.found == "PermissionError: no access"


def test_real_playbook_checker_is_used_not_targets(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    (project / "scripts" / "playbook_check.py").write_text(
        "raise SystemExit(0)\n", encoding="utf-8"
    )
    (project / "CLAUDE.md").write_text("rules\n", encoding="utf-8")
    assert "CLAUDE.md" in areas(audit.audit_repo(project, root))


def status(project: Path) -> str:
    done = subprocess.run(  # noqa: S603
        ["git", "-C", str(project), "status", "--porcelain"],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout


def test_git_status_untouched_in_git_repo(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    subprocess.run(["git", "init", "-q", str(project)], check=True)  # noqa: S603, S607
    before = status(project)
    audit.audit_repo(project, root)
    assert status(project) == before


def old_repo(tmp_path: Path, names: tuple[str, ...]) -> Path:
    repo = tmp_path / "r"
    (repo / "docs").mkdir(parents=True)
    for name in names:
        (repo / "docs" / name).write_text("# X\n", encoding="utf-8")
    return repo


def test_one_numbered_doc_is_small(tmp_path: Path) -> None:
    repo = old_repo(tmp_path, ("01-mental-model.md",))
    result = audit.audit_repo(repo, make_root(tmp_path))
    assert result.size == "small"
    assert "fewer than three" in result.size_why


def test_old_build_plan_name_means_full(tmp_path: Path) -> None:
    repo = old_repo(tmp_path, ("06-build-plan.md",))
    result = audit.audit_repo(repo, make_root(tmp_path))
    assert result.size == "full"
    assert "older name" in audit.render_audit(result)


def test_three_numbered_docs_mean_full_and_renames_are_suggested(tmp_path: Path) -> None:
    names = ("04-technology.md", "05-roles-and-instructions.md", "06-build-plan.md")
    repo = old_repo(tmp_path, names)
    result = audit.audit_repo(repo, make_root(tmp_path))
    assert result.size == "full"
    by_area = {g.area: g for g in result.gaps}
    tech = by_area["docs/05-technology-map.md"]
    assert tech.fix.startswith("rename or renumber `docs/04-technology.md`")
    assert "docs/06-roles-and-rules.md" in by_area["docs/06-roles-and-rules.md"].fix
    assert "docs/05-roles-and-instructions.md" in by_area["docs/06-roles-and-rules.md"].fix
    assert "playbook init" in by_area["docs/glossary.md"].fix


def test_claude_md_fix_says_move_rules_first(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    (project / "CLAUDE.md").write_text("rules\n", encoding="utf-8")
    gap = next(g for g in audit.audit_repo(project, root).gaps if g.area == "CLAUDE.md")
    assert gap.fix.startswith("move the rules in `CLAUDE.md` into `AGENTS.md` first")


def test_two_problems_in_one_workflow_are_both_kept(tmp_path: Path) -> None:
    project, root = fresh(tmp_path)
    ci = project / ".github" / "workflows" / "ci.yml"
    text = ci.read_text(encoding="utf-8").replace("scripts/check", "make test")
    ci.write_text(text + "      - uses: actions/checkout@v4\n", encoding="utf-8")
    found = [g.found for g in audit.audit_repo(project, root).gaps if g.area == audit.CI_WORKFLOW]
    assert len(found) == 2
    assert any("none runs" in f for f in found)
    assert any("not pinned" in f for f in found)


def test_every_script_that_enforces_the_checks_comes_before_security() -> None:
    scripts = ["playbook_check.py", "push-check", "cloud-start", "setup", "doctor"]
    named = [f"scripts/{name}" for name in scripts]
    gaps = [audit.Gap(area, "", "", "") for area in ("README.md", audit.THREAT_MODEL, *named)]
    order = [gap.area for gap in audit.order_gaps(gaps)]
    assert order == [*named, audit.THREAT_MODEL, "README.md"]


def test_plan_order_is_enforcement_then_security_then_rest(tmp_path: Path) -> None:
    repo = old_repo(tmp_path, ("07-build-plan.md",))
    got = areas(audit.audit_repo(repo, make_root(tmp_path)))
    last_enforcement = max(
        got.index(a) for a in ("scripts/check", "scripts/merge", audit.CI_WORKFLOW)
    )
    security = [got.index(audit.SECRET_SCANNING), got.index("docs/security/threat-model.md")]
    assert last_enforcement < min(security)
    assert max(security) < got.index("README.md")
    assert max(security) < got.index("docs/QUALITY.md")
