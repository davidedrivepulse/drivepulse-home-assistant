"""The dashboard cards in cards/, on a real Home Assistant.

Every entity and attribute a card shows exists after a trip, every card is one
of Home Assistant's own, and the parking spot sensor of parking-spot.yaml
takes the phone's position at a trip end, and only then.
"""

from __future__ import annotations

from pathlib import Path

import yaml
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from .conftest import message

CARDS = Path(__file__).resolve().parents[1] / "cards"
DASHBOARD_CARDS = ("last-trip-compact.yaml", "trips-full.yaml", "parking-map.yaml")
# Cards that come with Home Assistant: nothing to install.
NATIVE = {
    "entities",
    "grid",
    "history-graph",
    "logbook",
    "map",
    "statistics-graph",
    "tile",
    "vertical-stack",
}

TRIP = {
    "start": "2026-10-11T08:01:00Z",
    "end": "2026-10-11T08:25:00Z",
    "distance_km": 18.4,
    "duration_min": 24.0,
    "avg_speed_kmh": 46.0,
    "max_speed_kmh": 92.0,
    "avg_consumption_l_100km": 6.1,
    "odometer_km": 20400.2,
    "ended_at_home": True,
}
PHONE = "device_tracker.my_phone"
SPOT = "sensor.my_car_parking_spot"


def card(name: str) -> dict:
    return yaml.safe_load((CARDS / name).read_text(encoding="utf-8"))


def walk(node, types: list, entities: list) -> None:
    """Collect card types and (entity, attribute) pairs, at any depth."""
    if isinstance(node, dict):
        if "type" in node and ("cards" in node or "entities" in node or "entity" in node):
            if node["type"] != "attribute":
                types.append(node["type"])
        if "entity" in node:
            entities.append((node["entity"], node.get("attribute")))
        for value in node.values():
            walk(value, types, entities)
    elif isinstance(node, list):
        for value in node:
            if isinstance(value, str) and "." in value:
                entities.append((value, None))
            else:
                walk(value, types, entities)


def trip_end(sent_at: str, trip: dict | None = None, vehicle: str = "My car") -> dict:
    return message(
        "trip_end",
        vehicle=vehicle,
        sent_at=sent_at,
        odometer_km=20400.2,
        dtc_count=0,
        dtc=[],
        obd_connected=False,
        trip=trip or TRIP,
    )


async def phone_at(hass: HomeAssistant, lat: float, lon: float) -> None:
    hass.states.async_set(
        PHONE, "not_home", {"latitude": lat, "longitude": lon, "gps_accuracy": 12}
    )
    await hass.async_block_till_done()


async def setup_spot(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "template", card("parking-spot.yaml"))
    await hass.async_block_till_done()


def test_cards_are_native_only() -> None:
    for name in DASHBOARD_CARDS:
        types: list = []
        walk(card(name), types, [])
        assert types, name
        assert set(types) <= NATIVE, (name, set(types) - NATIVE)
        assert not any(t.startswith("custom:") for t in types), name


async def test_card_entities_exist_after_a_trip(hass: HomeAssistant, entry, send) -> None:
    await setup_spot(hass)
    await phone_at(hass, 45.4781, 9.2270)
    assert await send(message()) == 200
    await send(message("trip_start", sent_at="2026-10-11T08:01:05Z"))
    assert await send(trip_end("2026-10-11T08:25:20Z")) == 200
    assert await async_setup_component(
        hass, "zone", {}
    )
    await hass.async_block_till_done()

    for name in DASHBOARD_CARDS:
        found: list = []
        walk(card(name), [], found)
        assert found, name
        for entity_id, attribute in found:
            state = hass.states.get(entity_id)
            assert state is not None, (name, entity_id)
            assert state.state not in ("unavailable", "unknown"), (name, entity_id, state.state)
            if attribute:
                assert attribute in state.attributes, (name, entity_id, attribute)

    assert hass.states.get("sensor.my_car_last_trip").state == "18.4"
    assert hass.states.get("binary_sensor.my_car_parked_at_home").state == "on"


async def test_parking_spot_follows_trip_ends_only(hass: HomeAssistant, entry, send) -> None:
    await setup_spot(hass)
    assert await send(message()) == 200
    assert hass.states.get(SPOT).state == "unknown"

    # a trip end on time: the phone's position becomes the spot
    await phone_at(hass, 45.4781, 9.2270)
    await send(trip_end("2026-10-11T08:25:20Z"))
    spot = hass.states.get(SPOT)
    assert spot.attributes["latitude"] == 45.4781
    assert spot.attributes["longitude"] == 9.227
    assert spot.attributes["gps_accuracy"] == 12
    assert spot.state.startswith("2026-10-11T08:25:00")

    # the phone moves on: the spot stays
    await phone_at(hass, 45.5000, 9.3000)
    await send(message(sent_at="2026-10-11T09:00:00Z"))
    assert hass.states.get(SPOT).attributes["latitude"] == 45.4781

    # a trip end that arrives 40 minutes late: the phone is elsewhere, skipped
    late = dict(TRIP, start="2026-10-11T10:00:00Z", end="2026-10-11T10:20:00Z")
    await send(trip_end("2026-10-11T11:00:00Z", late))
    assert hass.states.get(SPOT).attributes["latitude"] == 45.4781

    # a trip sent again by hand from the app is not a trip end
    resent = dict(TRIP, start="2026-10-11T12:00:00Z", end="2026-10-11T12:20:00Z")
    payload = message("trip_resend", sent_at="2026-10-11T12:20:10Z", trip=dict(resent, id=7))
    await send(payload)
    assert hass.states.get(SPOT).attributes["latitude"] == 45.4781

    # another car of the same app does not move this car's spot
    await send(trip_end("2026-10-11T12:20:10Z", resent, vehicle="Other car"))
    assert hass.states.get(SPOT).attributes["latitude"] == 45.4781

    # without a phone position, a trip end keeps the old spot
    hass.states.async_set(PHONE, "unknown", {})
    await hass.async_block_till_done()
    await send(trip_end("2026-10-11T12:20:10Z", resent))
    assert hass.states.get(SPOT).attributes["latitude"] == 45.4781

    # the next trip end on time moves it
    await phone_at(hass, 45.5000, 9.3000)
    await send(trip_end("2026-10-11T12:20:30Z", resent))
    assert hass.states.get(SPOT).attributes["latitude"] == 45.5
