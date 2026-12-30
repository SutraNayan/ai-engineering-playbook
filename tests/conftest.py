"""What every test needs: git without the settings of the person who runs the tests."""

import os

import pytest


@pytest.fixture(autouse=True)
def own_git_settings_stay_out(monkeypatch: pytest.MonkeyPatch) -> None:
    """A global `core.hooksPath`, for one, would send a test's hooks somewhere else. A test
    that needs such a setting names its own file."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", os.devnull)
