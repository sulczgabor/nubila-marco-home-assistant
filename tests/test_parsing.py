"""Tests for the dependency-free response parsers."""

import base64
import importlib.util
import json
from pathlib import Path

# Load parsing.py directly so the tests need neither Home Assistant nor aiohttp.
_PATH = Path(__file__).parents[1] / "custom_components" / "nubila_marco" / "parsing.py"
_spec = importlib.util.spec_from_file_location("nubila_parsing", _PATH)
parsing = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(parsing)


def _jwt(claims: dict) -> str:
    body = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
    return f"eyJhbGciOiJIUzI1NiJ9.{body}.signature"


def test_find_token_observed_shape():
    token = _jwt({"exp": 1796170560})
    assert parsing.find_token({"ok": True, "data": {"token": token}}) == token


def test_find_token_fallback_and_missing():
    token = "x" * 60
    assert parsing.find_token({"result": {"access_token": token}}) == token
    assert parsing.find_token({"ok": False, "message": "wrong password"}) is None
    assert parsing.find_token("not json") is None


def test_token_expiry():
    assert parsing.token_expiry(_jwt({"exp": 1796170560})) == 1796170560
    assert parsing.token_expiry(_jwt({"sub": "1"})) is None
    assert parsing.token_expiry("garbage") is None


def test_find_devices_any_wrapping():
    payload = {"ok": True, "data": [{"id": 118900000000000001, "name": "Nubila_MIC"}]}
    assert parsing.find_devices(payload) == {"118900000000000001": "Nubila_MIC"}
    nested = {"data": {"devices": [{"device_id": "a", "alias": "Roof"}, {"id": "b", "name": "Garden"}]}}
    assert parsing.find_devices(nested) == {"a": "Roof", "b": "Garden"}
    assert parsing.find_devices({"ok": True, "data": []}) == {}


def test_latest_reading_picks_newest():
    payload = {"ok": True, "data": [
        {"timestamp": 1788384600, "temperature": 17.0},
        {"timestamp": 1788384900, "temperature": 17.3},
    ]}
    assert parsing.latest_reading(payload)["temperature"] == 17.3
    assert parsing.latest_reading({"ok": True, "data": []}) is None
    assert parsing.latest_reading({"ok": True, "data": {"timestamp": 1}}) == {"timestamp": 1}
    assert parsing.latest_reading(None) is None


def test_cloudflare_detection():
    assert parsing.is_cloudflare_block({"cloudflare_error": True, "ray_id": "abc"})
    assert parsing.is_cloudflare_block("error code: 1010 cloudflare")
    assert not parsing.is_cloudflare_block({"ok": False, "message": "forbidden"})
