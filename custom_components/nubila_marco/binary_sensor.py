"""'Stale' problem sensor: on when no new reading has arrived for 3 hours.

It catches every failure with one rule, because they all look the same: the
newest timestamp stops moving. That covers the station losing power or Wi-Fi,
Nubila's backend lagging, and the API refusing our requests.

Unlike the other entities it stays available while updates fail, since a
failing API is exactly what it is meant to report.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import STALE_AFTER
from .coordinator import NubilaConfigEntry, NubilaCoordinator
from .entity import NubilaEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: NubilaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the stale sensor for one station."""
    async_add_entities([NubilaStaleSensor(entry.runtime_data)])


class NubilaStaleSensor(NubilaEntity, BinarySensorEntity):
    """On when the newest reading is older than STALE_AFTER."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_translation_key = "stale"

    def __init__(self, coordinator: NubilaCoordinator) -> None:
        super().__init__(coordinator, "stale")
        # Time of the newest reading ever seen. Kept across failed updates.
        self._last_seen: datetime | None = None

    @property
    def available(self) -> bool:
        return True

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # Re-evaluate every minute so the sensor turns on even when the
        # coordinator has nothing new to say.
        self.async_on_remove(
            async_track_time_interval(
                self.hass, self._async_tick, timedelta(minutes=1)
            )
        )
        self._remember_timestamp()

    @callback
    def _async_tick(self, _now: datetime) -> None:
        self.async_write_ha_state()

    def _remember_timestamp(self) -> None:
        data = self.coordinator.data or {}
        ts = data.get("timestamp")
        if isinstance(ts, (int, float)) and ts > 0:
            seen = dt_util.utc_from_timestamp(ts)
            if self._last_seen is None or seen > self._last_seen:
                self._last_seen = seen

    @callback
    def _handle_coordinator_update(self) -> None:
        self._remember_timestamp()
        super()._handle_coordinator_update()

    @property
    def is_on(self) -> bool:
        if self._last_seen is None:
            return True
        return dt_util.utcnow() - self._last_seen > STALE_AFTER

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        return {
            "last_reading": self._last_seen.isoformat() if self._last_seen else None
        }
