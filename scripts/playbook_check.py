#!/usr/bin/env python3
"""Checks that a project keeps the shape the engineering playbook asks for.

    python3 scripts/playbook_check.py [--root PATH] structure
    python3 scripts/playbook_check.py [--root PATH] adapters
    python3 scripts/playbook_check.py [--root PATH] workflows
    python3 scripts/playbook_check.py [--root PATH] commit-msg [--no-trailer] FILE
    python3 scripts/playbook_check.py [--root PATH] pre-push
    python3 scripts/playbook_check.py [--root PATH] hooks
    python3 scripts/playbook_check.py [--root PATH] record REPORT
    python3 scripts/playbook_check.py [--root PATH] record --note ID TEXT
    python3 scripts/playbook_check.py [--root PATH] lane --base REF [--head REF]
        [--labels CSV] [--machine]
    python3 scripts/playbook_check.py test-results ID FILE [--collected FILE]
    python3 scripts/playbook_check.py swap-tests --adapters DIR --tests DIR
        --kind javascript|python|typescript
    python3 scripts/playbook_check.py [--root PATH] what-works

Each command but `lane` exits 0 when clean. Otherwise it prints one line per problem,
`<path>: <what is wrong> → <how to fix it>`, and exits 1. The first five only
read: they write nothing into the project. `record` is the one command that
writes: it copies the results from a `scripts/check` report into the results
block of `docs/QUALITY.md`, or, with `--note`, writes one note into its notes
block (scripts/setup notes there whether GitHub allows branch protection). It
changes nothing else in the file.

`commit-msg --no-trailer` checks the first line only. scripts/check uses it for
Dependabot's commits, which cannot carry the Built-with trailer, and only after
GitHub has confirmed the commit is Dependabot's own. `pre-push` is the hook that
refuses a push to `main`: pre-commit runs it before each `git push` and names the
branch being pushed to in PRE_COMMIT_REMOTE_BRANCH.

`hooks` only reads too. It exits 0 and prints nothing when the pre-commit, commit-msg and
pre-push hooks are all switched on in this copy of the project. If one is missing it prints
one note and exits 1. In CI, during `scripts/setup --ci` and outside a git repo no hooks are
expected, so it exits 0 there too.

`lane` only reads too. It says which lane a change takes (quick, normal or
careful) and why, in one sentence; with `--machine` it prints four lines: the
lane, the sentence, the number of review records and `yes` or `no` for an
emergency. It judges the change from `git diff BASE...HEAD` with the careful list
of the base commit's `.playbook/map.toml`, never the working tree's, so a change
cannot rewrite the rules that judge it. It exits 0, or 2 with a plain reason when
it cannot tell (the base is unknown, the history is shallow or the base's map is
not valid).

`test-results` only reads too. A check that runs tests calls it after the test run, with
the check's question ID and the results file the run was told to write: JUnit XML, or
Playwright's JSON report for a name ending in `.json`. The test tool writes that file only
at the very end of a run, so a run that a test ended early leaves none, even when it exits
0. It passes only if the file is there, records at least one test, records none stopped or
never started and none failed. With `--collected`, the output of `pytest --collect-only -q`
from before the run, it also fails when fewer tests ran than pytest found. It cannot catch a
test written to fake these files on purpose.

`swap-tests` only reads too. Each folder in the adapters folder is one adapter, and it
needs a stand-in in that folder and a swap test in the tests folder (the names are in
SWAP_KINDS). The settings adapter is exempt, and so are a missing adapters folder, a folder
whose name starts with `_` and a folder left holding only `__pycache__` or hidden entries.
A missing parent of the adapters folder fails: the --adapters path is wrong.

`what-works` only reads too. It checks the list of approved features in docs/what-works.md:
each test a feature names must exist and hold at least one test, and each feature needs the
date the owner approved it. A feature may say `none yet` instead of naming a test: that
passes, but every run says so.

`libraries` only reads too. It finds the languages, frameworks and libraries the project uses
(from its package files and how its files end) and checks that docs/libraries.md says what
checks each one, and why. "No good tool" is an answer, with what is done instead; every run
then names it. Code that is not the project's own can be left out with `borrowed` in the map.

The script uses the standard library only, so it runs anywhere Python 3.11 or
later does. This copy came from playbook PLAYBOOK_VERSION below; a later
playbook release replaces it.
"""

import argparse
import difflib
import fnmatch
import json
import os
import posixpath
import re
import subprocess
import sys
import tomllib
import unicodedata
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import NamedTuple, cast
from xml.etree import ElementTree

PLAYBOOK_VERSION = "1.5.0"

MAP_FILE = ".playbook/map.toml"
ARCHITECTURE = "docs/03-architecture.md"
FULL_MARKER = "docs/07-build-plan.md"
ARROW = "→"

# These two must equal templates/project/CLAUDE.md and
# templates/project/.agents/rules/agents-md.md in the playbook; a playbook test checks it.
CLAUDE_MD = "@AGENTS.md\n"
ANTIGRAVITY_RULE = (
    "---\n"
    "trigger: always_on\n"
    "---\n"
    "\n"
    "# Follow AGENTS.md\n"
    "\n"
    "Before any task, read `AGENTS.md` at the top of this project and follow it. "
    "It holds every rule, the map and the commands.\n"
    "\n"
    "Put no rules in this file. Rules go in `AGENTS.md`, "
    "so every AI tool reads the same ones.\n"
)

# The list of approved features, and what its tests cell says when a feature has none.
WHAT_WORKS = "docs/what-works.md"
NO_TESTS_YET = "none yet"
WHAT_WORKS_HEADER = ("Feature", "What must not change", "Tests that protect it", "Approved")
WHAT_WORKS_ROW = f"| {' | '.join(WHAT_WORKS_HEADER)} |"
BACKTICKED = re.compile(r"`([^`]+)`")
LIBRARIES = "docs/libraries.md"
LIBRARIES_HEADER = ("What we use", "What it does here", "What checks it", "Why", "Decided")
LIBRARIES_ROW = f"| {' | '.join(LIBRARIES_HEADER)} |"
# What a ready-made set of checks writes instead of a date: it was decided with the project.
AT_THE_START = "at the start"
# Words that stand where an answer should be. The first kind is no answer whatever follows it.
PUT_OFF = re.compile(r"(todo|tbd|fixme|xxx)\b")
NO_ANSWER = frozenset(
    {
        "no",
        "none",
        "to do",
        "n.a",
        "nbsp",
        "nothing",
        "later",
        "unknown",
        "n/a",
        "na",
        "pending",
        "undecided",
        "not sure",
    }
    | {"not decided", "not decided yet", "not yet", "no idea", "no good tool", "same", "see above"}
)
NO_GOOD_TOOL = re.compile(r"no good tool\b[\s:.,;–—-]*")
DECIDE = 'decide it with the set-up-checks skill ("no good tool" is an answer too)'
# The languages a project can be written in, by how its files end. Docker and GitHub Actions are
# found by name, and a script without an ending by its first line.
LANGUAGES = {
    "Python": ".py .pyi .pyw",
    "TypeScript": ".ts .tsx .mts .cts",
    "JavaScript": ".js .jsx .mjs .cjs",
    "HTML": ".html .htm .xhtml",
    "CSS": ".css .scss .sass .less .styl .pcss",
    "Vue": ".vue",
    "Svelte": ".svelte",
    "Astro": ".astro",
    "MDX": ".mdx",
    "Go": ".go",
    "Rust": ".rs",
    "Java": ".java",
    "Kotlin": ".kt .kts",
    "Groovy": ".groovy",
    "Ruby": ".rb .rake .ru",
    "PHP": ".php",
    "C#": ".cs",
    "F#": ".fs .fsx",
    "Visual Basic": ".vb .vbs",
    "Swift": ".swift",
    "Objective-C": ".m .mm",
    "Dart": ".dart",
    "Elixir": ".ex .exs",
    "Erlang": ".erl .hrl",
    "Scala": ".scala .sc",
    "Clojure": ".clj .cljs .cljc",
    "Haskell": ".hs .lhs",
    "OCaml": ".ml .mli",
    "Julia": ".jl",
    "Perl": ".pl .pm",
    "C": ".c .h",
    "C++": ".cc .cpp .cxx .hpp .hh",
    "Zig": ".zig",
    "Nim": ".nim",
    "Solidity": ".sol",
    "SQL": ".sql",
    "Prisma": ".prisma",
    "GraphQL": ".graphql .gql",
    "Protocol Buffers": ".proto",
    "Shell": ".sh .bash .zsh .fish .ksh",
    "PowerShell": ".ps1 .psm1 .psd1",
    "Batch": ".bat .cmd",
    "R": ".r .rmd",
    "Jupyter": ".ipynb",
    "Lua": ".lua",
    "Terraform": ".tf .tfvars .hcl",
    "Nix": ".nix",
    "AppleScript": ".applescript .scpt",
    "Handlebars": ".hbs .handlebars .mustache",
    "EJS": ".ejs",
    "ERB": ".erb",
    "Twig": ".twig",
    "Jinja": ".j2 .jinja .jinja2",
    "Mako": ".mako",
    "Liquid": ".liquid",
    "Nunjucks": ".njk",
    "Pug": ".pug .jade",
    "Razor": ".cshtml .razor",
}
LANGUAGE_OF = {end: name for name, ends in LANGUAGES.items() for end in ends.split()}
# Files that are not code: documents, settings, pictures, sound, fonts, data and what tools
# write. Any other ending that is not in LANGUAGES must be named, so nothing is used in silence.
NOT_CODE = frozenset(
    f".{end}"
    for end in (
        "md markdown txt text rst adoc pdf doc docx odt rtf xls xlsx ods ppt pptx odp key pages "
        "numbers epub tex bib ics vcf eml cff license "
        "json jsonc json5 jsonl ndjson geojson yaml yml toml ini cfg conf config properties env "
        "example sample xml xsd xsl plist lock lockb sum mod work tmpl template in webmanifest "
        "editorconfig props targets resx sln slnx strings xcstrings pbxproj xcscheme storyboard "
        "xib entitlements xcconfig xcworkspacedata xcprivacy csproj fsproj vbproj gradle cabal "
        "gemspec iml typed po pot mo "
        "png jpg jpeg gif webp avif heic ico icns bmp tif tiff svg eps psd ai fig sketch cur "
        "mp3 wav ogg m4a aac flac mp4 mov webm avi mkv srt vtt "
        "woff woff2 ttf otf eot obj stl step glb gltf hdr lottie riv "
        "csv tsv parquet db sqlite sqlite3 dat bin npy npz pkl pt onnx safetensors gguf h5 "
        "zip gz tgz tar bz2 xz 7z jar war whl dmg apk ipa exe dll so dylib a o pyc class wasm "
        "log bak orig rej patch diff snap map pem crt cer pub p12 keystore sig asc "
        "puml mmd drawio excalidraw dot gitkeep keep "
        "enc dev pro resolved stringsdict xctestplan xcfilelist dist stub neon arb meta asset "
        "prefab unity code-workspace service pid golden stdout stderr old tmp p8 jks pickle "
        "feather arrow opus m4v br zst patch lnk desktop url webloc"
    ).split()
)
# Files without an ending, or with one that says little, that are known by their name.
KNOWN_BY_NAME = {
    **dict.fromkeys(("Makefile", "makefile", "GNUmakefile"), "Make"),
    **dict.fromkeys(("CMakeLists.txt",), "CMake"),
    **dict.fromkeys(("Rakefile", "Fastfile", "Vagrantfile", "Guardfile", "Capfile"), "Ruby"),
    **dict.fromkeys(("justfile", "Justfile"), "Just"),
    **dict.fromkeys(("BUILD", "BUILD.bazel", "WORKSPACE", "WORKSPACE.bazel"), "Bazel"),
    "Jenkinsfile": "Groovy",
}
# Gradle writes these itself.
WRITTEN_BY_TOOLS = frozenset({"gradlew", "gradlew.bat", "mvnw", "mvnw.cmd"})
# The program in a script's first line, such as `#!/usr/bin/env python3`.
FIRST_LINE = re.compile(r"#!\s*(?:\S*/env\s+(?:-S\s+)?)?(?:\S*/)?([A-Za-z]+)")
STARTED_BY = {
    **dict.fromkeys(("bash", "sh", "zsh", "dash", "ksh", "fish"), "Shell"),
    **dict.fromkeys(("python", "uv", "pypy"), "Python"),
    **dict.fromkeys(("node", "nodejs"), "JavaScript"),
    **{"tsx": "TypeScript", "deno": "TypeScript", "bun": "TypeScript", "ruby": "Ruby"},
    **{"perl": "Perl", "php": "PHP", "rscript": "R", "lua": "Lua", "pwsh": "PowerShell"},
}
# Package files this script cannot read. The list must name the file itself, which says that
# somebody went through it.
UNREAD_PACKAGES = re.compile(
    r"pom\.xml|build\.gradle(\.kts)?|libs\.versions\.toml|build\.sbt|Package\.swift|Podfile"
    r"|Cartfile|pubspec\.yaml|mix\.exs|rebar\.config|deno\.jsonc?|package\.(json5|yaml)|bower\.json"
    r"|libman\.json|importmap\.rb|Pipfile|setup\.(py|cfg)|environment\.ya?ml|pixi\.toml"
    r"|.+\.(cs|fs|vb)proj|Directory\.Packages\.props|packages\.config|paket\.dependencies"
    r"|.+\.gemspec|conanfile\.(txt|py)|vcpkg\.json|.+\.cabal|stack\.yaml|dune-project|.+\.opam"
    r"|Project\.toml|DESCRIPTION|renv\.lock|build\.zig\.zon|.+\.(rockspec|nimble)|shard\.yml"
    r"|deps\.edn|project\.clj|elm\.json|cpanfile|MODULE\.bazel|flake\.nix|Brewfile"
)
# A lock file whose own package file is not next to it is the only list there is.
LOCKED: dict[str, tuple[str, ...]] = {
    "package-lock.json": ("package.json",),
    "yarn.lock": ("package.json",),
    "pnpm-lock.yaml": ("package.json",),
    "bun.lock": ("package.json",),
    "bun.lockb": ("package.json",),
    "poetry.lock": ("pyproject.toml",),
    "uv.lock": ("pyproject.toml",),
    "Pipfile.lock": ("Pipfile",),
    "go.sum": ("go.mod", "go.work"),
    "Cargo.lock": ("Cargo.toml",),
    "composer.lock": ("composer.json",),
    "Gemfile.lock": ("Gemfile",),
}
REQUIREMENTS = re.compile(r"(.*/)?((.+[-_.])?requirements([-_.].+)?|requirements/.+)\.(txt|in)")
# Code loaded from a web address, in a page or a script. From these addresses the package's name
# can be told; from any other, the address itself is the name.
LOADED = re.compile(
    r"<script\b[^>]*?\ssrc\s*=\s*[\"'{`]*(?:https?:)?//([^\"'`}\s>]+)"
    r"|<link\b(?=[^>]*stylesheet)[^>]*?\shref\s*=\s*[\"'{`]*(?:https?:)?//([^\"'`}\s>]+)"
    r"|(?:\bfrom|\bimport|\bimport\s*\(|\bimportScripts\s*\()\s*[\"']https?://([^\"'\s]+)"
    r"|@import\s+(?:url\(\s*)?[\"']?(?:https?:)?//([^\"'\s)]+)",
    re.IGNORECASE,
)
PACKAGE_ADDRESS = re.compile(
    r"(?:cdn\.jsdelivr\.net/npm|unpkg\.com|esm\.sh|esm\.run|cdn\.skypack\.dev"
    r"|cdnjs\.cloudflare\.com/ajax/libs|code\.jquery\.com|ga\.jspm\.io/npm:?)/?"
    r"(?:v\d+/)?((?:@[\w.-]+/)?[A-Za-z][\w.-]*?)(?=@|/|-\d|\.min|\.js|\?|$)"
)
PAGE_LANGUAGES = frozenset(
    "HTML CSS JavaScript TypeScript Vue Svelte Astro MDX EJS ERB Twig Jinja Liquid Nunjucks "
    "Handlebars Razor PHP".split()
)
COPIED_LIBRARY = re.compile(r".+\.min\.(js|mjs|css)")
SCRIPT_PACKAGES = re.compile(r"^# /// script\s*\n((?:#.*\n)*?)# ///\s*$", re.MULTILINE)
GITHUB_WORKFLOW = re.compile(r"\.github/(workflows/[^/]+|actions/.+/action)\.ya?ml")
BIGGEST_READ = 2_000_000
NOT_INSTALLED_HERE = ("workspace:", "file:", "link:", "portal:")
# What may stand between two test paths; anything else could be a path that lost its backticks.
BETWEEN_TESTS = re.compile(r"<br\s*/?>|\band\b|[,\s]")
APPROVAL_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
# What a test looks like in each language: not in a comment, and not part of another name,
# such as `submit(` or `pattern.test(`. In TypeScript and JavaScript `.only`, `.concurrent` and
# `.each` still run it; `.each` may be followed by a type or by a table in backticks. A test
# under `.skip` or `.todo` does not run, so it does not count. In Python a test's name starts
# with `test`, with or without an underscore, as pytest and unittest find it.
PYTHON_TEST = re.compile(r"^\s*(?:async\s+)?def test", re.MULTILINE)
SCRIPT_TEST = re.compile(
    r"^(?!\s*(?://|/?\*)).*?(?<![\w.$])(?:test|it)(?:\.(?:only|concurrent|each))*"
    r"(?:\(|(?<=\.each)[`<])",
    re.MULTILINE,
)
TEST_IN: dict[str, re.Pattern[str]] = {
    ".py": PYTHON_TEST,
    ".ts": SCRIPT_TEST,
    ".tsx": SCRIPT_TEST,
    ".js": SCRIPT_TEST,
    ".jsx": SCRIPT_TEST,
}

COMMIT_SUBJECT = re.compile(
    r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([a-z0-9-]+\))?!?: .+"
)
COMMIT_TRAILER = re.compile(r"Built-with: (claude|codex|gemini|antigravity|human)")
USES_LINE = re.compile(r"^\s*(?:-\s*)?uses:\s*(?P<ref>\S+)(?P<rest>.*)$")
PINNED = re.compile(r".+@[0-9a-f]{40}")
SKIPPED_IN_CODE_ROOTS = {"__pycache__"}
# Where tools put what they install or build: none of it is the project's own.
INSTALLED_FOLDERS = frozenset(
    {"node_modules", "__pycache__", "venv", "dist", "build", "target", "vendor"}
)
# The kit's own scripts: the playbook checks those.
KIT_SCRIPTS = frozenset(
    f"scripts/{name}"
    for name in (
        "check",
        "cloud-start",
        "doctor",
        "merge",
        "playbook_check.py",
        "push-check",
        "py",
        "setup",
    )
)
# Per kind of project: the stand-in's file name and the swap test's path under --tests.
SWAP_KINDS: dict[str, tuple[str, str]] = {
    "javascript": ("fake.js", "{name}.test.js"),
    "python": ("fake.py", "test_{name}.py"),
    "typescript": ("fake.ts", "{name}.test.ts"),
}
SWAP_EXEMPT = frozenset({"settings"})
# Files that may sit directly in the adapters folder.
SWAP_LOOSE_FILES = frozenset({"__init__.py", "index.js", "index.ts", "README.md"})
# The risky areas the owner fills in at project start. `guard-rails` and `new-package` are
# also careful, but the checker detects those itself in every project.
CAREFUL_KEYS: tuple[str, ...] = (
    "money",
    "private-data",
    "deleting-data",
    "logins",
    "messages",
    "ai-instructions",
    "fair-housing",
    "paid-services",
    "hosting",
)
QUALITY = "docs/QUALITY.md"
RESULTS = re.compile(r"<!-- results -->(?P<eol>\r?\n)(?P<body>.*?)<!-- /results -->", re.DOTALL)
NOTES = re.compile(r"<!-- notes -->(?P<eol>\r?\n)(?P<body>.*?)<!-- /notes -->", re.DOTALL)
QUESTION_ID = re.compile(r"[A-Z]+-\d+")
PROTECTED_BRANCH = "refs/heads/main"
HOOK_NAMES = ("pre-commit", "commit-msg", "pre-push")
# Where either of these is set, the hooks are left off on purpose.
NO_HOOKS_EXPECTED = ("CI", "PLAYBOOK_SETUP_CI")
HOOKS_OFF = (
    "Note: the automatic checks are off in this copy of the project. "
    "Switch them on with scripts/setup."
)
REPORT_ROW = re.compile(r"^\| (?P<id>[A-Z]+-\d+) \| (?P<tool>.*?) \| (?P<result>PASS|FAIL|SKIP) \|")
REPORT_DATE = re.compile(r"^Date: (?P<date>\d{4}-\d{2}-\d{2})", re.MULTILINE)
REPORT_SUMMARY = re.compile(r"^Result: (?P<summary>.+)$", re.MULTILINE)


def problem(path: str, what: str, fix: str) -> str:
    """One problem line in the shape every command prints."""
    return f"{path}: {what} {ARROW} {fix}"


def read_text(path: Path) -> str | None:
    """The file's text, or None when it is missing or not readable text."""
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def read_exact(path: Path) -> str | None:
    """Like read_text, but keeps line endings exactly as they are (no newline translation)."""
    try:
        with path.open(encoding="utf-8", newline="") as file:
            return file.read()
    except (OSError, UnicodeDecodeError):
        return None


def load_map(root: Path) -> tuple[dict[str, object] | None, list[str]]:
    """Read `.playbook/map.toml`; return its data, or None with the problems found."""
    text = read_text(root / MAP_FILE)
    if text is None:
        fix = "restore it from the playbook templates (templates/project/.playbook/map.toml.tmpl)"
        return None, [problem(MAP_FILE, "the folder map is missing or unreadable", fix)]
    try:
        return tomllib.loads(text), []
    except tomllib.TOMLDecodeError as error:
        what = f"the folder map is not valid TOML ({error})"
        fix = "correct the TOML syntax at the place named above"
        return None, [problem(MAP_FILE, what, fix)]


def string_list(data: dict[str, object], key: str) -> list[str]:
    value = data.get(key, [])
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]  # pyright: ignore[reportUnknownVariableType]


def map_paths(data: dict[str, object]) -> list[str]:
    """The `path` of every `[[folder]]` table."""
    folders = data.get("folder", [])
    if not isinstance(folders, list):
        return []
    paths: list[str] = []
    for folder in folders:  # pyright: ignore[reportUnknownVariableType]
        if isinstance(folder, dict):
            path = folder.get("path")  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
            if isinstance(path, str):
                paths.append(path.strip("/"))
    return paths


def subfolders(folder: Path, skip: set[str]) -> list[str]:
    if not folder.is_dir():
        return []
    return sorted(p.name for p in folder.iterdir() if p.is_dir() and p.name not in skip)


def unlisted_folders(root: Path, data: dict[str, object]) -> list[str]:
    listed = set(map_paths(data))
    ignore = set(string_list(data, "ignore"))
    lines: list[str] = []
    for name in subfolders(root, ignore):
        if name not in listed:
            what = f"the folder {name}/ is not in {MAP_FILE}"
            fix = f'add a [[folder]] table with path = "{name}" and a holds line to {MAP_FILE}'
            lines.append(problem(f"{name}/", what, fix))
    for code_root in string_list(data, "code_roots"):
        base = code_root.strip("/")
        for name in subfolders(root / base, ignore | SKIPPED_IN_CODE_ROOTS):
            if f"{base}/{name}" not in listed:
                what = f"the folder {base}/{name}/ is not in {MAP_FILE}"
                fix = f'add a [[folder]] table with path = "{base}/{name}" to {MAP_FILE}'
                lines.append(problem(f"{base}/{name}/", what, fix))
    return lines


def architecture_problems(root: Path, paths: list[str]) -> list[str]:
    text = read_text(root / ARCHITECTURE)
    if text is None:
        fix = "restore it; the full project keeps its map table there"
        return [problem(ARCHITECTURE, "the architecture document is missing", fix)]
    lines: list[str] = []
    for path in paths:
        if path not in text:
            what = f"{path} is in {MAP_FILE} but not in the document"
            fix = f'add a row for {path}/ to the "Where things live" table'
            lines.append(problem(ARCHITECTURE, what, fix))
    return lines


@dataclass(frozen=True)
class Lanes:
    """The careful list from the `[lanes]` table of the map.

    `careful` holds every key of CAREFUL_KEYS, in that order, then any unknown keys the map
    has. A key the map lacks gets an empty tuple and is named in `missing`, so
    `lanes_problems` can still report it. Patterns match paths as `matches` explains: a
    pattern ending in `/` matches everything under that folder, a pattern with no `/` matches
    a file name in any folder, and anything else is `fnmatch.fnmatchcase` on the whole path
    (`*` crosses folders).
    """

    core: tuple[str, ...]
    careful: dict[str, tuple[str, ...]]
    guard_rails: tuple[str, ...]
    confirmed_by_owner: str
    missing: tuple[str, ...] = ()


class NoLanesTableError(ValueError):
    """The map has no `[lanes]` table: it comes from a playbook before release 1.1.0."""


def lane_patterns(where: str, value: object) -> tuple[str, ...]:
    """A list of pattern strings from the map; ValueError when it is not one."""
    if not isinstance(value, list):
        raise ValueError(f"{where} must be a list of file patterns, each one a string")
    items = cast(list[object], value)
    if not all(isinstance(item, str) for item in items):
        raise ValueError(f"{where} must be a list of file patterns, each one a string")
    return tuple(str(item) for item in items)


def lanes_table(text: str) -> dict[str, object]:
    """The `[lanes]` table of the map's text; ValueError (NoLanesTableError if absent)."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f"the map is not valid TOML ({error})") from error
    table = data.get("lanes")
    if not isinstance(table, dict):
        raise NoLanesTableError("the map has no [lanes] table")
    return cast(dict[str, object], table)


def parse_lanes(text: str) -> Lanes:
    """Read the `[lanes]` table from the map's text; ValueError with a plain message if wrong."""
    lanes = lanes_table(text)
    careful = lanes.get("careful", {})
    if not isinstance(careful, dict):
        raise ValueError("[lanes.careful] must be a table")
    confirmed = lanes.get("confirmed_by_owner", "")
    if not isinstance(confirmed, str):
        raise ValueError('confirmed_by_owner must be a date in quotes, like "2026-12-14"')
    given = {
        str(key): lane_patterns(f"[lanes.careful] {key}", value)
        for key, value in cast(dict[str, object], careful).items()
    }
    padded = {key: given.get(key, ()) for key in CAREFUL_KEYS}
    padded.update(given)
    return Lanes(
        core=lane_patterns("core", lanes.get("core", [])),
        careful=padded,
        guard_rails=lane_patterns("guard_rails", lanes.get("guard_rails", [])),
        confirmed_by_owner=confirmed,
        missing=tuple(key for key in CAREFUL_KEYS if key not in given),
    )


def pattern_problem(pattern: str) -> str | None:
    """Why a pattern may not be used, or None. A pattern must stay inside the project."""
    if not pattern.strip():
        return "is empty"
    if pattern.startswith("/"):
        return "starts with /, but patterns are paths from the project root"
    if ".." in pattern.split("/"):
        return "contains .., which would leave the project"
    return None


def lanes_problems(lanes: Lanes) -> list[str]:
    """Plain-language problems with the careful list, as lines in the checker's shape."""
    lines: list[str] = []
    if lanes.confirmed_by_owner == "":
        what = (
            f"the careful list in {MAP_FILE} has not been confirmed with the owner yet: "
            "fill it in with the start-a-project skill"
        )
        lines.append(
            problem(MAP_FILE, what, "ask the owner, then set confirmed_by_owner to today's date")
        )
    else:
        try:
            date.fromisoformat(lanes.confirmed_by_owner)
        except ValueError:
            what = f"confirmed_by_owner is {lanes.confirmed_by_owner!r}, not a date"
            lines.append(problem(MAP_FILE, what, 'write it like "2026-12-14"'))
    allowed = ", ".join(CAREFUL_KEYS)
    for key in lanes.missing:
        what = f"[lanes.careful] has no {key} list"
        fix = f"add {key} = [] (an empty list means this project has none)"
        lines.append(problem(MAP_FILE, what, fix))
    for key in lanes.careful:
        if key not in CAREFUL_KEYS:
            what = f"[lanes.careful] has an unknown key {key}"
            lines.append(problem(MAP_FILE, what, f"use only these keys: {allowed}"))
    groups = {"core": lanes.core, "guard_rails": lanes.guard_rails}
    groups.update({f"[lanes.careful] {key}": value for key, value in lanes.careful.items()})
    for name, patterns in groups.items():
        for pattern in patterns:
            why = pattern_problem(pattern)
            if why is not None:
                what = f"the pattern {pattern!r} in {name} {why}"
                lines.append(
                    problem(MAP_FILE, what, "write a path from the project root, like src/pay/")
                )
    return lines


def map_lanes_problems(root: Path) -> list[str]:
    """Problems with the `[lanes]` table of the map in `root`."""
    text = read_text(root / MAP_FILE) or ""
    try:
        lanes = parse_lanes(text)
    except ValueError as error:
        fix = f"fix the [lanes] table in {MAP_FILE} (the template shows its shape)"
        return [problem(MAP_FILE, str(error), fix)]
    return lanes_problems(lanes)


def check_structure(root: Path) -> list[str]:
    data, lines = load_map(root)
    if data is None:
        return lines
    lines += map_lanes_problems(root)
    lines += unlisted_folders(root, data)
    paths = map_paths(data)
    for path in paths:
        if not (root / path).is_dir():
            what = f"{path} is in {MAP_FILE} but the folder does not exist"
            lines.append(problem(MAP_FILE, what, f"make the folder or remove its table for {path}"))
    if (root / FULL_MARKER).is_file():
        lines += architecture_problems(root, paths)
    return lines


def exact_file(root: Path, relative: str, expected: str, source: str) -> list[str]:
    actual = read_text(root / relative)
    if actual == expected:
        return []
    what = "is missing" if actual is None else "has been changed from the playbook's version"
    fix = f"restore it to exactly {source}; put rules in AGENTS.md, not here"
    return [problem(relative, what, fix)]


def gemini_problems(root: Path) -> list[str]:
    relative = ".gemini/settings.json"
    fix = 'set "context": {"fileName": ["AGENTS.md"]} in it'
    text = read_text(root / relative)
    if text is None:
        return [problem(relative, "is missing", fix)]
    try:
        data: object = json.loads(text)
    except json.JSONDecodeError:
        return [problem(relative, "is not valid JSON", fix)]
    context = data.get("context") if isinstance(data, dict) else None  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
    names = context.get("fileName") if isinstance(context, dict) else None  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
    if isinstance(names, list) and "AGENTS.md" in names:  # pyright: ignore[reportUnknownVariableType]
        return []
    return [problem(relative, "context.fileName does not include AGENTS.md", fix)]


def check_adapters(root: Path) -> list[str]:
    return [
        *exact_file(root, "CLAUDE.md", CLAUDE_MD, "the line @AGENTS.md"),
        *gemini_problems(root),
        *exact_file(
            root,
            ".agents/rules/agents-md.md",
            ANTIGRAVITY_RULE,
            "templates/project/.agents/rules/agents-md.md in the playbook",
        ),
    ]


def workflow_files(root: Path) -> list[Path]:
    folder = root / ".github" / "workflows"
    if not folder.is_dir():
        return []
    return sorted([*folder.glob("*.yml"), *folder.glob("*.yaml")])


def unpinned_uses(text: str) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        match = USES_LINE.match(line)
        if match is None:
            continue
        ref = match["ref"].strip("'\"")
        rest = match["rest"].strip()
        pinned = PINNED.fullmatch(ref) is not None and (rest == "" or rest.startswith("#"))
        if not ref.startswith("./") and not pinned:
            found.append((number, ref))
    return found


def check_workflows(root: Path) -> list[str]:
    lines: list[str] = []
    for path in workflow_files(root):
        relative = path.relative_to(root).as_posix()
        for number, ref in unpinned_uses(read_text(path) or ""):
            what = f"line {number} uses {ref}, which is not pinned to a full commit"
            fix = "end it with @ and the 40-character commit hash, then a # vX comment"
            lines.append(problem(relative, what, fix))
    return lines


def leftover_folder(folder: Path) -> bool:
    """True when `folder` holds only compiled files (`__pycache__`) or hidden entries."""
    return all(e.name in SKIPPED_IN_CODE_ROOTS or e.name.startswith(".") for e in folder.iterdir())


def swap_test_problems(adapters: Path, tests: Path, kind: str) -> list[str]:
    """One line per adapter without its stand-in or swap test, and per loose file."""
    fake, pattern = SWAP_KINDS[kind]
    lines: list[str] = []
    if not adapters.parent.is_dir():
        what = f"{adapters.parent.as_posix()} does not exist, so the adapters folder path is wrong"
        return [f"RE-6: {what} {ARROW} check the --adapters path in .playbook/checks.tsv"]
    entries = sorted(adapters.iterdir(), key=lambda p: p.name) if adapters.is_dir() else []
    for entry in entries:
        name = entry.name
        if name.startswith("."):
            continue
        if not entry.is_dir():
            if name not in SWAP_LOOSE_FILES:
                what = f"adapters/{name} is not in its own folder"
                fix = "put each adapter in its own folder, with its stand-in"
                lines.append(f"RE-6: {what} {ARROW} {fix}")
            continue
        if name.startswith("_") or name in SWAP_EXEMPT or leftover_folder(entry):
            continue
        if not (entry / fake).is_file():
            fix = f"add adapters/{name}/{fake}"
            lines.append(f"RE-6: adapter {name} has no stand-in {ARROW} {fix}")
        test = pattern.format(name=name)
        if not (tests / test).is_file():
            fix = f"add {tests.as_posix()}/{test}"
            lines.append(f"RE-6: adapter {name} has no swap tests {ARROW} {fix}")
    return lines


def run_swap_tests(adapters: Path, tests: Path, kind: str) -> int:
    """`swap-tests`: print each problem and exit 1, or say all is well and exit 0."""
    found = swap_test_problems(adapters, tests, kind)
    for line in found or ["RE-6: every adapter has its stand-in and swap tests"]:
        print(line)
    return 1 if found else 0


@dataclass(frozen=True)
class Approved:
    """One line of the what-works list. `tests` is empty when it says `none yet`."""

    feature: str
    tests: tuple[str, ...]
    approved: str


def table_cells(line: str) -> list[str]:
    """The cells of one table row. `\\|` is a bar inside a cell, not the end of one."""
    row = re.sub(r"(?<!\\)\|$", "", line.strip().removeprefix("|"))
    return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", row)]


def is_divider(line: str) -> bool:
    """Whether a line is the row of dashes that goes under a table's header."""
    return all(re.fullmatch(r":?-+:?", cell) for cell in table_cells(line))


def listed_tests(number: int, cell: str) -> tuple[str, ...]:
    """The test paths in a row's third cell; ValueError when it names none or is unclear."""
    if cell.strip("`") == NO_TESTS_YET:
        return ()
    tests = tuple(path.strip() for path in BACKTICKED.findall(cell))
    if not tests:
        raise ValueError(f"line {number} names no test in backticks and does not say none yet")
    if BETWEEN_TESTS.sub("", BACKTICKED.sub(" ", cell)):
        raise ValueError(f"line {number} has something besides test paths, each in backticks")
    return tests


def approved_row(number: int, line: str) -> Approved:
    """One row of the list; ValueError in plain words when it cannot be read."""
    cells = table_cells(line)
    if len(cells) != len(WHAT_WORKS_HEADER):
        raise ValueError(f"line {number} has {plural(len(cells), 'cell')}, not 4")
    if not cells[0]:
        raise ValueError(f"line {number} does not name its feature")
    return Approved(cells[0], listed_tests(number, cells[2]), cells[3])


def table_end(lines: Sequence[str], start: int) -> int | None:
    """The line after the table that starts here, at the next empty line; None if none does."""
    cells = table_cells(lines[start])
    under = lines[start + 1] if start + 1 < len(lines) else ""
    if "|" not in lines[start] or not is_divider(under) or len(table_cells(under)) != len(cells):
        return None
    end = start + 2
    while end < len(lines) and lines[end].strip():
        end += 1
    return end


def table_rows(text: str, wanted: Sequence[str]) -> list[tuple[int, str]]:
    """The rows of the one table in `text` with the header `wanted`, each with its line number.

    ValueError in plain words for anything it cannot read, so that no line of the list is ever
    ignored: no such table or two of them, or a row that is not in any table, such as one an
    empty line cuts off. Other tables are left alone.
    """
    lines = text.splitlines()
    header = list(wanted)
    rows: list[tuple[int, str]] | None = None
    number = 0
    while number < len(lines):
        cells = table_cells(lines[number])
        end = table_end(lines, number)
        if cells == header:
            if rows is not None:
                raise ValueError(f"line {number + 1} starts a second list, so keep only one")
            if end is None:
                raise ValueError(f"line {number + 2} is not the row of dashes a table needs")
            rows = [(n + 1, lines[n]) for n in range(number + 2, end)]
        elif end is not None:
            for n in range(number + 2, end):
                if table_cells(lines[n]) == header:
                    raise ValueError(f"line {n + 1} needs an empty line above it")
        elif lines[number].lstrip().startswith("|") or len(cells) == len(header):
            raise ValueError(
                f"line {number + 1} looks like a row of the list but is not in its table "
                "(an empty line ends a table)"
            )
        number = end or number + 1
    if rows is None:
        raise ValueError(f"it has no table with the header | {' | '.join(wanted)} |")
    return rows


def approved_features(text: str) -> list[Approved]:
    """The rows of the what-works table in `text`; an empty table is an empty list.

    ValueError in plain words when the list or one of its rows cannot be read.
    """
    return [approved_row(number, line) for number, line in table_rows(text, WHAT_WORKS_HEADER)]


def holds_test(file: Path) -> bool:
    """Whether a file has at least one test in it."""
    pattern = TEST_IN.get(file.suffix)
    return pattern is not None and pattern.search(read_text(file) or "") is not None


def folder_holds_test(root: Path, folder: str) -> bool:
    """Whether a test file in the folder has a test. Installed and hidden folders inside it do
    not count, nor do links: git reports a change to the file a link leads to, not to the link.
    """
    for file in (root / folder).rglob("*"):
        inside = file.relative_to(root / folder).parts
        skipped = file.is_symlink() or any(p == "node_modules" or p[0] == "." for p in inside)
        if not skipped and is_test_file(file.relative_to(root).as_posix()) and holds_test(file):
            return True
    return False


def spelled_as_on_disk(root: Path, parts: Sequence[str]) -> bool:
    """Whether each part is a real name on disk. A disk that ignores capitals, as a Mac's does,
    opens `Tests/` for `tests/`, but git does not take them for the same."""
    folders = [root.joinpath(*parts[:n]) for n in range(len(parts))]
    return all(part in os.listdir(folder) for folder, part in zip(folders, parts, strict=True))


def listed_path_problem(root: Path, path: str) -> tuple[str, str] | None:
    """Why git would not know a listed path by this name, or None. It must be there."""
    parts = path.removesuffix("/").split("/")
    top, target = root.resolve(), (root / path).resolve()
    if any(part in ("", ".", "..") for part in parts) or not target.is_relative_to(top):
        fix = "write its path from the project's top folder, like tests/test_prices.py"
        return "which is not a path inside the project", fix
    if not ((root / path).is_dir() if path.endswith("/") else (root / path).exists()):
        return "which does not exist", "fix the path or restore the test"
    if not spelled_as_on_disk(root, parts):
        return "which has other capital letters on disk", "write it exactly as it is on disk"
    real = target.relative_to(top).as_posix() + ("/" if target.is_dir() else "")
    if real.removesuffix("/") != "/".join(parts):
        return "which is a link to another place", f"write its real path, {real}"
    return None


def listed_test_problem(root: Path, path: str) -> tuple[str, str] | None:
    """What is wrong with one listed test and how to fix it, or None."""
    wrong = listed_path_problem(root, path)
    if wrong is not None:
        return wrong
    folder = path.endswith("/")
    if not folder and (root / path).is_dir():
        return "which is a folder", "end it with / to name every test in it"
    if not folder and not is_test_file(path):
        return "which is not a test file", "name the file that holds its tests"
    if not (folder_holds_test(root, path) if folder else holds_test(root / path)):
        return "which has no tests in it", "add a test there, or name the file that has them"
    return None


def has_date(text: str) -> bool:
    """Whether the text holds a real date, written YYYY-MM-DD."""
    for found in APPROVAL_DATE.findall(text):
        try:
            date.fromisoformat(found)
        except ValueError:
            continue
        return True
    return False


def check_what_works(root: Path) -> tuple[list[str], list[str]]:
    """The problems with the what-works list, then the features with no tests yet."""
    text = read_text(root / WHAT_WORKS)
    if text is None:
        what = f"{WHAT_WORKS} is missing"
        return [problem("RE-7", what, "add it (copy the one playbook init writes)")], []
    try:
        features = approved_features(text)
    except ValueError as error:
        what = f"{WHAT_WORKS} cannot be read: {error}"
        return [problem("RE-7", what, f"write each feature as {WHAT_WORKS_ROW}")], []
    lines: list[str] = []
    for item in features:
        for path in item.tests:
            wrong = listed_test_problem(root, path)
            if wrong is not None:
                lines.append(problem("RE-7", f"{item.feature} names {path}, {wrong[0]}", wrong[1]))
        if not has_date(item.approved):
            fix = "add the date the owner approved it, like 2026-12-14"
            lines.append(problem("RE-7", f"{item.feature} has no approval date", fix))
    return lines, [item.feature for item in features if not item.tests]


def run_what_works(root: Path) -> int:
    """`what-works`: print each problem and exit 1, or say how the list stands and exit 0."""
    problems, untested = check_what_works(root)
    if problems:
        print("\n".join(problems))
        return 1
    if untested:
        print(f"RE-7: no tests yet for: {', '.join(untested)}")
    elif approved_features(read_text(root / WHAT_WORKS) or ""):
        print("RE-7: every approved feature has its tests")
    else:
        print("RE-7: no approved features yet")
    return 0


@dataclass(frozen=True)
class Decided:
    """One line of the libraries list: what it names, what checks it, and when it was decided."""

    names: tuple[str, ...]
    checked_by: str
    decided: str


def same_name(name: str) -> str:
    """A name as it is compared: package registries take `Foo_Bar` and `foo-bar` for the same."""
    return re.sub(r"[-_.]+", "-", name.strip()).lower()


def plain_words(cell: str) -> str:
    """A cell as it reads: without bold, code marks or line breaks, in small letters."""
    return re.sub(r"<br\s*/?>|&nbsp;|[*_`~]", " ", cell).strip().lower()


def is_answer(cell: str) -> bool:
    """Whether a cell says something. `No good tool` needs what is done instead, in words."""
    words = plain_words(cell)
    gap = NO_GOOD_TOOL.match(words)
    if gap is not None:
        words = words[gap.end() :]
        if len(words.split()) < 3:
            return False
    bare = words.strip(" .:;,!?-–—")
    return len(bare) > 1 and bare not in NO_ANSWER and PUT_OFF.match(bare) is None


def decided_row(number: int, line: str) -> Decided:
    """One row of the libraries list; ValueError in plain words when an answer is missing."""
    cells = table_cells(line)
    if len(cells) != len(LIBRARIES_HEADER):
        raise ValueError(f"line {number} has {plural(len(cells), 'cell')}, not 5")
    names = tuple(name.strip() for name in BACKTICKED.findall(cells[0]))
    if not names:
        raise ValueError(f"line {number} names nothing in backticks, like `react`")
    for title, cell in zip(LIBRARIES_HEADER[1:4], cells[1:4], strict=True):
        if not is_answer(cell):
            more = ": say what you do instead" if NO_GOOD_TOOL.match(plain_words(cell)) else ""
            raise ValueError(f'line {number} ({names[0]}) has no answer under "{title}"{more}')
    if not has_date(cells[4]) and cells[4].lower() != AT_THE_START:
        raise ValueError(f"line {number} ({names[0]}) has no date, like 2027-01-31")
    return Decided(names, cells[2], cells[4].lower())


def npm_names(text: str) -> set[str]:
    data: object = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("it is not a list of settings")
    found: set[str] = set()
    for group in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
        for name, version in as_table(as_table(data).get(group)).items():
            if not str(version).startswith(NOT_INSTALLED_HERE):
                found.add(name)
    return found


def as_table(value: object) -> dict[str, object]:
    """A TOML or JSON table, or an empty one when it is anything else."""
    return {str(key): item for key, item in value.items()} if isinstance(value, dict) else {}


def python_name(line: str) -> str | None:
    """The package a requirement names: `Foo[x]>=1; python_version > "3"` is Foo."""
    found = re.match(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?", line.strip())
    return found[0] if found else None


def requirement_names(lines: object) -> set[str]:
    texts = [line for line in lines if isinstance(line, str)] if isinstance(lines, list) else []
    return {name for name in map(python_name, texts) if name is not None}


def pyproject_names(text: str) -> set[str]:
    data: dict[str, object] = tomllib.loads(text)
    project, tool = as_table(data.get("project")), as_table(data.get("tool"))
    found = requirement_names(project.get("dependencies"))
    groups = [project.get("optional-dependencies"), data.get("dependency-groups")]
    for group in groups:
        for lines in as_table(group).values():
            found |= requirement_names(lines)
    poetry = as_table(tool.get("poetry"))
    tables = [poetry, *map(as_table, as_table(poetry.get("group")).values())]
    for table in tables:
        for key in ("dependencies", "dev-dependencies"):
            packages = as_table(table.get(key)).items()
            found |= {n for n, v in packages if "path" not in as_table(v)} - {"python"}
    uv = as_table(tool.get("uv"))
    found |= requirement_names(uv.get("dev-dependencies"))
    for lines in as_table(as_table(tool.get("pdm")).get("dev-dependencies")).values():
        found |= requirement_names(lines)
    for env in as_table(as_table(tool.get("hatch")).get("envs")).values():
        for key in ("dependencies", "extra-dependencies"):
            found |= requirement_names(as_table(env).get(key))
    pixi = as_table(tool.get("pixi"))
    found |= (
        set(as_table(pixi.get("dependencies"))) | set(as_table(pixi.get("pypi-dependencies")))
    ) - {"python"}
    own = as_table(uv.get("sources"))
    local = {n for n, where in own.items() if as_table(where).keys() & {"path", "workspace"}}
    return {name for name in found if same_name(name) not in set(map(same_name, local))}


def requirements_names(text: str) -> set[str]:
    """The packages of a requirements file. One that comes from an address is named by its `egg`,
    or else by the last part of the address."""
    found: set[str] = set()
    for raw in text.splitlines():
        line = re.sub(r"(^|\s)#.*$", "", raw).strip()
        line = re.sub(r"^(-e|--editable)[\s=]+", "", line)
        if not line or line[0] in "-./":
            continue
        address = re.match(r"(?:[a-z]+\+)?[a-z]+://\S+", line)
        if address is None:
            found |= requirement_names([line])
            continue
        egg = re.search(r"[#&]egg=([A-Za-z0-9._-]+)", line)
        last = re.split(r"[@#?]", address[0].split("://", 1)[1].split("/", 1)[-1])[0]
        name = last.rstrip("/").rsplit("/", 1)[-1].removesuffix(".git")
        found.add(egg[1] if egg else re.split(r"-\d|\.(?:zip|tar|whl)", name)[0])
    return found


def included_files(path: str, text: str) -> set[str]:
    """Other files a Python package file takes its packages from, as paths from the root."""
    names = re.findall(r"^\s*(?:-r|--requirement)[\s=]+(\S+)", text, re.MULTILINE)
    if path.endswith("pyproject.toml"):
        setuptools = as_table(as_table(tomllib.loads(text).get("tool")).get("setuptools"))
        dynamic = as_table(setuptools.get("dynamic"))
        tables = [dynamic.get("dependencies")]
        tables += as_table(dynamic.get("optional-dependencies")).values()
        for table in tables:
            files = as_table(table).get("file")
            names += [files] if isinstance(files, str) else string_list({"file": files}, "file")
    folder = posixpath.dirname(path)
    return {posixpath.normpath(posixpath.join(folder, name)) for name in names}


def go_names(text: str) -> set[str]:
    found: set[str] = set()
    inside = False
    for raw in text.splitlines():
        line, _, comment = (part.strip() for part in raw.partition("//"))
        words = line.replace("(", " ( ").split()
        if words[:2] == ["require", "("]:
            inside, words = True, words[2:]
        elif words[:1] == ["require"]:
            words = words[1:]
        elif not inside:
            continue
        if words[:1] == [")"]:
            inside = False
        elif words and comment != "indirect":
            found.add(words[0].strip('"'))
    return found


def cargo_names(text: str) -> set[str]:
    data: dict[str, object] = tomllib.loads(text)
    tables = [data, as_table(data.get("workspace"))]
    tables += [as_table(target) for target in as_table(data.get("target")).values()]
    found: set[str] = set()
    for table in tables:
        for key in ("dependencies", "dev-dependencies", "build-dependencies"):
            for name, value in as_table(table.get(key)).items():
                if "path" not in as_table(value):
                    found.add(name)
    return found


def composer_names(text: str) -> set[str]:
    data = as_table(json.loads(text))
    names = {name for key in ("require", "require-dev") for name in as_table(data.get(key))}
    return {name for name in names if "/" in name}  # The others are PHP itself and its parts.


def gem_names(text: str) -> set[str]:
    return set(re.findall(r"^\s*gem\s*\(?\s*[\"']([^\"']+)[\"']", text, re.MULTILINE))


PACKAGE_READERS: dict[str, Callable[[str], set[str]]] = {
    "package.json": npm_names,
    "pyproject.toml": pyproject_names,
    "go.mod": go_names,
    "Cargo.toml": cargo_names,
    "composer.json": composer_names,
    "Gemfile": gem_names,
    "gems.rb": gem_names,
}


def package_reader(path: str) -> Callable[[str], set[str]] | None:
    if REQUIREMENTS.fullmatch(path) and not path.startswith("docs/"):
        return requirements_names
    return PACKAGE_READERS.get(path.rsplit("/", 1)[-1])


def loaded_names(text: str) -> set[str]:
    """What a page or script loads from a web address: the package's name, or the address."""
    found: set[str] = set()
    text = re.sub(r"/\*.*?\*/|(?:^|(?<=\s))//[^\n]*", "", text, flags=re.DOTALL)
    for groups in LOADED.findall(re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)):
        address = next(part for part in groups if part)
        package = PACKAGE_ADDRESS.match(address)
        found.add(package[1] if package else address.split("/", 1)[0].split("?", 1)[0])
    return found


def script_names(text: str) -> set[str]:
    """The packages a single Python script lists in its own first lines (`# /// script`)."""
    block = SCRIPT_PACKAGES.search(text)
    if block is None:
        return set()
    lines = [line.removeprefix("#").removeprefix(" ") for line in block[1].splitlines()]
    return requirement_names(tomllib.loads("\n".join(lines)).get("dependencies"))


def project_files(root: Path) -> list[str]:
    """The project's own files: what git knows or would add, or every file when git can't say."""
    try:
        listed = git(root, "ls-files", "-co", "--exclude-standard", "-z")
    except LaneUnknownError:
        listed = None
    if (root / ".git").exists() and listed is not None and listed.returncode == 0:
        names = {os.fsdecode(name) for name in listed.stdout.split(b"\0") if name}
        return sorted(name for name in names if (root / name).is_file())
    found: list[str] = []
    for folder, folders, files in os.walk(root):
        folders[:] = [
            f
            for f in folders
            if f == ".github" or (f not in INSTALLED_FOLDERS and not f.startswith("."))
        ]
        found += [(Path(folder) / file).relative_to(root).as_posix() for file in files]
    return sorted(found)


def language_of(path: str, first_line: str = "") -> str | None:
    """The language of a file; its ending when this script does not know it; None when the file
    is not code. A file without an ending is known by its first line."""
    name = path.rsplit("/", 1)[-1]
    if re.fullmatch(
        r"(.+\.)?([Dd]ocker|[Cc]ontainer)file(\..+)?|(docker-)?compose(\..+)?\.ya?ml", name
    ):
        return "Docker"
    if name in KNOWN_BY_NAME:
        return KNOWN_BY_NAME[name]
    if name.endswith((".mk", ".cmake")):
        return "Make" if name.endswith(".mk") else "CMake"
    end = os.path.splitext(name)[1].lower()
    started = FIRST_LINE.match(first_line)
    if end in ("", ".") or end[1:].isdigit():
        return STARTED_BY.get(started[1].lower(), started[1]) if started else None
    return LANGUAGE_OF.get(end) or (None if end in NOT_CODE else end)


@dataclass
class InUse:
    """What a project uses: each name with the files it was found in, and what could not be read."""

    found: dict[str, list[str]]
    unread: list[str]
    problems: list[str]


def read_file(root: Path, path: str) -> str:
    """A text file, with or without the mark some Windows tools put first."""
    return (root / path).read_text(encoding="utf-8-sig")


def own_packages(root: Path, paths: Sequence[str]) -> set[str]:
    """The names of the project's own npm packages: one may use another."""
    found: set[str] = set()
    for path in paths:
        if path.rsplit("/", 1)[-1] == "package.json":
            try:
                name = as_table(json.loads(read_file(root, path))).get("name")
            except (OSError, ValueError, RecursionError):
                continue  # in_use() reports it.
            if isinstance(name, str):
                found.add(name)
    return found


def names_in(root: Path, path: str, used: InUse) -> set[str]:
    """The libraries one file names, and its language."""
    name = path.rsplit("/", 1)[-1]
    reader = package_reader(path)
    if reader is not None:
        return reader(read_file(root, path))
    folder = (root / path).parent
    alone = name in LOCKED and not any((folder / own).is_file() for own in LOCKED[name])
    if alone or UNREAD_PACKAGES.fullmatch(name):
        used.unread.append(path)
        return {name}
    found: set[str] = {name} if COPIED_LIBRARY.fullmatch(name) else set()
    text = ""
    if os.path.splitext(name)[1].lower() not in NOT_CODE:
        # Enough of a big file, and as much as can be read of one in another alphabet.
        with (root / path).open(encoding="utf-8-sig", errors="replace") as file:
            text = file.read(BIGGEST_READ)
    language = language_of(path, text.partition("\n")[0])
    if language is not None:
        found.add(language)
    if language in PAGE_LANGUAGES and name not in found:
        found |= loaded_names(text)
    if language == "Python":
        found |= script_names(text)
    return found


def in_use(root: Path) -> InUse:
    """Go through the project's own files: the kit's, hidden and borrowed ones aside."""
    data, _ = load_map(root)
    borrowed = string_list(data or {}, "borrowed")
    used = InUse({}, [], [])
    paths = [
        path
        for path in project_files(root)
        if path not in KIT_SCRIPTS
        and path.rsplit("/", 1)[-1] not in WRITTEN_BY_TOOLS
        and not any(matches(path, pattern) for pattern in borrowed)
    ]
    if any(GITHUB_WORKFLOW.fullmatch(path) for path in paths):
        where = [path for path in paths if GITHUB_WORKFLOW.fullmatch(path)]
        used.found["GitHub Actions"] = where
    own = own_packages(root, paths)
    todo = [path for path in paths if not any(part[0] == "." for part in path.split("/"))]
    seen = {path for path in todo if package_reader(path) is not None}
    for path in todo:
        try:
            names = names_in(root, path, used)
            if REQUIREMENTS.fullmatch(path) or path.endswith("pyproject.toml"):
                more = included_files(path, read_file(root, path))
                while more:  # One of these can take packages from yet another file.
                    other = more.pop()
                    if other in seen or other.startswith("../") or not (root / other).is_file():
                        continue
                    seen.add(other)
                    text = read_file(root, other)
                    more |= included_files(other, text)
                    for name in requirements_names(text):
                        used.found.setdefault(name, []).append(other)
        except (OSError, ValueError, RecursionError) as error:
            fix = "fix the file, or leave it out with `borrowed` in .playbook/map.toml if it is not"
            used.problems.append(
                problem(path, f"cannot be read: {error}", f"{fix} your project's own")
            )
            continue
        for name in names - (own if path.endswith("package.json") else set()):
            used.found.setdefault(name, []).append(path)
    return used


def and_list(names: Sequence[str]) -> str:
    """Names in backticks, as a person would write them: `a`, `b` and `c`."""
    quoted = [f"`{name}`" for name in names]
    return quoted[0] if len(quoted) == 1 else f"{', '.join(quoted[:-1])} and {quoted[-1]}"


def undecided(used: InUse, rows: Sequence[Decided]) -> list[str]:
    """One problem for each file that uses something the list does not name."""
    known = {same_name(name) for row in rows for name in row.names}
    by_file: dict[str, list[str]] = {}
    for name in sorted(used.found, key=str.lower):
        if same_name(name) not in known:
            by_file.setdefault(used.found[name][0], []).append(name)
    lines: list[str] = []
    for path, names in sorted(by_file.items()):
        if path in used.unread:
            what = f"is a list of packages this check can't read, and {LIBRARIES} doesn't name it"
            fix = f"add a line for each library in it, and one for `{names[0]}` itself: {DECIDE}"
            lines.append(problem(path, what, fix))
        elif names[0].startswith("."):
            what = f"ends in `{names[0]}`, which this check doesn't know"
            lines.append(problem(path, what, f"say what it is: {DECIDE}"))
        else:
            it = "it" if len(names) == 1 else "them"
            what = f"uses {and_list(names)}, and nobody has decided what checks {it}"
            lines.append(problem(path, what, DECIDE))
    return lines


def check_libraries(root: Path) -> tuple[list[str], list[str]]:
    """The problems with the libraries list, then what a person should know when it has none."""
    text = read_text(root / LIBRARIES)
    if text is None:
        what = "is missing, so nobody can see what checks the languages and libraries in use"
        used = in_use(root)
        missing = problem(LIBRARIES, what, f"copy the one playbook init writes, then {DECIDE}")
        return [missing, *used.problems, *undecided(used, [])], []
    try:
        rows = [decided_row(n, line) for n, line in table_rows(text, LIBRARIES_HEADER)]
    except ValueError as error:
        fix = f"write each one as {LIBRARIES_ROW}"
        return [problem(LIBRARIES, f"cannot be read: {error}", fix)], []
    used = in_use(root)
    problems = used.problems + undecided(used, rows)
    if problems:
        return problems, []
    here = {same_name(name) for name in used.found}
    notes: list[str] = []
    gaps = [
        name
        for row in rows
        if NO_GOOD_TOOL.match(plain_words(row.checked_by))
        for name in row.names
    ]
    if gaps:
        notes.append(f"no good tool for {and_list(gaps)}: {LIBRARIES} says what is done instead")
    # A ready-made set names what its setup will install, so its lines can be ahead of the files.
    dated = [row for row in rows if row.decided != AT_THE_START]
    gone = [name for row in dated for name in row.names if same_name(name) not in here]
    if gone and not used.unread:
        notes.append(
            f"{and_list(gone)} {'is' if len(gone) == 1 else 'are'} in {LIBRARIES} but not in the "
            "files. A service, such as payments or email, stays on the list. A library you took "
            "out can go"
        )
    return [], notes or [
        f"every language and library has its checks decided ({len(here)})"
        if here
        else "no languages or libraries yet"
    ]


def undecided_names(root: Path) -> list[str]:
    """Each name the list does not have, a tab, and the first file that uses it."""
    text = read_text(root / LIBRARIES)
    rows = [] if text is None else table_rows(text, LIBRARIES_HEADER)
    known = {same_name(n) for _, line in rows for n in BACKTICKED.findall(table_cells(line)[0])}
    found = in_use(root).found
    names = [name for name in sorted(found, key=str.lower) if same_name(name) not in known]
    return [f"{name}\t{found[name][0]}" for name in names]


def run_libraries(root: Path, undecided_only: bool = False) -> int:
    """`libraries`: print each problem and exit 1, or say how the list stands and exit 0.
    `--undecided` prints only the names nobody has decided on, for `playbook suggest`."""
    if undecided_only:
        try:
            names = undecided_names(root)
        except ValueError as error:
            print(problem(LIBRARIES, f"cannot be read: {error}", f"write each as {LIBRARIES_ROW}"))
            return 1
        print("".join(f"{name}\n" for name in names), end="")
        return 0
    problems, notes = check_libraries(root)
    print("\n".join(problems or [f"EN-8: {note}" for note in notes]))
    return 1 if problems else 0


def message_lines(text: str) -> list[str]:
    """The message without git's `#` comment lines or trailing blank lines."""
    lines = [line for line in text.splitlines() if not line.startswith("#")]
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


def last_paragraph(lines: list[str]) -> list[str]:
    paragraph: list[str] = []
    for line in reversed(lines):
        if not line.strip():
            break
        paragraph.append(line)
    return paragraph


def message_problems(text: str, trailer: bool = True) -> list[tuple[str, str]]:
    """(what is wrong, how to fix it) for a message; with `trailer` False, the first line only."""
    lines = message_lines(text)
    found: list[tuple[str, str]] = []
    if not lines or COMMIT_SUBJECT.match(lines[0]) is None:
        what = "the first line is not in the form type(scope): summary"
        fix = "start with feat, fix, docs, style, refactor, perf, test, build, ci, chore or revert"
        found.append((what, fix))
    has_trailer = any(COMMIT_TRAILER.fullmatch(line.rstrip()) for line in last_paragraph(lines))
    if trailer and not has_trailer:
        what = "the Built-with trailer is missing from the last paragraph"
        fix = "add a last line such as Built-with: claude (or codex, gemini, antigravity, human)"
        found.append((what, fix))
    return found


def check_commit_msg(file: Path, trailer: bool = True) -> list[str]:
    """The message's problems; with `trailer` False, only the first line is checked."""
    text = read_text(file)
    name = str(file)
    if text is None:
        return [problem(name, "the commit message file cannot be read", "give git's message file")]
    return [problem(name, what, fix) for what, fix in message_problems(text, trailer)]


def check_pre_push(remote_branch: str | None) -> list[str]:
    """Refuse a push to `main`. `remote_branch` is the ref pre-commit names (refs/heads/...)."""
    if remote_branch != PROTECTED_BRANCH:
        return []
    what = "this push goes to main, and changes reach main only through a pull request"
    fix = "push a branch instead, open a pull request and merge it with scripts/merge"
    return [problem("git push", what, fix)]


def report_rows(text: str) -> list[tuple[str, str, str]]:
    """(question ID, tool, PASS/FAIL/SKIP) for each row of a check report, in order."""
    rows: list[tuple[str, str, str]] = []
    for line in text.splitlines():
        match = REPORT_ROW.match(line)
        if match is not None:
            rows.append((match["id"], match["tool"], match["result"]))
    return rows


def overall(results: list[str]) -> str:
    """One result for a question: FAIL if any check failed, else PASS if any passed, else SKIP."""
    for word in ("FAIL", "PASS"):
        if word in results:
            return word
    return "SKIP"


def results_text(date: str, summary: str, rows: list[tuple[str, str, str]]) -> str:
    """The new body of the results block: the date, the totals and one row per question."""
    by_question: dict[str, list[tuple[str, str]]] = {}
    for qid, tool, result in rows:
        by_question.setdefault(qid, []).append((tool, result))
    lines = [
        "",
        f"Last run of `scripts/check`: {date}. {summary}.",
        "",
        "| ID | Result | Checks |",
        "|---|---|---|",
    ]
    for qid, checks in by_question.items():
        detail = ", ".join(f"{tool} {result}" for tool, result in checks)
        lines.append(f"| {qid} | {overall([r for _, r in checks])} | {detail} |")
    return "\n".join(lines) + "\n\n"


def parse_report(report: Path) -> tuple[str | None, list[str]]:
    """The results block body built from `report`, or None with the problems found."""
    name = str(report)
    text = read_text(report)
    if text is None:
        return None, [problem(name, "the report cannot be read", "run scripts/check first")]
    rows = report_rows(text)
    if not rows:
        return None, [problem(name, "the report holds no results", "run scripts/check again")]
    date = REPORT_DATE.search(text)
    if date is None:
        fix = "run scripts/check again; its report starts with the date"
        return None, [problem(name, "the report has no Date: line", fix)]
    summary = REPORT_SUMMARY.search(text)
    totals = summary["summary"] if summary is not None else f"{len(rows)} checks"
    return results_text(date["date"], totals, rows), []


def rewrite_block(
    root: Path, block: re.Pattern[str], name: str, body_for: Callable[[str], str]
) -> list[str]:
    """Replace the body of one marked block of docs/QUALITY.md with `body_for(old body)`.

    `body_for` works with plain newlines; the file keeps its own line endings.
    """
    text = read_exact(root / QUALITY)
    if text is None:
        fix = "restore it from the playbook templates"
        return [problem(QUALITY, "is missing or unreadable", fix)]
    match = block.search(text)
    if match is None:
        what = f"the <!-- {name} --> and <!-- /{name} --> markers are missing"
        fix = "put the two markers back from the playbook templates, each on its own line"
        if name == "results":
            fix = "put the two markers back at the end of the file, each on its own line"
        return [problem(QUALITY, what, fix)]
    eol = match["eol"]
    body = body_for(match["body"].replace(eol, "\n")).replace("\n", eol)
    new = text[: match.start("body")] + body + text[match.end("body") :]
    if new != text:
        with (root / QUALITY).open("w", encoding="utf-8", newline="") as file:
            file.write(new)
    return []


def record_results(root: Path, report: Path) -> list[str]:
    """Rewrite only the results block of docs/QUALITY.md from a check report."""
    body, problems = parse_report(report)
    if body is None:
        return problems
    return rewrite_block(root, RESULTS, "results", lambda _old: body)


def notes_text(old: str, qid: str, text: str) -> str:
    """The notes block body with the note for `qid` put in place of any earlier one."""
    note = f"- {qid}: {text}"
    notes = [line for line in old.splitlines() if line.startswith("- ")]
    kept = [line if not line.startswith(f"- {qid}: ") else note for line in notes]
    if note not in kept:
        kept.append(note)
    return "\n" + "\n".join(kept) + "\n\n"


def record_note(root: Path, qid: str, text: str) -> list[str]:
    """Write one note, for question `qid`, into the notes block of docs/QUALITY.md."""
    if QUESTION_ID.fullmatch(qid) is None:
        return [problem(QUALITY, f"{qid!r} is not a question ID", "give an ID such as EN-6")]
    if not text.strip() or any(char in text for char in "\r\n"):
        return [problem(QUALITY, "a note must be one line of text", "give the note on one line")]
    return rewrite_block(root, NOTES, "notes", lambda old: notes_text(old, qid, text.strip()))


# A test run's results file (rulings R39 and R40): the proof that the run finished and that
# every test in it ran. A test can end the run early (os._exit, pytest.exit, process.exit) or
# bend how it ends (atexit, process.on, process.exitCode), so the run's exit code alone
# proves nothing; its results file and pytest's count of the tests before the run do.
STOP_FIX = (
    "find the test that ends the run early (for example one that calls os._exit, sys.exit, "
    "pytest.exit or process.exit) and take that call out"
)
BEND_FIX = (
    "fix the failing tests, then find the test that changes how the run ends (for example "
    "one that uses atexit, process.on or process.exitCode) and take that out"
)
COUNT_FIX = (
    "run `pytest --collect-only -q --color=no` and check that its last line gives a count "
    "(colour codes, or an extra -q in the pytest settings' addopts, can hide it); if the run "
    "stops before that line, find the test that ends it early (for example one that calls "
    "os._exit, sys.exit or pytest.exit) and take that call out"
)
REPORT_ROOTS = ("testsuites", "testsuite")
# Terminal colour codes (ESC [ … letter), which FORCE_COLOR=1 or PY_COLORS=1 make pytest
# print even into a file (pytest 9.2.0, _pytest/_io/terminalwriter.py, should_do_markup).
COLOUR_CODE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
# The one summary line of `pytest --collect-only -q` (pytest 9.2.0, _pytest/terminal.py,
# _build_collect_only_summary_stats_line and format_session_duration): "N test(s)
# collected", "N/M tests collected (K deselected)" or "no tests collected", maybe ", N
# error(s)", then " in 0.12s" or " in 75.00s (0:01:15)". The whole line must match: `-q`
# prints each test's ID on a line of its own, and an ID can hold any text.
COLLECTED = re.compile(
    r"(?:=+ )?(?:(?P<count>\d+)(?:/\d+)? tests? collected|no tests collected)"
    r"(?: \(\d+ deselected\))?(?:, \d+ errors?)? in \d+\.\d\ds(?: \([\d:]+\))?(?: =+)?"
)


@dataclass(frozen=True)
class RunRecord:
    """What a test results file records: its tests, the failed ones, the ones stopped before
    they finished or never started, and errors outside any test."""

    tests: int
    failed: int = 0
    unfinished: int = 0
    errors: int = 0


def plural(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def read_results(results: Path) -> tuple[bytes | None, str]:
    """The bytes of a results file, or None and why there are none."""
    try:
        data = results.read_bytes()
    except OSError:
        return None, "no test results were written"
    if not data.strip():
        return None, "its test results file is empty"
    return data, ""


def junit_record(data: bytes) -> tuple[RunRecord | None, str]:
    """A JUnit XML report (pytest, Playwright): the sum of each `testsuite`'s `tests` count
    and the test cases holding a `failure` or `error`. No `testsuite` at all is no tests."""
    try:
        # The test tool on this computer wrote it, for this run, into a new empty folder.
        report = ElementTree.fromstring(data)  # noqa: S314
    except ElementTree.ParseError:
        return None, "its test results file could not be read"
    if report.tag not in REPORT_ROOTS:
        return None, "its test results file is not a test report"
    counts = [suite.get("tests", "") for suite in report.iter("testsuite")]
    if not all(count.isdigit() for count in counts):
        return None, "its test results file could not be read"
    cases = report.iter("testcase")
    failed = [c for c in cases if c.find("failure") is not None or c.find("error") is not None]
    return RunRecord(sum(int(count) for count in counts), len(failed)), ""


def json_tests(value: object) -> list[dict[str, object]]:
    """Every test entry in a Playwright JSON report's suites: each holds `expectedStatus`."""
    if isinstance(value, list):
        return [test for item in cast(list[object], value) for test in json_tests(item)]
    if not isinstance(value, dict):
        return []
    entry = cast(dict[str, object], value)
    if "expectedStatus" in entry:
        return [entry]
    return [test for item in entry.values() for test in json_tests(item)]


def unfinished(test: Mapping[str, object]) -> bool:
    """A Playwright test that was stopped ("interrupted") or never started: no results, or
    only skipped ones although the test was not marked to be skipped (Playwright 1.65.2,
    computeTestCaseOutcome in packages/playwright/src/isomorphic/teleReceiver.ts)."""
    results = test.get("results")
    items = cast(list[object], results) if isinstance(results, list) else []
    statuses = [cast(dict[str, object], r).get("status") for r in items if isinstance(r, dict)]
    skipped = test.get("status") == "skipped" and test.get("expectedStatus") != "skipped"
    return not statuses or "interrupted" in statuses or skipped


def json_record(data: bytes) -> tuple[RunRecord | None, str]:
    """A Playwright JSON report: its tests, those whose status is "unexpected", those stopped
    or never started, and the errors outside any test."""
    try:
        report: object = json.loads(data)
    except ValueError:
        return None, "its test results file could not be read"
    if not isinstance(report, dict) or "suites" not in report:
        return None, "its test results file is not a test report"
    found = cast(dict[str, object], report)
    tests = json_tests(found["suites"])
    errors = found.get("errors")
    return RunRecord(
        len(tests),
        sum(1 for test in tests if test.get("status") == "unexpected"),
        sum(1 for test in tests if unfinished(test)),
        len(cast(list[object], errors)) if isinstance(errors, list) else 0,
    ), ""


def tests_collected(collected: Path) -> int | None:
    """The count in `pytest --collect-only -q` output, with any colour codes taken out; None
    unless there is exactly one."""
    text = read_text(collected) or ""
    lines = (COLOUR_CODE.sub("", line).strip() for line in text.splitlines())
    found = [match for match in map(COLLECTED.fullmatch, lines) if match]
    if len(found) != 1:
        return None
    return int(found[0]["count"] or 0)


def collected_problem(record: RunRecord, collected: Path) -> tuple[str, str] | None:
    """Whether fewer tests ran than pytest found before the run."""
    count = tests_collected(collected)
    if count is None:
        why = "pytest gave no count of the tests before the run, so there is no telling "
        return why + "whether every test ran", COUNT_FIX
    if record.tests < count:
        what = f"the test results record {plural(record.tests, 'test')}, but pytest found "
        return what + f"{count} before the run, so {count - record.tests} never ran", STOP_FIX
    return None


def record_problem(record: RunRecord, collected: Path | None) -> tuple[str, str] | None:
    """What is wrong with a finished run's record, as (what is wrong, how to fix it)."""
    if record.tests == 0:
        return "the test run finished without running any tests", f"add a test, or {STOP_FIX}"
    if record.unfinished:
        noun = "test was" if record.unfinished == 1 else "tests were"
        return f"{record.unfinished} {noun} stopped or never ran", STOP_FIX
    found = None if collected is None else collected_problem(record, collected)
    if found is not None:
        return found
    said = "but the test run said all passed"
    if record.failed:
        return f"the test results show {plural(record.failed, 'failed test')}, {said}", BEND_FIX
    if record.errors:
        what = f"the test results show {plural(record.errors, 'error')} outside the tests"
        return f"{what}, {said}", BEND_FIX
    return None


def check_test_results(qid: str, results: Path, collected: Path | None = None) -> list[str]:
    """`test-results`: the run that should have written `results` finished, ran at least one
    test, stopped none, ran as many as pytest found in `collected`, and none failed.

    `results` is Playwright's JSON report when its name ends in `.json`, else JUnit XML.
    """
    data, why = read_results(results)
    record: RunRecord | None = None
    if data is not None:
        reader = json_record if results.suffix == ".json" else junit_record
        record, why = reader(data)
    if record is None:
        return [problem(qid, f"the test run stopped before it finished ({why})", STOP_FIX)]
    found = record_problem(record, collected)
    return [] if found is None else [problem(qid, *found)]


# The lane check: which lane a change takes (quick, normal or careful) and why.
QUICK_MAX_LINES = 50
AREA_REVIEW_LINES = 150
LANES_IN_ORDER: tuple[str, ...] = ("quick", "normal", "careful")
# Always careful, in every project: the checks, the CI setup, the hooks and the AI rules.
# A name with no "/" is that file in any folder. Some are the kit's own scripts, CI, map and
# hooks (.pre-commit-config.yaml). Some are what the AI tools and reviewers read (AGENTS.md,
# CLAUDE.md, GEMINI.md, the AI tools' folders, the review notes and checklist). Some say how
# git or the kit treats the project (.gitattributes, .playbook-version). The rest are
# settings or ignore files that one of the kit's checks reads, often before or instead of the
# one the project keeps, so a new copy could switch the check off or change what it measures.
GUARD_RAILS: tuple[str, ...] = (
    "scripts/",
    ".github/",
    ".playbook/",
    ".pre-commit-config.yaml",
    ".playbook-version",
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    ".gemini/",
    ".claude/",
    ".codex/",
    ".agents/",
    "docs/review-notes.md",
    "docs/reviews/checklist.md",
    ".gitattributes",
    "ruff.toml",
    ".ruff.toml",
    "pyrightconfig.json",
    "pytest.ini",
    "conftest.py",
    ".coveragerc",
    "setup.cfg",
    "tox.ini",
    "eslint.config.*",
    "vitest.config.*",
    "vitest.workspace.*",
    "playwright.config.*",
    "tsconfig*.json",
    ".stylelintrc*",
    "stylelint.config.*",
    "lighthouserc*",
    "pytest.toml",
    ".pytest.toml",
    ".pytest.ini",
    ".importlinter",
    ".lighthouserc*",
    "stryker.conf.*",
    "stryker.config.*",
    ".stryker.*",
    ".prettierrc*",
    "prettier.config.*",
    ".prettierignore",
    ".stylelintignore",
    ".gitleaks.toml",
    ".gitleaksignore",
    ".semgrepignore",
    ".coveragerc.toml",
    "vite.config.*",
    ".editorconfig",
    "package.yaml",
    # Ignore files: a check skips what they list, so one could hide the code from it.
    ".gitignore",
    ".ignore",
    # The `.config` folder in any folder, where stylelint's settings loader also looks.
    ".config/",
    "*/.config/*",
    # The shape checks' settings (CQ-8, CQ-9, SE-7), by their full paths. A new project's map
    # lists them too; a project upgraded from 1.1.0 has a map that does not.
    "server/boundaries.py",
    "server/.semgrep/settings.yml",
    "web/depcruise-front-doors.json",
    "web/depcruise-outside-packages.json",
    "web/.semgrep/settings.yml",
)
# Always careful, in every project: a change here can add a new tool or package, or change
# where packages come from.
PACKAGE_FILES: tuple[str, ...] = (
    "pyproject.toml",
    "uv.lock",
    "requirements*.txt",
    "package.json",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "uv.toml",
    ".npmrc",
    ".yarnrc*",
    "pip.conf",
    ".gitmodules",
)
TEST_FOLDERS = frozenset({"tests", "test", "__tests__"})
TEST_NAME = re.compile(r"test_.*\.py|.*_test\.py|.+\.(test|spec)\.(ts|tsx|js|jsx)")
# Always careful, in every project (rulings R40 and R41): a line added to a test file that
# uses one of these words can end the test run early, change how it ends, or change how tests
# run or are reported (a plugin, a hook, or a marker put on every test). A test file is code
# that runs with full power, and its lines do not count toward the lane. Each word comes with
# what it can do, as the lane sentence says it. `process.exitCode` comes before
# `process.exit`, which it contains.
ENDS_EARLY = "can end the test run early"
CHANGES_THE_END = "can change how the test run ends"
CHANGES_TESTS = "can change how tests run or are reported"
EARLY_END_WORDS: tuple[tuple[str, str], ...] = (
    ("os._exit", ENDS_EARLY),
    ("sys.exit", ENDS_EARLY),
    ("pytest.exit", ENDS_EARLY),
    ("atexit", CHANGES_THE_END),
    ("pytest_plugins", CHANGES_TESTS),
    ("pluginmanager", CHANGES_TESTS),
    ("hookimpl", CHANGES_TESTS),
    ("add_marker", CHANGES_TESTS),
    ("session.items", CHANGES_TESTS),
    ("signal.", ENDS_EARLY),
    ("process.exitCode", CHANGES_THE_END),
    ("process.exit", ENDS_EARLY),
    ("process.kill", ENDS_EARLY),
    ("process.on(", CHANGES_THE_END),
    ("process.abort", ENDS_EARLY),
    ("process.reallyExit", ENDS_EARLY),
)
# A line added to a test file that already existed, using one of these, switches a test off.
# In a new test file they mean nothing. `mark.skip` is also `skipif`, and `pytest.mark.skip`.
# The second pattern is for TypeScript and JavaScript only; `\b` keeps `onExit(` from reading
# as `xit(`. Known limit: an added line can still switch an old test off without these words,
# such as a second test with the same name, `"""` around the file or an early `return`. The
# lane sentence does not name those; the reviewer checks for them.
SWITCHES_OFF = re.compile(
    r"\bmark\.(?:skip|xfail)|\bpytest\.(?:skip|xfail)\(|\bunittest\.skip|\.skipTest\(|\bSkipTest\b"
)
SCRIPT_SWITCHES_OFF = re.compile(
    r"\.(?:skip|only|todo)[.(`]|\.(?:skipIf|runIf|fixme|fails)\(|\b(?:xit|xdescribe|xtest)(?:\(|\.each\b)"
)
SCRIPT_NAME = re.compile(r".+\.[cm]?[jt]sx?")
TESTS_NAMED = 3  # The lane sentence names this many changed tests, then says how many more.
REVIEWS_FOLDER = "docs/reviews/"
NOT_REVIEW_RECORDS = frozenset({"README.md", "slice-review-template.md", "checklist.md"})
LANE_LINE = re.compile(r"^Lane: *(?P<lane>\S+) *$", re.MULTILINE)
MERGE_LANES = frozenset({"quick", "normal", "careful", "emergency"})
MAX_MERGES = 500
MIN_SHA = 7
NO_CAREFUL_LIST = "the base commit has no careful list yet (playbook 1.1.0 adds it)"
LIST_UNREADABLE = (
    f"the base commit's {WHAT_WORKS} can't be read, so the tests it protects are not known"
)
START_LIST_UNREADABLE = (
    f"{WHAT_WORKS} can't be read in the commit this branch started from, "
    "so the tests it protects are not known"
)
# Reasons that are whole phrases, not things a change touches.
BASE_REASONS = frozenset({NO_CAREFUL_LIST, LIST_UNREADABLE, START_LIST_UNREADABLE})
FETCH_HINT = "fetch the base branch: git fetch origin main"
SHALLOW_HISTORY = (
    "the history is shallow, so the lane can't be worked out (fetch it all: git fetch --unshallow)"
)
# Git's own rule for a binary file: a NUL byte in its first 8000 bytes.
BINARY_PROBE_BYTES = 8000
GITLINK_MODE = "160000"


class LaneUnknownError(Exception):
    """The lane cannot be told: the base is unknown, the history is shallow or the map is bad."""


@dataclass(frozen=True)
class FileChange:
    """One changed file. `old_path` is set for a rename; `lines` is 0 for a binary file.

    `lines` is the lines added plus the lines taken out; `removed` is the lines taken out;
    `old_lines` is every line of the old file of a rename (0 when either side is binary);
    `stops_early` is the first of EARLY_END_WORDS on a line added to a test file;
    `loses_lines` is whether a file that was there before is no longer all there (see
    `lost_lines`); `switches_off` is whether an old test file was given a line that switches a
    test off; `submodule` is whether either side is a submodule.
    """

    path: str
    old_path: str | None
    lines: int
    deleted: bool
    removed: int = 0
    old_lines: int = 0
    stops_early: str | None = None
    loses_lines: bool = False
    switches_off: bool = False
    submodule: bool = False


@dataclass(frozen=True)
class Verdict:
    """The lane of a change and why. `found_lane` is the lane before any label moved it;
    `tests_changed` is the tests that already existed and are not as they were."""

    lane: str
    reasons: tuple[str, ...]
    lines: int
    records: tuple[str, ...]
    emergency: bool
    found_lane: str = ""
    tests_changed: tuple[str, ...] = ()


def matches(path: str, pattern: str) -> bool:
    """Whether a path from the project root matches a careful-list pattern.

    Ending in `/`: everything under that folder. No `/`: a file name in any folder.
    Anything else: `fnmatch.fnmatchcase` on the whole path. A pattern also matches its exact
    text, so a folder like `app/[id]/` works without its brackets being read as a pattern.
    """
    if pattern.endswith("/"):
        return path.startswith(pattern) or fnmatch.fnmatchcase(path, pattern + "*")
    target = path if "/" in pattern else path.rsplit("/", 1)[-1]
    return target == pattern or fnmatch.fnmatchcase(target, pattern)


def is_test_file(path: str) -> bool:
    """Whether a path holds tests, whose lines do not count towards the lane."""
    *folders, name = path.split("/")
    return any(folder in TEST_FOLDERS for folder in folders) or bool(TEST_NAME.fullmatch(name))


def area(path: str) -> str:
    """The first folder of a path, or "(root)" for a file at the top level."""
    return path.split("/", 1)[0] if "/" in path else "(root)"


def git(root: Path, *args: str, data: bytes | None = None) -> subprocess.CompletedProcess[bytes]:
    """Run git in `root` with fixed arguments and no shell; the caller checks the result."""
    try:
        return subprocess.run(  # noqa: S603 (fixed arguments, no shell)
            ["git", "-C", str(root), *args],  # noqa: S607 (git from PATH, as the other scripts)
            input=data,
            capture_output=True,
            check=False,
        )
    except OSError as error:
        raise LaneUnknownError(f"git could not be run ({error})") from error


def git_text(root: Path, *args: str) -> str:
    """The output of a git command that must work; LaneUnknownError when it does not."""
    done = git(root, *args)
    if done.returncode != 0:
        why = done.stderr.decode("utf-8", "replace").strip().splitlines()
        raise LaneUnknownError(f"git {args[0]} failed ({why[-1] if why else 'no message'})")
    return done.stdout.decode("utf-8", "replace")


def check_hooks(root: Path) -> list[str]:
    """The note that the hooks are off, unless git would run all three or none are expected.

    Git names the folder itself, so a worktree and `core.hooksPath` are both right.
    """
    if any(os.environ.get(name) for name in NO_HOOKS_EXPECTED):
        return []
    try:
        folder = git_text(root, "rev-parse", "--git-path", "hooks").removesuffix("\n")
    except LaneUnknownError:  # Not a git repo, or no git: there are no hooks to switch on.
        return []
    hooks = [root / folder / name for name in HOOK_NAMES]
    on = all(hook.is_file() and os.access(hook, os.X_OK) for hook in hooks)
    return [] if on else [HOOKS_OFF]


Counts = tuple[int, int]  # (lines added plus lines taken out, lines taken out)


def numstat_entries(output: str) -> list[tuple[str, str | None, Counts | None]]:
    """(path, old path or None, counts) from `git diff -z --numstat` output.

    Counts are None where git printed `-` because it took the file for binary.
    """
    entries: list[tuple[str, str | None, Counts | None]] = []
    items = iter(output.split("\0"))
    for item in items:
        if not item:
            continue
        added, deleted, path = item.split("\t", 2)
        old: str | None = None
        if path == "":
            old, path = next(items), next(items)
        counts = (
            None if added == "-" or deleted == "-" else (int(added) + int(deleted), int(deleted))
        )
        entries.append((path, old, counts))
    return entries


@dataclass(frozen=True)
class Blobs:
    """The old and new blob of a changed file (None for a side with no file), and if deleted.

    `retyped` is whether a file became a link or a submodule, or the other way round. Its blob
    can stay the same: a link's blob is the path it leads to. `submodule` is whether either side
    is a submodule.
    """

    old: str | None
    new: str | None
    deleted: bool
    retyped: bool = False
    submodule: bool = False


def blob_name(mode: str, sha: str) -> str | None:
    """The blob hash of one side of a raw diff line; None for no file or a submodule commit."""
    return sha if mode != GITLINK_MODE and sha.strip("0") else None


def raw_entries(output: str) -> dict[str, Blobs]:
    """{path: its blobs} from `git diff -z --raw --no-abbrev` output; the new path of a rename."""
    found: dict[str, Blobs] = {}
    items = iter(output.split("\0"))
    for header in items:
        if not header:
            continue
        old_mode, new_mode, old_sha, new_sha, status = header.lstrip(":").split(" ")
        path = next(items)
        if status[0] in "RC":
            path = next(items)
        old, new = blob_name(old_mode, old_sha), blob_name(new_mode, new_sha)
        submodule = GITLINK_MODE in (old_mode, new_mode)
        found[path] = Blobs(old, new, status == "D", status[0] == "T", submodule)
    return found


def read_blobs(root: Path, shas: Collection[str]) -> dict[str, bytes]:
    """The contents of the given blobs, read from git's object store, never the working tree."""
    wanted = sorted(set(shas))
    if not wanted:
        return {}
    done = git(root, "cat-file", "--batch", data="".join(f"{sha}\n" for sha in wanted).encode())
    if done.returncode != 0:
        raise LaneUnknownError("git cat-file could not read the changed files")
    out, at, contents = done.stdout, 0, dict[str, bytes]()
    for sha in wanted:
        end = out.index(b"\n", at)
        header, at = out[at:end].split(), end + 1
        if len(header) == 3:
            size = int(header[2])
            contents[sha] = out[at : at + size]
            at += size + 1
    return contents


def is_binary(content: bytes) -> bool:
    """Git's own rule for a binary file: a NUL byte in its first 8000 bytes."""
    return b"\0" in content[:BINARY_PROBE_BYTES]


def text_lines_changed(old: bytes, new: bytes) -> Counts:
    """Lines added plus deleted, and lines deleted, for a file git would not diff as text."""
    before = old.decode("utf-8", "replace").splitlines()
    after = new.decode("utf-8", "replace").splitlines()
    matcher = difflib.SequenceMatcher(None, before, after)
    changed = [op for op in matcher.get_opcodes() if op[0] != "equal"]
    removed = sum(end_a - start_a for _, start_a, end_a, _, _ in changed)
    added = sum(end_b - start_b for _, _, _, start_b, end_b in changed)
    return added + removed, removed


def counted_lines(git_counts: Counts | None, blobs: Blobs, contents: Mapping[str, bytes]) -> Counts:
    """The lines a change counts: 0 only for a file that is binary by git's own NUL rule.

    A `.gitattributes` setting such as `-diff` or `binary` makes git print `-` even for text
    with `--text`, so then the lines are counted from the blobs themselves.
    """
    old = contents.get(blobs.old, b"") if blobs.old is not None else b""
    new = contents.get(blobs.new, b"") if blobs.new is not None else b""
    if is_binary(old) or is_binary(new):
        return 0, 0
    if git_counts is not None:
        return git_counts
    return text_lines_changed(old, new)


def blob_lines(content: bytes) -> int:
    """The lines git counts in a text file: one per newline, plus an unfinished last line."""
    return content.count(b"\n") + (1 if content and not content.endswith(b"\n") else 0)


def old_file_lines(old: str | None, blobs: Blobs, contents: Mapping[str, bytes]) -> int:
    """Every line of a renamed file's old side; 0 when it is no rename or either side is binary."""
    if old is None or blobs.old is None:
        return 0
    before = contents.get(blobs.old, b"")
    after = contents.get(blobs.new, b"") if blobs.new is not None else b""
    return 0 if is_binary(before) or is_binary(after) else blob_lines(before)


def added_lines(old: bytes, new: bytes) -> list[str]:
    """The lines of `new` that `old` does not have, counting repeats (a moved line is not new)."""
    before = Counter(old.decode("utf-8", "replace").splitlines())
    after = Counter(new.decode("utf-8", "replace").splitlines())
    return list((after - before).elements())


def early_end_word(
    path: str, old: str | None, blobs: Blobs, contents: Mapping[str, bytes]
) -> str | None:
    """The first of EARLY_END_WORDS on a line added to a test file; None for other files.

    A file moved into a test path from a path that was not one adds every line it has.
    """
    if not is_test_file(path) or blobs.new is None:
        return None
    was_test = old is None or is_test_file(old)
    before = contents.get(blobs.old, b"") if blobs.old is not None and was_test else b""
    lines = added_lines(before, contents.get(blobs.new, b""))
    found = (word for word, _ in EARLY_END_WORDS if any(word in line for line in lines))
    return next(found, None)


def switches_test_off(
    path: str, old: str | None, blobs: Blobs, contents: Mapping[str, bytes]
) -> bool:
    """Whether a test file that already existed was given a line that switches a test off."""
    if blobs.old is None or blobs.new is None or not is_test_file(old or path):
        return False
    lines = added_lines(contents.get(blobs.old, b""), contents.get(blobs.new, b""))
    script = SCRIPT_NAME.fullmatch(path) is not None
    return any(
        SWITCHES_OFF.search(line) or (script and SCRIPT_SWITCHES_OFF.search(line)) for line in lines
    )


def git_lines(content: bytes) -> list[bytes]:
    """The lines of a file as git splits them, whether or not the last one is finished."""
    return content.removesuffix(b"\n").split(b"\n") if content else []


def lost_lines(old: str | None, removed: int, blobs: Blobs, contents: Mapping[str, bytes]) -> bool:
    """Whether a file that was there before was deleted, renamed, swapped for a link or a
    submodule, or had a line changed or taken out. A binary file, whose lines cannot be
    counted, counts when it is not the same.

    The lines are compared here, not taken from git's count, which also counts a last line
    that only gained its line break.
    """
    if old is not None or blobs.deleted or blobs.retyped:
        return True
    if blobs.old is None:  # A new file, or a submodule, for which git counts one line.
        return removed > 0
    before = contents.get(blobs.old, b"")
    after = contents.get(blobs.new, b"") if blobs.new is not None else b""
    if is_binary(before) or is_binary(after):
        return blobs.old != blobs.new
    rest = iter(git_lines(after))
    return not all(line in rest for line in git_lines(before))  # `in` moves `rest` along.


def changed_files(root: Path, base: str, head: str) -> list[FileChange]:
    """The files changed from the merge base of `base` and `head` to `head`.

    No `.gitattributes` file (committed or not) can hide lines: see `counted_lines`. Nor can
    `ignore = all` in `.gitmodules` hide a submodule.
    """
    span = f"{base}...{head}"
    options = (
        "-z",
        "--find-renames",
        "--no-ext-diff",
        "--no-textconv",
        "--no-color",
        "--ignore-submodules=none",
    )
    numstat = git_text(root, "diff", "--numstat", "--text", *options, span, "--")
    raw = raw_entries(git_text(root, "diff", "--raw", "--no-abbrev", *options, span, "--"))
    shas = [sha for blobs in raw.values() for sha in (blobs.old, blobs.new) if sha is not None]
    contents = read_blobs(root, shas)
    changes: list[FileChange] = []
    for path, old, git_counts in numstat_entries(numstat):
        blobs = raw.get(path, Blobs(None, None, False))
        lines, removed = counted_lines(git_counts, blobs, contents)
        whole = old_file_lines(old, blobs, contents)
        stops = early_end_word(path, old, blobs, contents)
        deleted = old is None and blobs.deleted
        loses = lost_lines(old, removed, blobs, contents)
        off = switches_test_off(path, old, blobs, contents)
        changes.append(
            FileChange(
                path, old, lines, deleted, removed, whole, stops, loses, off, blobs.submodule
            )
        )
    return changes


def touched(change: FileChange) -> tuple[str, ...]:
    """Both paths of a rename, so a move out of a careful folder still counts."""
    return (change.path,) if change.old_path is None else (change.path, change.old_path)


def changed_tests(changes: Sequence[FileChange]) -> tuple[str, ...]:
    """The tests that already existed and were changed, deleted, renamed or switched off, by
    the path they had. A test file with only other lines added is not one of them."""
    return tuple(
        change.old_path or change.path
        for change in changes
        if is_test_file(change.old_path or change.path)
        and (change.loses_lines or change.switches_off)
    )


def first_match(changes: Sequence[FileChange], patterns: Sequence[str]) -> str | None:
    """The first changed path that matches any of `patterns`."""
    for change in changes:
        for path in touched(change):
            if any(matches(path, pattern) for pattern in patterns):
                return path
    return None


def lines_counted(change: FileChange) -> int:
    """The lines of one change that count towards the lane (rulings R35 and R37).

    Lines added to a test file do not count. Lines deleted from a test file do, and so does
    every line of a deleted test file. A file moved into a test path from a path that was not
    one counts every line it had before the move, as deleting it would; a binary file still
    counts 0. A file moved out of a test path counts only the lines changed in the move.
    """
    if not is_test_file(change.path):
        return change.lines
    if change.old_path is not None and not is_test_file(change.old_path):
        return change.old_lines
    return change.removed


def lines_by_area(changes: Sequence[FileChange]) -> dict[str, int]:
    """The changed lines per area, not counting lines added to tests."""
    found: dict[str, int] = {}
    for change in changes:
        count = lines_counted(change)
        if count or not is_test_file(change.path):
            name = area(change.path)
            found[name] = found.get(name, 0) + count
    return found


def merge_lanes(root: Path, base: str) -> tuple[list[tuple[str, str | None]], bool]:
    """((merge commit, its `Lane:` word or None) for the merges into `base`, newest first,
    and whether older merges were left out because there are more than MAX_MERGES)."""
    output = git_text(
        root,
        "log",
        "--first-parent",
        "--merges",
        f"--max-count={MAX_MERGES + 1}",
        "-z",
        "--no-show-signature",
        "--no-color",
        "--format=%H%x00%B",
        base,
        "--",
    )
    items = output.split("\0")
    merges: list[tuple[str, str | None]] = []
    for sha, message in zip(items[0::2], items[1::2], strict=False):
        found = LANE_LINE.findall(message)
        word = found[-1].lower() if found else None
        merges.append((sha, word if word in MERGE_LANES else None))
    return merges[:MAX_MERGES], len(merges) > MAX_MERGES


class QuickHistory(NamedTuple):
    """What the recent merges say about quick changes: the quick lines per area since that
    area's last review, the areas a review closed inside the window, and whether the window
    was cut (older merges than the last MAX_MERGES exist and were not read)."""

    totals: dict[str, int]
    closed: frozenset[str]
    cut: bool


def quick_lines_since_review(root: Path, base: str) -> QuickHistory:
    """The lines of quick changes per area since that area's last review, from merge commits.

    A `Lane: quick` merge adds its lines to the areas not yet closed. A normal or careful
    merge, or one with no `Lane:` line (Release 1 merges were all reviewed), closes the areas
    it touched. An emergency merge neither adds nor closes. Only the last MAX_MERGES merges are
    read; when there are more, `cut` is true and an area not in `closed` has no known review.
    """
    totals: dict[str, int] = {}
    closed: set[str] = set()
    merges, cut = merge_lanes(root, base)
    for sha, lane in merges:
        if lane == "emergency":
            continue
        changes = changed_files(root, f"{sha}^1", sha)
        if lane == "quick":
            for name, count in lines_by_area(changes).items():
                if name not in closed:
                    totals[name] = totals.get(name, 0) + count
        else:
            closed.update(area(path) for change in changes for path in touched(change))
    return QuickHistory(totals, frozenset(closed), cut)


def review_records(changes: Sequence[FileChange]) -> tuple[str, ...]:
    """The review records a change adds or edits: Markdown files under docs/reviews/."""
    return tuple(
        change.path
        for change in changes
        if not change.deleted
        and change.path.startswith(REVIEWS_FOLDER)
        and change.path.endswith(".md")
        and change.path.rsplit("/", 1)[-1] not in NOT_REVIEW_RECORDS
    )


def careful_items(lanes: Lanes) -> list[tuple[str, tuple[str, ...]]]:
    """(name in plain words, patterns) for each careful item, in the order sentences use."""
    items = [(key.replace("-", " "), patterns) for key, patterns in lanes.careful.items()]
    items.append(("guard rails", GUARD_RAILS + lanes.guard_rails))
    items.append(("new package", PACKAGE_FILES))
    return items


def early_end_use(changes: Sequence[FileChange]) -> str | None:
    """`<test file> uses <word>, which <what it can do>` for the first test file given a line
    with one of EARLY_END_WORDS (rulings R40 and R41), or None. The word is shown without a
    trailing `(` or `.`."""
    for change in changes:
        if change.stops_early is not None:
            word = change.stops_early
            what = dict(EARLY_END_WORDS)[word]
            return f"{change.path} uses {word.rstrip('(.')}, which {what}"
    return None


class Protected(NamedTuple):
    """The tests the what-works lists name, and why that is not all of them (None if it is)."""

    paths: tuple[str, ...]
    unread: str | None


def is_protected(path: str, protected: Sequence[str]) -> bool:
    """Whether the what-works list names this test, or a folder it is in. Its paths are plain
    ones from the project's top folder, never patterns. A listed folder can itself be a
    submodule, which git names without the last `/`."""
    return any(path == p or (p.endswith("/") and f"{path}/".startswith(p)) for p in protected)


def what_works_hits(changes: Sequence[FileChange], protected: Sequence[str]) -> list[str]:
    """The first protected test the change alters, and the list itself if it loses a line. A
    submodule counts when it is in a protected folder or holds a protected test, whatever its
    own name is: git names only the submodule, not the files in it."""
    pinned = [c.old_path or c.path for c in changes if c.submodule and c.loses_lines]
    hits = [path for path in changed_tests(changes) if is_protected(path, protected)]
    hits += [
        path
        for path in pinned
        if is_protected(path, protected) or any(p.startswith(f"{path}/") for p in protected)
    ]
    hits = hits[:1]
    if any(c.loses_lines and (c.old_path or c.path) == WHAT_WORKS for c in changes):
        hits.append(WHAT_WORKS)
    return [f"what works ({path})" for path in hits]


def careful_hits(
    changes: Sequence[FileChange], lanes: Lanes, protected: Sequence[str] = ()
) -> list[str]:
    """`item (first matching path)` for every careful item the change touches. A test file
    given a line that can stop the test run early counts as a guard rail too. `protected` is
    the tests the what-works list names."""
    hits: list[str] = []
    for name, patterns in careful_items(lanes):
        path = first_match(changes, patterns)
        if path is not None:
            hits.append(f"{name} ({path})")
        if name == "guard rails" and (use := early_end_use(changes)) is not None:
            hits.append(f"{name} ({use})")
    return hits + what_works_hits(changes, protected)


def area_label(name: str) -> str:
    return "the top folder" if name == "(root)" else f"{name}/"


def area_reasons(by_area: Mapping[str, int], history: QuickHistory) -> list[str]:
    """Why the areas a change touches are due a review, from the quick changes before it."""
    reasons: list[str] = []
    for name, count in sorted(by_area.items()):
        total = history.totals.get(name, 0) + count
        if total > AREA_REVIEW_LINES:
            reasons.append(
                f"{area_label(name)} has had {total} lines of quick changes since its last "
                f"review (more than {AREA_REVIEW_LINES})"
            )
        elif history.cut and name not in history.closed:
            reasons.append(
                f"{area_label(name)} has no review in the last {MAX_MERGES} merges, so its "
                "quick changes can't be added up"
            )
    return reasons


def normal_reasons(changes: Sequence[FileChange], lanes: Lanes, history: QuickHistory) -> list[str]:
    """Why a change with nothing on the careful list is normal; empty when it is quick."""
    by_area = lines_by_area(changes)
    lines = sum(by_area.values())
    reasons: list[str] = []
    if lines > QUICK_MAX_LINES:
        reasons.append(f"{lines} lines (more than {QUICK_MAX_LINES})")
    core = first_match(changes, lanes.core)
    if core is not None:
        reasons.append(f"touches the core ({core})")
    return reasons + area_reasons(by_area, history)


def classify(
    changes: Sequence[FileChange],
    lanes: Lanes,
    history: QuickHistory,
    protected: Protected,
) -> Verdict:
    """The lane from the changed files alone: careful beats normal beats quick. When a
    what-works list cannot be read, every change is careful."""
    reasons = careful_hits(changes, lanes, protected.paths)
    if protected.unread is not None:
        reasons.insert(0, protected.unread)
    lane = "careful"
    if not reasons:
        reasons = normal_reasons(changes, lanes, history)
        lane = "normal" if reasons else "quick"
    return verdict_for(changes, lane, reasons)


def verdict_for(changes: Sequence[FileChange], lane: str, reasons: Sequence[str]) -> Verdict:
    """The verdict on these changes for a lane already chosen, before any label."""
    lines = sum(lines_by_area(changes).values())
    records, tests = review_records(changes), changed_tests(changes)
    return Verdict(lane, tuple(reasons), lines, records, False, lane, tests)


def apply_labels(verdict: Verdict, labels: Collection[str]) -> Verdict:
    """Move the lane by the pull request's labels; labels it does not know are ignored.

    `lane:normal` and `lane:careful` only move a change up. `lane:quick` moves a normal
    change down; it never moves a careful one. `emergency` lets the merge go ahead before the
    review record exists; it turns no check off.
    """
    lane = verdict.lane
    if "lane:quick" in labels and lane == "normal":
        lane = "quick"
    for higher in ("normal", "careful"):
        if f"lane:{higher}" in labels and rank(higher) > rank(lane):
            lane = higher
    emergency = verdict.emergency or "emergency" in labels
    found = verdict.found_lane or verdict.lane
    return replace(verdict, lane=lane, emergency=emergency, found_lane=found)


def rank(lane: str) -> int:
    return LANES_IN_ORDER.index(lane)


def lane_body(verdict: Verdict, found: str) -> str:
    if found == "quick" or not verdict.reasons:
        word = "line" if verdict.lines == 1 else "lines"
        return f"{verdict.lines} {word}, nothing on the careful list"
    if found != "careful":
        return "; ".join(verdict.reasons)
    said = [reason for reason in verdict.reasons if reason in BASE_REASONS]
    touches = [reason for reason in verdict.reasons if reason not in BASE_REASONS]
    return "; ".join(said + (["touches " + ", ".join(touches)] if touches else []))


def tests_note(tests: Sequence[str]) -> str:
    """The sentence that names the tests that already existed and changed; "" for none."""
    if not tests:
        return ""
    more = len(tests) - TESTS_NAMED
    named = ", ".join(tests[:TESTS_NAMED]) + (f" and {more} more" if more > 0 else "")
    return f" Changes tests that already existed: {named}."


def sentence(verdict: Verdict) -> str:
    """The lane and its reason in one plain sentence, then the tests that already existed and
    changed, then a note for each label used. Always one line: a line break in a file's name
    shows as a space, and so does each control or invisible character.

    The emergency note shows only when the emergency counts (ruling R16): the change is not
    quick and has no review record yet, so its review is still due.
    """
    found = verdict.found_lane or verdict.lane
    text = f"{verdict.lane.capitalize()}: {lane_body(verdict, found)}."
    text += tests_note(verdict.tests_changed)
    if rank(verdict.lane) > rank(found):
        text += f" Moved up by the label lane:{verdict.lane}."
    elif rank(verdict.lane) < rank(found):
        text += " The owner moved it down to Quick (label lane:quick)."
    if verdict.emergency and verdict.lane != "quick" and not verdict.records:
        text += " Emergency: the review is due within one day."
    hidden = ("Cc", "Cf", "Zl", "Zp")  # As scripts/merge cleans the names GitHub gives.
    line = " ".join(text.splitlines())
    return "".join(" " if unicodedata.category(char) in hidden else char for char in line)


def hint(which: str) -> str:
    """How to fix an unknown ref: only a missing base is fixed by fetching it."""
    return f" ({FETCH_HINT})" if which == "base" else ""


def resolve(root: Path, ref: str, which: str) -> str:
    """The commit a ref names; LaneUnknownError when this copy of the project lacks it."""
    if not ref or ref.startswith("-"):
        raise LaneUnknownError(f"the {which} {ref!r} is not a branch or commit name{hint(which)}")
    done = git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    if done.returncode != 0:
        what = f"the {which} {ref} is not a commit this copy of the project has{hint(which)}"
        raise LaneUnknownError(what)
    return done.stdout.decode("utf-8", "replace").strip()


def base_lanes(root: Path, base_sha: str, base: str) -> Lanes | None:
    """The careful list in the base commit's map, never the working tree's; None if it has none."""
    done = git(root, "cat-file", "blob", f"{base_sha}:{MAP_FILE}")
    if done.returncode != 0:
        raise LaneUnknownError(f"the base {base} has no {MAP_FILE}")
    try:
        return parse_lanes(done.stdout.decode("utf-8"))
    except NoLanesTableError:
        return None
    except (UnicodeDecodeError, ValueError) as error:
        what = f"the {MAP_FILE} in the base {base} is not valid: {error}"
        raise LaneUnknownError(what) from error


def protected_paths(root: Path, sha: str) -> tuple[str, ...] | None:
    """Every test path in one commit's what-works list, never the working tree's. Empty when
    the commit has no list; None when it has one that cannot be read."""
    if not git_text(root, "ls-tree", "--full-tree", "-z", sha, "--", WHAT_WORKS):
        return ()
    done = git(root, "cat-file", "blob", f"{sha}:{WHAT_WORKS}")
    if done.returncode != 0:
        return None
    try:
        features = approved_features(done.stdout.decode("utf-8"))
    except ValueError:  # Also a UnicodeDecodeError.
        return None
    return tuple(path for feature in features for path in feature.tests)


def protected_tests(root: Path, base_sha: str, head_sha: str) -> Protected:
    """The tests listed in the base commit or where the change started from it. A test renamed
    on the base since then has its old path only in the older list, and git carries a change
    to the old path into the renamed file."""
    starts = git_text(root, "merge-base", "--all", base_sha, head_sha).split()
    lists = [(protected_paths(root, base_sha), LIST_UNREADABLE)]
    lists += [(protected_paths(root, s), START_LIST_UNREADABLE) for s in starts if s != base_sha]
    paths = tuple(path for found, _ in lists for path in found or ())
    return Protected(paths, next((why for found, why in lists if found is None), None))


def lane_verdict(root: Path, base: str, head: str) -> Verdict:
    """The lane of the change from `base` to `head`, judged by the base commit's careful list
    and the what-works lists `protected_tests` reads."""
    base_sha = resolve(root, base, "base")
    head_sha = resolve(root, head, "head")
    if git_text(root, "rev-parse", "--is-shallow-repository").strip() == "true":
        raise LaneUnknownError(SHALLOW_HISTORY)
    if git(root, "merge-base", base_sha, head_sha).returncode != 0:
        raise LaneUnknownError(f"{base} and {head} have no commit in common")
    lanes = base_lanes(root, base_sha, base)
    changes = changed_files(root, base_sha, head_sha)
    if lanes is None:
        return verdict_for(changes, "careful", (NO_CAREFUL_LIST,))
    history = quick_lines_since_review(root, base_sha)
    return classify(changes, lanes, history, protected_tests(root, base_sha, head_sha))


def run_lane(root: Path, base: str, head: str, labels: str, machine: bool) -> int:
    """`lane`: print the lane sentence (four lines with --machine); exit 2 if it cannot tell."""
    try:
        verdict = lane_verdict(root, base, head)
    except LaneUnknownError as error:
        print(f"lane: cannot tell the lane: {error}", file=sys.stderr)
        return 2
    names = {label.strip().lower() for label in labels.split(",") if label.strip()}
    verdict = apply_labels(verdict, names)
    if machine:
        print(verdict.lane)
        print(sentence(verdict))
        print(len(verdict.records))
        print("yes" if verdict.emergency else "no")
    else:
        print(sentence(verdict))
    return 0


def commit_texts(root: Path, base_sha: str, head_sha: str) -> list[tuple[str, str]]:
    """(SHA, message) of every non-merge commit in `base..head`, oldest first."""
    shas = git_text(root, "rev-list", "--reverse", "--no-merges", f"{base_sha}..{head_sha}")
    return [(sha, git_text(root, "log", "-1", "--format=%B", sha, "--")) for sha in shas.split()]


def run_commit_msgs(root: Path, base: str, head: str, exempt: Collection[str]) -> int:
    """`commit-msgs`: check every commit message in `base..head`; a base it cannot find fails."""
    try:
        base_sha = resolve(root, base, "base")
        head_sha = resolve(root, head, "head")
    except LaneUnknownError as error:
        print(f"commit messages: cannot check them: {error}")
        return 1
    bad = 0
    for sha, text in commit_texts(root, base_sha, head_sha):
        named = any(sha == n or (len(n) >= MIN_SHA and sha.startswith(n)) for n in exempt)
        subject = (message_lines(text) or [""])[0]
        for what, fix in message_problems(text, trailer=not named):
            print(f"{sha[:7]} {subject}: {what} {ARROW} {fix}")
            bad += 1
    return 1 if bad else 0


def base_guard_rails(root: Path, base_sha: str, base: str) -> tuple[str, ...]:
    """The map's `guard_rails` in the base commit; none if it has no map or no `[lanes]` table."""
    if git(root, "cat-file", "-e", f"{base_sha}:{MAP_FILE}").returncode != 0:
        return ()
    lanes = base_lanes(root, base_sha, base)
    return () if lanes is None else lanes.guard_rails


def must_run(root: Path, base: str, workdir: str) -> bool:
    """Whether the check in `workdir` must run: a change there, in a guard rail or a package file.

    Anything it cannot work out (a bad base, a shallow history, a bad map) means it must run.
    """
    folder = "/".join(part for part in workdir.strip().split("/") if part not in ("", "."))
    if not folder:
        return True
    base_sha = resolve(root, base, "base")
    head_sha = resolve(root, "HEAD", "head")
    if git_text(root, "rev-parse", "--is-shallow-repository").strip() == "true":
        raise LaneUnknownError(SHALLOW_HISTORY)
    if git(root, "merge-base", base_sha, head_sha).returncode != 0:
        raise LaneUnknownError(f"{base} and HEAD have no commit in common")
    extra = base_guard_rails(root, base_sha, base)
    patterns = (f"{folder}/", *GUARD_RAILS, *PACKAGE_FILES, *extra)
    return first_match(changed_files(root, base_sha, head_sha), patterns) is not None


def run_needs_run(root: Path, base: str, workdir: str) -> int:
    """`needs-run`: print `skip` only when nothing the check covers changed, else `run`.

    Both exit 0. A caller skips only on exit 0 with exactly `skip`; a crash, any other exit
    code or any other output means the check runs, so unknown never skips a check.
    """
    try:
        answer = "run" if must_run(root, base, workdir) else "skip"
    except Exception:  # Unknown never skips a check, whatever went wrong.
        answer = "run"
    print(answer)
    return 0


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", type=Path, default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    parser = argparse.ArgumentParser(
        prog="playbook_check.py", description="Check this project against the playbook."
    )
    parser.add_argument("--root", type=Path, default=None, help="The project folder (default: .)")
    parser.add_argument("--version", action="version", version=PLAYBOOK_VERSION)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("structure", parents=[common], help="Folders match the map.")
    commands.add_parser("adapters", parents=[common], help="AI tool files point at AGENTS.md.")
    commands.add_parser("workflows", parents=[common], help="CI actions are pinned.")
    msg = commands.add_parser("commit-msg", parents=[common], help="A commit message is in shape.")
    msg.add_argument("file", type=Path, help="The commit message file.")
    msg.add_argument(
        "--no-trailer", action="store_true", help="Check the first line only (Dependabot)."
    )
    commands.add_parser("pre-push", parents=[common], help="Refuse a push to main.")
    commands.add_parser("hooks", parents=[common], help="Say so if the git hooks are off.")
    rec = commands.add_parser("record", parents=[common], help="Copy results into QUALITY.md.")
    rec.add_argument("report", type=Path, nargs="?", help="The report scripts/check wrote.")
    rec.add_argument(
        "--note", nargs=2, metavar=("ID", "TEXT"), help="Write one note for question ID instead."
    )
    msgs = commands.add_parser(
        "commit-msgs", parents=[common], help="Every commit message in BASE..HEAD is in shape."
    )
    msgs.add_argument("--base", required=True, help="The branch it merges into (origin/main).")
    msgs.add_argument("--head", default="HEAD", help="The change's last commit (default HEAD).")
    msgs.add_argument(
        "--exempt",
        action="append",
        default=[],
        metavar="SHA",
        help="Skip the trailer (Dependabot).",
    )
    need = commands.add_parser(
        "needs-run",
        parents=[common],
        help="Print skip if nothing a check covers changed, else run.",
    )
    need.add_argument("--base", required=True, help="The branch it merges into (origin/main).")
    need.add_argument("--workdir", required=True, help="The folder the check runs in.")
    results = commands.add_parser(
        "test-results", parents=[common], help="A test run finished and wrote its results."
    )
    results.add_argument("qid", help="The check's question ID, such as RE-2.")
    results.add_argument(
        "file", type=Path, help="The results file the run wrote: JUnit XML, or Playwright JSON."
    )
    results.add_argument(
        "--collected",
        type=Path,
        default=None,
        help="What `pytest --collect-only -q` printed before the run.",
    )
    swap = commands.add_parser(
        "swap-tests", parents=[common], help="Every adapter has a stand-in and swap tests."
    )
    swap.add_argument("--adapters", type=Path, required=True, help="The adapters folder.")
    swap.add_argument("--tests", type=Path, required=True, help="The swap tests folder.")
    swap.add_argument("--kind", required=True, choices=sorted(SWAP_KINDS))
    commands.add_parser(
        "what-works", parents=[common], help="Every approved feature's tests exist."
    )
    used = commands.add_parser(
        "libraries", parents=[common], help="Every language and library has its checks decided."
    )
    used.add_argument(
        "--undecided", action="store_true", help="Print only the names without a decision."
    )
    lane = commands.add_parser("lane", parents=[common], help="Say which lane a change takes.")
    lane.add_argument("--base", required=True, help="The branch it merges into (origin/main).")
    lane.add_argument("--head", default="HEAD", help="The change's last commit (default HEAD).")
    lane.add_argument("--labels", default="", help="The pull request's labels, comma-separated.")
    lane.add_argument(
        "--machine", action="store_true", help="Print lane, sentence, records, emergency."
    )
    return parser


def record(root: Path, report: Path | None, note: list[str] | None) -> list[str]:
    """`record`: the results from a report, or one note; exactly one of the two."""
    if note is not None and report is None:
        return record_note(root, note[0], note[1])
    if report is not None and note is None:
        return record_results(root, report)
    what = "record needs either a report or --note ID TEXT, not both or neither"
    return [problem("record", what, "give one of them")]


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root: Path = args.root if args.root is not None else Path.cwd()
    if args.command == "lane":
        return run_lane(root, args.base, args.head, args.labels, args.machine)
    if args.command == "commit-msgs":
        return run_commit_msgs(root, args.base, args.head, args.exempt)
    if args.command == "needs-run":
        return run_needs_run(root, args.base, args.workdir)
    if args.command == "swap-tests":
        return run_swap_tests(args.adapters, args.tests, args.kind)
    if args.command == "what-works":
        return run_what_works(root)
    if args.command == "libraries":
        return run_libraries(root, args.undecided)
    commands: dict[str, Callable[[], list[str]]] = {
        "structure": lambda: check_structure(root),
        "adapters": lambda: check_adapters(root),
        "workflows": lambda: check_workflows(root),
        "pre-push": lambda: check_pre_push(os.environ.get("PRE_COMMIT_REMOTE_BRANCH")),
        "hooks": lambda: check_hooks(root),
        "record": lambda: record(root, args.report, args.note),
        "commit-msg": lambda: check_commit_msg(args.file, trailer=not args.no_trailer),
        "test-results": lambda: check_test_results(args.qid, args.file, args.collected),
    }
    found = commands[args.command]()
    for line in found:
        print(line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
