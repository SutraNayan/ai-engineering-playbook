"""Tests for a new project's scripts/merge, the helper that merges only green pull requests.

A fake `gh` on `PATH` answers each GitHub request with canned JSON from an
environment variable (GH_PULL, GH_RUNS, GH_STATUS, GH_MERGE, GH_ISSUE, GH_ISSUES), runs
the script's `--jq` filter over it with `jq`, as `gh` does with its built-in jq,
and records every call in GH_LOG. GH_PULL_<n> answers for pull request n alone.
GH_JOBS and GH_NOTES (a check's annotations) hold one answer for each check's id; an id
they leave out is "Not Found", as on GitHub. GH_RUNS_ALL answers for every attempt
(`filter=all`), and is GH_RUNS unless told. GH_RUNS_AFTER and GH_STATUS_AFTER take over
once the project's (fake) full check has run in the fresh copy. GH_FAIL names one request
(pull, runs, status, job, notes, issues, merge, issue or recheck) that fails the way `gh`
does: a message on stderr and exit 1. The `-f` fields of the merge and issue requests are
saved, one file each, in `<tmp>/fields/` (a re-check issue's as `recheck-...`).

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
    --paginate) ;;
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
# by_id ANSWERS: print the answer for the check whose id is in the address.
by_id() {
  id=${endpoint%%\\?*}
  id=${id%/annotations}
  printf '%s' "$1" | jq -ce --arg id "${id##*/}" '.[$id] // empty'
}
not_found() {
  echo "gh: Not Found (HTTP 404)" >&2
  exit 1
}
case "$method $endpoint" in
  "PUT "*/merge) name=merge; body=${GH_MERGE:-}; save "merge-$number" ;;
  "POST "*/issues)
    name=issue
    case "$(cat "$fields/title.new")" in "Re-check main"*) name=recheck ;; esac
    body=${GH_ISSUE:-}
    save "$name" ;;
  "GET "*/issues\\?*) name=issues; body=${GH_ISSUES:-} ;;
  "GET "*/actions/jobs/*) name=job; body=$(by_id "${GH_JOBS:-}") || not_found ;;
  "GET "*/check-runs/*/annotations*) name=notes; body=$(by_id "${GH_NOTES:-}") || not_found ;;
  "GET "*/check-runs*)
    name=runs
    body=${GH_RUNS:-}
    case "$endpoint" in *filter=all*) body=${GH_RUNS_ALL:-$body} ;; esac
    [ ! -e "$GH_DIR/check-env" ] || body=${GH_RUNS_AFTER:-$body} ;;
  "GET "*/status)
    name=status
    body=${GH_STATUS:-}
    [ ! -e "$GH_DIR/check-env" ] || body=${GH_STATUS_AFTER:-$body} ;;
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
    head_repo: int | None = 1,
) -> str:
    return json.dumps(
        {
            "state": state,
            "mergeable": mergeable,
            "head": {
                "sha": sha,
                "ref": head_ref,
                "repo": None if head_repo is None else {"id": head_repo},
            },
            "base": {"sha": base, "ref": base_ref, "repo": {"id": 1}},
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
    "GH_ISSUES": "[]",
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
    issues_call, pull_call, runs_call, status_call, put_call = calls(tmp_path)
    assert issues_call.startswith(f"api --paginate repos/{REPO}/issues?state=open&per_page=100 ")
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
    assert len(calls(tmp_path)) == 5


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
    assert calls(tmp_path)[1].startswith(f"api repos/{REPO}/pulls/7 ")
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


# --- The backup merge, for when GitHub has no minutes (release 1.3.0) ---

BLOCKED = (
    "The job was not started because recent account payments have failed or your spending "
    "limit needs to be increased. Please check the 'Billing & plans' section in your settings"
)
MOVED = "main or the pull request changed while the check ran; try again."
LOCAL_CHECK_FAILED = "the full check failed in a fresh copy (above). Nothing was merged."
# Stands in for the project's own scripts/setup and scripts/check: it notes its folder, its
# arguments, the parents of the commit it runs on and its environment.
FAKE_STEP = """#!/usr/bin/env bash
printf '%s\\n' "{name}|$PWD|$*|$(git log -1 --format=%P)" >> "$GH_DIR/ran.log"
env > "$GH_DIR/{name}-env"
echo "the fake {name} ran"
eval "${{DURING_{upper}:-}}"
exit "${{EXIT_{upper}:-0}}"
"""
FAKE_STEPS = {
    f"scripts/{name}": FAKE_STEP.format(name=name, upper=name.upper())
    for name in ("setup", "check")
}


def check_run(
    number: int,
    name: str,
    conclusion: str | None = "failure",
    status: str = "completed",
    app: str | None = "github-actions",
) -> dict[str, object]:
    return {
        "id": number,
        "name": name,
        "status": status,
        "conclusion": conclusion,
        "app": None if app is None else {"slug": app},
    }


def check_runs(*items: dict[str, object]) -> str:
    return json.dumps({"total_count": len(items), "check_runs": items})


def job(number: int, steps: object = ()) -> dict[str, object]:
    return {"id": number, "conclusion": "failure", "steps": steps}


def note(message: str) -> list[dict[str, str]]:
    return [{"path": ".github", "annotation_level": "failure", "message": message}]


# What GitHub answers when it never starts the checks, as of December 2026, cut to what matters.
NEVER_STARTED: dict[str, str] = {
    "GH_RUNS": check_runs(
        check_run(103, "claude", "skipped"), check_run(102, "lane"), check_run(101, "check")
    ),
    "GH_JOBS": json.dumps({"101": job(101), "102": job(102)}),
    "GH_NOTES": json.dumps({"101": note(BLOCKED), "102": note(BLOCKED)}),
}


def backup_project(tmp_path: Path, change: dict[str, str] | None = None, **more: str) -> Path:
    """A project whose setup and check are the fakes, and pull request 7."""
    base = {**FAKE_STEPS, **more}
    return project_with_origin(tmp_path, base_files=base, pulls={7: change or QUICK_CHANGE})


def backup(
    project: Path, tmp_path: Path, *args: str, **changes: str
) -> subprocess.CompletedProcess[str]:
    env = env_for(tmp_path, **{**NEVER_STARTED, **changes})
    return run(project, "merge", env, "--backup", *(args or ("7",)))


def ran(tmp_path: Path) -> list[list[str]]:
    """Each run of the fake setup and check: its name, folder, arguments and parent commits."""
    log = tmp_path / "ran.log"
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return [line.split("|") for line in lines]


def posts(tmp_path: Path) -> list[str]:
    return [line for line in calls(tmp_path) if line.startswith("api -X POST")]


def move_main(project: Path, tmp_path: Path, files: dict[str, str]) -> str:
    """Commit `files` on the stand-in GitHub's main, as if another change had landed."""
    write_files(project, files)
    git_out(project, "add", "-A")
    git_out(project, "commit", "-q", "-m", "docs: another change")
    git_out(project, "push", "-q", str(tmp_path / "origin.git"), "main")
    return git_out(project, "rev-parse", "HEAD")


def test_backup_merges_when_github_never_started_the_checks(tmp_path: Path) -> None:
    project = backup_project(tmp_path)
    tip = move_main(project, tmp_path, {"docs/other.md": "other\n"})
    result = backup(project, tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert len(merge_calls(tmp_path)) == 1
    assert field(tmp_path, "merge-7-commit_message") == (
        f"{TITLE}\n\nChecked: full check in a fresh copy, because GitHub had no minutes\n"
        "Lane: quick"
    )
    head = (tmp_path / "head-7").read_text(encoding="utf-8")
    assert f"-f sha={head} " in merge_calls(tmp_path)[0]

    setup, check = ran(tmp_path)
    assert (setup[0], setup[2]) == ("setup", "--ci")
    assert (check[0], check[2]) == ("check", "--base origin/main")
    assert setup[1] == check[1] != str(project)
    assert setup[3] == check[3] == f"{tip} {head}"
    assert "the fake setup ran" in result.stdout and "the fake check ran" in result.stdout
    assert not Path(check[1]).exists()

    assert len(posts(tmp_path)) == 1
    log = calls(tmp_path)
    assert log.index(posts(tmp_path)[0]) > log.index(merge_calls(tmp_path)[0])
    title = field(tmp_path, "recheck-title")
    assert title == "Re-check main on GitHub: #7 was merged with a backup check"
    body = field(tmp_path, "recheck-body")
    for words in (
        "no minutes",
        "f" * 40,
        head,
        "re-run them on `main`",
        "close this",
        "fix `main`",
    ):
        assert words in body, words
    assert "issue #99" in result.stdout
    assert "CI now runs again on main" not in result.stdout


def test_backup_accepts_a_reviewed_careful_change(tmp_path: Path) -> None:
    project = backup_project(tmp_path, {**CAREFUL_CHANGE, **RECORD})
    result = backup(project, tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert merged_lane(tmp_path) == "Lane: careful"


REAL_FAILURE = 'the check "check" really failed, so a backup merge is not allowed. Fix it first.'
CANNOT_TELL = 'could not tell why the check "check" did not pass, so a backup merge is not allowed.'
RAN_STEPS = [{"name": "Set up job", "conclusion": "success"}]


@pytest.mark.parametrize(
    ("changes", "says"),
    [
        pytest.param(
            {
                "GH_RUNS": check_runs(check_run(101, "check")),
                "GH_JOBS": json.dumps({"101": job(101, RAN_STEPS)}),
                "GH_NOTES": json.dumps({"101": note("Process completed with exit code 1.")}),
            },
            REAL_FAILURE,
            id="ran-and-failed",
        ),
        pytest.param(
            {
                "GH_RUNS": check_runs(check_run(101, "check"), check_run(102, "lane")),
                "GH_JOBS": json.dumps({"101": job(101), "102": job(102, RAN_STEPS)}),
            },
            REAL_FAILURE.replace('"check"', '"lane"'),
            id="one-blocked-one-failed",
        ),
        pytest.param(
            {
                "GH_RUNS": check_runs(
                    check_run(101, "check"), check_run(102, "lane", None, "in_progress")
                )
            },
            'the check "lane" has not finished yet (in_progress); try again when it has.',
            id="one-blocked-one-pending",
        ),
        pytest.param(
            {"GH_NOTES": json.dumps({"101": note("The runner was lost."), "102": note(BLOCKED)})},
            CANNOT_TELL,
            id="unknown-message",
        ),
        pytest.param(
            {"GH_NOTES": json.dumps({"101": note(f"Note: {BLOCKED}"), "102": note(BLOCKED)})},
            CANNOT_TELL,
            id="message-only-quoted",
        ),
        pytest.param(
            {"GH_JOBS": json.dumps({"101": job(101, RAN_STEPS), "102": job(102)})},
            REAL_FAILURE,
            id="job-with-steps-that-writes-the-message-itself",
        ),
        pytest.param(
            {"GH_JOBS": json.dumps({"101": job(101, None), "102": job(102)})},
            CANNOT_TELL,
            id="job-without-a-list-of-steps",
        ),
        pytest.param(
            {"GH_JOBS": json.dumps({"101": job(999), "102": job(102)})},
            CANNOT_TELL,
            id="another-job-answered",
        ),
        pytest.param(
            {"GH_JOBS": json.dumps({"102": job(102)})}, CANNOT_TELL, id="check-that-is-not-a-job"
        ),
        pytest.param(
            {"GH_RUNS": check_runs(check_run(101, "check"), check_run(102, "x", app="other"))},
            REAL_FAILURE.replace('"check"', '"x"'),
            id="failed-check-from-another-app",
        ),
        pytest.param(
            {"GH_RUNS": check_runs(check_run(101, "check"), check_run(102, "x", app=None))},
            REAL_FAILURE.replace('"check"', '"x"'),
            id="failed-check-from-no-app",
        ),
        pytest.param(
            {"GH_NOTES": json.dumps({"101": [], "102": note(BLOCKED)})},
            CANNOT_TELL,
            id="no-annotations",
        ),
        pytest.param(
            {"GH_FAIL": "notes"}, CANNOT_TELL.replace('"check"', '"lane"'), id="no-answer"
        ),
        pytest.param(
            {"GH_RUNS": check_runs(check_run(101, "check", "cancelled"))},
            CANNOT_TELL,
            id="cancelled",
        ),
        pytest.param(
            {"GH_RUNS": check_runs(check_run(101, "check", None))}, CANNOT_TELL, id="no-conclusion"
        ),
        pytest.param(
            {"GH_RUNS": GREEN["GH_RUNS"]},
            "GitHub ran its checks, so use a normal merge: scripts/merge 7.",
            id="all-green",
        ),
        pytest.param(
            {"GH_RUNS": check_runs(check_run(102, "lane"))}, '"check"', id="only-lane-blocked"
        ),
        pytest.param(
            {"GH_RUNS": check_runs(check_run(101, "check", "success"), check_run(102, "lane"))},
            '"check"',
            id="check-passed-lane-blocked",
        ),
        pytest.param({"GH_RUNS": runs()}, "no checks have run", id="no-checks"),
        pytest.param({"GH_STATUS": status("failure", 1)}, "failure, not success", id="status"),
        pytest.param({"GH_PULL": pull(state="closed")}, "closed, not open", id="closed"),
        pytest.param({"GH_PULL": pull(head_repo=2)}, "another repo", id="fork"),
        pytest.param({"GH_PULL": pull(head_repo=None)}, "another repo", id="deleted-fork"),
    ],
)
def test_backup_refuses(tmp_path: Path, changes: dict[str, str], says: str) -> None:
    project = backup_project(tmp_path)
    refused(backup(project, tmp_path, **changes), says)
    assert merge_calls(tmp_path) == []
    assert posts(tmp_path) == []
    assert ran(tmp_path) == []


def test_backup_refuses_without_a_review_record(tmp_path: Path) -> None:
    project = backup_project(tmp_path, NORMAL_CHANGE)
    refused(backup(project, tmp_path), "is Normal and has no review record")
    assert merge_calls(tmp_path) == []
    assert ran(tmp_path) == []


def test_backup_refuses_from_a_copy_that_is_not_mains(tmp_path: Path) -> None:
    project = backup_project(tmp_path)
    helper = project / "scripts" / "merge"
    helper.write_text(helper.read_text(encoding="utf-8") + "# edited\n", encoding="utf-8")
    refused(backup(project, tmp_path), "scripts/merge here differs from main's copy")
    assert merge_calls(tmp_path) == []
    assert ran(tmp_path) == []


def test_backup_refuses_when_main_has_no_helper_to_compare(tmp_path: Path) -> None:
    project = backup_project(tmp_path)
    git_out(project, "rm", "-q", "--cached", "scripts/merge")
    git_out(project, "commit", "-q", "-m", "chore: drop scripts/merge from main")
    git_out(project, "push", "-q", str(tmp_path / "origin.git"), "main")
    refused(backup(project, tmp_path), "main has no scripts/merge")
    assert merge_calls(tmp_path) == []
    assert ran(tmp_path) == []


def test_backup_refuses_when_the_local_check_fails(tmp_path: Path) -> None:
    project = backup_project(tmp_path)
    refused(backup(project, tmp_path, EXIT_CHECK="1"), LOCAL_CHECK_FAILED)
    assert merge_calls(tmp_path) == []
    assert posts(tmp_path) == []


def test_backup_refuses_when_setup_fails(tmp_path: Path) -> None:
    project = backup_project(tmp_path)
    refused(backup(project, tmp_path, EXIT_SETUP="3"), LOCAL_CHECK_FAILED)
    assert merge_calls(tmp_path) == []
    assert [step[0] for step in ran(tmp_path)] == ["setup"]


def test_backup_refuses_on_a_conflict(tmp_path: Path) -> None:
    project = backup_project(tmp_path)
    move_main(project, tmp_path, dict.fromkeys(QUICK_CHANGE, "Something else.\n"))
    refused(backup(project, tmp_path), "conflict")
    assert merge_calls(tmp_path) == []
    assert ran(tmp_path) == []


def test_backup_refuses_when_main_moves_during_the_check(tmp_path: Path) -> None:
    project = backup_project(tmp_path)
    # A new commit on main, made from the pull request's merge the check runs on.
    move = '"$REAL_GIT" push -q "$GIT_ORIGIN_DIR" HEAD:refs/heads/main'
    refused(backup(project, tmp_path, DURING_CHECK=move), MOVED)
    assert merge_calls(tmp_path) == []


@pytest.mark.parametrize(
    "after",
    [pull(sha="2" * 40), pull(state="closed"), pull(base_ref="release")],
    ids=["new-commit", "closed", "aimed-at-another-branch"],
)
def test_backup_refuses_when_the_branch_moves_during_the_check(tmp_path: Path, after: str) -> None:
    project = backup_project(tmp_path)
    changes = {"GH_PULL_7_FIRST": pull(), "GH_PULL_7": after}
    refused(backup(project, tmp_path, **changes), MOVED)
    assert merge_calls(tmp_path) == []
    assert [step[0] for step in ran(tmp_path)] == ["setup", "check"]


@pytest.mark.parametrize(
    "args",
    [(), ("7", "8"), ("7", "7"), ("x",), ("--backup", "7"), ("7", "--force")],
)
def test_backup_takes_one_pull_request(tmp_path: Path, args: tuple[str, ...]) -> None:
    project = backup_project(tmp_path)
    result = run(project, "merge", env_for(tmp_path, **NEVER_STARTED), "--backup", *args)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "scripts/merge --backup <pr-number>" in result.stderr
    assert calls(tmp_path) == []


def test_backup_comes_before_the_number(tmp_path: Path) -> None:
    project = backup_project(tmp_path)
    result = run(project, "merge", env_for(tmp_path, **NEVER_STARTED), "7", "--backup")
    assert result.returncode == 2, result.stdout + result.stderr
    assert calls(tmp_path) == []


def test_a_normal_merge_never_uses_the_backup(tmp_path: Path) -> None:
    project = backup_project(tmp_path)
    env = env_for(tmp_path, **NEVER_STARTED, backup="yes")
    refused(run(project, "merge", env, "7"), 'the check "lane" ended failure')
    assert merge_calls(tmp_path) == []
    assert ran(tmp_path) == []
    assert not any("/actions/jobs/" in line for line in calls(tmp_path))


def test_backup_reports_githubs_own_refusal(tmp_path: Path) -> None:
    """Branch protection that wants a green check says no: that is reported, never changed."""
    project = backup_project(tmp_path)
    refused(backup(project, tmp_path, GH_FAIL="merge"), "HTTP 502")
    assert posts(tmp_path) == []
    assert not any("protection" in line for line in calls(tmp_path))


def test_backup_issue_failure_says_what_to_do(tmp_path: Path) -> None:
    project = backup_project(tmp_path)
    result = backup(project, tmp_path, GH_FAIL="recheck")
    assert result.returncode == 3, result.stdout + result.stderr
    assert len(merge_calls(tmp_path)) == 1
    assert "Merged #7, but could not open the re-check issue: gh: Something" in result.stderr
    assert "Re-check main on GitHub: #7 was merged with a backup check" in result.stderr
    assert "by hand" in result.stderr
    assert "Not merged:" not in result.stderr


@pytest.mark.parametrize(("fail", "code"), [("", 0), ("recheck", 3), ("issue", 3)])
def test_a_backup_of_an_emergency_opens_both_issues(tmp_path: Path, fail: str, code: int) -> None:
    """One issue that cannot be opened must not keep the other from being opened."""
    project = backup_project(tmp_path, CAREFUL_CHANGE)
    result = backup(project, tmp_path, GH_PULL=pull(labels=("emergency",)), GH_FAIL=fail)
    assert result.returncode == code, result.stdout + result.stderr
    assert merged_lane(tmp_path) == "Lane: emergency"
    assert field(tmp_path, "issue-title").startswith("Review emergency change #7")
    assert field(tmp_path, "recheck-title").startswith("Re-check main on GitHub: #7")


def test_an_open_recheck_issue_is_mentioned(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path)
    title = "Re-check main on GitHub: #5 was merged with a backup check"
    issues = [
        {"number": 11, "title": "Something else"},
        {"number": 12, "title": f"{title}\nSNEAKY"},
        {"number": 13, "title": title, "pull_request": {"url": "x"}},
        {"number": 14, "title": f"About: {title}"},
    ]
    result = run(project, "merge", env_for(tmp_path, GH_ISSUES=json.dumps(issues)), "7")
    assert result.returncode == 0, result.stdout + result.stderr
    reminders = [line for line in result.stdout.splitlines() if "Reminder" in line]
    assert reminders == ["Reminder: main still needs its GitHub check (issue #12)."]
    assert result.stdout.startswith("Reminder: ")
    assert "SNEAKY" not in result.stdout


@pytest.mark.parametrize(
    "changes",
    [
        {"GH_FAIL": "issues"},
        {"GH_ISSUES": '{"message": "no"}'},
        {"GH_ISSUES": '[{"number": "1; x", "title": "Re-check main on GitHub: #5"}]'},
    ],
)
def test_a_failed_issue_lookup_does_not_stop_a_merge(
    tmp_path: Path, changes: dict[str, str]
) -> None:
    project = project_with_origin(tmp_path)
    result = run(project, "merge", env_for(tmp_path, **changes), "7")
    assert result.returncode == 0, result.stdout + result.stderr
    assert len(merge_calls(tmp_path)) == 1
    assert "Could not look for an open re-check issue" in result.stderr
    assert "Reminder" not in result.stdout


def test_tokens_do_not_reach_the_fresh_copy(tmp_path: Path) -> None:
    project = backup_project(tmp_path)
    hidden = ("GH_TOKEN", "GITHUB_TOKEN", "VIRTUAL_ENV", "GIT_DIR", "GIT_INDEX_FILE", "GIT_PREFIX")
    result = backup(
        project,
        tmp_path,
        GH_TOKEN="only-for-the-helper",  # noqa: S106
        GITHUB_TOKEN="only-for-the-helper",  # noqa: S106
        VIRTUAL_ENV="/somewhere/.venv",
        GIT_DIR=str(project / ".git"),
        GIT_INDEX_FILE=str(project / ".git" / "index"),
        GIT_PREFIX="x/",
    )
    assert result.returncode == 0, result.stdout + result.stderr
    for name in ("setup", "check"):
        seen = (tmp_path / f"{name}-env").read_text(encoding="utf-8").splitlines()
        names = {line.split("=", 1)[0] for line in seen}
        assert not names & set(hidden), name
        assert "only-for-the-helper" not in "\n".join(seen)
        assert "PLAYBOOK_SETUP_CI=1" in seen


def test_the_fresh_copy_ignores_the_owners_own_hooks(tmp_path: Path) -> None:
    """A hook the owner set for all their repos must not judge the throwaway merge."""
    project = backup_project(tmp_path)
    write_tool(tmp_path / "hooks", "commit-msg", "#!/bin/sh\nexit 1\n")
    config = tmp_path / "gitconfig"
    config.write_text(
        f"[core]\n\thooksPath = {tmp_path / 'hooks'}\n[commit]\n\tgpgsign = true\n",
        encoding="utf-8",
    )
    result = backup(project, tmp_path, GIT_CONFIG_GLOBAL=str(config))
    assert result.returncode == 0, result.stdout + result.stderr


# --- Task 7, fix round 1: every attempt, a second look, and GitHub's own way of merging ---

OLD_FAILURE = check_run(90, "check")  # an attempt whose job ran, before the re-run
OLD_JOBS = json.dumps({"90": job(90, RAN_STEPS), "101": job(101), "102": job(102)})


def test_backup_merges_when_every_attempt_was_blocked(tmp_path: Path) -> None:
    project = backup_project(tmp_path)
    result = backup(
        project,
        tmp_path,
        GH_RUNS=check_runs(check_run(101, "check")),
        GH_RUNS_ALL=check_runs(check_run(101, "check"), check_run(91, "check")),
        GH_JOBS=json.dumps({"91": job(91), "101": job(101)}),
        GH_NOTES=json.dumps({"91": note(BLOCKED), "101": note(BLOCKED)}),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    asked = [line for line in calls(tmp_path) if "/check-runs?" in line]
    assert any("/check-runs?filter=all&per_page=100 " in line for line in asked)


@pytest.mark.parametrize(
    ("changes", "says"),
    [
        pytest.param(
            {
                "GH_RUNS": check_runs(check_run(101, "check")),
                "GH_RUNS_ALL": check_runs(check_run(101, "check"), OLD_FAILURE),
                "GH_JOBS": OLD_JOBS,
            },
            REAL_FAILURE,
            id="failed-then-blocked",
        ),
        pytest.param(
            {
                "GH_RUNS": check_runs(check_run(101, "check"), check_run(103, "lint", "success")),
                "GH_RUNS_ALL": check_runs(
                    check_run(101, "check"),
                    check_run(103, "lint", "success"),
                    check_run(90, "lint"),
                ),
                "GH_JOBS": OLD_JOBS,
            },
            REAL_FAILURE.replace('"check"', '"lint"'),
            id="failed-then-passed-with-another-blocked",
        ),
        pytest.param(
            {
                "GH_RUNS": check_runs(check_run(101, "check")),
                "GH_RUNS_ALL": check_runs(check_run(101, "check"), OLD_FAILURE),
            },
            CANNOT_TELL,
            id="an-attempt-it-cannot-explain",
        ),
        pytest.param(
            {
                "GH_RUNS": check_runs(check_run(101, "check")),
                "GH_RUNS_ALL": json.dumps(
                    {"total_count": 101, "check_runs": [check_run(101, "check")]}
                ),
            },
            "101 checks but only 1 could be read",
            id="not-every-attempt-could-be-read",
        ),
        pytest.param(
            {
                "GH_RUNS": check_runs(check_run(101, "check"), check_run(90, "lint")),
                "GH_RUNS_ALL": check_runs(check_run(101, "check")),
                "GH_JOBS": OLD_JOBS,
            },
            REAL_FAILURE.replace('"check"', '"lint"'),
            id="failure-only-in-the-latest-answer",
        ),
        pytest.param(
            {
                "GH_RUNS": check_runs(check_run(103, "check", "success"), check_run(102, "lane")),
                "GH_RUNS_ALL": check_runs(
                    check_run(103, "check", "success"),
                    check_run(102, "lane"),
                    check_run(101, "check"),
                ),
            },
            'the check named "check"',
            id="check-passed-on-its-second-attempt",
        ),
        pytest.param(
            {
                "GH_RUNS": check_runs(check_run(103, "check", "success")),
                "GH_RUNS_ALL": check_runs(
                    check_run(103, "check", "success"), check_run(101, "check")
                ),
            },
            "GitHub ran its checks, so use a normal merge: scripts/merge 7.",
            id="blocked-then-all-passed",
        ),
    ],
)
def test_backup_looks_at_every_attempt(tmp_path: Path, changes: dict[str, str], says: str) -> None:
    project = backup_project(tmp_path)
    refused(backup(project, tmp_path, **changes), says)
    assert merge_calls(tmp_path) == []
    assert ran(tmp_path) == []


@pytest.mark.parametrize(
    ("changes", "says"),
    [
        pytest.param(
            {
                "GH_RUNS_AFTER": check_runs(check_run(90, "check")),
                "GH_JOBS": OLD_JOBS,
            },
            REAL_FAILURE,
            id="really-failed",
        ),
        pytest.param(
            {"GH_RUNS_AFTER": check_runs(check_run(104, "check", None, "in_progress"))},
            'the check "check" has not finished yet (in_progress)',
            id="running",
        ),
        pytest.param(
            {"GH_STATUS_AFTER": status("failure", 1)}, "failure, not success", id="status"
        ),
        pytest.param(
            {"GH_RUNS_AFTER": GREEN["GH_RUNS"]},
            "GitHub ran its checks, so use a normal merge: scripts/merge 7.",
            id="all-passed",
        ),
    ],
)
def test_backup_asks_github_again_after_the_local_check(
    tmp_path: Path, changes: dict[str, str], says: str
) -> None:
    project = backup_project(tmp_path)
    refused(backup(project, tmp_path, **changes), says)
    assert [step[0] for step in ran(tmp_path)] == ["setup", "check"]
    assert merge_calls(tmp_path) == []
    assert posts(tmp_path) == []


def test_a_normal_merge_asks_only_for_the_latest_attempt(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path)
    changes = {"GH_RUNS_ALL": check_runs(OLD_FAILURE), "GH_JOBS": OLD_JOBS}
    result = run(project, "merge", env_for(tmp_path, **changes), "7")
    assert result.returncode == 0, result.stdout + result.stderr
    assert len([line for line in calls(tmp_path) if "/check-runs?" in line]) == 1
    assert (
        len([line for line in calls(tmp_path) if line.split(" --jq")[0].endswith("/status")]) == 1
    )


def test_backup_names_the_checks_that_never_ran(tmp_path: Path) -> None:
    project = backup_project(tmp_path)
    odd = "la`ne\x1b[31m\u202e\n@someone"
    result = backup(
        project,
        tmp_path,
        GH_RUNS=check_runs(
            check_run(103, "claude", "skipped"),
            check_run(104, "lint", "success"),
            check_run(102, odd),
            check_run(101, "check"),
            check_run(105, "claude", "skipped"),
            check_run(101, "check"),
        ),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    never = "GitHub never started: `lane [31m  @someone`, `check`."
    assert f"#7: {never} It skipped: `claude`." in result.stdout
    body = field(tmp_path, "recheck-body")
    assert f"{never} It skipped: `claude`." in body
    assert "`lint`" not in body
    assert not {"\x1b", "\u202e", "\n"} & set(body)


def test_backup_says_nothing_of_skipped_checks_when_there_are_none(tmp_path: Path) -> None:
    project = backup_project(tmp_path)
    result = backup(project, tmp_path, GH_RUNS=check_runs(check_run(101, "check")))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "GitHub never started: `check`." in field(tmp_path, "recheck-body")
    assert "skipped" not in result.stdout + field(tmp_path, "recheck-body")


@pytest.mark.parametrize("where", ["driver", "config", "attributes-file"])
def test_the_throwaway_merge_ignores_a_global_way_to_settle_conflicts(
    tmp_path: Path, where: str
) -> None:
    """A conflict on GitHub is a conflict here, whatever the owner's git would do with it."""
    attributes = "*.md merge=mine\n" if where == "driver" else ""
    project = backup_project(tmp_path, None, **{".gitattributes": attributes})
    move_main(project, tmp_path, dict.fromkeys(QUICK_CHANGE, "Something else.\n"))
    settings = {
        "driver": '[merge "mine"]\n\tdriver = true\n',
        "config": f"[core]\n\tattributesFile = {tmp_path / 'attributes'}\n",
        "attributes-file": "",
    }
    union = "* merge=union\n"
    write_files(tmp_path, {"gitconfig": settings[where], "attributes": union})
    if where == "attributes-file":
        write_files(tmp_path, {"xdg/git/attributes": union})
    env = {"GIT_CONFIG_GLOBAL": str(tmp_path / "gitconfig"), "XDG_CONFIG_HOME": f"{tmp_path}/xdg"}
    refused(backup(project, tmp_path, **env), "conflict")
    assert merge_calls(tmp_path) == []
    assert ran(tmp_path) == []


# --- What GitHub's names and words look like on the owner's screen ---

ODD = "a\x1b[31m\u202e\u200b\nb"
SHOWN = "a [31m   b"


@pytest.mark.parametrize(
    ("changes", "says"),
    [
        pytest.param(
            {"GH_RUNS": runs(("completed", "failure", ODD))},
            f'the check "{SHOWN}" ended failure',
            id="check-name",
        ),
        pytest.param(
            {"GH_RUNS": runs(("completed", ODD, "check"))},
            f'the check "check" ended {SHOWN}',
            id="check-conclusion",
        ),
        pytest.param(
            {"GH_RUNS": runs((ODD, None, "check"))},
            f'the check "check" has not finished yet ({SHOWN})',
            id="check-status",
        ),
        pytest.param({"GH_STATUS": status(ODD, 1)}, f"say {SHOWN}, not", id="commit-status"),
        pytest.param({"GH_PULL": pull(state=ODD)}, f"is {SHOWN}, not open", id="state"),
        pytest.param(
            {"GH_PULL": pull(head_ref=f"-{ODD}")}, f'the branch name "-{SHOWN}"', id="branch"
        ),
        pytest.param(
            {"GH_PULL": pull(base_ref=f"-{ODD}")},
            f'the base branch name "-{SHOWN}"',
            id="base-branch",
        ),
    ],
)
def test_a_refusal_shows_no_control_or_invisible_characters(
    tmp_path: Path, changes: dict[str, str], says: str
) -> None:
    project = project_with_origin(tmp_path)
    result = run(project, "merge", env_for(tmp_path, **changes), "7")
    refused(result, says)
    assert not {"\x1b", "\u202e", "\u200b"} & set(result.stdout + result.stderr)
    assert merge_calls(tmp_path) == []


def test_a_merge_message_has_no_control_or_invisible_characters(tmp_path: Path) -> None:
    project = project_with_origin(tmp_path)
    env = env_for(tmp_path, GH_PULL=pull(title=ODD, head_ref=ODD))
    result = run(project, "merge", env, "7")
    assert result.returncode == 0, result.stdout + result.stderr
    assert field(tmp_path, "merge-7-commit_title") == f"Merge pull request #7 from {SHOWN}"
    assert field(tmp_path, "merge-7-commit_message") == f"{SHOWN}\n\nLane: quick"


def test_a_failed_check_also_points_to_the_backup_merge(tmp_path: Path) -> None:
    """It does not claim to know whether the check failed or never started."""
    project = project_with_origin(tmp_path)
    env = env_for(tmp_path, GH_RUNS=runs(("completed", "failure", "check")))
    line = refused(run(project, "merge", env, "7"))
    assert line == (
        'Not merged: the check "check" ended failure; fix it, push, and try again. Or, if GitHub '
        'never started it, see "backup merge" in the merge skill.'
    )
    assert not any("/actions/jobs/" in call for call in calls(tmp_path))
