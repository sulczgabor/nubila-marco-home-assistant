"""Pure helpers for reading Nubila API responses.

No Home Assistant or aiohttp imports here, so this module can be unit tested
on its own.
"""

from __future__ import annotations

import base64
import json
from typing import Any

_ID_KEYS = ("id", "device_id", "deviceId")
_NAME_KEYS = ("name", "device_name", "alias")


def find_token(payload: Any) -> str | None:
    """Return the login token from a login response, or None.

    The observed shape is {"ok": true, "data": {"token": "<JWT>"}}; fall back
    to a generic search so a small change in wrapping does not break login.
    """
    if isinstance(payload, dict):
        data = payload.get("data")
        if isinstance(data, dict) and isinstance(data.get("token"), str):
            return data["token"]
        for key, value in payload.items():
            if (
                isinstance(value, str)
                and len(value) > 40
                and any(s in key.lower() for s in ("token", "jwt", "access"))
            ):
                return value
            found = find_token(value)
            if found:
                return found
    elif isinstance(payload, list):
        for value in payload:
            found = find_token(value)
            if found:
                return found
    return None


def find_devices(payload: Any) -> dict[str, str]:
    """Return {device_id: name} for every device object in a /devices response."""
    devices: dict[str, str] = {}

    def walk(obj: Any) -> None:
        if isinstance(obj, dict):
            dev_id = next((obj[k] for k in _ID_KEYS if obj.get(k) not in (None, "")), None)
            name = next((obj[k] for k in _NAME_KEYS if obj.get(k)), None)
            if dev_id is not None and name is not None:
                devices.setdefault(str(dev_id), str(name))
            for value in obj.values():
                walk(value)
        elif isinstance(obj, list):
            for value in obj:
                walk(value)

    walk(payload)
    return devices


def latest_reading(payload: Any) -> dict[str, Any] | None:
    """Return the newest reading from a /weather/device/<id> response.

    data is a list, newest first. Sort by timestamp anyway, in case the order
    ever changes.
    """
    if not isinstance(payload, dict):
        return None
    data = payload.get("data")
    if isinstance(data, dict):
        return data
    if isinstance(data, list):
        readings = [r for r in data if isinstance(r, dict)]
        if not readings:
            return None
        return max(readings, key=lambda r: r.get("timestamp") or 0)
    return None


def token_expiry(token: str) -> int | None:
    """Return the JWT exp claim (Unix seconds), or None if it cannot be read."""
    try:
        segment = token.split(".")[1]
        segment += "=" * (-len(segment) % 4)
        exp = json.loads(base64.urlsafe_b64decode(segment)).get("exp")
    except (IndexError, ValueError, TypeError, AttributeError):
        return None
    return int(exp) if isinstance(exp, (int, float)) else None


def is_cloudflare_block(payload: Any) -> bool:
    """True if the body is a Cloudflare error rather than a Nubila answer."""
    if isinstance(payload, dict):
        return bool(payload.get("cloudflare_error") or payload.get("ray_id"))
    if isinstance(payload, str):
        low = payload.lower()
        return "cloudflare" in low and ("1010" in low or "error" in low)
    return False
