"""Shared entity base for Nubila Marco."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_DEVICE_NAME, DOMAIN
from .coordinator import NubilaCoordinator


class NubilaEntity(CoordinatorEntity[NubilaCoordinator]):
    """An entity that belongs to one Marco station."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: NubilaCoordinator, key: str) -> None:
        super().__init__(coordinator)
        device_id = coordinator.device_id
        self._attr_unique_id = f"{device_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            name=coordinator.config_entry.data.get(CONF_DEVICE_NAME) or "Nubila Marco",
            manufacturer="Nubila",
            model="Marco",
        )
