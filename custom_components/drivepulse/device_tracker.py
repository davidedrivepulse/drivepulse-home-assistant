"""Where a DrivePulse vehicle is parked, on the map.

The app sends trip.parking (latitude, longitude, time) with trip_end only, and
only with its switch "Parking location" on (off by default, app 3.6.8 and
later). Never the route, never a position while driving. The tracker appears
with the first spot, and after a restart if it ever had one.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.device_tracker import SourceType, TrackerEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DrivePulseConfigEntry
from .entity import DrivePulseEntity
from .hub import DrivePulseHub, Vehicle

KEY = "parking"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DrivePulseConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """The parking tracker of every vehicle that has sent a spot."""
    hub = entry.runtime_data
    async_add_entities(
        DrivePulseParking(hub, vehicle)
        for vehicle in hub.vehicles.values()
        if vehicle.parking_known
    )
    hub.listen_parking_known(
        lambda vehicle: async_add_entities([DrivePulseParking(hub, vehicle)])
    )


class DrivePulseParking(DrivePulseEntity, TrackerEntity):
    """The spot where the last trip ended."""

    _attr_source_type = SourceType.GPS

    def __init__(self, hub: DrivePulseHub, vehicle: Vehicle) -> None:
        super().__init__(hub, vehicle, KEY)

    @property
    def latitude(self) -> float | None:
        spot = self._vehicle.parking
        return spot["lat"] if spot else None

    @property
    def longitude(self) -> float | None:
        spot = self._vehicle.parking
        return spot["lon"] if spot else None

    @property
    def location_accuracy(self) -> int:
        # The phone's GPS at the end of the trip: the app does not send its
        # accuracy, and 0 keeps Home Assistant's zones working as usual.
        return 0

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        spot = self._vehicle.parking
        return {"parked_at": spot["at"]} if spot else None
