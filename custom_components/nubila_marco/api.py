"""Minimal async client for the Nubila owner API (the one the app uses)."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import aiohttp

from .const import API_BASE, LOGGER, USER_AGENT
from .parsing import (
    find_devices,
    find_token,
    is_cloudflare_block,
    latest_reading,
    token_expiry,
)

_TIMEOUT = aiohttp.ClientTimeout(total=30)
# Log in again this long before the JWT says it expires.
_RENEW_MARGIN = 24 * 3600


class NubilaError(Exception):
    """Base error."""


class NubilaAuthError(NubilaError):
    """Wrong e-mail or password, or the account was rejected."""


class NubilaConnectionError(NubilaError):
    """Network problem, timeout or unexpected answer."""


class NubilaBlockedError(NubilaConnectionError):
    """Cloudflare rejected the request before it reached Nubila."""


class NubilaClient:
    """Logs in with e-mail and password and keeps the token fresh by itself."""

    def __init__(self, session: aiohttp.ClientSession, email: str, password: str) -> None:
        self._session = session
        self._email = email
        self._password = password
        self._token: str | None = None
        self._token_exp: int | None = None
        self._lock = asyncio.Lock()

    @property
    def token_expires(self) -> int | None:
        """Unix time the current token expires, if known."""
        return self._token_exp

    async def _request(
        self, method: str, path: str, *, json_body: Any = None, auth: bool = True
    ) -> tuple[int, Any]:
        headers = {
            "Accept": "application/json",
            # Required: Cloudflare answers 403 (error 1010) to non-browser
            # user agents, which includes aiohttp's default.
            "User-Agent": USER_AGENT,
        }
        if auth:
            headers["Authorization"] = f"Bearer {self._token}"
        try:
            async with self._session.request(
                method, API_BASE + path, json=json_body, headers=headers, timeout=_TIMEOUT
            ) as resp:
                text = await resp.text()
                try:
                    body: Any = await resp.json(content_type=None) if text else None
                except ValueError:
                    body = text
                status = resp.status
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise NubilaConnectionError(f"Cannot reach Nubila: {err}") from err

        if status == 403 and is_cloudflare_block(body):
            raise NubilaBlockedError("Cloudflare blocked the request (HTTP 403)")
        return status, body

    async def async_login(self) -> None:
        """Log in and store a fresh token."""
        status, body = await self._request(
            "POST",
            "/login",
            json_body={"email": self._email, "password": self._password},
            auth=False,
        )
        token = find_token(body) if status == 200 else None
        if not token:
            if status in (400, 401, 403, 404, 422):
                raise NubilaAuthError(f"Login rejected (HTTP {status})")
            raise NubilaConnectionError(f"Login failed (HTTP {status})")
        self._token = token
        self._token_exp = token_expiry(token)
        LOGGER.debug("Logged in to Nubila, token expires at %s", self._token_exp)

    async def _ensure_token(self) -> None:
        async with self._lock:
            if self._token is None or (
                self._token_exp is not None
                and self._token_exp - _RENEW_MARGIN < time.time()
            ):
                await self.async_login()

    async def _authed_get(self, path: str) -> Any:
        await self._ensure_token()
        status, body = await self._request("GET", path)
        if status == 401:
            # Token revoked or expired early: log in once more and retry.
            async with self._lock:
                await self.async_login()
            status, body = await self._request("GET", path)
            if status == 401:
                raise NubilaAuthError("Nubila rejected a freshly issued token")
        if status != 200:
            raise NubilaConnectionError(f"GET {path} returned HTTP {status}")
        return body

    async def async_get_devices(self) -> dict[str, str]:
        """Return {device_id: name} for the account's stations."""
        return find_devices(await self._authed_get("/devices"))

    async def async_get_latest(self, device_id: str) -> dict[str, Any]:
        """Return the newest reading for one station."""
        reading = latest_reading(await self._authed_get(f"/weather/device/{device_id}"))
        if reading is None:
            raise NubilaConnectionError("No readings in the API response")
        return reading
