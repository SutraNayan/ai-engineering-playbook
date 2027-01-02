"""One planted mistake for every check of every ready-made set.

A check that never fails proves nothing. Each `Mistake` is written into a built sample, the
check that should see it is run on its own, and the files are put back. `test_samples.py`
runs them; this module holds only the mistakes and the way to plant them.
"""

import random
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path


@dataclass(frozen=True)
class Mistake:
    """Files that break one rule. `shows` is what the failing check must print about it.

    `files` are written whole. `swaps` change a file that is there: (path, old, new).
    `command` runs next to package.json after them, for a mistake that only a tool can make.
    """

    qid: str
    what: str
    shows: str
    files: dict[str, str] = field(default_factory=dict[str, str])
    swaps: tuple[tuple[str, str, str], ...] = ()
    command: tuple[str, ...] = ()


def noise(kilobytes: int) -> str:
    """Text that stays big when it is compressed, and is the same in every run."""
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    picked = random.Random(1).choices(letters, k=kilobytes * 1024)  # noqa: S311 (not a secret)
    return "".join(picked)


BRANCHES = "".join(f"  if (n === {i}) return {i * 2};\n" for i in range(12))
MANY_PATHS = f"export function many(n: number) {{\n{BRANCHES}  return 0;\n}}\n"
SCORING = {
    "web/src/core/scoring/index.ts": 'export { weight } from "./rules";\n',
    "web/src/core/scoring/rules.ts": "export const weight = 1;\n",
}
# A package with known holes that are rated high: https://github.com/advisories/GHSA-35jh-r3h4-6jhm
OLD_PACKAGE = ("npm", "install", "--package-lock-only", "--save-exact", "lodash@4.17.15")

WRONG_ANSWER = Mistake(
    "RE-2",
    "a rule that gives the wrong answer",
    "1 failed",
    {
        "web/src/core/price.ts": "export const total = (a: number, b: number) => a - b;\n",
        "web/tests/price.test.ts": 'import { expect, test } from "vitest";\n'
        'import { total } from "../src/core/price";\n\n'
        'test("total", () => {\n  expect(total(1, 2)).toBe(3);\n});\n',
    },
)

# What the sets for a TypeScript project share: the code in web/src has the same folders.
TYPESCRIPT = (
    Mistake(
        "CQ-2",
        "a name that breaks the standard",
        "naming-convention",
        {"web/src/core/names.ts": "export const Bad_name = 1;\n"},
    ),
    Mistake(
        "CQ-4",
        "a function with too many paths",
        "complexity",
        {"web/src/core/many.ts": MANY_PATHS},
    ),
    Mistake(
        "CQ-6",
        "a rule that needs an adapter",
        "core-imports-nothing-outer",
        {"web/src/core/out.ts": 'export { loadSettings } from "../adapters/settings";\n'},
    ),
    Mistake(
        "CQ-8",
        "a file that reaches inside another part",
        "src/core/pipeline/index.ts → src/core/scoring/rules.ts",
        {
            **SCORING,
            "web/src/core/pipeline/index.ts": 'export { weight } from "../scoring/rules";\n',
        },
    ),
    Mistake(
        "CQ-9",
        "a rule that uses an outside package",
        "src/core/types.ts → some-pkg",
        {"web/src/core/types.ts": 'export type { X } from "some-pkg";\n'},
    ),
    Mistake(
        "RE-3",
        "a rule whose test notices nothing",
        "mutation score: 33%",
        {
            "web/src/core/price.ts": "export const total = (a: number, b: number) => a + b * 2;\n",
            "web/tests/price.test.ts": 'import { expect, test } from "vitest";\n'
            'import { total } from "../src/core/price";\n\n'
            'test("total", () => {\n  expect(total(1, 2)).toBeTypeOf("number");\n});\n',
        },
    ),
    Mistake(
        "RE-6",
        "an adapter without a stand-in",
        "adapter maps has no stand-in",
        {"web/src/adapters/maps/live.ts": "export const place = 1;\n"},
    ),
    Mistake(
        "SE-7",
        "a setting read outside the settings file",
        "src/core/keys.ts",
        {"web/src/core/keys.ts": "export const key = process.env.KEY;\n"},
    ),
    Mistake(
        "SE-2",
        "a visitor's text in a database question",
        "text-in-a-database-question",
        {
            "web/src/adapters/leads/live.ts": 'import { Pool } from "pg";\n\n'
            "const pool = new Pool();\n\nexport const find = (name: string) =>\n"
            "  pool.query(`SELECT * FROM leads WHERE name = '${name}'`);\n"
        },
    ),
    Mistake(
        "SE-2",
        "a visitor's text run as a command",
        "text-run-as-a-command",
        {
            "web/src/adapters/files/live.ts": 'import { exec } from "node:child_process";\n\n'
            "export const list = (folder: string) => exec(`ls ${folder}`);\n"
        },
    ),
    Mistake(
        "SE-2",
        "a visitor's text shown as page code",
        "text-shown-as-page-code",
        {
            "web/src/features/notes/index.ts": "export function show("
            "place: HTMLElement, text: string) {\n  place.innerHTML = text;\n}\n"
        },
    ),
    Mistake(
        "SE-2",
        "a password that is quick to guess",
        "password-kept-with-a-fast-hash",
        {
            "web/src/adapters/login/live.ts": 'import { createHash } from "node:crypto";\n\n'
            "export const keep = (password: string) =>\n"
            '  createHash("sha256").update(password).digest("hex");\n'
        },
    ),
    Mistake(
        "SE-2",
        "a secret key written in the code",
        "hardcoded-jwt-secret",
        {
            "web/src/adapters/passes/live.ts": 'import jwt from "jsonwebtoken";\n\n'
            'export const pass = jwt.sign({ id: 1 }, "not-a-real-key");\n'
        },
    ),
    Mistake("SE-3", "a package with known holes", "lodash", command=OLD_PACKAGE),
)

NEXTJS = (
    *TYPESCRIPT,
    Mistake(
        "CQ-1",
        "a plain link, which loads the whole page again",
        "no-html-link-for-pages",
        {
            "web/src/app/about/page.tsx": "export default function AboutPage() {\n"
            '  return <a href="/">Home</a>;\n}\n'
        },
    ),
    Mistake(
        "CQ-1",
        "a React hook that runs only sometimes",
        "rules-of-hooks",
        {
            "web/src/features/welcome/clock.tsx": '"use client";\n'
            'import { useState } from "react";\n\n'
            "export function Clock({ on }: { on: boolean }) {\n  if (!on) return null;\n"
            "  const [now] = useState(0);\n  return <p>{now}</p>;\n}\n"
        },
    ),
    Mistake(
        "CQ-1",
        "a colour outside the design",
        "color-no-hex",
        {"web/src/styles/zz.css": "h2 {\n  color: #f00;\n}\n"},
    ),
    Mistake(
        "CQ-3",
        "a number where a text belongs",
        "TS2322",
        swaps=(("web/src/features/welcome/welcome.tsx", "name: string", "name: number"),),
    ),
    Mistake(
        "RE-2",
        "a part of the page that lost its heading",
        "the welcome shows the project's name as its heading",
        swaps=(("web/src/features/welcome/welcome.tsx", "<h1>{name}</h1>", "<p>{name}</p>"),),
    ),
    Mistake(
        "RE-4",
        "a home page without its heading",
        "the home screen opens",
        swaps=(("web/src/features/welcome/welcome.tsx", "<h1>{name}</h1>", "<p>{name}</p>"),),
    ),
    Mistake(
        "AC-1",
        "a picture nobody described",
        "image-alt",
        swaps=(
            (
                "web/src/features/welcome/welcome.tsx",
                "<h1>{name}</h1>",
                '<h1>{name}</h1><img src="/icon.png" width="9" height="9" />',
            ),
        ),
    ),
    Mistake(
        "SE-7",
        "a secret that would be sent to every visitor",
        "no-secret-with-a-public-name",
        {
            "web/src/adapters/settings/mail.ts": "export const key = "
            "process.env.NEXT_PUBLIC_MAIL_SECRET;\n"
        },
    ),
    Mistake(
        "PE-1",
        "a page that sends far too much",
        "resource-summary",
        {
            "web/src/features/welcome/heavy.tsx": '"use client";\n\n'
            f'const text = "{noise(400)}";\n\n'
            "export function Heavy() {\n  return <p>{text.charAt(Date.now() % 9)}</p>;\n}\n"
        },
        (
            (
                "web/src/features/welcome/welcome.tsx",
                "export function Welcome",
                'import { Heavy } from "./heavy";\n\nexport function Welcome',
            ),
            ("web/src/features/welcome/welcome.tsx", "<h1>{name}</h1>", "<h1>{name}</h1><Heavy />"),
        ),
    ),
)

WELCOME = "web/src/features/welcome/welcome.astro"
NO_HEADING = ((WELCOME, "<h1>{name}</h1>", "<p>{name}</p>"),)


def astro_page(head: str, body: str) -> dict[str, str]:
    """A part of a page of its own, with `head` between its lines of code."""
    return {"web/src/features/extra/extra.astro": f"---\n{head}\n---\n\n{body}\n"}


ASTRO = (
    *TYPESCRIPT,
    Mistake(
        "CQ-1",
        "a picture nobody described",
        "img elements must have an alt prop",
        astro_page("// A picture.", '<img src="/a.png" />'),
    ),
    Mistake(
        "CQ-1",
        "a visitor's text shown as page code",
        "`set:html` can lead to XSS attack",
        astro_page('const text = Astro.url.searchParams.get("text");', "<p set:html={text} />"),
    ),
    Mistake(
        "CQ-1",
        "a page that uses an outside package itself",
        "CQ-9: use an outside package only in its adapter",
        astro_page('import { Map } from "leaflet";', "<p>{Map}</p>"),
    ),
    Mistake(
        "CQ-1",
        "a page that reaches inside another part",
        "CQ-8: import it from that part's index.ts",
        astro_page('import Other from "../welcome/welcome.astro";', '<Other name="a" />'),
    ),
    Mistake(
        "CQ-1",
        "a page that reads a setting itself",
        "SE-7: read it in src/adapters/settings",
        astro_page("const key = import.meta.env.KEY;", "<p>{key}</p>"),
    ),
    Mistake(
        "CQ-1",
        "a colour outside the design",
        "color-no-hex",
        {"web/src/styles/zz.css": "h2 {\n  color: #f00;\n}\n"},
    ),
    Mistake(
        "CQ-3",
        "a number where a text belongs",
        "ts(2322)",
        astro_page('import { Welcome } from "../welcome";', "<Welcome name={3} />"),
    ),
    WRONG_ANSWER,
    Mistake("RE-4", "a home page without its heading", "the home screen opens", swaps=NO_HEADING),
    Mistake(
        "AC-1",
        "a text too pale to read",
        "color-contrast",
        swaps=(("web/src/styles/tokens.css", "--color-text: #1a1a1a", "--color-text: #ccc"),),
    ),
    Mistake(
        "SE-7",
        "a secret that would be sent to every visitor",
        "no-secret-with-a-public-name",
        {
            "web/src/adapters/settings/mail.ts": "export const key = "
            "import.meta.env.PUBLIC_MAIL_SECRET;\n"
        },
    ),
    Mistake(
        "PE-1",
        "a page that sends far too much",
        "resource-summary",
        {
            "web/src/features/welcome/heavy.ts": f'const text = "{noise(400)}";\n\n'
            "console.log(text.charAt(Date.now() % 9));\n"
        },
        (
            (
                WELCOME,
                "<h1>{name}</h1>",
                '<h1>{name}</h1>\n<script>\n  import "./heavy";\n</script>',
            ),
        ),
    ),
)

PAGE = "web/src/index.html"
JS_TEST = (
    'import { expect, test } from "vitest";\nimport { total } from "../src/core/price.js";\n\n'
)
ADD = "/** @param {number} a @param {number} b */\nexport const total = (a, b) => "

JAVASCRIPT = (
    Mistake(
        "CQ-1",
        "two parts of a page with the same name",
        "no-dup-id",
        swaps=((PAGE, "</h1>", '</h1>\n      <p id="main">Twice</p>'),),
    ),
    Mistake(
        "CQ-1",
        "code from another address without a fingerprint",
        "require-sri",
        swaps=(
            (
                PAGE,
                '<script type="module" src="main.js"></script>',
                '<script type="module" src="main.js"></script>\n'
                '    <script src="https://cdn.example.com/map.js"></script>',
            ),
        ),
    ),
    Mistake(
        "CQ-1",
        "a value that is never used",
        "no-unused-vars",
        {"web/src/core/unused.js": "const forgotten = 1;\nexport {};\n"},
    ),
    Mistake(
        "CQ-1",
        "a colour outside the design",
        "color-no-hex",
        {"web/src/styles/zz.css": "h2 {\n  color: #f00;\n}\n"},
    ),
    Mistake(
        "CQ-2",
        "a name that breaks the standard",
        "naming-convention",
        {"web/src/core/names.js": "export const Bad_name = 1;\n"},
    ),
    Mistake(
        "CQ-3",
        "a text where a number belongs",
        "TS2345",
        {"web/src/core/price.js": f'{ADD}a + b;\nexport const wrong = total("1", 2);\n'},
    ),
    Mistake(
        "CQ-4",
        "a function with too many paths",
        "complexity",
        {"web/src/core/many.js": MANY_PATHS.replace(": number", "")},
    ),
    Mistake(
        "CQ-6",
        "a rule that needs an adapter",
        "core-imports-nothing-outer",
        {
            "web/src/adapters/maps/live.js": "export const place = 1;\n",
            "web/src/core/out.js": 'export { place } from "../adapters/maps/live.js";\n',
        },
    ),
    Mistake(
        "CQ-8",
        "a file that reaches inside another part",
        "src/core/pipeline/index.js → src/core/scoring/rules.js",
        {
            "web/src/core/scoring/index.js": 'export { weight } from "./rules.js";\n',
            "web/src/core/scoring/rules.js": "export const weight = 1;\n",
            "web/src/core/pipeline/index.js": 'export { weight } from "../scoring/rules.js";\n',
        },
    ),
    Mistake(
        "CQ-9",
        "a feature that loads code from another address",
        "src/features/places/index.js → https://cdn.example.com/map.js",
        {
            "web/src/features/places/index.js": "export { map } from "
            '"https://cdn.example.com/map.js";\n'
        },
    ),
    Mistake(
        "RE-2",
        "a rule that gives the wrong answer",
        "1 failed",
        {
            "web/src/core/price.js": f"{ADD}a - b;\n",
            "web/tests/price.test.js": f'{JS_TEST}test("total", () => {{\n'
            "  expect(total(1, 2)).toBe(3);\n});\n",
        },
    ),
    Mistake(
        "RE-3",
        "a rule whose test notices nothing",
        "mutation score: 33%",
        {
            "web/src/core/price.js": f"{ADD}a + b * 2;\n",
            "web/tests/price.test.js": f'{JS_TEST}test("total", () => {{\n'
            '  expect(total(1, 2)).toBeTypeOf("number");\n});\n',
        },
    ),
    Mistake(
        "RE-4",
        "a home page without its heading",
        "the home screen opens",
        swaps=((PAGE, "<h1>", "<p>"), (PAGE, "</h1>", "</p>")),
    ),
    Mistake(
        "RE-6",
        "an adapter without a stand-in",
        "adapter maps has no stand-in",
        {"web/src/adapters/maps/live.js": "export const place = 1;\n"},
    ),
    Mistake(
        "SE-2",
        "a visitor's text shown as page code",
        "text-shown-as-page-code",
        {
            "web/src/features/notes/index.js": "/** @param {HTMLElement} place */\n"
            "export function show(place) {\n  place.innerHTML = location.hash;\n}\n"
        },
    ),
    Mistake(
        "SE-2",
        "a visitor's text run as code",
        "text-run-as-code",
        {"web/src/features/run/index.js": "export const run = () => eval(location.hash);\n"},
    ),
    Mistake("SE-3", "a package with known holes", "lodash", command=OLD_PACKAGE),
    Mistake(
        "AC-1",
        "a picture nobody described",
        "image-alt",
        swaps=((PAGE, "</h1>", '</h1>\n      <img src="a.png" width="9" height="9" />'),),
    ),
    Mistake(
        "PE-1",
        "a page that sends far too much",
        "resource-summary",
        {"web/src/main.js": f'console.log("{noise(400)}".length);\n'},
    ),
)


TYPESCRIPT_WEB = (
    *TYPESCRIPT,
    Mistake(
        "CQ-1",
        "a value that is never used",
        "no-unused-vars",
        {"web/src/core/unused.ts": "const forgotten = 1;\nexport {};\n"},
    ),
    Mistake(
        "CQ-3",
        "a text where a number belongs",
        "TS2322",
        {"web/src/core/price.ts": 'export const price: number = "1";\n'},
    ),
    WRONG_ANSWER,
)


HOME = "web/index.html"
# The web-app set goes on top of typescript-web: its checks open the page that Vite builds.
WEB_APP = (
    Mistake(
        "CQ-1",
        "a colour outside the design",
        "color-no-hex",
        {"web/src/styles/zz.css": "h2 {\n  color: #f00;\n}\n"},
    ),
    Mistake(
        "SE-2",
        "code written inside the page, where the checks can't read it",
        "script-inside-a-page",
        swaps=((HOME, "</h1>", "</h1>\n      <script>document.write(location.hash);</script>"),),
    ),
    Mistake(
        "RE-4",
        "a home page without its heading",
        "the home screen opens",
        swaps=((HOME, "<h1>", "<p>"), (HOME, "</h1>", "</p>")),
    ),
    Mistake(
        "AC-1",
        "a picture nobody described",
        "image-alt",
        swaps=((HOME, "</h1>", '</h1>\n      <img src="a.png" width="9" height="9" />'),),
    ),
    Mistake(
        "PE-1",
        "a page that sends far too much",
        "resource-summary",
        {"web/src/main.ts": f'console.log("{noise(400)}".charAt(Date.now() % 9));\n'},
    ),
)


def on_a_server(mistake: Mistake) -> Mistake:
    """The same mistake in `server/`, where an import names the file with its ending."""

    def named(found: re.Match[str]) -> str:
        path = found[1]
        return f'from "{path}/index.ts"' if path.endswith("settings") else f'from "{path}.ts"'

    files = {
        path.replace("web/", "server/").replace("/features/", "/actions/"): re.sub(
            r'from "(\.[^"]*)"', named, text
        )
        for path, text in mistake.files.items()
    }
    return replace(mistake, files=files)


SERVICE = (
    *(on_a_server(mistake) for mistake in TYPESCRIPT),
    Mistake(
        "CQ-1",
        "a value that is never used",
        "no-unused-vars",
        {"server/src/core/unused.ts": "const forgotten = 1;\nexport {};\n"},
    ),
    Mistake(
        "CQ-3",
        "a text where a number belongs",
        "TS2322",
        {"server/src/core/price.ts": 'export const price: number = "1";\n'},
    ),
    Mistake(
        "RE-2",
        "an address that stopped answering",
        "the health address says the server works",
        swaps=(("server/src/api/server.ts", 'request.url === "/health"', 'request.url === "/"'),),
    ),
    Mistake(
        "RE-2",
        "a database change that does not work",
        "nowhere",
        {"server/migrations/0001_wrong.sql": "alter table nowhere add column note text;\n"},
    ),
    Mistake(
        "SE-2",
        "a database change that loses data",
        "ban-drop-column",
        {
            "server/migrations/0001_leads.sql": "create table leads (id bigint, email text);\n",
            "server/migrations/0002_drop.sql": "set local lock_timeout = '2s';\n"
            "set local statement_timeout = '30s';\n\nalter table leads drop column email;\n",
        },
    ),
    Mistake(
        "PE-1",
        "an address that answers too slowly",
        "/health answers within",
        swaps=(
            (
                "server/src/api/server.ts",
                "      answer(response, 200, { ok: true });",
                "      setTimeout(() => answer(response, 200, { ok: true }), 400);",
            ),
        ),
    ),
    Mistake(
        "PE-1",
        "an address that answers with an error",
        "errors: FAIL",
        swaps=(("server/src/api/server.ts", "answer(response, 200,", "answer(response, 500,"),),
    ),
)

PY = "server/orders_app"
IMPORT_TOTAL = "from orders_app.core.price import total\n\n\ndef test_total() -> None:\n"
MANY_PYTHON_PATHS = "".join(f"    if n == {i}:\n        return {i * 2}\n" for i in range(12))
PYTHON = (
    Mistake(
        "CQ-1",
        "a value that is never used",
        "F841",
        {f"{PY}/core/unused.py": "def unused() -> None:\n    forgotten = 1\n"},
    ),
    Mistake(
        "CQ-2",
        "a name that breaks the standard",
        "N802",
        {f"{PY}/core/names.py": "def BadName() -> None:\n    return None\n"},
    ),
    Mistake(
        "CQ-3",
        "a text where a number belongs",
        "reportAssignmentType",
        {f"{PY}/core/price.py": 'price: int = "1"\n'},
    ),
    Mistake(
        "CQ-4",
        "a function with too many paths",
        "C901",
        {f"{PY}/core/many.py": f"def many(n: int) -> int:\n{MANY_PYTHON_PATHS}    return 0\n"},
    ),
    Mistake(
        "CQ-6",
        "a rule that needs an adapter",
        "orders_app.core.out -> orders_app.adapters",
        {f"{PY}/core/out.py": "from orders_app import adapters\n\nUSED = adapters\n"},
    ),
    Mistake(
        "CQ-8",
        "a file that reaches inside another part",
        "orders_app.core.pipeline -> orders_app.core.scoring.rules",
        {
            f"{PY}/core/scoring/__init__.py": "",
            f"{PY}/core/scoring/rules.py": "WEIGHT = 1\n",
            f"{PY}/core/pipeline/__init__.py": "from orders_app.core.scoring.rules import WEIGHT"
            "\n\nUSED = WEIGHT\n",
        },
    ),
    Mistake(
        "CQ-9",
        "a rule that uses an outside package",
        "orders_app.core.geo -> requests",
        {f"{PY}/core/geo.py": "from requests import get\n\nFETCH = get\n"},
    ),
    Mistake(
        "RE-2",
        "a rule that gives the wrong answer",
        "1 failed",
        {
            f"{PY}/core/price.py": "def total(a: int, b: int) -> int:\n    return a - b\n",
            "server/tests/test_price.py": f"{IMPORT_TOTAL}    assert total(1, 2) == 3\n",
        },
    ),
    Mistake(
        "RE-3",
        "a rule whose test notices nothing",
        "mutation score",
        {
            f"{PY}/core/price.py": "def total(a: int, b: int) -> int:\n    return a + b * 2\n",
            "server/tests/test_price.py": IMPORT_TOTAL
            + "    assert isinstance(total(1, 2), int)\n",
        },
    ),
    Mistake(
        "RE-6",
        "an adapter without a stand-in",
        "adapter maps has no stand-in",
        {f"{PY}/adapters/maps/live.py": "PLACE = 1\n"},
    ),
    Mistake(
        "SE-2",
        "a visitor's text in a database question",
        "sqlalchemy-execute-raw-query",
        {
            f"{PY}/adapters/leads/live.py": "def find(database, name):\n"
            '    return database.execute("SELECT * FROM leads WHERE name = \'" + name + "\'")\n'
        },
    ),
    Mistake(
        "SE-7",
        "a setting read outside the settings file",
        "orders_app/core/keys.py",
        {f"{PY}/core/keys.py": 'import os\n\nKEY = os.environ["KEY"]\n'},
    ),
    # Last: the package stays in the sample's own environment.
    Mistake(
        "SE-3",
        "a package with known holes",
        "jinja2",
        command=("uv", "pip", "install", "--python", ".venv/bin/python", "jinja2==2.10"),
    ),
)

MISTAKES: dict[str, tuple[Mistake, ...]] = {
    "astro": ASTRO,
    "javascript-site": JAVASCRIPT,
    "nextjs": NEXTJS,
    "python-service": PYTHON,
    "typescript-service": SERVICE,
    "typescript-web": (*TYPESCRIPT_WEB, *WEB_APP),
}


def plant_mistake(
    project: Path,
    mistake: Mistake,
    check: Callable[[Path, str], subprocess.CompletedProcess[str]],
) -> tuple[int, str]:
    """Write `mistake` into `project`, run its check, put every file back; the exit code and
    everything the check printed."""
    touched = {*mistake.files, *(path for path, _, _ in mistake.swaps)}
    folder = next(name for name in ("web", "server") if (project / name).is_dir())
    if mistake.command and (project / folder / "package.json").is_file():
        touched |= {f"{folder}/package.json", f"{folder}/package-lock.json"}
    before = {name: _read(project / name) for name in touched}
    try:
        for name, text in mistake.files.items():
            (project / name).parent.mkdir(parents=True, exist_ok=True)
            (project / name).write_text(text, encoding="utf-8")
        for name, old, new in mistake.swaps:
            text = (project / name).read_text(encoding="utf-8")
            assert text.count(old) == 1, (name, old)
            (project / name).write_text(text.replace(old, new), encoding="utf-8")
        if mistake.command:
            subprocess.run(mistake.command, cwd=project / folder, check=True, capture_output=True)  # noqa: S603 (fixed arguments)
        done = check(project, mistake.qid)
    finally:
        for name, text in before.items():
            path = project / name
            if text is None:
                path.unlink(missing_ok=True)
                _remove_empty(path.parent)
            else:
                path.write_text(text, encoding="utf-8")
    return done.returncode, done.stdout + done.stderr


def _read(path: Path) -> str | None:
    return path.read_text(encoding="utf-8") if path.is_file() else None


def _remove_empty(folder: Path) -> None:
    """Take away the folders a mistake made, so the next check does not meet an empty part."""
    while folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()
        folder = folder.parent
