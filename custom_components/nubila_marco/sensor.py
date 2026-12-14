"""Sensors for the Nubila Marco weather station.

Only fields that were seen to change with the weather are exposed. These were
constant zero or empty over an 11 hour observation and are left out:
temperature_min, temperature_max, feels_like, wet_bulb, luminance,
wind_direction and the condition_* fields. See docs/API.md.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    UV_INDEX,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import NubilaConfigEntry, NubilaCoordinator
from .entity import NubilaEntity


def _number(field: str) -> Callable[[dict[str, Any]], Any]:
    def get(data: dict[str, Any]) -> float | None:
        value = data.get(field)
        return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None

    return get


def _timestamp(data: dict[str, Any]) -> datetime | None:
    ts = data.get("timestamp")
    if not isinstance(ts, (int, float)) or ts <= 0:
        return None
    return dt_util.utc_from_timestamp(ts)


@dataclass(frozen=True, kw_only=True)
class NubilaSensorDescription(SensorEntityDescription):
    """Describes one sensor and where its value comes from."""

    value_fn: Callable[[dict[str, Any]], Any]


SENSORS: tuple[NubilaSensorDescription, ...] = (
    NubilaSensorDescription(
        key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_number("temperature"),
    ),
    NubilaSensorDescription(
        key="humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_number("humidity"),
    ),
    NubilaSensorDescription(
        key="pressure",
        device_class=SensorDeviceClass.ATMOSPHERIC_PRESSURE,
        native_unit_of_measurement=UnitOfPressure.HPA,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_number("pressure"),
    ),
    # m/s, confirmed against the Beaufort wind_scale the API sends with it.
    NubilaSensorDescription(
        key="wind_speed",
        device_class=SensorDeviceClass.WIND_SPEED,
        native_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_number("wind_speed"),
    ),
    NubilaSensorDescription(
        key="uv_index",
        translation_key="uv_index",
        native_unit_of_measurement=UV_INDEX,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_number("uv"),
    ),
    # Unit not yet confirmed (no rainfall seen during testing), so no unit,
    # device class or statistics: a wrong unit would be hard to undo later.
    NubilaSensorDescription(
        key="rain",
        translation_key="rain",
        value_fn=_number("rain"),
    ),
    NubilaSensorDescription(
        key="last_reading",
        translation_key="last_reading",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_timestamp,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: NubilaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create the sensors for one station."""
    coordinator = entry.runtime_data
    async_add_entities(NubilaSensor(coordinator, desc) for desc in SENSORS)


class NubilaSensor(NubilaEntity, SensorEntity):
    """One reading from the station."""

    entity_description: NubilaSensorDescription

    def __init__(
        self, coordinator: NubilaCoordinator, description: NubilaSensorDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        if not self.coordinator.data:
            return None
        return self.entity_description.value_fn(self.coordinator.data)
