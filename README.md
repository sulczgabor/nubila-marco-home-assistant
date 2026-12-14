# Nubila Marco weather station in Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories)
[![Validate](https://github.com/sulczgabor/nubila-marco-home-assistant/actions/workflows/validate.yml/badge.svg)](https://github.com/sulczgabor/nubila-marco-home-assistant/actions/workflows/validate.yml)

Pull the live readings of **your own Nubila Marco weather station** into Home Assistant, using nothing but the account you already have in the Nubila app. No paid API plan.

There are two ways to set it up:

* **Integration via HACS (recommended).** Sign in once in the Home Assistant UI. The integration renews its token by itself, so there is nothing to refresh every 3 months.
* **Plain YAML package.** No custom component, just a `rest` sensor block and a token you paste into `secrets.yaml` and renew by hand. See [Alternative: YAML package](#alternative-yaml-package).

[Magyar leírás itt](README.hu.md)

> This is a community project by a Marco owner. It is not affiliated with Nubila. The API path used here is the one Nubila support pointed us to for device owners (September 2026); the public, key-based data API is a different, paid product.

## Install with HACS

[![Open your Home Assistant instance and open this repository inside HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=sulczgabor&repository=nubila-marco-home-assistant&category=integration)

1. In Home Assistant open **HACS**, the three-dot menu → **Custom repositories**, add `https://github.com/sulczgabor/nubila-marco-home-assistant` with type **Integration**. (Or click the button above.)
2. Search HACS for **Nubila Marco**, download it, and restart Home Assistant.
3. **Settings → Devices & services → Add integration → Nubila Marco.** Enter the e-mail and password of your Nubila app account. If the account has more than one station, pick one; add the integration again for each of the others.

That's it. You get one device per station with the entities below.

Requires Home Assistant 2025.2 or newer.

### How the integration differs from the YAML package

* **No token to renew.** Your e-mail and password are stored in Home Assistant (like any other cloud integration) and the integration logs in again a day before the token expires, or immediately if Nubila rejects it. If the password stops working (for example you changed it in the app), Home Assistant shows a "Re-authenticate" prompt.
* **No device ID hunting.** The setup lists your stations.
* **Entity IDs follow the station name** you set in the app, e.g. `sensor.nubila_mic_temperature`. You can rename them in the UI.
* **No built-in automation.** The stale sensor is included; add the notification yourself if you want one (example below).
* Diagnostics can be downloaded from the device page, with credentials, IDs and location removed.

### Watchdog notification (optional)

```yaml
automation:
  - alias: "Nubila Marco watchdog"
    triggers:
      - trigger: state
        entity_id: binary_sensor.nubila_mic_stale   # use your entity ID
        to: "on"
        for: "00:10:00"
    actions:
      - action: persistent_notification.create
        data:
          notification_id: nubila_marco_watchdog
          title: "Nubila Marco station is silent"
          message: "No new reading for 3 hours. Is the station powered and on Wi-Fi?"
```

### Moving from the YAML package

Remove `nubila_marco.yaml` from `/config/packages/` and the `nubila_bearer` line from `secrets.yaml`, restart, then add the integration. The new entities have different IDs, so long-term statistics start fresh; if you want to keep the history, rename the new entities to the old IDs (`sensor.nubila_marco_temperature` and so on) after deleting the old ones.

## What you get

Entity IDs below are the ones the YAML package creates. With the integration they start with your station's name instead of `nubila_marco`.


| Entity | Source field | Unit | Notes |
|---|---|---|---|
| `sensor.nubila_marco_temperature` | `temperature` | °C | |
| `sensor.nubila_marco_humidity` | `humidity` | % | |
| `sensor.nubila_marco_pressure` | `pressure` | hPa | |
| `sensor.nubila_marco_wind_speed` | `wind_speed` | m/s | HA can display km/h or mph, see below |
| `sensor.nubila_marco_uv_index` | `uv` | (index) | |
| `sensor.nubila_marco_rain` | `rain` | mm (assumed) | see field notes |
| `sensor.nubila_marco_last_reading` | `timestamp` | timestamp | when the station last reported |
| `binary_sensor.nubila_marco_stale` | derived | problem | on if no new reading for 3 hours |

The YAML package also includes an automation that raises a notification when the station goes silent and clears it when data returns.

The station reports about every 5 minutes; both setups poll every 10. Polling faster does not give you fresher data.

## Alternative: YAML package

Use this if you'd rather not install a custom component. You need: a Marco that is online, the e-mail and password of your Nubila **app** account, and write access to your Home Assistant `configuration.yaml` and `secrets.yaml` (File editor add-on, Samba, SSH, whatever you use).

### 1. Find your device ID and check the API

Run the probe script on any computer with `bash`, `curl` and `python3` (macOS, Linux, WSL). It asks for your e-mail and password interactively, never prints them, and shows you the structure of what the API returns:

```bash
git clone https://github.com/sulczgabor/nubila-marco-home-assistant.git
cd nubila-marco-home-assistant
bash scripts/nubila_probe.sh
```

Typical output:

```
=== 1. LOGIN ===
  HTTP 200
  token field: data.token  (209 chars)
  token expires: 2026-12-01 22:36  (in 89 days)

=== 2. DEVICES ===
  HTTP 200
  DEVICE_ID = 1189xxxxxxxxxxxxxx    name = Nubila_MIC

=== 3. LATEST READING (device 1189xxxxxxxxxxxxxx) ===
  HTTP 200
  readings returned: 2 (newest first), 300 s apart
    temperature   = 17.3
    humidity      = 69
    pressure      = 1008.1
    ...
```

Write down the `DEVICE_ID`.

### 2. Get a token and put it in `secrets.yaml`

```bash
bash scripts/nubila_get_token.sh
```

It prints exactly one line, ready to paste into your Home Assistant `secrets.yaml`:

```yaml
nubila_bearer: "Bearer eyJhbGciOi..."
```

The token is a JWT that was valid for about 90 days when we tested. Put a reminder in your calendar; when it expires the sensors go `unavailable` and the watchdog fires. Renewal is the same one-liner plus a reload of the REST entities.

### 3. Add the Home Assistant package

Copy [`homeassistant/packages/nubila_marco.yaml`](homeassistant/packages/nubila_marco.yaml) into your `/config/packages/` folder and replace `YOUR_DEVICE_ID` in the `resource:` line with the ID from step 1.

If you have never used packages, add this to `configuration.yaml` once:

```yaml
homeassistant:
  packages: !include_dir_named packages
```

Then **restart Home Assistant** (a plain "reload REST entities" is not enough the first time: reloading updates existing entities, it does not create new ones).

### 4. Check

Settings → Devices & services → Entities, search for `nubila`. Within 10 minutes `sensor.nubila_marco_last_reading` should show a timestamp a few minutes old.

## How the API works

Everything below was verified with live calls on 2026-09-02 and has been running in production since. Full details, response samples and a field-by-field validity table are in [docs/API.md](docs/API.md).

1. **Login**: `POST https://api.nubila.ai/api/v1/login` with `{"email": ..., "password": ...}` returns `{"ok": true, "data": {"token": "<JWT>"}}`.
2. **Your devices**: `GET https://api.nubila.ai/api/v1/devices` with `Authorization: Bearer <token>` lists your stations with `id` and `name`.
3. **Readings**: `GET https://api.nubila.ai/api/v1/weather/device/<DEVICE_ID>` with the same header returns `{"ok": true, "data": [ ...readings, newest first... ]}`.

**The one thing that will bite you:** the API sits behind Cloudflare, and Cloudflare rejects requests with a non-browser `User-Agent` (HTTP 403, Cloudflare error 1010). `curl` gets through, Python's default `urllib` does not, and Home Assistant's `rest` integration does not either unless you set a browser-like `User-Agent` header. The package does this for you.

## Which fields are real

We logged every field for 11 hours on a sunny day and compared histories. Only these changed with the weather: `temperature`, `humidity`, `pressure`, `wind_speed`, `uv`, `timestamp`. These were constant zero or empty the whole time, including `luminance` in full sunshine and `wind_direction` while `wind_speed` moved between 0 and 5.3: `temperature_min`, `temperature_max`, `feels_like`, `wet_bulb`, `luminance`, `wind_direction`, `condition*`. The package therefore only creates sensors for the fields that carry data. `rain` had not been observed during rainfall at the time of writing, so it is included without a unit or long-term statistics until someone confirms it. If you see a non-zero `rain`, please open an issue with the value and what fell.

`wind_speed` is in m/s: with a value of 2.3 the API reported `wind_scale` 2, which is Beaufort 2 (1.6 to 3.3 m/s). If you prefer km/h or mph, open the entity in Home Assistant, click the gear, and change the unit; Home Assistant converts because the sensor has `device_class: wind_speed`.

`is_online` was `false` while the station was demonstrably sending fresh data, so we do not use it. The watchdog looks at the age of the last reading instead, which catches an offline station, an expired token and a Cloudflare change with a single rule.

## Rewards and the wallet question

Not part of the Home Assistant setup, but it is the other thing every owner asks: claiming Marco rewards happens on the web dashboard, not in the app, and you must link your app account to your wallet there. Nubila support's step-by-step answer is in [docs/REWARDS-CLAIM.md](docs/REWARDS-CLAIM.md).

## Files

```
custom_components/nubila_marco/   the Home Assistant integration installed by HACS
hacs.json                         HACS metadata
tests/                            parser tests (run in CI with hassfest and HACS validation)
scripts/nubila_probe.sh            login, list devices, show latest reading (nothing secret is printed)
scripts/nubila_get_token.sh        print the secrets.yaml line with a fresh token
homeassistant/packages/nubila_marco.yaml   sensors + staleness watchdog, drop into /config/packages
homeassistant/dashboard-example.yaml       a minimal Lovelace card
docs/API.md                        endpoints, response samples, field validity table
docs/TROUBLESHOOTING.md            403, 401, missing entities, unit display, editor gotchas
docs/REWARDS-CLAIM.md              how to claim $NB, as answered by Nubila support
```

## Contributing

Issues and pull requests are welcome, especially: a confirmed `rain` value with its unit, observations from a second station (is `wind_direction` dead everywhere or only on some units?), and the exact token lifetime you see. Please never paste a token, a password or your device ID into an issue.

## License

MIT, see [LICENSE](LICENSE).
