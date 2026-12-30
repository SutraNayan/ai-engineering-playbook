# adapters: outside services, databases and data sources, each behind an interface the actions use.

Each outside library, database or service gets its own folder here, and only that folder
imports it. The boundary check (CQ-9) fails on an outside import anywhere else but here and
in `api/`, unless the owner approved it as a core helper in `pyproject.toml`. The standard
library's helpers, such as `json`, `datetime` and `dataclasses`, are never wrapped: import
them anywhere. A database, file store or network service reached through the standard
library (`sqlite3`, `urllib`, `http.client`, `smtplib`, `socket`, or `open()` on a data
file) is still an outside service, so it goes in an adapter here. No machine sees that;
reviewers do.

Every adapter folder needs a stand-in, `fake.py`, and swap tests,
`tests/swap/test_<name>.py`, that run the same tests against both (RE-6: the check fails
when either is missing). A loose module such as `adapters/maps.py` fails too: put each
adapter in its own folder. Never start an adapter folder's name with `_`: the check skips
those folders, so an adapter named that way escapes it. `settings/` is exempt: it is the
one place that reads environment variables and keys (SE-7).

## Worked example: a geocoder

`<package>` below is the service's package, the folder this README is in.

1. The port, in `core/ports/__init__.py`. The core owns it and uses only it:

   ```python
   from typing import Protocol


   class Geocoder(Protocol):
       def locate(self, address: str) -> tuple[float, float] | None:
           """The latitude and longitude of `address`, or None when it is not found."""
           ...
   ```

2. The stand-in, `adapters/geocoder/fake.py`: in memory, free and offline.

   ```python
   class FakeGeocoder:
       def __init__(self, known: dict[str, tuple[float, float]]) -> None:
           self._known = known

       def locate(self, address: str) -> tuple[float, float] | None:
           return self._known.get(address)
   ```

3. The real adapter, `adapters/geocoder/live.py`, the only module that imports the outside
   library. It translates the library's answer into the port's shape:

   ```python
   import some_maps_library  # the outside library: imported here and nowhere else


   class LiveGeocoder:
       def __init__(self, api_key: str) -> None:
           self._client = some_maps_library.Client(api_key)

       def locate(self, address: str) -> tuple[float, float] | None:
           found = self._client.find(address)
           return None if found is None else (found.lat, found.lng)
   ```

4. The swap tests, `tests/swap/test_geocoder.py`: one set of tests for every geocoder. The
   stand-in runs on every check. The real one is marked `contract_live`, so it runs only
   with `uv run pytest -m contract_live`, weekly or by hand, never on every change:

   ```python
   import pytest

   from <package>.adapters.geocoder.fake import FakeGeocoder
   from <package>.adapters.settings import load_settings
   from <package>.core.ports import Geocoder

   DOWNING_STREET = (51.5034, -0.1276)


   def fake() -> Geocoder:
       return FakeGeocoder({"10 Downing Street, London": DOWNING_STREET})


   def live() -> Geocoder:
       from <package>.adapters.geocoder.live import LiveGeocoder

       return LiveGeocoder(load_settings().maps_api_key)


   @pytest.fixture(params=[fake, pytest.param(live, marks=pytest.mark.contract_live)])
   def geocoder(request: pytest.FixtureRequest) -> Geocoder:
       return request.param()


   def test_a_known_address_has_its_place(geocoder: Geocoder) -> None:
       place = geocoder.locate("10 Downing Street, London")
       assert place is not None
       assert (round(place[0], 2), round(place[1], 2)) == (51.5, -0.13)


   def test_an_unknown_address_is_not_found(geocoder: Geocoder) -> None:
       assert geocoder.locate("no such street, nowhere") is None
   ```

Every other test uses the stand-in. Swapping the maps library later means writing a new
`live.py` and changing one line of wiring; the swap tests say when it is done.

The real adapter counts toward the coverage floor (RE-2), but its swap tests run only with
`-m contract_live`, so on every other run its lines count as untested. Cover its
translation without the network: a unit test, such as `tests/test_geocoder_live.py`, puts
a small stub in place of the library's client (pytest's `monkeypatch.setattr` on
`some_maps_library.Client`) and checks that `locate` turns the stub's answer into the
port's shape, and a missing place into `None`.
