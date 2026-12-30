"""Tests for profile loading and validation."""

from pathlib import Path

import pytest

from playbook_tools import generated, profiles
from playbook_tools.questions import Question, load_questions

ROOT = generated.find_root()
FIXTURES = Path(__file__).parent / "fixtures" / "profiles"
PUB = "Example Org; example.org/tool; checked 2026-12-07"


def q(qid: str, applies: str = "always", by: str = "profile", size: str = "small") -> Question:
    return Question(
        id=qid,
        group="code-quality",
        text="t",
        min_size=size,  # type: ignore[arg-type]
        applies_when=applies,  # type: ignore[arg-type]
        answered_by=by,  # type: ignore[arg-type]
        evidence="e",
        document=None,
    )


def make(tmp_path: Path, name: str, body: str, kind: str = "language", extra: str = "") -> Path:
    folder = tmp_path / name
    folder.mkdir()
    (folder / "README.md").write_text("Owner summary.\n", encoding="utf-8")
    (folder / "profile.toml").write_text(
        f'name = "{name}"\nkind = "{kind}"\nsummary = "README.md"\n{extra}\n{body}',
        encoding="utf-8",
    )
    return folder


def answer(qid: str, publisher: str = PUB) -> str:
    pub = f'publisher = "{publisher}"\n' if publisher else ""
    return f'[answers.{qid}]\ntool = "t"\ncommand = "true"\n{pub}\n'


def test_valid_profile_loads() -> None:
    profile = profiles.load_profile(FIXTURES / "language" / "fake-lang")
    assert profile.name == "fake-lang"
    assert profile.kind == "language"
    assert profile.summary.startswith("# fake-lang")
    assert profile.files_dir == FIXTURES / "language" / "fake-lang" / "files"
    assert profile.setup == ("echo setup-fake-lang",)
    assert profile.answers["RE-2"].threshold == profiles.Threshold(80, "min", "% lines")
    assert profile.answers["CQ-1"].schedule == "every"
    assert profile.answers["RE-3"].schedule == "weekly"
    catalogue = load_questions(ROOT / "playbook" / "questions.toml")
    for sub in ("language/fake-lang", "language/fake-strict", "product/web-app"):
        loaded = profiles.load_profile(FIXTURES / sub)
        assert profiles.validate_profile(loaded, catalogue) == []


def test_missing_publisher_rejected(tmp_path: Path) -> None:
    profile = profiles.load_profile(make(tmp_path, "lang", answer("CQ-1", publisher="")))
    errors = profiles.validate_profile(profile, [q("CQ-1")])
    assert any("lang" in e and "CQ-1" in e and "publisher" in e for e in errors)


def test_gap_without_reason_rejected(tmp_path: Path) -> None:
    profile = profiles.load_profile(make(tmp_path, "lang", '[answers.CQ-1]\ngap = ""\n'))
    errors = profiles.validate_profile(profile, [q("CQ-1")])
    assert any("lang" in e and "CQ-1" in e and "gap" in e for e in errors)


def test_unknown_question_rejected(tmp_path: Path) -> None:
    body = answer("CQ-1") + answer("ZZ-9")
    errors = profiles.validate_profile(
        profiles.load_profile(make(tmp_path, "lang", body)), [q("CQ-1")]
    )
    assert any("ZZ-9" in e and "unknown" in e for e in errors)


def test_non_profile_question_rejected(tmp_path: Path) -> None:
    body = answer("CQ-1") + answer("CQ-9")
    errors = profiles.validate_profile(
        profiles.load_profile(make(tmp_path, "lang", body)), [q("CQ-1"), q("CQ-9", by="kit")]
    )
    assert any("CQ-9" in e for e in errors)


def test_unanswered_required_question_reported(tmp_path: Path) -> None:
    errors = profiles.validate_profile(
        profiles.load_profile(make(tmp_path, "lang", answer("CQ-1"))), [q("CQ-1"), q("CQ-2")]
    )
    assert any("CQ-2" in e and "lang" in e for e in errors)


def test_language_must_cover_pe1_and_skips_screens(tmp_path: Path) -> None:
    cat = [q("PE-1"), q("RE-4", "screens")]
    errors = profiles.validate_profile(profiles.load_profile(make(tmp_path, "lang", "")), cat)
    assert any("PE-1" in e for e in errors)
    assert not any("RE-4" in e for e in errors)


def test_product_covers_flag_questions_and_may_add_others(tmp_path: Path) -> None:
    cat = [q("PE-1"), q("RE-4", "screens")]
    prod = profiles.load_profile(make(tmp_path, "web-app", answer("PE-1"), kind="product"))
    errors = profiles.validate_profile(prod, cat)
    assert any("RE-4" in e for e in errors)
    assert not any("PE-1" in e for e in errors)


def test_unknown_product_rejected(tmp_path: Path) -> None:
    prod = profiles.load_profile(make(tmp_path, "toaster", "", kind="product"))
    errors = profiles.validate_profile(prod, [q("CQ-1")])
    assert any("toaster" in e and "product" in e for e in errors)


def test_base_answers_nothing_and_needs_publishers(tmp_path: Path) -> None:
    ok = make(tmp_path, "common", '[tools.gitleaks]\npublisher = "Gitleaks; checked"\n', "base")
    assert profiles.validate_profile(profiles.load_profile(ok), [q("CQ-1")]) == []
    bad = make(tmp_path, "common2", '[tools.gitleaks]\npublisher = ""\n' + answer("CQ-1"), "base")
    errors = profiles.validate_profile(profiles.load_profile(bad), [q("CQ-1")])
    assert any("gitleaks" in e for e in errors)
    assert any("CQ-1" in e and "base" in e for e in errors)


def test_threshold_and_schedule_values_checked(tmp_path: Path) -> None:
    body = '[answers.CQ-1]\ntool = "t"\ncommand = "c"\npublisher = "p"\nschedule = "hourly"\n'
    with pytest.raises(ValueError, match="schedule"):
        profiles.load_profile(make(tmp_path, "a", body))
    body = answer("CQ-1") + 'threshold = { value = 1, direction = "sideways", unit = "x" }\n'
    with pytest.raises(ValueError, match="direction"):
        profiles.load_profile(make(tmp_path, "b", body))
    with pytest.raises(ValueError, match="kind"):
        profiles.load_profile(make(tmp_path, "c", "", kind="odd"))


def test_an_unknown_schedule_is_refused(tmp_path: Path) -> None:
    body = answer("CQ-1") + 'schedule = "nightly"\n'
    with pytest.raises(ValueError, match="use every or weekly"):
        profiles.load_profile(make(tmp_path, "lang", body))


def test_find_profiles_and_duplicates(tmp_path: Path) -> None:
    found = profiles.find_profiles(FIXTURES)
    assert set(found) == {"fake-lang", "fake-strict", "web-app"}
    make(tmp_path, "dup", "")
    nested = tmp_path / "x"
    nested.mkdir()
    make(nested, "dup", "")
    with pytest.raises(ValueError, match="dup"):
        profiles.find_profiles(tmp_path)


def test_precommit_names_only_questions_the_profile_answers(tmp_path: Path) -> None:
    body = answer("CQ-1") + '[answers.CQ-2]\ngap = "none yet"\n'
    extra = 'precommit = ["CQ-1", "CQ-2", "CQ-9", "ruff-check"]'
    profile = profiles.load_profile(make(tmp_path, "lang", body, extra=extra))
    errors = profiles.validate_profile(profile, [q("CQ-1"), q("CQ-2")])
    hook_errors = [e for e in errors if "precommit" in e]
    assert len(hook_errors) == 3, errors
    assert not any("CQ-1" in e for e in hook_errors)
    for qid in ("CQ-2", "CQ-9", "ruff-check"):
        assert any(qid in e for e in hook_errors), qid
    ok = profiles.load_profile(make(tmp_path, "ok", answer("CQ-1"), extra='precommit = ["CQ-1"]'))
    assert profiles.validate_profile(ok, [q("CQ-1")]) == []


def test_base_profile_may_not_list_precommit_hooks(tmp_path: Path) -> None:
    body = '[tools.gitleaks]\npublisher = "Gitleaks; checked"\n'
    base = make(tmp_path, "common", body, "base", extra='precommit = ["SE-1"]')
    errors = profiles.validate_profile(profiles.load_profile(base), [q("SE-1", by="kit")])
    assert any("precommit" in e and "SE-1" in e for e in errors)


def test_ci_setup_must_be_pinned_to_a_commit(tmp_path: Path) -> None:
    pin = "0123456789abcdef0123456789abcdef01234567"
    good = f"astral-sh/setup-uv@{pin} # v7.1.0"
    bad = ["astral-sh/setup-uv@v7", f"astral-sh/setup-uv@{pin}", f"x@{pin} # v1", "a/b@c\nd"]
    extra = "ci_setup = " + str([good, *bad]).replace("'", '"').replace("\n", "\\n")
    profile = profiles.load_profile(make(tmp_path, "lang", answer("CQ-1"), extra=extra))
    errors = [e for e in profiles.validate_profile(profile, [q("CQ-1")]) if "ci_setup" in e]
    assert len(errors) == len(bad), errors
    assert not any(good in e for e in errors)


def test_precommit_may_not_name_a_weekly_step(tmp_path: Path) -> None:
    body = (
        answer("CQ-1") + f'[answers.CQ-2]\ntool = "slow"\ncommand = "true"\npublisher = "{PUB}"\n'
    )
    body += 'schedule = "weekly"\n'
    extra = 'precommit = ["CQ-1", "CQ-2"]'
    profile = profiles.load_profile(make(tmp_path, "lang", body, extra=extra))
    errors = [
        e for e in profiles.validate_profile(profile, [q("CQ-1"), q("CQ-2")]) if "precommit" in e
    ]
    assert len(errors) == 1, errors
    assert "CQ-2" in errors[0] and "weekly" in errors[0]


def test_code_roots_and_folders_load_and_need_path_and_holds(tmp_path: Path) -> None:
    extra = (
        'code_roots = ["app/__package__"]\n'
        '[[folder]]\npath = "app"\nholds = "The app"\n'
        '[[folder]]\npath = "app/__package__/core"\nholds = " "\n'
        '[[folder]]\npath = ""\nholds = "Nothing"\n'
    )
    profile = profiles.load_profile(make(tmp_path, "base-ish", "", kind="base", extra=extra))
    assert profile.code_roots == ("app/__package__",)
    assert profile.folders[0] == profiles.Folder("app", "The app")
    errors = profiles.validate_profile(profile, [])
    assert errors == [
        "base-ish folder app/__package__/core: holds is missing",
        "base-ish folder #3: path is missing",
    ]


def test_sizes_on_folders_and_file_sets_load_and_validate(tmp_path: Path) -> None:
    extra = (
        '[[folder]]\npath = "app"\nholds = "The app"\nmin_size = "full"\n'
        '[[folder]]\npath = "lib"\nholds = "Lib"\nmax_size = "huge"\n'
        '[[folder]]\npath = "odd"\nholds = "Odd"\nmin_size = "full"\nmax_size = "small"\n'
        '[[files]]\npath = "files/small"\nmax_size = "small"\n'
        '[[files]]\npath = "files/full"\nmin_size = "full"\n'
        '[[files]]\npath = " "\nmin_size = "tiny"\n'
    )
    folder = make(tmp_path, "sized", "", kind="base", extra=extra)
    profile = profiles.load_profile(folder)
    assert profile.folders[0] == profiles.Folder("app", "The app", "full", "full")
    assert profile.file_sets[0] == profiles.FileSet(folder / "files" / "small", "small", "small")
    assert profile.file_sets[1] == profiles.FileSet(folder / "files" / "full", "full", "full")
    assert profiles.validate_profile(profile, []) == [
        "sized folder lib: unknown max_size 'huge'; use small or full",
        "sized folder odd: min_size full is above max_size small",
        "sized files #3: path is missing",
        "sized files #3: unknown min_size 'tiny'; use small or full",
    ]


def test_without_file_sets_the_files_folder_is_for_every_size(tmp_path: Path) -> None:
    folder = make(tmp_path, "plain", "", kind="base")
    profile = profiles.load_profile(folder)
    assert profile.file_sets == (profiles.FileSet(folder / "files", "small", "full"),)
    assert profiles.Folder("x", "y") == profiles.Folder("x", "y", "small", "full")


def test_ci_setup_entry_may_carry_inputs(tmp_path: Path) -> None:
    pin = "0123456789abcdef0123456789abcdef01234567"
    uses = f"actions/setup-node@{pin} # v7.2.0"
    extra = (
        "ci_setup = [\n"
        f'  {{ uses = "{uses}", with = {{ node-version = "26" }} }},\n'
        f'  {{ uses = "{uses}", with = {{ "bad key" = "1" }} }},\n'
        '  { with = { node-version = "26" } },\n'
        f'  {{ uses = "{uses}", with = {{ cache = "a\\nb" }} }},\n'
        "]"
    )
    profile = profiles.load_profile(make(tmp_path, "lang", answer("CQ-1"), extra=extra))
    assert profile.ci_setup[0] == profiles.CiStep(uses, (("node-version", "26"),))
    errors = [e for e in profiles.validate_profile(profile, [q("CQ-1")]) if "ci_setup" in e]
    assert any("bad key" in e for e in errors), errors
    assert any("not pinned" in e for e in errors), errors
    assert any("cache" in e and "line break" in e for e in errors), errors
    assert len(errors) == 3, errors
    number = f'ci_setup = [{{ uses = "{uses}", with = {{ node-version = 26 }} }}]'
    with pytest.raises(ValueError, match="node-version must be a string"):
        profiles.load_profile(make(tmp_path, "num", answer("CQ-1"), extra=number))


def test_answer_may_apply_to_full_projects_only(tmp_path: Path) -> None:
    body = answer("RE-3") + 'min_size = "full"\n' + answer("CQ-3") + 'min_size = "huge"\n'
    profile = profiles.load_profile(make(tmp_path, "lang", body))
    assert profile.answers["RE-3"].min_size == "full"
    errors = profiles.validate_profile(profile, [q("RE-3", size="full"), q("CQ-3")])
    assert errors == ["lang CQ-3: unknown min_size 'huge'; use small or full"]


def test_bad_min_size_does_not_hide_the_answers_other_errors(tmp_path: Path) -> None:
    body = '[answers.CQ-1]\ntool = "t"\nmin_size = "huge"\n'
    profile = profiles.load_profile(make(tmp_path, "lang", body))
    errors = profiles.validate_profile(profile, [q("CQ-1")])
    assert errors == [
        "lang CQ-1: unknown min_size 'huge'; use small or full",
        "lang CQ-1: command is missing",
        "lang CQ-1: publisher is missing",
    ]


def test_full_only_answer_refused_where_small_projects_need_it(tmp_path: Path) -> None:
    body = answer("CQ-1") + 'min_size = "full"\n'
    lang = profiles.load_profile(make(tmp_path, "lang", body))
    errors = profiles.validate_profile(lang, [q("CQ-1")])
    assert len(errors) == 1, errors
    assert errors[0].startswith("lang CQ-1: min_size full leaves small projects"), errors
    # A product profile need not cover CQ-1 at all, so it may cover it for full projects only.
    product = profiles.load_profile(make(tmp_path, "web-app", body, kind="product"))
    assert profiles.validate_profile(product, [q("CQ-1")]) == []
    # A screens question that small projects get must be covered for them too.
    (tmp_path / "s").mkdir()
    screens = profiles.load_profile(
        make(tmp_path / "s", "web-app", answer("AC-9") + 'min_size = "full"\n', kind="product")
    )
    found = profiles.validate_profile(screens, [q("AC-9", applies="screens")])
    assert len(found) == 1 and "min_size full leaves small projects" in found[0], found


def test_ci_setup_entry_refuses_unknown_keys(tmp_path: Path) -> None:
    uses = "actions/setup-node@0123456789abcdef0123456789abcdef01234567 # v7.2.0"
    typo = f'ci_setup = [{{ uses = "{uses}", wiht = {{ node-version = "26" }} }}]'
    with pytest.raises(ValueError, match="unknown key 'wiht'; use uses and with"):
        profiles.load_profile(make(tmp_path, "lang", answer("CQ-1"), extra=typo))


def test_profile_guard_rails_load_and_default_to_none(tmp_path: Path) -> None:
    plain = profiles.load_profile(make(tmp_path, "plain", ""))
    assert plain.guard_rails == ()
    listed = profiles.load_profile(make(tmp_path, "listed", "", extra='guard_rails = ["a.toml"]'))
    assert listed.guard_rails == ("a.toml",)


@pytest.mark.parametrize("value", ["[1]", '"a.toml"', '["a.toml", 2]'])
def test_profile_guard_rails_must_be_strings(tmp_path: Path, value: str) -> None:
    folder = make(tmp_path, "bad", "", extra=f"guard_rails = {value}")
    with pytest.raises(ValueError, match="guard_rails"):
        profiles.load_profile(folder)
