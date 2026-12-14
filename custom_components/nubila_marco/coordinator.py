"""Polling coordinator for one Nubila Marco station."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import NubilaAuthError, NubilaBlockedError, NubilaClient, NubilaError
from .const import CONF_DEVICE_ID, DOMAIN, LOGGER, SCAN_INTERVAL

type NubilaConfigEntry = ConfigEntry[NubilaCoordinator]


class NubilaCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetches the newest reading every 10 minutes."""

    config_entry: NubilaConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: NubilaConfigEntry, client: NubilaClient
    ) -> None:
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.client = client
        self.device_id: str = entry.data[CONF_DEVICE_ID]

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.client.async_get_latest(self.device_id)
        except NubilaAuthError as err:
            # Starts Home Assistant's re-authentication flow.
            raise ConfigEntryAuthFailed(str(err)) from err
        except NubilaBlockedError as err:
            raise UpdateFailed(
                "Cloudflare blocked the request; the API may have tightened its "
                "bot rules. Please open an issue on the project."
            ) from err
        except NubilaError as err:
            raise UpdateFailed(str(err)) from err
