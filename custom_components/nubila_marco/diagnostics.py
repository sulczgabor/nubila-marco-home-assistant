"""Diagnostics download, with credentials and location removed."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant

from .const import CONF_DEVICE_ID
from .coordinator import NubilaConfigEntry

TO_REDACT = {
    CONF_EMAIL,
    CONF_PASSWORD,
    CONF_DEVICE_ID,
    "id",
    "source",
    "latitude",
    "longitude",
    "location_name",
    "address",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: NubilaConfigEntry
) -> dict[str, Any]:
    """Return redacted entry data and the latest raw reading."""
    coordinator = entry.runtime_data
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "token_expires": coordinator.client.token_expires,
        "last_update_success": coordinator.last_update_success,
        "latest_reading": async_redact_data(coordinator.data or {}, TO_REDACT),
    }
