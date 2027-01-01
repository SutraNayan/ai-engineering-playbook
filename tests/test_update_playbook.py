"""Tests for scripts/update-playbook, which installs the playbook in a person's AI tools.

GitHub is a local repo here, Claude Code is a pretend program, and home is an empty folder,
so nothing on the computer that runs the tests is read or changed.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from test_project_scripts import BASH4_ONLY, BASICS, write_tool

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "update-playbook"
URL = "https://github.com/SutraNayan/ai-engineering-playbook.git"
SKILLS = ("start-a-project", "audit-a-project", "set-up-checks")
NAME = "SutraNayan/ai-engineering-playbook"
# It behaves like Claude Code 2.1.358 did on 2026-12-30. It installs from its own copy of the
# marketplace, which only `marketplace update` refreshes. The files in $STATE: `source` (where
# the marketplace comes from), `copy` (the version in its copy), `plugin`, `off`, `project` (a
# plugin of one project), `shared` (only a project names the marketplace), `broken` (nothing can
# be installed). Removing the marketplace drops every plugin from it, a project's too.
CLAUDE = """#!/usr/bin/env bash
pwd >> "$STATE/where"
cd "$STATE" || exit 1
case "$*" in
  "plugin marketplace list")
    [ ! -e mute ] || exit 1
    printf 'Configured marketplaces:\\n\\n  > other-directory\\n    Source: Built in (Other)\\n'
    [ ! -e source ] || printf '\\n  > engineering-playbook\\n    Source: %s\\n' "$(cat source)" ;;
  "plugin marketplace add SutraNayan/ai-engineering-playbook")
    echo "GitHub (SutraNayan/ai-engineering-playbook)" > source; cp newest copy ;;
  "plugin marketplace update engineering-playbook")
    cp newest copy ;;
  "plugin marketplace remove engineering-playbook --scope user")
    [ ! -e stuckmarket ] || exit 1
    [ ! -e shared ] || { echo "it is not declared in user settings"; exit 1; }
    rm -f source copy plugin off project ;;
  "plugin uninstall --scope user playbook@engineering-playbook")
    [ ! -e stuck ] || exit 1
    rm plugin && rm -f off ;;
  "plugin list")
    [ ! -e nolist ] || exit 1
    [ ! -e lastlist ] || touch nolist
    echo "Installed plugins:"
    show() { printf '\\n  > %s\\n    Version: %s\\n    Scope: %s\\n' "$1" "$2" "$3"; }
    show other@somewhere 9.9.9 user
    [ ! -e project ] || show playbook@engineering-playbook "$(cat project)" project
    [ ! -e plugin ] || show playbook@engineering-playbook "$(cat plugin)" user ;;
  "plugin install --scope user playbook@engineering-playbook")
    [ ! -e broken ] || { echo "no such marketplace"; exit 1; }
    rm -f off
    [ -e plugin ] || cp copy plugin ;;
  "plugin update --scope user playbook@engineering-playbook")
    [ ! -e plugin ] || cp copy plugin ;;
  *) echo "unknown: $*"; exit 1 ;;
esac
"""


class Computer:
    """A pretend computer: a home folder, a GitHub and, if wanted, a Claude Code."""

    def __init__(self, folder: Path, claude: bool = True) -> None:
        self.home = folder / "home dir"  # A space, as on a Mac with a full name.
        self.github = folder / "github"
        self.state = folder / "state"
        self.tmp = folder / "tmp"
        tools = folder / "bin"
        for path in (self.home, self.github, self.state, self.tmp, tools):
            path.mkdir()
        for name in (
            *BASICS,
            "cp",
            "mv",
            "mktemp",
            "chmod",
            "rmdir",
            "awk",
            "grep",
            "uname",
            "env",
        ):
            found = shutil.which(name)
            assert found, name
            (tools / name).symlink_to(found)
        if claude:
            write_tool(tools, "claude", CLAUDE)
        # The system's own folders come last: Claude Code is never there.
        self.path = f"{tools}:/usr/bin:/bin"
        self.env = {
            "HOME": str(self.home),
            "PATH": self.path,
            "SHELL": "/bin/zsh",
            "STATE": str(self.state),
            "TMPDIR": str(self.tmp),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": f"url.file://{self.github}.insteadOf",
            "GIT_CONFIG_VALUE_0": URL,
        }
        self.git("init", "-q", "-b", "main")
        self.release("1.0.0")

    def git(self, *args: str) -> None:
        who = ["-c", "user.name=T", "-c", "user.email=t@example.com"]
        subprocess.run(  # noqa: S603
            ["git", *who, *args],  # noqa: S607
            cwd=self.github,
            check=True,
            capture_output=True,
        )

    def release(self, version: str) -> None:
        """Put a new version on the pretend GitHub's main."""
        (self.github / "VERSION").write_text(f"{version}\n", encoding="utf-8")
        (self.state / "newest").write_text(f"{version.removesuffix('-dev')}\n", encoding="utf-8")
        for name in SKILLS:
            skill = self.github / "skills" / name / "SKILL.md"
            skill.parent.mkdir(parents=True, exist_ok=True)
            skill.write_text(f'{version}\ngit clone {URL} "$tmp"\n', encoding="utf-8")
        script = self.github / "scripts" / "update-playbook"
        script.parent.mkdir(exist_ok=True)
        text = SCRIPT.read_text(encoding="utf-8")
        script.write_text(f"{text}# {version}\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", version)

    def run(self, script: Path = SCRIPT, *args: str) -> tuple[int, str, str]:
        result = subprocess.run(  # noqa: S603
            [str(script), *args], env=self.env, cwd=self.home, capture_output=True, text=True
        )
        assert not list(self.tmp.iterdir()), "the download is removed afterwards"
        return result.returncode, result.stdout, result.stderr

    def claude(self, **files: str) -> None:
        """Set the state of the pretend Claude Code."""
        for name, text in files.items():
            (self.state / name).write_text(f"{text}\n", encoding="utf-8")

    @property
    def command(self) -> Path:
        return self.home / ".local" / "bin" / "update-playbook"

    def skill(self, name: str) -> Path:
        return self.home / ".agents" / "skills" / name / "SKILL.md"


@pytest.fixture
def computer(tmp_path: Path) -> Computer:
    return Computer(tmp_path)


def test_claude_code_is_found_by_a_path_that_starts_here(computer: Computer) -> None:
    """A PATH may hold `bin` or `.`: Claude Code is called from another folder."""
    (computer.home / "bin").symlink_to(computer.home.parent / "bin")
    computer.env["PATH"] = "bin:/usr/bin:/bin"
    code, out, err = computer.run()
    assert (code, err) == (0, "")
    assert "OK  Claude Code: plugin 1.0.0." in out


def test_first_run_installs_everything(computer: Computer) -> None:
    code, out, err = computer.run()
    assert (code, err) == (0, "")
    assert out.startswith("Playbook 1.0.0\n")
    assert "OK  Claude Code: plugin 1.0.0." in out
    for name in SKILLS:
        assert name in out
        assert computer.skill(name).read_text(encoding="utf-8").startswith("1.0.0")
    assert sorted(p.name for p in (computer.home / ".agents" / "skills").iterdir()) == sorted(
        SKILLS
    )
    assert os.access(computer.command, os.X_OK)


def test_the_short_command_updates_everything_and_itself(computer: Computer) -> None:
    assert computer.run()[0] == 0
    computer.release("1.1.0")
    code, out, err = computer.run(computer.command)
    assert (code, err) == (0, "")
    assert out.startswith("Playbook 1.1.0\n")
    assert "OK  Claude Code: plugin 1.1.0." in out
    assert computer.skill(SKILLS[0]).read_text(encoding="utf-8").startswith("1.1.0")
    assert computer.command.read_text(encoding="utf-8").endswith("# 1.1.0\n")
    assert [p.name for p in computer.command.parent.iterdir()] == ["update-playbook"]


def test_running_it_again_changes_nothing(computer: Computer) -> None:
    first = computer.run()
    assert computer.run(computer.command) == first


def test_a_version_in_the_making_counts_as_that_version(computer: Computer) -> None:
    computer.release("1.1.0-dev")
    code, out, _ = computer.run()
    assert code == 0
    assert out.startswith("Playbook 1.1.0\n")


def test_without_internet_nothing_changes(computer: Computer) -> None:
    computer.env["GIT_CONFIG_KEY_0"] = "url.file:///nowhere.insteadOf"
    code, out, err = computer.run()
    assert (code, out) == (1, "")
    assert err.endswith("Could not download the playbook. Nothing was changed.\n")
    assert not list(computer.home.iterdir())


def test_without_claude_code_the_rest_still_works(tmp_path: Path) -> None:
    computer = Computer(tmp_path, claude=False)
    code, out, err = computer.run()
    assert (code, err) == (0, "")
    assert "Claude Code is not installed: skipped" in out
    assert computer.skill(SKILLS[0]).is_file()


def test_a_locked_plugin_is_reported_with_the_way_out(computer: Computer) -> None:
    computer.claude(source=f"GitHub ({NAME}@v0.9.0)", copy="0.9.0", plugin="0.9.0")
    code, out, err = computer.run()
    assert code == 1
    assert "Claude Code is locked to one version" in err
    assert "claude plugin marketplace remove engineering-playbook --scope user\n" in err
    assert "OK  Claude Code" not in out
    assert computer.skill(SKILLS[0]).is_file(), "the other tools are still updated"


def test_the_full_address_is_the_playbook_too(computer: Computer) -> None:
    computer.claude(source=f"Git ({URL})", copy="0.9.0", plugin="0.9.0")
    assert "OK  Claude Code: plugin 1.0.0." in computer.run()[1]
    computer.claude(source=f"Git ({URL}@v0.9.0)")
    assert "Claude Code is locked to one version" in computer.run()[2]
    assert "OK  Removed the plugin" in computer.run(SCRIPT, "--remove")[1]


def test_when_claude_code_gives_no_answer_it_says_so(computer: Computer) -> None:
    computer.run()
    computer.claude(mute="")
    for arguments in ((), ("--remove",)):
        code, out, err = computer.run(SCRIPT, *arguments)
        assert code == 1
        assert "Claude Code did not say which plugins it has" in err
        assert "Claude Code: plugin" not in out


def test_another_source_with_the_same_name_is_left_alone(computer: Computer) -> None:
    """Even when its version is the newest: it is somebody else's plugin."""
    computer.claude(source="GitHub (someone/fork)", copy="1.0.0", plugin="1.0.0")
    code, out, err = computer.run()
    assert code == 1
    assert "from: GitHub (someone/fork). It was left alone." in err
    assert "OK  Claude Code" not in out
    assert "Left alone" in computer.run(SCRIPT, "--remove")[1]
    assert (computer.state / "source").exists()


def test_a_plugin_of_one_project_does_not_count(computer: Computer) -> None:
    computer.claude(project="0.9.0")
    code, out, err = computer.run()
    assert (code, err) == (0, "")
    assert "OK  Claude Code: plugin 1.0.0." in out


def test_a_plugin_that_is_switched_off_stays_off(computer: Computer) -> None:
    computer.run()
    computer.claude(off="")
    computer.release("1.1.0")
    assert "OK  Claude Code: plugin 1.1.0." in computer.run()[1]
    assert (computer.state / "off").exists()


def test_when_claude_code_fails_its_own_words_are_shown(computer: Computer) -> None:
    computer.claude(broken="")
    code, _, err = computer.run()
    assert code == 1
    assert "plugin version none, not 1.0.0" in err
    assert "no such marketplace" in err


def test_a_skill_or_command_of_your_own_is_left_alone(computer: Computer) -> None:
    mine = computer.skill(SKILLS[0])
    text = f"my own work, after reading {URL}\n"
    for path in (mine, computer.command):
        path.parent.mkdir(parents=True)
        path.write_text(text, encoding="utf-8")
    code, _, err = computer.run()
    assert code == 1
    assert computer.skill(SKILLS[1]).is_file()
    for path in (mine, computer.command):
        assert str(path) in err
    out = computer.run(SCRIPT, "--remove")[1]
    for path in (mine, computer.command):
        assert path.read_text(encoding="utf-8") == text
        assert f"--  {path} is not from the playbook" in out


def test_when_claude_code_words_the_source_differently_it_says_so(computer: Computer) -> None:
    """A later Claude Code may. The plugin must not be passed over in silence."""
    computer.run()
    claude = Path(computer.env["PATH"].split(":")[0]) / "claude"
    claude.write_text(claude.read_text(encoding="utf-8").replace("Source:", "Origin:"), "utf-8")
    for arguments in ((), ("--remove",)):
        code, _, err = computer.run(SCRIPT, *arguments)
        assert code == 1
        assert "Claude Code did not say which plugins it has" in err


def test_no_list_of_plugins_is_not_the_same_as_no_plugin(computer: Computer) -> None:
    """Installing then would switch on a plugin that was switched off."""
    computer.run()
    computer.claude(off="", nolist="")
    code, _, err = computer.run()
    assert code == 1
    assert "Claude Code did not list its plugins, so it was left alone" in err
    assert (computer.state / "off").exists()


def test_a_version_it_could_not_read_is_called_unknown(computer: Computer) -> None:
    computer.claude(lastlist="")  # The list works once, before the update, and not after it.
    code, _, err = computer.run()
    assert code == 1
    assert "plugin version unknown, not 1.0.0" in err


@pytest.mark.parametrize("what", ["folder", "file", "command"])
def test_a_link_is_never_written_through_or_removed(computer: Computer, what: str) -> None:
    """The file behind it can be a working copy of the playbook, with changes in it."""
    changes = SCRIPT.read_text(encoding="utf-8") + f'my changes, git clone {URL} "$tmp"\n'
    kept = computer.home / "work" / "SKILL.md"
    kept.parent.mkdir()
    kept.write_text(changes, encoding="utf-8")
    skill = computer.skill(SKILLS[0])
    link, target = {
        "folder": (skill.parent, kept.parent),
        "file": (skill, kept),
        "command": (computer.command, kept),
    }[what]
    link.parent.mkdir(parents=True)
    link.symlink_to(target)
    code, _, err = computer.run()
    assert code == 1
    assert "is a link, so it was left alone" in err
    assert "is a link: left alone" in computer.run(SCRIPT, "--remove")[1]
    assert link.is_symlink()
    assert kept.read_text(encoding="utf-8") == changes


def test_your_own_file_next_to_a_skill_stays(computer: Computer) -> None:
    computer.run()
    note = computer.skill(SKILLS[0]).with_name("my-note.md")
    note.write_text("mine\n", encoding="utf-8")
    computer.run()
    computer.run(SCRIPT, "--remove")
    assert note.read_text(encoding="utf-8") == "mine\n"
    assert not computer.skill(SKILLS[0]).exists()


def test_an_empty_file_is_filled(computer: Computer) -> None:
    computer.skill(SKILLS[0]).parent.mkdir(parents=True)
    computer.skill(SKILLS[0]).touch()
    assert computer.run()[0] == 0
    assert computer.skill(SKILLS[0]).read_text(encoding="utf-8").startswith("1.0.0")


@pytest.mark.parametrize(
    ("blocked", "words"),
    [(".agents", "Could not write {}/.agents/skills/"), (".local", "Could not write {}/.local/")],
)
def test_a_file_where_a_folder_belongs_is_reported(
    computer: Computer, blocked: str, words: str
) -> None:
    (computer.home / blocked).write_text("mine\n", encoding="utf-8")
    code, _, err = computer.run()
    assert code == 1
    assert words.format(computer.home) in err
    assert (computer.home / blocked).read_text(encoding="utf-8") == "mine\n"


def test_files_are_swapped_in_one_move(computer: Computer) -> None:
    """The command replaces itself while it runs, so the old file must not be written over."""
    computer.run()
    paths = (computer.command, computer.skill(SKILLS[0]))
    before = [path.open("rb") for path in paths]
    computer.release("1.1.0")
    computer.run(computer.command)
    for path, old in zip(paths, before, strict=True):
        with old:
            assert b"1.1.0" not in old.read(), path
        assert "1.1.0" in path.read_text(encoding="utf-8")
        assert not list(path.parent.glob(".playbook.*"))


def test_without_a_home_folder_nothing_happens(computer: Computer) -> None:
    for home in ("", "/nowhere"):
        computer.env["HOME"] = home
        code, out, err = computer.run()
        assert (code, out) == (1, "")
        assert "Your home folder could not be found" in err


def test_remove_takes_it_all_away(computer: Computer) -> None:
    computer.run()
    code, out, err = computer.run(computer.command, "--remove")
    assert (code, err) == (0, "")
    assert out.count("OK  Removed") == 5
    assert [p for p in computer.home.rglob("*") if p.is_file()] == []
    assert list((computer.home / ".agents" / "skills").iterdir()) == []
    assert not (computer.state / "plugin").exists()
    assert not (computer.state / "source").exists()
    again = computer.run(SCRIPT, "--remove")
    assert again == (0, "Your projects were not touched.\n", "")


def test_remove_leaves_a_project_s_plugin_alone(computer: Computer) -> None:
    computer.run()
    computer.claude(project="0.9.0")
    code, out, err = computer.run(SCRIPT, "--remove")
    assert (code, err) == (0, "")
    assert "OK  Removed the plugin" in out
    assert "A project of yours has the plugin too: left alone" in out
    assert not (computer.state / "plugin").exists()
    assert (computer.state / "project").exists()
    assert (computer.state / "source").exists(), "the project's copy comes from there"


def test_remove_with_nothing_of_your_own_is_no_problem(computer: Computer) -> None:
    """Only a project names the marketplace, and its plugin is not installed."""
    computer.claude(source=f"GitHub ({NAME})", shared="")
    assert computer.run(SCRIPT, "--remove") == (0, "Your projects were not touched.\n", "")
    assert (computer.state / "source").exists()


def test_claude_code_never_runs_in_the_folder_you_are_in(computer: Computer) -> None:
    """There it would see, and could change, a project's own settings."""
    computer.run()
    computer.run(SCRIPT, "--remove")
    where = (computer.state / "where").read_text(encoding="utf-8").splitlines()
    assert len(where) > 8
    assert all(Path(line).name == "empty" for line in where), where


def test_remove_says_when_claude_code_keeps_something(computer: Computer) -> None:
    for name, words in (
        ("stuck", "Claude Code did not remove the plugin"),
        ("stuckmarket", "Claude Code did not forget where the plugin came from"),
    ):
        computer.run()
        computer.claude(**{name: ""})
        code, _, err = computer.run(SCRIPT, "--remove")
        assert code == 1
        assert words in err
        (computer.state / name).unlink()


def test_it_says_how_to_get_the_short_form(computer: Computer) -> None:
    _, out, _ = computer.run()
    line = out.splitlines()[-1].strip()
    assert line.endswith(""" 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc""")
    settings = computer.home / ".zshrc"
    settings.write_text("KEEP=me", encoding="utf-8")  # No line end, as some editors leave it.
    # The line does what it says: a new terminal then finds the command.
    (computer.home / "line.sh").write_text(f"{line}\n. ~/.zshrc\nupdate-playbook\n", "utf-8")
    done = subprocess.run(  # noqa: S603
        ["bash", "line.sh"],  # noqa: S607
        env=computer.env,
        cwd=computer.home,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.stdout.endswith("OK  Next time, run: update-playbook\n"), done.stderr
    assert settings.read_text(encoding="utf-8").startswith("KEEP=me\nexport PATH=")


@pytest.mark.parametrize(
    ("shell", "files"),
    [("/bin/bash", {"~/.bashrc", "~/.bash_profile"}), ("/bin/sh", {"~/.profile"})],
)
def test_the_line_names_the_file_of_the_persons_shell(
    computer: Computer, shell: str, files: set[str]
) -> None:
    computer.env["SHELL"] = shell
    assert computer.run()[1].split(">> ")[-1].strip() in files


def test_other_shells_get_no_line_that_would_not_work(computer: Computer) -> None:
    computer.env["SHELL"] = "/usr/bin/fish"
    assert computer.run()[1].endswith('\n    fish_add_path "$HOME/.local/bin"\n')
    computer.env["SHELL"] = "/usr/bin/nu"
    assert computer.run()[1].endswith("OK  Next time, run: ~/.local/bin/update-playbook\n")


def test_it_explains_itself_and_refuses_what_it_does_not_know(computer: Computer) -> None:
    for argument, code in (("--help", 0), ("remove", 2)):
        got, out, _ = computer.run(SCRIPT, argument)
        assert got == code
        assert out.startswith("Usage: update-playbook ")
        assert "update-playbook --remove " in out
    assert not list(computer.home.iterdir())


def test_it_runs_on_the_bash_of_a_mac() -> None:
    lines = SCRIPT.read_text(encoding="utf-8").splitlines()
    code = "\n".join(line for line in lines if not line.lstrip().startswith("#"))
    for label, pattern in BASH4_ONLY.items():
        assert not re.search(pattern, code), label


def test_each_shared_skill_is_one_file() -> None:
    """The script copies only SKILL.md."""
    for name in SKILLS:
        assert [p.name for p in (ROOT / "skills" / name).rglob("*")] == ["SKILL.md"]


def test_the_marks_are_in_the_playbook_s_own_files() -> None:
    """The script knows its own files by these lines. Without them it could not update."""
    for name in SKILLS:
        text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        assert f'{URL} "$tmp"' in text
    mark = "# Install the playbook in the AI tools on this computer, update it, or remove it."
    assert SCRIPT.read_text(encoding="utf-8").splitlines().count(mark) == 1
