"""Constants for the Nubila Marco integration."""

from __future__ import annotations

from datetime import timedelta
import logging

DOMAIN = "nubila_marco"
LOGGER = logging.getLogger(__package__)

API_BASE = "https://api.nubila.ai/api/v1"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"
)

CONF_DEVICE_ID = "device_id"
CONF_DEVICE_NAME = "device_name"

# The station reports every 5 minutes; Nubila support said polling faster
# gives nothing fresher. 10 minutes matches the original YAML package.
SCAN_INTERVAL = timedelta(minutes=10)

# No new reading for this long means the station (or the API) is silent.
STALE_AFTER = timedelta(hours=3)
