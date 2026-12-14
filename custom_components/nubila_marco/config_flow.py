"""Config flow: sign in with the Nubila app account, pick a station."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import NubilaAuthError, NubilaBlockedError, NubilaClient, NubilaError
from .const import CONF_DEVICE_ID, CONF_DEVICE_NAME, DOMAIN, LOGGER

USER_SCHEMA = vol.Schema(
    {vol.Required(CONF_EMAIL): str, vol.Required(CONF_PASSWORD): str}
)


class NubilaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Nubila Marco."""

    VERSION = 1

    def __init__(self) -> None:
        self._email: str = ""
        self._password: str = ""
        self._devices: dict[str, str] = {}

    async def _async_fetch_devices(self, email: str, password: str) -> dict[str, str]:
        """Log in and list devices. Raises NubilaError subclasses."""
        client = NubilaClient(async_get_clientsession(self.hass), email, password)
        await client.async_login()
        return await client.async_get_devices()

    @staticmethod
    def _error_key(err: Exception) -> str:
        if isinstance(err, NubilaAuthError):
            return "invalid_auth"
        if isinstance(err, NubilaBlockedError):
            return "blocked"
        if isinstance(err, NubilaError):
            return "cannot_connect"
        LOGGER.exception("Unexpected error while talking to Nubila")
        return "unknown"

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the app e-mail and password."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                devices = await self._async_fetch_devices(
                    user_input[CONF_EMAIL], user_input[CONF_PASSWORD]
                )
            except Exception as err:  # noqa: BLE001
                errors["base"] = self._error_key(err)
            else:
                if not devices:
                    return self.async_abort(reason="no_devices")
                self._email = user_input[CONF_EMAIL]
                self._password = user_input[CONF_PASSWORD]
                configured = self._async_current_ids(include_ignore=False)
                self._devices = {
                    dev_id: name
                    for dev_id, name in devices.items()
                    if dev_id not in configured
                }
                if not self._devices:
                    return self.async_abort(reason="already_configured")
                if len(self._devices) == 1:
                    return await self._async_create(next(iter(self._devices)))
                return await self.async_step_device()

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input or {}),
            errors=errors,
        )

    async def async_step_device(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick one station when the account has several."""
        if user_input is not None:
            return await self._async_create(user_input[CONF_DEVICE_ID])
        return self.async_show_form(
            step_id="device",
            data_schema=vol.Schema(
                {vol.Required(CONF_DEVICE_ID): vol.In(self._devices)}
            ),
        )

    async def _async_create(self, device_id: str) -> ConfigFlowResult:
        await self.async_set_unique_id(device_id)
        self._abort_if_unique_id_configured()
        name = self._devices.get(device_id) or "Nubila Marco"
        return self.async_create_entry(
            title=name,
            data={
                CONF_EMAIL: self._email,
                CONF_PASSWORD: self._password,
                CONF_DEVICE_ID: device_id,
                CONF_DEVICE_NAME: name,
            },
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start re-authentication after the stored login stopped working."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the (new) password again."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                devices = await self._async_fetch_devices(
                    user_input[CONF_EMAIL], user_input[CONF_PASSWORD]
                )
            except Exception as err:  # noqa: BLE001
                errors["base"] = self._error_key(err)
            else:
                if entry.data[CONF_DEVICE_ID] not in devices:
                    errors["base"] = "device_missing"
                else:
                    return self.async_update_reload_and_abort(
                        entry,
                        data_updates={
                            CONF_EMAIL: user_input[CONF_EMAIL],
                            CONF_PASSWORD: user_input[CONF_PASSWORD],
                        },
                    )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self.add_suggested_values_to_schema(
                USER_SCHEMA, {CONF_EMAIL: entry.data[CONF_EMAIL]}
            ),
            description_placeholders={"name": entry.title},
            errors=errors,
        )
