"""Parking: where the car stopped at the end of the last trip, on the map.

The app (3.6.8 and later) sends trip.parking (lat, lon, at) with trip_end
only, and only with its switch "Parking location" on (off by default). Never
with trip_resend or trip_recovered: an older spot would move the car back on
the map. Never the route, never a position while driving.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.const import STATE_NOT_HOME, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from .conftest import find, message
from .test_trip_resend import resend, trip

KEY = "parking"
SPOT = {"lat": 45.46420, "lon": 9.18998, "at": "2026-10-12T08:00:00.000Z"}


def end(parking: Any = "missing", **fields: Any) -> dict[str, Any]:
    the_trip = trip("2026-10-12T08:00:00Z")
    if parking != "missing":
        the_trip["parking"] = parking
    return message("trip_end", trip=the_trip, **fields)


def tracker(hass: HomeAssistant, entry, vehicle: str = "my_car"):
    entity_id = find(hass, entry, "device_tracker", KEY, vehicle)
    return None if entity_id is None else hass.states.get(entity_id)


async def test_it_appears_with_the_first_spot(hass: HomeAssistant, entry, send) -> None:
    await send(end())
    await send(end(None))
    assert tracker(hass, entry) is None, "no spot yet: no tracker"

    assert await send(end(SPOT)) == 200
    state = tracker(hass, entry)
    assert state is not None
    assert state.attributes["latitude"] == 45.4642
    assert state.attributes["longitude"] == 9.18998
    assert state.attributes["source_type"] == "gps"
    assert state.attributes["parked_at"] == SPOT["at"]
    assert state.state == STATE_NOT_HOME, "away from the home zone of the test"


async def test_null_takes_it_off_the_map_and_a_missing_key_changes_nothing(
    hass: HomeAssistant, entry, send
) -> None:
    await send(end(SPOT))
    await send(end())
    assert tracker(hass, entry).attributes["latitude"] == 45.4642, (
        "an older app: left as it was"
    )
    # The switch turned off in the app: the next trip takes the car off.
    await send(end(None))
    state = tracker(hass, entry)
    assert state.state == STATE_UNKNOWN
    assert "latitude" not in state.attributes
    await send(end({**SPOT, "lat": 45.5}))
    assert tracker(hass, entry).attributes["latitude"] == 45.5


async def test_a_spot_that_does_not_check_out_is_unknown(
    hass: HomeAssistant, entry, send
) -> None:
    await send(end(SPOT))
    for bad in (
        {**SPOT, "lat": 91},
        {**SPOT, "lon": -181},
        {**SPOT, "lat": "45.4"},
        {**SPOT, "at": "yesterday"},
        {"lat": 45.4, "lon": 9.1},
        [45.4, 9.1],
    ):
        assert await send(end(bad)) == 200, bad
        assert tracker(hass, entry).state == STATE_UNKNOWN, bad
        await send(end(SPOT))


async def test_only_trip_end_moves_it(hass: HomeAssistant, entry, send) -> None:
    await send(end(SPOT))
    moved = {**SPOT, "lat": 40.0}
    newer = trip("2026-10-13T08:00:00Z", parking=moved)
    assert await send(resend(newer)) == 200
    assert await send(message("trip_recovered", trip=newer)) == 200
    assert await send(message("trip_start", trip=newer)) == 200
    assert await send(message("live")) == 200
    assert await send(message("test")) == 200
    assert tracker(hass, entry).attributes["latitude"] == 45.4642


async def test_each_car_has_its_own(hass: HomeAssistant, entry, send) -> None:
    await send(end(SPOT))
    await send(end({**SPOT, "lat": 41.9}, vehicle="Panda"))
    assert tracker(hass, entry).attributes["latitude"] == 45.4642
    assert tracker(hass, entry, "panda").attributes["latitude"] == 41.9


async def test_never_on_the_bus_nor_in_the_last_trip(
    hass: HomeAssistant, entry, send
) -> None:
    seen: list[dict[str, Any]] = []
    hass.bus.async_listen("drivepulse_trip_end", lambda e: seen.append(e.data))
    await send(end(SPOT))
    await hass.async_block_till_done()
    assert seen
    assert "parking" not in repr(seen)
    assert "45.4642" not in repr(seen)


async def test_it_survives_a_restart(
    hass: HomeAssistant, entry, send, hass_storage
) -> None:
    await send(end(SPOT))
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))
    await hass.async_block_till_done()
    saved = hass_storage[f"drivepulse.{entry.entry_id}"]["data"]["vehicles"]
    assert saved[0]["parking"] == {"lat": 45.4642, "lon": 9.18998, "at": SPOT["at"]}
    assert saved[0]["parking_known"] is True

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert tracker(hass, entry).attributes["latitude"] == 45.4642


async def test_never_known_no_tracker_after_a_restart(
    hass: HomeAssistant, entry, send
) -> None:
    await send(end(None))
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert tracker(hass, entry) is None
