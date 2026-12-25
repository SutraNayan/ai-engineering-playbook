"""The question catalogue: what every project must answer.

`playbook/questions.toml` holds the questions. `load_questions` checks every
rule and names the question ID in any error. This module does not import
`generated`; `generated` imports it to register the `questions` block.
"""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast, get_args

GROUPS: tuple[str, ...] = (
    "code-quality",
    "reliability",
    "security",
    "performance",
    "accessibility",
    "ai-behaviour",
    "operations",
    "outside-rules",
    "cost",
    "enforcement",
    "explainability",
)

PREFIXES: dict[str, str] = {
    "CQ": "code-quality",
    "RE": "reliability",
    "SE": "security",
    "PE": "performance",
    "AC": "accessibility",
    "AI": "ai-behaviour",
    "OP": "operations",
    "OR": "outside-rules",
    "CO": "cost",
    "EN": "enforcement",
    "EX": "explainability",
}

type MinSize = Literal["small", "full"]
type AppliesWhen = Literal["always", "screens", "ai-agent", "runs-live"]
type AnsweredBy = Literal["profile", "document", "kit", "review"]

CATALOGUE = Path(__file__).resolve().parents[2] / "playbook" / "questions.toml"


@dataclass(frozen=True)
class Question:
    """One quality question every project must answer."""

    id: str
    group: str
    text: str
    min_size: MinSize
    applies_when: AppliesWhen
    answered_by: AnsweredBy
    evidence: str
    document: str | None


def _choice(qid: str, raw: dict[str, object], field: str, allowed: tuple[str, ...]) -> str:
    value = raw.get(field)
    if not isinstance(value, str) or value not in allowed:
        raise ValueError(f"{qid}: unknown {field} {value!r}; use one of {', '.join(allowed)}")
    return value


def _text(qid: str, raw: dict[str, object], field: str) -> str:
    value = raw.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{qid}: {field} is missing")
    return value


def _build(raw: dict[str, object], seen: set[str]) -> Question:
    qid = _text("(no id)", raw, "id")
    if qid in seen:
        raise ValueError(f"{qid}: duplicate ID")
    group = _choice(qid, raw, "group", GROUPS)
    if PREFIXES.get(qid.split("-")[0]) != group:
        raise ValueError(f"{qid}: ID prefix does not match group {group}")
    answered_by = _choice(qid, raw, "answered_by", get_args(AnsweredBy.__value__))
    document = raw.get("document")
    if (answered_by == "document") != (document is not None):
        raise ValueError(f"{qid}: document is required when answered_by is document, and only then")
    return Question(
        id=qid,
        group=group,
        text=_text(qid, raw, "text"),
        min_size=cast(MinSize, _choice(qid, raw, "min_size", get_args(MinSize.__value__))),
        applies_when=cast(
            AppliesWhen, _choice(qid, raw, "applies_when", get_args(AppliesWhen.__value__))
        ),
        answered_by=cast(AnsweredBy, answered_by),
        evidence=_text(qid, raw, "evidence"),
        document=_text(qid, raw, "document") if document is not None else None,
    )


def load_questions(path: Path) -> list[Question]:
    """Read the catalogue at `path`; raise ValueError naming the ID on any rule break."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    rows = cast(list[dict[str, object]], data.get("question", []))
    loaded: list[Question] = []
    seen: set[str] = set()
    for raw in rows:
        question = _build(raw, seen)
        seen.add(question.id)
        loaded.append(question)
    return loaded


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def _how(question: Question) -> str:
    if question.document is None:
        return question.answered_by
    return f"document `{question.document}`"


def _row(question: Question) -> str:
    mark = f"{question.id} **S**" if question.min_size == "small" else question.id
    cells = (mark, question.text, question.applies_when, _how(question), question.evidence)
    return "| " + " | ".join(_cell(cell) for cell in cells) + " |"


def render_tables(loaded: list[Question]) -> str:
    """Render one table per group, in GROUPS order."""
    parts: list[str] = []
    for group in GROUPS:
        rows = [_row(q) for q in loaded if q.group == group]
        if not rows:
            continue
        header = "| ID | Question | Applies when | How it's answered | Evidence |"
        rule = "|---|---|---|---|---|"
        parts.append("\n".join([f"### {group}", "", header, rule, *rows]))
    return "\n\n".join(parts)


def render() -> str:
    """Render the catalogue file for the generated `questions` block."""
    return render_tables(load_questions(CATALOGUE))
