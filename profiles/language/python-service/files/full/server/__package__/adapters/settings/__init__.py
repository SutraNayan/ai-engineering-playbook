"""Settings: the one place the service reads environment variables and keys (SE-7).

load_settings reads them once, at start-up, checks them and hands back plain values in a
Settings object. Every other part of the service takes the values it needs from that
object and never reads the environment itself; .semgrep/settings.yml fails the check when
it does. Name each key in the setup guide's list of keys.

To add a setting, give Settings a field and read it in load_settings:

    @dataclass(frozen=True)
    class Settings:
        maps_api_key: str

    def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
        source = os.environ if environ is None else environ
        key = source.get("MAPS_API_KEY", "")
        if not key:
            raise ValueError("MAPS_API_KEY is not set; add it to the environment")
        return Settings(maps_api_key=key)
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """The service's settings, read once at start-up. No fields yet (see above)."""


def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
    """Read the settings from `environ`, or from the environment when it is None."""
    source = os.environ if environ is None else environ
    del source  # Nothing to read yet: read each new setting from `source` here.
    return Settings()
