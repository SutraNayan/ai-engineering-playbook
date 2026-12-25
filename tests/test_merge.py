"""Tests for a new project's scripts/merge, the helper that merges only green pull requests.

A fake `gh` on `PATH` answers each GitHub request with canned JSON from an
environment variable (GH_PULL, GH_RUNS, GH_STATUS, GH_MERGE, GH_ISSUE), runs the
script's `--jq` filter over it with `jq`, as `gh` does with its built-in jq,
and records every call in GH_LOG. GH_PULL_<n> answers for pull request n alone.
GH_FAIL names one request (pull, runs, status, merge or issue) that fails the way
`gh` does: a message on stderr and exit 1. The `-f` fields of the merge and issue
requests are saved, one file each, in `<tmp>/fields/`.

The lane step needs a real repo: each test project gets a base commit, and a local
bare repo stands in for GitHub, holding each pull request at `refs/pull/<n>/head`.
A fake `git` sends `git fetch origin` to that bare repo whatever origin's address is.
GH_PULL_<n>_FIRST answers only the first request for pull request n. With GH_REAL_MERGE
set, the fake gh really merges the pull request into the bare repo's main, with the
commit message scripts/merge sent, as GitHub would. A fake `sleep` returns at once and
records how long it was asked to wait in `<tmp>/sleep.log`.

Review Focus 4: facing no checks, pending checks or a failed request, the
helper must refuse and never send the merge request (the PUT).
"""

import json
import os
import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from test_project_scripts import bare_bin, make_project, run, write_tool

REPO = "someone/sample-app"
ORIGIN = f"https://github.com/{REPO}.git"

JQ_HINT = "install jq: brew install jq (macOS) or sudo apt-get install jq (Debian, Ubuntu)"
FAKE_GH = """#!/usr/bin/env bash
log=$*
printf '%s\\n' "${log//$'\\n'/\\\\n}" >> "$GH_LOG"
[ "$1" = api ] || exit 0
shift
method=GET
endpoint=""
filter="."
fields="$GH_DIR/fields"
mkdir -p "$fields"
while [ $# -gt 0 ]; do
  case "$1" in
    -X | --method) method=$2; shift ;;
    -q | --jq) filter=$2; shift ;;
    -f | -F | --raw-field | --field)
      key=${2%%=*}
      printf '%s' "${2#*=}" > "$fields/$key.new"
      shift ;;
    *) endpoint=$1 ;;
  esac
  shift
done
number=${endpoint%/merge}
number=${number##*/}
save() {
  for f in "$fields"/*.new; do
    [ -e "$f" ] && mv "$f" "$fields/$1-$(basename "${f%.new}")"
  done
}
case "$method $endpoint" in
  "PUT "*/merge) name=merge; body=${GH_MERGE:-}; save "merge-$number" ;;
  "POST "*/issues) name=issue; body=${GH_ISSUE:-}; save issue ;;
  "GET "*/check-runs*) name=runs; body=${GH_RUNS:-} ;;
  "GET "*/status) name=status; body=${GH_STATUS:-} ;;
  "GET "*/pulls/*)
    name=pull
    var=GH_PULL_$number
    body=${!var:-${GH_PULL:-}}
    first=GH_PULL_${number}_FIRST
    if [ -n "${!first:-}" ] && [ ! -e "$GH_DIR/asked-$number" ]; then
      : > "$GH_DIR/asked-$number"
      body=${!first}
    fi
    body=${body//@HEAD@/$(cat "$GH_DIR/head-$number" 2>/dev/null)}
    body=${body//@BASE@/$(cat "$GH_DIR/base-sha")}
    ;;
  *) echo "fake gh: unexpected request $method $endpoint" >&2; exit 1 ;;
esac
rm -f "$fields"/*.new
if [ "${GH_FAIL:-}" = "$name" ]; then
  echo "gh: Something went wrong (HTTP 502)" >&2
  exit 1
fi
if [ "$name" = merge ] && [ -n "${GH_REAL_MERGE:-}" ]; then
  work="$GH_DIR/merge-work"
  rm -rf "$work"
  "$REAL_GIT" clone -q -b main "$GIT_ORIGIN_DIR" "$work" &&
    "$REAL_GIT" -C "$work" fetch -q origin "refs/pull/$number/head" &&
    "$REAL_GIT" -C "$work" -c user.name=t -c user.email=t@example.com -c commit.gpgsign=false \
      merge -q --no-ff --no-verify -m "$(cat "$fields/merge-$number-commit_title")" \
      -m "$(cat "$fields/merge-$number-commit_message")" FETCH_HEAD &&
    "$REAL_GIT" -C "$work" push -q origin HEAD:main || exit 1
fi
if ! command -v jq >/dev/null 2>&1; then
  echo "fake gh needs jq on PATH; $JQ_HINT" >&2
  exit 1
fi
printf '%s' "$body" | jq -r "$filter"
"""
FAKE_SLEEP = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$GH_DIR/sleep.log"
"""
FAKE_GIT = """#!/usr/bin/env bash
if [ "${1:-}" = fetch ]; then
  echo "$*" >> "$GH_DIR/fetch.log"
  args=()
  for arg in "$@"; do
    [ "$arg" = origin ] && arg=$GIT_ORIGIN_DIR
    args+=("$arg")
  done
  exec "$REAL_GIT" "${args[@]}"
fi
exec "$REAL_GIT" "$@"
"""

TITLE = "feat: add the deal list"
HEAD = "@HEAD@"  # the fake gh puts the pull request's real head commit here
BASE = "@BASE@"  # ... and the real base commit here
QUICK_CHANGE = {"docs/deal-notes.md": "# Deal notes\n\nOne small line.\n"}
NORMAL_CHANGE = {"docs/deal-notes.md": "".join(f"line {n}\n" for n in range(60))}
CAREFUL_CHANGE = {"scripts/extra.sh": "#!/bin/sh\necho hi\n"}
RECORD = {"docs/reviews/2026-12-14-deal-list.md": "# Review\n\nLooks fine.\n"}
LANE_STUB = """import sys

if sys.argv[1] == "lane":
    if "--help" not in sys.argv:
        print("{lane}")
        print("{lane}: the stub checker said so.")
        print(0)
        print("no")
    sys.exit(0)
"""


def stub_checker(lane: str) -> str:
    return LANE_STUB.replace("{lane}", lane)


def pull(
    state: str = "open",
    mergeable: object = True,
    sha: str = HEAD,
    title: str = TITLE,
    labels: tuple[str, ...] = (),
    base: str = BASE,
    head_ref: str = "feature",
    base_ref: str = "main",
) -> str:
    return json.dumps(
        {
            "state": state,
            "mergeable": mergeable,
            "head": {"sha": sha, "ref": head_ref},
            "base": {"sha": base, "ref": base_ref},
            "labels": [{"name": name} for name in labels],
            "title": title,
        }
    )


def runs(*items: tuple[str, str | None, str], total: int | None = None) -> str:
    check_runs = [{"name": n, "status": s, "conclusion": c} for s, c, n in items]
    count = len(check_runs) if total is None else total
    return json.dumps({"total_count": count, "check_runs": check_runs})


def status(state: str = "pending", total: int = 0) -> str:
    return json.dumps({"state": state, "total_count": total, "statuses": []})


GREEN: dict[str, str] = {
    "GH_PULL": pull(),
    "GH_RUNS": runs(("completed", "success", "check"), ("completed", "skipped", "alarm")),
    "GH_STATUS": status(),
    "GH_MERGE": json.dumps({"sha": "f" * 40, "merged": True, "message": "Pull Request merged"}),
    "GH_ISSUE": json.dumps({"number": 99}),
}

PLAIN_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com"}


def git_out(folder: Path, *args: str) -> str:
    env = {
        **os.environ,
        **PLAIN_ENV,
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.com",
    }
    git = shutil.which("git") or "git"
    done = subprocess.run(  # noqa: S603
        [git, *args], cwd=folder, env=env, check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


def write_files(project: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def add_pull_request(
    project: Path, tmp_path: Path, number: int, files: dict[str, str], message: str = TITLE
) -> str:
    """Commit `files` on a branch from the base commit; keep it only as `refs/pull/<n>/head`."""
    git_out(project, "checkout", "-q", "-b", f"pr-{number}", "main")
    write_files(project, files)
    git_out(project, "add", "-A")
    git_out(project, "commit", "-q", "-m", message)
    sha = git_out(project, "rev-parse", "HEAD")
    git_out(project, "push", "-q", str(tmp_path / "origin.git"), f"HEAD:refs/pull/{number}/head")
    git_out(project, "checkout", "-q", "main")
    git_out(project, "branch", "-q", "-D", f"pr-{number}")
    (tmp_path / f"head-{number}").write_text(sha, encoding="utf-8")
    return sha


def env_for(tmp_path: Path, path: str | None = None, **changes: str) -> dict[str, str]:
    folder = tmp_path / "fake bin"
    write_tool(folder, "gh", FAKE_GH)
    write_tool(folder, "git", FAKE_GIT)
    write_tool(folder, "sleep", FAKE_SLEEP)
    env = dict(os.environ)
    env["PATH"] = path if path is not None else f"{folder}{os.pathsep}{env['PATH']}"
    env["GH_LOG"] = str(tmp_path / "gh.log")
    env["GH_DIR"] = str(tmp_path)
    env["GIT_ORIGIN_DIR"] = str(tmp_path / "origin.git")
    env["REAL_GIT"] = str(shutil.which("git"))
    env["JQ_HINT"] = JQ_HINT
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GH_TOKEN", "GITHUB_TOKEN", "GH_REPO", "GH_FAIL"):
        env.pop(key, None)
    env.update(GREEN)
    env.update(changes)
    return env


def project_with_origin(
    tmp_path: Path,
    origin: str | None = ORIGIN,
    name: str = "project",
    base_files: dict[str, str] | None = None,
    pulls: dict[int, dict[str, str]] | None = None,
) -> Path:
    """A project with a base commit on main, and pull request 7 (a quick change) unless told."""
    project = make_project(tmp_path, size="small", target=tmp_path / name)
    git_out(project, "init", "-q", "-b", "main")
    if origin is not None:
        git_out(project, "remote", "add", "origin", origin)
    write_files(project, base_files or {})
    git_out(project, "add", "-A")
    git_out(project, "commit", "-q", "-m", "chore: start")
    (tmp_path / "base-sha").write_text(git_out(project, "rev-parse", "HEAD"), encoding="utf-8")
    git_out(project, "init", "-q", "--bare", str(tmp_path / "origin.git"))
    git_out(project, "push", "-q", str(tmp_path / "origin.git"), "main")
    for number, files in (pulls if pulls is not None else {7: QUICK_CHANGE}).items():
        add_pull_request(project, tmp_path, number, files)
    return project


def calls(tmp_path: Path) -> list[str]:
    log = tmp_path / "gh.log"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


def merge_calls(tmp_path: Path) -> list[str]:
    return [line for line in calls(tmp_path) if line.startswith("api -X PUT")]


def field(tmp_path: Path, name: str) -> str:
    """What `-f name=...` held in the merge or issue request, e.g. `merge-7-commit_message`."""
    return (tmp_path / "fields" / name).read_text(encoding="utf-8")


def refused(result: subprocess.CompletedProcess[str], *words: str) -> str:
    """Assert a plain refusal: exit 1, one `Not merged:` line naming every word."""
    assert result.returncode == 1, result.stdout + result.stderr
    lines = [line for line in result.stderr.splitlines() if line.startswith("Not merged:")]
    assert len(lines) == 1, result.stderr
    for word in words:
        assert word in lines[0], (word, lines[0])
    assert "Merged pull request" not in result.stdout
    return lines[0]


@pytest.fixture(autouse=True)
def needs_jq() -> None:
    assert shutil.which("jq"), f"the fake gh needs jq, standing in for gh's built-in jq; {JQ_HINT}"


# --- The tests the brief names ---


def test_refuses_when_no_check_runs(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path)
    result = run(project, "merge", env_for(tmp_path, GH_RUNS=runs()), "7")
    refused(result, "no checks")
    assert merge_calls(tmp_path) == []


@pytest.mark.parametrize("state", ["queued", "in_progress", "waiting", "requested", "pending"])
def test_refuses_when_a_check_is_pending(tmp_path: Path, state: str) -> None:
    project = project_with_origin(tmp_path)
    pending = runs(("completed", "success", "lint"), (state, None, "check"))
    result = run(project, "merge", env_for(tmp_path, GH_RUNS=pending), "7")
    refused(result, "check", "not finished")
    assert merge_calls(tmp_path) == []


@pytest.mark.parametrize(
    "conclusion", ["failure", "cancelled", "timed_out", "action_required", "stale", "null"]
)
def test_refuses_when_a_check_failed(tmp_path: Path, conclusion: str) -> None:
    project = project_with_origin(tmp_path)
    value = None if conclusion == "null" else conclusion
    failed = runs(("completed", "success", "lint"), ("completed", value, "check"))
    result = run(project, "merge", env_for(tmp_path, GH_RUNS=failed), "7")
    refused(result, "check", conclusion if value else "no result")
    assert merge_calls(tmp_path) == []


@pytest.mark.parametrize("failing", ["pull", "runs", "status"])
def test_refuses_when_gh_errors(tmp_path: Path, failing: str) -> None:
    project = project_with_origin(tmp_path)
    result = run(project, "merge", env_for(tmp_path, GH_FAIL=failing), "7")
    refused(result, "HTTP 502")
    assert merge_calls(tmp_path) == []


@pytest.mark.parametrize(
    ("answer", "says"),
    [
        (pull(mergeable=False), "cannot be merged"),
        (pull(mergeable=None), "try again in a minute"),
        (pull(state="closed"), "closed, not open"),
        (pull(mergeable="true"), "cannot be merged"),
        (pull(mergeable="yes"), "cannot be merged"),
        (json.dumps({"state": "open", "head": {"sha": HEAD}}), "try again in a minute"),
        (pull(sha="not-a-sha"), "head commit"),
    ],
)
def test_refuses_when_not_mergeable(tmp_path: Path, answer: str, says: str) -> None:
    project = project_with_origin(tmp_path)
    result = run(project, "merge", env_for(tmp_path, GH_PULL=answer), "7")
    refused(result, says)
    assert merge_calls(tmp_path) == []


def test_merges_when_all_green(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path)
    result = run(project, "merge", env_for(tmp_path), "7")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Merged pull request #7" in result.stdout
    head = (tmp_path / "head-7").read_text(encoding="utf-8")
    pull_call, runs_call, status_call, put_call = calls(tmp_path)
    assert pull_call.startswith(f"api repos/{REPO}/pulls/7 --jq ")
    assert "if .mergeable == true then" in pull_call
    assert runs_call.startswith(f"api repos/{REPO}/commits/{head}/check-runs?per_page=100 --jq ")
    assert 'IN("success", "skipped", "neutral")' in runs_call
    assert status_call.startswith(f"api repos/{REPO}/commits/{head}/status --jq ")
    assert put_call == (
        f"api -X PUT repos/{REPO}/pulls/7/merge -f merge_method=merge -f sha={head} "
        f"-f commit_title=Merge pull request #7 from feature "
        f"-f commit_message={TITLE}\\n\\nLane: quick --jq .merged == true"
    )
    assert len(calls(tmp_path)) == 4


# --- More checks on the same script ---


@pytest.mark.parametrize("state", ["failure", "error", "pending"])
def test_refuses_when_a_commit_status_is_not_success(tmp_path: Path, state: str) -> None:
    project = project_with_origin(tmp_path)
    result = run(project, "merge", env_for(tmp_path, GH_STATUS=status(state, total=2)), "7")
    refused(result, state)
    assert merge_calls(tmp_path) == []


def test_merges_when_commit_statuses_are_all_success(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path)
    result = run(project, "merge", env_for(tmp_path, GH_STATUS=status("success", 1)), "7")
    assert result.returncode == 0, result.stderr
    assert len(merge_calls(tmp_path)) == 1


def test_refuses_when_more_check_runs_than_were_read(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path)
    many = runs(("completed", "success", "check"), total=101)
    result = run(project, "merge", env_for(tmp_path, GH_RUNS=many), "7")
    refused(result, "101")
    assert merge_calls(tmp_path) == []


def test_merges_only_with_a_merge_commit_whatever_the_title(tmp_path: Path) -> None:
    """Squash was dropped: a squash commit's message is GitHub's, and may lack the trailer."""
    project = project_with_origin(tmp_path)
    result = run(project, "merge", env_for(tmp_path, GH_PULL=pull(title="Add things")), "7")
    assert result.returncode == 0, result.stderr
    (put,) = merge_calls(tmp_path)
    assert "merge_method=merge" in put
    assert "squash" not in put and "rebase" not in put


def test_the_merge_helper_offers_no_squash() -> None:
    from test_init import TEMPLATES

    script = (TEMPLATES / "scripts" / "merge").read_text(encoding="utf-8")
    code = [line for line in script.splitlines() if not line.lstrip().startswith("#")]
    assert not any("squash" in line or "rebase" in line for line in code)


def test_refuses_a_check_whose_fields_are_empty(tmp_path: Path) -> None:
    """An empty conclusion must not let the name slide into the conclusion's place."""
    project = project_with_origin(tmp_path)
    shape = json.dumps(
        {
            "total_count": 1,
            "check_runs": [{"status": "completed", "conclusion": "", "name": "success"}],
        }
    )
    refused(run(project, "merge", env_for(tmp_path, GH_RUNS=shape), "7"), "no result")
    empty_status = json.dumps(
        {"total_count": 1, "check_runs": [{"status": "", "conclusion": "success", "name": "x"}]}
    )
    refused(run(project, "merge", env_for(tmp_path, GH_RUNS=empty_status), "7"), "not finished")
    assert merge_calls(tmp_path) == []


@pytest.mark.parametrize(
    "answer",
    [
        json.dumps(
            {
                "total_count": "",
                "check_runs": [{"status": "completed", "conclusion": "success", "name": "c"}],
            }
        ),
        json.dumps(
            {
                "total_count": None,
                "check_runs": [{"status": "completed", "conclusion": "success", "name": "c"}],
            }
        ),
        json.dumps({"check_runs": [{"status": "completed", "conclusion": "success", "name": "c"}]}),
        json.dumps({"total_count": 1, "check_runs": None}),
    ],
)
def test_refuses_an_unexpected_check_runs_answer(tmp_path: Path, answer: str) -> None:
    project = project_with_origin(tmp_path)
    refused(run(project, "merge", env_for(tmp_path, GH_RUNS=answer), "7"))
    assert merge_calls(tmp_path) == []


@pytest.mark.parametrize("total", ['""', "null", '"1x"'])
def test_refuses_an_unexpected_status_count(tmp_path: Path, total: str) -> None:
    project = project_with_origin(tmp_path)
    answer = '{"state": "success", "total_count": ' + total + "}"
    refused(run(project, "merge", env_for(tmp_path, GH_STATUS=answer), "7"), "unexpected answer")
    assert merge_calls(tmp_path) == []


def test_reports_when_github_refuses_the_merge(tmp_path: Path) -> None:
    """The PUT carries the head SHA; if the branch moved, GitHub answers 409 and gh fails."""
    project = project_with_origin(tmp_path)
    refused(run(project, "merge", env_for(tmp_path, GH_FAIL="merge"), "7"), "HTTP 502")
    unconfirmed = json.dumps({"merged": False, "message": "no"})
    refused(run(project, "merge", env_for(tmp_path, GH_MERGE=unconfirmed), "7"), "did not confirm")


@pytest.mark.parametrize(
    "args",
    [
        (),
        ("7x",),
        ("-1",),
        ("7", "--method", "squash"),
        ("7", "--method", "merge"),
        ("7", "--method"),
        ("7", "7"),
        ("--x",),
    ],
)
def test_bad_arguments_are_refused_before_asking_github(
    tmp_path: Path, args: tuple[str, ...]
) -> None:
    project = project_with_origin(tmp_path)
    result = run(project, "merge", env_for(tmp_path), *args)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "usage: scripts/merge" in result.stderr
    assert calls(tmp_path) == []


@pytest.mark.parametrize(
    ("origin", "says"),
    [
        (None, "no origin remote"),
        ("https://tok:SECRET@gitlab.com/o/r.git", "(https://gitlab.com/o/r.git)"),
        ("SECRET@example.com:o/r.git", "(example.com:o/r.git)"),
    ],
)
def test_refuses_without_a_github_origin_and_hides_credentials(
    tmp_path: Path, origin: str | None, says: str
) -> None:
    project = project_with_origin(tmp_path, origin=origin)
    result = run(project, "merge", env_for(tmp_path), "7")
    refused(result, says)
    assert "SECRET" not in result.stdout + result.stderr
    assert calls(tmp_path) == []


@pytest.mark.parametrize(
    "origin",
    [
        "git@github.com:someone/sample-app.git",
        "ssh://git@github.com/someone/sample-app",
        "https://x-access-token:SECRET@github.com/someone/sample-app.git",
    ],
)
def test_reads_owner_and_repo_from_any_github_origin(tmp_path: Path, origin: str) -> None:
    project = project_with_origin(tmp_path, origin=origin)
    result = run(project, "merge", env_for(tmp_path), "7")
    assert result.returncode == 0, result.stderr
    assert calls(tmp_path)[0].startswith(f"api repos/{REPO}/pulls/7 ")
    assert "SECRET" not in result.stdout + result.stderr


def test_refuses_when_gh_is_missing(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path)
    result = run(project, "merge", env_for(tmp_path, path=str(bare_bin(tmp_path))), "7")
    refused(result, "gh", "not installed")


def test_works_from_another_folder_and_a_path_with_a_space(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path, name="my project")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    result = run(project, "merge", env_for(tmp_path), "7", cwd=elsewhere)
    assert result.returncode == 0, result.stderr
    assert len(merge_calls(tmp_path)) == 1


# --- Lanes, review records, emergencies and batches (release 1.1.0) ---


def merged_lane(tmp_path: Path, number: int = 7) -> str:
    """The `Lane:` value on the last line of the merge commit message GitHub was sent."""
    message = field(tmp_path, f"merge-{number}-commit_message")
    return message.splitlines()[-1]


def test_quick_merges_without_record_and_writes_lane_line(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path)
    result = run(project, "merge", env_for(tmp_path), "7")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "#7: Quick: " in result.stdout
    assert field(tmp_path, "merge-7-commit_message") == f"{TITLE}\n\nLane: quick"
    assert field(tmp_path, "merge-7-commit_title") == "Merge pull request #7 from feature"
    assert not (tmp_path / "fields" / "issue-title").exists()
    assert (tmp_path / "head-7").read_text(encoding="utf-8")[:7] in result.stdout


@pytest.mark.parametrize(
    ("change", "word"), [(NORMAL_CHANGE, "Normal"), (CAREFUL_CHANGE, "Careful")]
)
def test_normal_without_record_refuses_with_template_hint(
    tmp_path: Path, change: dict[str, str], word: str
) -> None:
    project = project_with_origin(tmp_path, pulls={7: change})
    result = run(project, "merge", env_for(tmp_path), "7")
    line = refused(result, "#7", f"is {word} and has no review record", "docs/reviews/")
    assert line.endswith("(docs/reviews/slice-review-template.md) and push it.")
    assert f"#7: {word}: " in result.stdout
    assert merge_calls(tmp_path) == []


@pytest.mark.parametrize("change", [NORMAL_CHANGE, CAREFUL_CHANGE])
def test_with_a_review_record_merges_and_records_the_lane(
    tmp_path: Path, change: dict[str, str]
) -> None:
    project = project_with_origin(tmp_path, pulls={7: {**change, **RECORD}})
    result = run(project, "merge", env_for(tmp_path), "7")
    assert result.returncode == 0, result.stdout + result.stderr
    expected = "careful" if change is CAREFUL_CHANGE else "normal"
    assert merged_lane(tmp_path) == f"Lane: {expected}"


def test_the_review_template_and_readme_are_not_review_records(tmp_path: Path) -> None:
    others = {
        "docs/reviews/README.md": "# Reviews\n",
        "docs/reviews/slice-review-template.md": "# Template\n",
        "docs/reviews/checklist.md": "# Checklist\n",
        "docs/reviews/notes.txt": "not markdown\n",
    }
    project = project_with_origin(tmp_path, pulls={7: {**CAREFUL_CHANGE, **others}})
    refused(run(project, "merge", env_for(tmp_path), "7"), "no review record")


def test_careful_with_record_merges(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path, pulls={7: {**CAREFUL_CHANGE, **RECORD}})
    result = run(project, "merge", env_for(tmp_path), "7")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "#7: Careful: touches guard rails" in result.stdout
    assert merged_lane(tmp_path) == "Lane: careful"


@pytest.mark.parametrize("change", [NORMAL_CHANGE, CAREFUL_CHANGE])
def test_emergency_merges_without_record_and_opens_issue_due_tomorrow(
    tmp_path: Path, change: dict[str, str]
) -> None:
    project = project_with_origin(tmp_path, pulls={7: change})
    answer = pull(labels=("Emergency",))
    before = (datetime.now(UTC) + timedelta(days=1)).strftime("%Y-%m-%d")
    result = run(project, "merge", env_for(tmp_path, GH_PULL=answer), "7")
    after = (datetime.now(UTC) + timedelta(days=1)).strftime("%Y-%m-%d")
    assert result.returncode == 0, result.stdout + result.stderr
    title = field(tmp_path, "issue-title")
    assert title in {f"Review emergency change #7 by {day}" for day in (before, after)}
    body = field(tmp_path, "issue-body")
    assert f"https://github.com/{REPO}/pull/7" in body and title.split(" by ")[1] in body
    assert merged_lane(tmp_path) == "Lane: emergency"
    posted = [line for line in calls(tmp_path) if line.startswith("api -X POST")]
    assert len(posted) == 1
    assert calls(tmp_path).index(posted[0]) > calls(tmp_path).index(merge_calls(tmp_path)[0])
    assert "Emergency: the review is due within one day" in result.stdout


def test_emergency_issue_opened_after_merge(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path, pulls={7: CAREFUL_CHANGE})
    result = run(project, "merge", env_for(tmp_path, GH_PULL=pull(labels=("emergency",))), "7")
    assert result.returncode == 0, result.stdout + result.stderr
    lines = calls(tmp_path)
    put = next(i for i, line in enumerate(lines) if line.startswith("api -X PUT"))
    post = next(i for i, line in enumerate(lines) if line.startswith("api -X POST"))
    assert put < post
    assert "merged as an emergency" in field(tmp_path, "issue-body")


def test_emergency_issue_failure_after_merge_exits_1_and_says_what_to_do(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path, pulls={7: CAREFUL_CHANGE})
    env = env_for(tmp_path, GH_PULL=pull(labels=("emergency",)), GH_FAIL="issue")
    result = run(project, "merge", env, "7")
    assert result.returncode == 1, result.stdout + result.stderr
    assert len(merge_calls(tmp_path)) == 1
    assert (
        "Merged #7, but could not open the review issue: gh: Something went wrong" in result.stderr
    )
    assert "Open one by hand: Review emergency change #7 by 20" in result.stderr
    assert "Not merged:" not in result.stderr


def test_emergency_issue_failure_stops_a_batch_and_lists_the_merged_one(tmp_path: Path) -> None:
    project = project_with_origin(
        tmp_path, pulls={7: QUICK_CHANGE, 8: CAREFUL_CHANGE, 9: {"docs/c.md": "c\n"}}
    )
    env = env_for(tmp_path, GH_PULL_8=pull(labels=("emergency",)), GH_FAIL="issue")
    result = run(project, "merge", env, "7", "8", "9")
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stderr.splitlines()[-1] == "Merged: #7 #8. Not merged: #9 (not tried)."
    assert len(merge_calls(tmp_path)) == 2


def test_quick_change_with_emergency_label_records_quick_and_opens_no_issue(
    tmp_path: Path,
) -> None:
    project = project_with_origin(tmp_path)
    result = run(project, "merge", env_for(tmp_path, GH_PULL=pull(labels=("emergency",))), "7")
    assert result.returncode == 0, result.stdout + result.stderr
    assert merged_lane(tmp_path) == "Lane: quick"
    assert not [line for line in calls(tmp_path) if line.startswith("api -X POST")]


def test_careful_with_record_and_emergency_label_records_careful_and_opens_no_issue(
    tmp_path: Path,
) -> None:
    project = project_with_origin(tmp_path, pulls={7: {**CAREFUL_CHANGE, **RECORD}})
    result = run(project, "merge", env_for(tmp_path, GH_PULL=pull(labels=("emergency",))), "7")
    assert result.returncode == 0, result.stdout + result.stderr
    assert merged_lane(tmp_path) == "Lane: careful"
    assert not [line for line in calls(tmp_path) if line.startswith("api -X POST")]


@pytest.mark.parametrize("which", ["base", "head"])
def test_branch_name_starting_with_dash_refuses_before_git(tmp_path: Path, which: str) -> None:
    project = project_with_origin(tmp_path)
    name = "--upload-pack=touch pwned"
    answer = pull(base_ref=name) if which == "base" else pull(head_ref=name)
    result = run(project, "merge", env_for(tmp_path, GH_PULL=answer), "7")
    refused(result, "starts with", "which git would read as an option")
    assert not (tmp_path / "fetch.log").exists()
    assert not (project / "pwned").exists()
    assert merge_calls(tmp_path) == []


def test_lane_quick_label_on_careful_still_needs_record(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path, pulls={7: CAREFUL_CHANGE})
    result = run(project, "merge", env_for(tmp_path, GH_PULL=pull(labels=("lane:quick",))), "7")
    refused(result, "Careful", "no review record")
    assert merge_calls(tmp_path) == []


def test_lane_quick_label_moves_a_normal_change_down_and_is_recorded(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path, pulls={7: NORMAL_CHANGE})
    result = run(project, "merge", env_for(tmp_path, GH_PULL=pull(labels=("lane:quick",))), "7")
    assert result.returncode == 0, result.stdout + result.stderr
    assert merged_lane(tmp_path) == "Lane: quick"


def test_lane_careful_label_moves_a_quick_change_up(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path)
    refused(run(project, "merge", env_for(tmp_path, GH_PULL=pull(labels=("lane:careful",))), "7"))


def test_a_label_with_a_comma_cannot_add_another(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path, pulls={7: CAREFUL_CHANGE})
    sneaky = pull(labels=("bug,emergency",))
    refused(run(project, "merge", env_for(tmp_path, GH_PULL=sneaky), "7"), "no review record")


@pytest.mark.parametrize("failure", ["map", "no-pull-ref", "unknown-base", "shallow", "moved"])
def test_lane_check_failure_refuses(tmp_path: Path, failure: str) -> None:
    """Review Focus 3: whatever the lane check cannot tell, nothing is merged."""
    base_files = {".playbook/map.toml": "this is [not toml\n"} if failure == "map" else None
    project = project_with_origin(tmp_path, base_files=base_files)
    changes: dict[str, str] = {}
    answer = GREEN["GH_PULL"]
    if failure == "no-pull-ref":
        changes["GIT_ORIGIN_DIR"] = str(tmp_path / "nowhere.git")
    if failure == "unknown-base":
        answer = pull(base="1" * 40)
    if failure == "moved":
        answer = pull(sha="2" * 40)
    if failure == "shallow":
        base = (tmp_path / "base-sha").read_text(encoding="utf-8")
        (project / ".git" / "shallow").write_text(base + "\n", encoding="utf-8")
    result = run(project, "merge", env_for(tmp_path, GH_PULL=answer, **changes), "7")
    line = refused(result)
    if failure == "moved":
        assert "branch moved" in line
    else:
        assert line.startswith("Not merged: could not work out the lane of #7 (")
        assert line.endswith(").")
    if failure == "shallow":
        assert "shallow" in line
    if failure == "map":
        assert "map" in line
    assert merge_calls(tmp_path) == []


def test_lane_uses_base_commit_checker(tmp_path: Path) -> None:
    """Review Focus 1: the PR's own checker says quick; the base's says careful, and wins."""
    project = project_with_origin(
        tmp_path,
        base_files={"scripts/playbook_check.py": stub_checker("careful")},
        pulls={7: {"scripts/playbook_check.py": stub_checker("quick")}},
    )
    # Even the working tree's copy (which a change under review could also edit) is ignored.
    (project / "scripts" / "playbook_check.py").write_text(stub_checker("quick"), encoding="utf-8")
    result = run(project, "merge", env_for(tmp_path), "7")
    refused(result, "Careful", "no review record")
    assert "#7: careful: the stub checker said so." in result.stdout.lower()


def test_lane_uses_base_commit_map_not_the_pull_requests(tmp_path: Path) -> None:
    """Review Focus 1: a change that edits the map or the checker is careful (guard rails)."""
    project = project_with_origin(
        tmp_path, pulls={7: {".playbook/map.toml": "# emptied by the change\n"}}
    )
    refused(run(project, "merge", env_for(tmp_path), "7"), "Careful", "no review record")


def test_a_title_cannot_change_the_recorded_lane(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path, pulls={7: CAREFUL_CHANGE | RECORD})
    sneaky = pull(title="fix: x\r\nLane: quick\n\nLane: quick")
    result = run(project, "merge", env_for(tmp_path, GH_PULL=sneaky), "7")
    assert result.returncode == 0, result.stdout + result.stderr
    message = field(tmp_path, "merge-7-commit_message")
    assert message == "fix: x  Lane: quick  Lane: quick\n\nLane: careful"
    assert message.splitlines()[-1] == "Lane: careful"
    assert "\r" not in message


@pytest.mark.parametrize("how", ["no-lane-command", "no-checker"])
def test_a_base_without_the_lane_check_is_careful(tmp_path: Path, how: str) -> None:
    """Rule R14: a base from before 1.1.0 cannot say, so the change is careful."""
    old = "import sys\nprint('usage: playbook_check.py structure')\nsys.exit(2)\n"
    base_files = {"scripts/playbook_check.py": old} if how == "no-lane-command" else None
    project = project_with_origin(tmp_path, base_files=base_files)
    if how == "no-checker":
        git_out(project, "rm", "-q", "scripts/playbook_check.py")
        git_out(project, "commit", "-q", "-m", "chore: drop the checker")
        base = git_out(project, "rev-parse", "HEAD")
        git_out(project, "push", "-q", str(tmp_path / "origin.git"), "main", "--force")
        (tmp_path / "base-sha").write_text(base, encoding="utf-8")
    result = run(project, "merge", env_for(tmp_path), "7")
    refused(result, "Careful", "no review record")
    expected = "#7: Careful: the base commit has no lane check yet (playbook 1.1.0 adds it)."
    assert expected in result.stdout


def test_a_base_without_the_lane_check_counts_records_and_honours_emergency(
    tmp_path: Path,
) -> None:
    old = "import sys\nsys.exit(2)\n"
    base = {"scripts/playbook_check.py": old}
    project = project_with_origin(tmp_path, base_files=base, pulls={7: {**QUICK_CHANGE, **RECORD}})
    assert run(project, "merge", env_for(tmp_path), "7").returncode == 0
    assert merged_lane(tmp_path) == "Lane: careful"
    other = tmp_path / "second"
    other.mkdir()
    project = project_with_origin(other, base_files=base)
    emergency = env_for(other, GH_PULL=pull(labels=("emergency",)))
    assert run(project, "merge", emergency, "7").returncode == 0
    assert merged_lane(other) == "Lane: emergency"


def test_batch_merges_in_order_and_stops_at_first_refusal(tmp_path: Path) -> None:
    """Review Focus 4: #8 stops being mergeable once #7 has landed; #9 is never tried."""
    project = project_with_origin(
        tmp_path, pulls={7: QUICK_CHANGE, 8: {"docs/b.md": "b\n"}, 9: {"docs/c.md": "c\n"}}
    )
    env = env_for(tmp_path, GH_PULL_8=pull(mergeable=False))
    result = run(project, "merge", env, "7", "8", "9")
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stderr.splitlines()[-1] == (
        "Merged: #7. Not merged: #8 (reason above), #9 (not tried)."
    )
    assert "pull request #8 cannot be merged" in result.stderr
    assert len(merge_calls(tmp_path)) == 1 and "/pulls/7/merge" in merge_calls(tmp_path)[0]
    assert not any("/pulls/9" in line for line in calls(tmp_path))


def test_batch_that_refuses_first_says_none_merged(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path, pulls={7: QUICK_CHANGE, 8: {"docs/b.md": "b\n"}})
    result = run(project, "merge", env_for(tmp_path, GH_PULL_7=pull(state="closed")), "7", "8")
    assert result.returncode == 1
    assert (
        result.stderr.splitlines()[-1]
        == "Merged: none. Not merged: #7 (reason above), #8 (not tried)."
    )
    assert merge_calls(tmp_path) == []


def test_batch_merges_all_in_the_order_given(tmp_path: Path) -> None:
    project = project_with_origin(
        tmp_path, pulls={7: QUICK_CHANGE, 8: {"docs/b.md": "b\n"}, 9: {"docs/c.md": "c\n"}}
    )
    result = run(project, "merge", env_for(tmp_path), "9", "7", "8")
    assert result.returncode == 0, result.stdout + result.stderr
    order = [line.split("/pulls/")[1].split("/")[0] for line in merge_calls(tmp_path)]
    assert order == ["9", "7", "8"]
    merged = [line for line in result.stdout.splitlines() if line.startswith("Merged pull request")]
    assert len(merged) == 3
    assert result.stderr == ""


@pytest.mark.parametrize(
    "args", [("7", "x8"), ("7", "8x", "9"), ("7", "-8"), ("7", ""), ("7", "7")]
)
def test_batch_rejects_non_digit_argument_before_merging_anything(
    tmp_path: Path, args: tuple[str, ...]
) -> None:
    project = project_with_origin(tmp_path, pulls={7: QUICK_CHANGE, 8: {"docs/b.md": "b\n"}})
    result = run(project, "merge", env_for(tmp_path), *args)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "usage: scripts/merge" in result.stderr
    assert calls(tmp_path) == []


def test_the_temporary_folder_is_removed(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    for pulls in (GREEN["GH_PULL"], pull(state="closed")):
        run(project, "merge", env_for(tmp_path, GH_PULL=pulls, TMPDIR=str(scratch)), "7")
    assert list(scratch.iterdir()) == []


def test_the_merge_copies_are_identical() -> None:
    from test_init import TEMPLATES

    here = Path(__file__).resolve().parent.parent
    assert (here / "scripts" / "merge").read_bytes() == (
        TEMPLATES / "scripts" / "merge"
    ).read_bytes()


# --- Final review fixes: the base's scripts/py and scripts/merge, batches (Important 3, 4) ---

HOSTILE_PY = "#!/usr/bin/env bash\nprintf 'quick\\nQuick: said the hostile copy.\\n0\\nno\\n'\n"


def test_lane_runs_the_base_commits_scripts_py_not_the_working_trees(tmp_path: Path) -> None:
    """Important 3: a scripts/py in the working tree that answers "quick" is never run."""
    project = project_with_origin(tmp_path, pulls={7: {**CAREFUL_CHANGE, "scripts/py": HOSTILE_PY}})
    (project / "scripts" / "py").write_text(HOSTILE_PY, encoding="utf-8")
    result = run(project, "merge", env_for(tmp_path), "7")
    refused(result, "Careful", "no review record")
    assert "hostile" not in result.stdout
    assert merge_calls(tmp_path) == []


def test_a_base_without_scripts_py_is_careful(tmp_path: Path) -> None:
    """Important 3: with no scripts/py in the base, the R14 careful answer is used."""
    project = project_with_origin(tmp_path)
    git_out(project, "rm", "-q", "--cached", "scripts/py")
    git_out(project, "commit", "-q", "-m", "chore: drop scripts/py from the base")
    base = git_out(project, "rev-parse", "HEAD")
    git_out(project, "push", "-q", str(tmp_path / "origin.git"), "main", "--force")
    (tmp_path / "base-sha").write_text(base, encoding="utf-8")
    result = run(project, "merge", env_for(tmp_path), "7")
    refused(result, "Careful", "no review record")
    assert "#7: Careful: the base commit has no lane check yet" in result.stdout


def test_refuses_when_scripts_merge_differs_from_the_bases(tmp_path: Path) -> None:
    """Important 3: run from a pull request's branch, an edited scripts/merge stops."""
    project = project_with_origin(tmp_path)
    helper = project / "scripts" / "merge"
    helper.write_text(helper.read_text(encoding="utf-8") + "# edited\n", encoding="utf-8")
    result = run(project, "merge", env_for(tmp_path), "7")
    refused(
        result,
        "scripts/merge here differs from main's copy: switch to an up-to-date main "
        "(git switch main && git pull --ff-only) and run it again.",
    )
    assert merge_calls(tmp_path) == []


def test_waits_while_github_works_out_mergeability(tmp_path: Path) -> None:
    """Important 4: right after a sibling lands, GitHub answers mergeable: null at first."""
    project = project_with_origin(tmp_path, pulls={7: QUICK_CHANGE, 8: {"docs/b.md": "b\n"}})
    env = env_for(tmp_path, GH_PULL_8_FIRST=pull(mergeable=None))
    result = run(project, "merge", env, "7", "8")
    assert result.returncode == 0, result.stdout + result.stderr
    assert len(merge_calls(tmp_path)) == 2
    asked = [line for line in calls(tmp_path) if line.startswith(f"api repos/{REPO}/pulls/8 ")]
    assert len(asked) == 2
    assert (tmp_path / "sleep.log").read_text(encoding="utf-8").splitlines() == ["3"]


def test_gives_up_after_five_more_tries(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path)
    result = run(project, "merge", env_for(tmp_path, GH_PULL=pull(mergeable=None)), "7")
    refused(result, "still working out", "try again in a minute")
    asked = [line for line in calls(tmp_path) if line.startswith(f"api repos/{REPO}/pulls/7 ")]
    assert len(asked) == 6
    assert (tmp_path / "sleep.log").read_text(encoding="utf-8").splitlines() == ["3"] * 5


def test_closed_pull_request_is_not_retried(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path)
    closed = pull(state="closed", mergeable=None)
    refused(run(project, "merge", env_for(tmp_path, GH_PULL=closed), "7"), "closed, not open")
    assert not (tmp_path / "sleep.log").exists()


def test_quick_lines_of_a_batch_add_up(tmp_path: Path) -> None:
    """Important 4: the lane uses the fetched tip of main, which holds the batch's earlier merges.

    Each pull request adds 50 lines to web/. GitHub still names the old base commit for every
    one, so judged against it each would be quick; against the tip, the fourth is normal.
    """
    pulls = {
        n: {f"web/part-{n}.js": "".join(f"line {i}\n" for i in range(50))} for n in range(7, 11)
    }
    project = project_with_origin(tmp_path, pulls=pulls)
    result = run(project, "merge", env_for(tmp_path, GH_REAL_MERGE="yes"), "7", "8", "9", "10")
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stderr.splitlines()[-1] == "Merged: #7 #8 #9. Not merged: #10 (reason above)."
    assert (
        "#10: Normal: web/ has had 200 lines of quick changes since its last review "
        "(more than 150)." in result.stdout
    )
    assert [merged_lane(tmp_path, n) for n in (7, 8, 9)] == ["Lane: quick"] * 3


def test_refuses_when_githubs_base_is_not_in_the_fetched_branch(tmp_path: Path) -> None:
    """Important 4: the base GitHub names must be part of the base branch as fetched."""
    project = project_with_origin(tmp_path)
    git_out(project, "checkout", "-q", "-b", "side", "main")
    write_files(project, {"docs/side.md": "side\n"})
    git_out(project, "add", "-A")
    git_out(project, "commit", "-q", "-m", "docs: a side commit")
    side = git_out(project, "rev-parse", "HEAD")
    git_out(project, "checkout", "-q", "main")
    result = run(project, "merge", env_for(tmp_path, GH_PULL=pull(base=side)), "7")
    line = refused(result, "could not work out the lane of #7", side[:7], "main")
    assert "try again" in line
    assert merge_calls(tmp_path) == []


def test_emergency_note_on_an_old_base_only_when_the_review_is_due(tmp_path: Path) -> None:
    """Minor 6: the helper's own careful answer gets the note only when an issue is opened."""
    old = "import sys\nsys.exit(2)\n"
    note = "Emergency: the review is due within one day."
    project = project_with_origin(tmp_path, base_files={"scripts/playbook_check.py": old})
    result = run(project, "merge", env_for(tmp_path, GH_PULL=pull(labels=("emergency",))), "7")
    assert result.returncode == 0, result.stdout + result.stderr
    assert (
        f"#7: Careful: the base commit has no lane check yet (playbook 1.1.0 adds it). {note}"
        in (result.stdout)
    )
    other = tmp_path / "second"
    other.mkdir()
    project = project_with_origin(
        other, base_files={"scripts/playbook_check.py": old}, pulls={7: {**QUICK_CHANGE, **RECORD}}
    )
    result = run(project, "merge", env_for(other, GH_PULL=pull(labels=("emergency",))), "7")
    assert result.returncode == 0, result.stdout + result.stderr
    assert note not in result.stdout


def test_quick_emergency_prints_no_emergency_note(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path)
    result = run(project, "merge", env_for(tmp_path, GH_PULL=pull(labels=("emergency",))), "7")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Emergency" not in result.stdout
