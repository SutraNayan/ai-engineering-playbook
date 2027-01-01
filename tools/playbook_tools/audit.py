"""`playbook audit`: compare any repo with what the playbook expects.

The audit reads the target and writes a plain catch-up plan as Markdown. It
never changes the target: it writes no file there, not even a cache. The
playbook's own `scripts/playbook_check.py` (not the target's copy, which a
never-adopted repo does not have) runs against the target for the folder map,
the AI tool files and the pinned CI actions.

What it cannot know it says so. The size is inferred from
`docs/07-build-plan.md`; the `screens` and `runs-live` flags from the
documents those projects have; `ai-agent` cannot be inferred. Places that
need a flag the audit cannot infer are reported as "not checked".
"""

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING

from playbook_tools.fixed_places import FixedPlace
from playbook_tools.generated import find_root
from playbook_tools.init import load_rules

if TYPE_CHECKING:
    from playbook_tools.cli import Subparsers

CHANGELOG_URL = "https://github.com/SutraNayan/ai-engineering-playbook/blob/main/CHANGELOG.md"
CHECKER = Path("templates") / "project" / "scripts" / "playbook_check.py"
VERSION_FILE = ".playbook-version"
FULL_MARKER = "docs/07-build-plan.md"
MAP_FILE = ".playbook/map.toml"
CI_WORKFLOW = ".github/workflows/ci.yml"
PRE_COMMIT = ".pre-commit-config.yaml"
WHAT_WORKS = "docs/what-works.md"
THREAT_MODEL = "docs/security/threat-model.md"
SECRET_SCANNING = "Secret scanning"  # noqa: S105 (an area name, not a secret)
SCREEN_SIGNS = ("docs/04-ux-and-ui-design.md", "docs/design")
LIVE_SIGNS = ("docs/operations.md",)
SIGNS: dict[str, tuple[str, ...]] = {"screens": SCREEN_SIGNS, "runs-live": LIVE_SIGNS}
CANNOT_TELL: dict[str, str] = {
    "screens": "whether the project has screens",
    "runs-live": "whether it runs live",
    "ai-agent": "whether it has an AI agent",
}
# Enforcement first (CI, pre-commit hooks, merge helper, scripts/check), then security.
ENFORCEMENT_ORDER = (CI_WORKFLOW, PRE_COMMIT, "scripts/merge", "scripts/check")
ENFORCEMENT_EXTRA = (
    "scripts/playbook_check.py",
    "scripts/push-check",
    "scripts/cloud-start",
    "scripts/setup",
    "scripts/doctor",
)
SECURITY_ORDER = (SECRET_SCANNING, THREAT_MODEL)
SCANNERS = ("gitleaks", "trufflehog", "detect-secrets")
VERSION_PATTERN = re.compile(r"^(\d+(?:\.\d+)*)(-dev)?$")
FIX_COPY = "run `playbook init` in a scratch folder and copy `{path}` from it"
ARCHITECTURE = "docs/03-architecture.md"
SHAPE_HEADING = re.compile(r"^## Overall shape[ \t]*$", re.MULTILINE)


@dataclass(frozen=True)
class Gap:
    """One difference between the repo and the playbook, with the fix in plain words."""

    area: str
    expected: str
    found: str
    fix: str


@dataclass(frozen=True)
class AuditResult:
    """What the audit found. The last four fields say what it inferred and skipped."""

    repo: Path
    version: str | None
    latest: str
    gaps: list[Gap]
    size: str = "small"
    flags: tuple[str, ...] = ()
    inferred: list[str] = field(default_factory=lambda: [])
    size_why: str = ""
    not_checked: dict[str, list[str]] = field(default_factory=lambda: {})


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def parse_version(text: str) -> tuple[tuple[int, ...], int] | None:
    """A plain dotted version with an optional `-dev` suffix, as a sortable key."""
    match = VERSION_PATTERN.match(text.strip())
    if match is None:
        return None
    numbers = tuple(int(part) for part in match.group(1).split("."))
    return numbers, 0 if match.group(2) else 1


def is_behind(version: str, latest: str) -> bool:
    """True when `version` is below `latest`; an unreadable version counts as behind."""
    have, want = parse_version(version), parse_version(latest)
    if want is None:
        return False
    return have is None or have < want


STEP_DOC = re.compile(r"^0\d-.+\.md$")
STEP_WORDS = {
    "docs/01-mental-model.md": "mental",
    "docs/02-requirements.md": "requirements",
    "docs/03-architecture.md": "architecture",
    "docs/04-ux-and-ui-design.md": "ux",
    "docs/05-technology-map.md": "technology",
    "docs/06-roles-and-rules.md": "roles",
    "docs/07-build-plan.md": "build-plan",
}


def _step_docs(repo: Path) -> list[str]:
    folder = repo / "docs"
    if not folder.is_dir():
        return []
    return sorted(p.name for p in folder.iterdir() if p.is_file() and STEP_DOC.match(p.name))


def size_reason(repo: Path) -> tuple[str, str]:
    """The inferred size and the plain reason for it."""
    names = _step_docs(repo)
    if (repo / FULL_MARKER).is_file():
        return "full", f"`{FULL_MARKER}` exists"
    plans = [n for n in names if "build-plan" in n]
    if plans:
        return "full", f"`docs/{plans[0]}` is a build plan under an older name"
    if len(names) >= 3:
        return (
            "full",
            f"it has {len(names)} numbered step documents in `docs/` (an older numbering)",
        )
    return "small", f"there is no `{FULL_MARKER}` and fewer than three numbered step documents"


def infer_size(repo: Path) -> str:
    return size_reason(repo)[0]


def _renamed_from(repo: Path, path: str) -> str | None:
    """An existing numbered doc that looks like the missing step document, if any."""
    word = STEP_WORDS.get(path)
    if word is None or (repo / path).exists():
        return None
    for name in _step_docs(repo):
        if word in name and f"docs/{name}" not in STEP_WORDS:
            return f"docs/{name}"
    return None


def infer_flags(repo: Path) -> tuple[set[str], list[str]]:
    """The flags the repo's documents show, and a plain line for each one found."""
    flags: set[str] = set()
    notes: list[str] = []
    for flag, signs in SIGNS.items():
        shown = [sign for sign in signs if (repo / sign).exists()]
        if shown:
            flags.add(flag)
            notes.append(f"`{flag}` is on because `{shown[0]}` exists")
    return flags, notes


def _applies(rule: FixedPlace, size: str, flags: set[str]) -> bool | None:
    """True or False when the rule applies; None when it needs a flag the audit cannot infer."""
    if rule.min_size == "full" and size != "full":
        return False
    if rule.applies_when == "always":
        return True
    if rule.applies_when in flags:
        return True
    return None if rule.applies_when in CANNOT_TELL else False


def _similar(repo: Path, path: str) -> str:
    """A file next to the missing one with the same name stem, if any, for the "found" text."""
    target = Path(path)
    folder = repo / target.parent
    if not folder.is_dir():
        return ""
    names = sorted(p.name for p in folder.glob(f"{target.stem}.*") if p.is_file())
    if not names:
        return ""
    return f"; similar file: `{(target.parent / names[0]).as_posix()}`"


def _file_gap(repo: Path, rule: FixedPlace) -> Gap:
    old = _renamed_from(repo, rule.path)
    if old is not None:
        return Gap(
            area=rule.path,
            expected=f"`{rule.path}`: {rule.holds}",
            found=f"missing; `{old}` looks like it under an older name",
            fix=f"rename or renumber `{old}` to `{rule.path}`, then check it covers the step",
        )
    fix = FIX_COPY.format(path=rule.path)
    if rule.path.startswith(("docs/", "README")):
        fix += ", then fill it in for this project"
    elif rule.path.startswith("."):
        fix += ", then edit it for this project"
    return Gap(
        area=rule.path,
        expected=f"`{rule.path}`: {rule.holds}",
        found="missing" + _similar(repo, rule.path),
        fix=fix,
    )


def _handled_elsewhere(path: str) -> bool:
    return path in (VERSION_FILE, CI_WORKFLOW, PRE_COMMIT, WHAT_WORKS)


def check_places(
    repo: Path, rules: dict[str, FixedPlace], size: str, flags: set[str]
) -> tuple[list[Gap], dict[str, list[str]]]:
    """A gap for each missing place that applies; the places skipped, by the flag they need."""
    gaps: list[Gap] = []
    skipped: dict[str, list[str]] = {}
    for path, rule in rules.items():
        if _handled_elsewhere(path):
            continue
        verdict = _applies(rule, size, flags)
        if verdict is None:
            skipped.setdefault(rule.applies_when, []).append(path)
        elif verdict and not (repo / path).is_file():
            gaps.append(_file_gap(repo, rule))
    return gaps, skipped


def check_version(repo: Path, latest: str) -> tuple[str | None, list[Gap]]:
    """The recorded version (None when never adopted) and any gap about it."""
    text = _read(repo / VERSION_FILE)
    if text is None:
        gap = Gap(
            area=VERSION_FILE,
            expected=f"`{VERSION_FILE}` holding the playbook version the repo follows",
            found="missing: this repo has never adopted the playbook",
            fix=f"once the other gaps are closed, create `{VERSION_FILE}` holding `{latest}`",
        )
        return None, [gap]
    version = text.strip()
    if not is_behind(version, latest):
        return version, []
    shown = version or "(empty)"
    gap = Gap(
        area="Playbook version",
        expected=f"playbook version {latest} or later",
        found=f"behind: the repo follows {shown}",
        fix=(
            f"read what changed in the playbook's changelog ({CHANGELOG_URL}), bring the repo "
            f"in line, then put `{latest}` in `{VERSION_FILE}`"
        ),
    )
    return version, [gap]


def check_shape(repo: Path, size: str) -> list[Gap]:
    """A full project's architecture doc needs its "Overall shape" section (EX-5, 1.2.0).
    A missing doc is already a gap of its own."""
    text = _read(repo / ARCHITECTURE)
    if size != "full" or text is None or SHAPE_HEADING.search(text):
        return []
    gap = Gap(
        area=ARCHITECTURE,
        expected=(
            f'`{ARCHITECTURE}` with an "Overall shape" section: the decision table, the split '
            "triggers and a link to the decision record (EX-5)"
        ),
        found="the file has no `## Overall shape` heading",
        fix=(
            'write the "Overall shape" section as a fresh `playbook init` project has it: pick '
            "the shape with the decision table, list the split triggers and link the decision "
            "record in `docs/adr/`"
        ),
    )
    return [gap]


def _workflow_texts(repo: Path) -> dict[str, str]:
    folder = repo / ".github" / "workflows"
    if not folder.is_dir():
        return {}
    files = sorted(p for p in folder.iterdir() if p.suffix in (".yml", ".yaml") and p.is_file())
    return {p.name: _read(p) or "" for p in files}


def check_ci(repo: Path) -> list[Gap]:
    """A CI workflow that runs `scripts/check` must exist."""
    expected = f"a CI workflow (`{CI_WORKFLOW}`) that runs `scripts/check`"
    texts = _workflow_texts(repo)
    fix = FIX_COPY.format(path=CI_WORKFLOW) + ", so CI runs the same checks as your computer"
    if not texts:
        return [Gap(CI_WORKFLOW, expected, "no CI workflow", fix)]
    if any("scripts/check" in text for text in texts.values()):
        return []
    names = ", ".join(f"`{name}`" for name in texts)
    found = f"workflows exist ({names}) but none runs `scripts/check`"
    return [Gap(CI_WORKFLOW, expected, found, fix)]


def check_pre_commit(repo: Path) -> list[Gap]:
    """The pre-commit config needs the gitleaks hook and the commit-msg hook."""
    text = _read(repo / PRE_COMMIT)
    if text is None:
        expected = f"`{PRE_COMMIT}` with a gitleaks hook and a commit-msg hook"
        fix = FIX_COPY.format(path=PRE_COMMIT) + ", then run `pre-commit install`"
        return [Gap(PRE_COMMIT, expected, "missing", fix)]
    gaps: list[Gap] = []
    if "gitleaks" not in text:
        gaps.append(
            Gap(
                SECRET_SCANNING,
                f"a gitleaks hook in `{PRE_COMMIT}`",
                "the config has no gitleaks hook",
                f"add the gitleaks hook as `{PRE_COMMIT}` does in a fresh `playbook init` project",
            )
        )
    if "playbook_check.py commit-msg" not in text:
        gaps.append(
            Gap(
                PRE_COMMIT,
                f"a commit-msg hook in `{PRE_COMMIT}` that runs `playbook_check.py commit-msg`",
                "the config has no such commit-msg hook",
                "add the `playbook-commit-msg` hook from a fresh `playbook init` project, "
                "and run `pre-commit install`",
            )
        )
    return gaps


def _mentions_scanner(repo: Path) -> bool:
    texts = list(_workflow_texts(repo).values())
    texts += [_read(repo / name) or "" for name in (PRE_COMMIT, "scripts/check", "scripts/setup")]
    return any(scanner in text for text in texts for scanner in SCANNERS)


def check_secret_scanning(repo: Path) -> list[Gap]:
    """Without a pre-commit config the hook gap covers it; still ask for a scanner somewhere."""
    if (repo / PRE_COMMIT).is_file() or _mentions_scanner(repo):
        return []
    return [
        Gap(
            SECRET_SCANNING,
            "a secret scanner (gitleaks) that blocks a commit holding a secret",
            "no secret scanner found in the pre-commit config, CI or scripts",
            "add the gitleaks hook and the gitleaks CI step from a fresh `playbook init` project",
        )
    ]


CHECKER_EXPECTS = "what `playbook_check.py` expects"


WHAT_WORKS_EXPECTS = "every approved feature listed with tests that exist (RE-7)"
LIBRARIES_EXPECTS = "every language and library with its checks decided (EN-8)"


CLAUDE_FIX = (
    "move the rules in `CLAUDE.md` into `AGENTS.md` first, "
    "then make `CLAUDE.md` exactly `@AGENTS.md`"
)


def _problem_gap(line: str) -> Gap:
    """Turn one `<path>: <what> → <fix>` line from the checker into a gap."""
    where, _, rest = line.partition(": ")
    what, _, fix = rest.partition(" → ")
    if where == "CLAUDE.md":
        fix = CLAUDE_FIX
    if where == "RE-7":
        return Gap(area=WHAT_WORKS, expected=WHAT_WORKS_EXPECTS, found=what, fix=fix)
    return Gap(area=where, expected=CHECKER_EXPECTS, found=what, fix=fix)


def run_checker(root: Path, repo: Path, command: str) -> list[Gap]:
    """Run the playbook's own checker on `repo`; it only reads the repo."""
    script = root / CHECKER
    argv = [sys.executable, "-B", str(script), "--root", str(repo), command]
    done = subprocess.run(argv, capture_output=True, text=True, check=False)  # noqa: S603
    if done.returncode == 0:
        return []  # what-works says how the list stands even when all is well
    problems = [line for line in done.stdout.splitlines() if line.strip()]
    if done.returncode != 1 or not problems:  # An uncaught error in Python also exits with 1.
        found = (done.stderr.strip().splitlines() or ["did not run"])[-1]
        return [Gap(f"{command} check", "the check runs", found, "report this to the playbook")]
    return [_problem_gap(line) for line in problems]


def check_scripts(root: Path, repo: Path) -> list[Gap]:
    """The checker's structure, adapters, workflows, what-works and libraries checks."""
    gaps: list[Gap] = []
    for command in ("structure", "adapters", "workflows", "what-works", "libraries"):
        if command == "structure" and not (repo / MAP_FILE).is_file():
            continue  # the missing map is already a gap
        found = run_checker(root, repo, command)
        if command == "libraries":
            found = [replace(gap, expected=LIBRARIES_EXPECTS) for gap in found]
        gaps += found
    return gaps


def _rank(area: str) -> tuple[int, int]:
    if area in ENFORCEMENT_ORDER:
        return 0, ENFORCEMENT_ORDER.index(area)
    if area in ENFORCEMENT_EXTRA or area.startswith(".github/workflows/"):
        return 0, len(ENFORCEMENT_ORDER)
    if area in SECURITY_ORDER:
        return 1, SECURITY_ORDER.index(area)
    return 2, 0


def order_gaps(gaps: list[Gap]) -> list[Gap]:
    """Enforcement first, then security, then the rest; ties keep their order."""
    return sorted(gaps, key=lambda gap: _rank(gap.area))


def _dedupe(gaps: list[Gap]) -> list[Gap]:
    """Drop a checker line that says a file is missing when the file already has a gap."""
    seen = {g.area for g in gaps if g.expected != CHECKER_EXPECTS}
    return [
        g
        for g in gaps
        if g.expected != CHECKER_EXPECTS or g.area not in seen or "missing" not in g.found
    ]


def audit_repo(repo: Path, playbook_root: Path) -> AuditResult:
    """Compare `repo` with the playbook. Reads the repo; writes nothing in it."""
    repo = repo.resolve()
    latest = (playbook_root / "VERSION").read_text(encoding="utf-8").strip()
    rules = load_rules(playbook_root)
    size, why = size_reason(repo)
    flags, inferred = infer_flags(repo)
    gaps, skipped = check_places(repo, rules, size, flags)
    gaps += check_shape(repo, size)
    version, version_gaps = check_version(repo, latest)
    gaps += version_gaps + check_ci(repo) + check_pre_commit(repo) + check_secret_scanning(repo)
    gaps += check_scripts(playbook_root, repo)
    return AuditResult(
        repo=repo,
        version=version,
        latest=latest,
        gaps=order_gaps(_dedupe(gaps)),
        size=size,
        flags=tuple(sorted(flags)),
        inferred=inferred,
        size_why=why,
        not_checked=skipped,
    )


def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def _summary(result: AuditResult) -> str:
    count = len(result.gaps)
    gaps = "no gaps" if count == 0 else f"{count} gap{'s' if count != 1 else ''}"
    if result.version is None:
        where = f"has never adopted the playbook (no `{VERSION_FILE}`)"
    else:
        where = f"follows playbook version {result.version or '(empty)'}"
    return f"**Summary:** {gaps}. The repo {where}; the latest playbook version is {result.latest}."


def _inferred_lines(result: AuditResult) -> list[str]:
    lines = [f"- Size: {result.size}, because {result.size_why}."]
    lines += [f"- {note}." for note in result.inferred]
    for flag, paths in result.not_checked.items():
        names = ", ".join(f"`{p}`" for p in paths)
        lines.append(f"- Not checked (can't tell {CANNOT_TELL[flag]}): {names}.")
    return lines


def render_audit(result: AuditResult) -> str:
    """The audit as Markdown: a summary, a gap table and a numbered catch-up plan."""
    lines = [f"# Playbook audit: {result.repo.name}", "", _summary(result), ""]
    lines += ["## What the audit inferred", "", *_inferred_lines(result), ""]
    if not result.gaps:
        lines += ["## Gaps", "", "None. The repo matches what the playbook expects.", ""]
        return "\n".join(lines)
    lines += ["## Gaps", "", "| # | Area | Expected | Found |", "|---|---|---|---|"]
    for number, gap in enumerate(result.gaps, 1):
        lines.append(
            f"| {number} | {_cell(gap.area)} | {_cell(gap.expected)} | {_cell(gap.found)} |"
        )
    lines += ["", "## Catch-up plan", ""]
    lines += ["Enforcement comes first, then security, then the rest.", ""]
    lines += [f"{n}. {_cell(gap.area)}: {gap.fix}" for n, gap in enumerate(result.gaps, 1)]
    lines.append("")
    return "\n".join(lines)


def run(args: argparse.Namespace) -> int:
    """Handler for `playbook audit`."""
    repo: Path = args.repo
    output: Path | None = args.output
    if not repo.is_dir():
        print(f"audit failed: {repo} is not a folder", file=sys.stderr)
        return 2
    if output is not None and repo.resolve() in (output.resolve(), *output.resolve().parents):
        print(
            "audit failed: the report may not be written inside the audited repo", file=sys.stderr
        )
        return 2
    result = audit_repo(repo, args.playbook_root)
    text = render_audit(result)
    if output is None:
        sys.stdout.write(text)
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
        print(f"wrote {output}")
    return 1 if args.strict and result.gaps else 0


def register(subparsers: "Subparsers") -> None:
    parser = subparsers.add_parser("audit", help="Compare any repo with the playbook.")
    parser.add_argument("repo", type=Path, help="The repo to audit (it is never changed).")
    parser.add_argument("--output", type=Path, default=None, help="Write the report here.")
    parser.add_argument("--strict", action="store_true", help="Exit 1 when there are gaps.")
    parser.add_argument("--playbook-root", type=Path, default=find_root(), help=argparse.SUPPRESS)
    parser.set_defaults(handler=run)
