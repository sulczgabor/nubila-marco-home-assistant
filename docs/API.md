# Nubila owner API, as observed

Everything here comes from live calls made on 2026-09-02 against a Marco that had been online since early 2026, followed by an 11 hour field-by-field observation on 2026-09-05/06 and continuous production use since. Identifiers and coordinates in the samples are replaced with placeholders; the shapes and the other values are real.

This is **not** the public data API documented at nubila-1.gitbook.io (`GET /api/v1/weather?lat=..&lon=..` with an `X-Api-Key` header, sold as a plan). It is the API the Nubila mobile app and web dashboard use, which Nubila support recommended to us for reading our own station. It carries no formal documentation or stability promise; if it changes, please open an issue.

## Base URL and common headers

```
https://api.nubila.ai/api/v1
Accept: application/json
User-Agent: <any browser-like string>
```

**Cloudflare:** requests with a non-browser `User-Agent` (Python `urllib`, Home Assistant's default, many HTTP libraries) get HTTP 403 with a JSON body containing `cloudflare_error`, `ray_id` and `zone`, before the request ever reaches Nubila. `curl`'s default UA was accepted in our tests, but do not rely on it; send an explicit browser UA everywhere.

## 1. Login

```
POST /login
Content-Type: application/json

{"email": "you@example.com", "password": "..."}
```

Response (HTTP 200):

```json
{"ok": true, "data": {"token": "eyJhbGciOiJIUzI1NiIs..."}}
```

* The token is a JWT (209 characters in our case). Its `exp` claim was about **90 days** after issue (issued 2026-09-02, expiring 2026-12-01).
* Use it as `Authorization: Bearer <token>`.
* An empty or malformed body returns HTTP 400. Wrong credentials return a non-200 with a `message`.

## 2. List your devices

```
GET /devices
Authorization: Bearer <token>
```

HTTP 200. The response contains your station objects; each has at least `id` (a long numeric string, 18 digits for us) and `name` (the name you gave the station in the app). The probe script walks the JSON generically, so it does not matter whether Nubila wraps the list differently in the future. Without a token: HTTP 401. (`GET /me` also exists and also requires auth; we did not need it.)

## 3. Readings for one device

```
GET /weather/device/<DEVICE_ID>
Authorization: Bearer <token>
```

Response (HTTP 200), trimmed to two readings:

```json
{
  "ok": true,
  "data": [
    {
      "id": "2046156458953472",
      "created_at": "2026-09-02T21:34:51.393514Z",
      "updated_at": "2026-09-02T21:34:51.393514Z",
      "latitude": 47.71,
      "longitude": 19.08,
      "temperature": 17.3,
      "temperature_min": 0,
      "temperature_max": 0,
      "feels_like": 0,
      "pressure": 1008.1,
      "humidity": 69,
      "wind_speed": 0,
      "wind_scale": 0,
      "wind_speed_list": null,
      "wind_scale_list": null,
      "wind_direction": 0,
      "condition": "",
      "condition_desc": "",
      "condition_code": 0,
      "condition_icon": "",
      "uv": 0,
      "luminance": 0,
      "elevation": 115,
      "rain": 0,
      "wet_bulb": 0,
      "timestamp": 1788384900,
      "timezone": 7200,
      "location_name": "Leányfalu",
      "address": "Leányfalu, HU",
      "source": "<numeric id>",
      "tag": "marco",
      "device_id": "<DEVICE_ID>",
      "is_online": false,
      "is_malfunction": false,
      "is_rewards_eligible": true
    },
    {
      "timestamp": 1788384600,
      "...": "same fields, previous reading"
    }
  ]
}
```

* `data` is a **list, newest first**. Use `data[0]` for the current conditions.
* Consecutive `timestamp` values were **300 seconds apart**, i.e. the station reports every 5 minutes. `timestamp` is Unix seconds; `timezone` is the UTC offset in seconds.
* Without a token or with an expired one: HTTP 401. A non-existent path returns 404, so 401 vs 404 tells you whether an endpoint exists.

## Field validity

Logged every 10 minutes for 11 hours (night into a sunny day, wind picking up in the morning), then compared histories. A field that never changes while a physically related one does is not measured by the device, it is just present in the schema.

| Field | Verdict | Evidence |
|---|---|---|
| `temperature` | real | tracked the day, matched nearby stations |
| `humidity` | real | |
| `pressure` | real | hPa |
| `wind_speed` | real, **m/s** | 45 changes, 0 to 5.3. At 2.3 the API gave `wind_scale` 2 = Beaufort 2 (1.6 to 3.3 m/s); in km/h it would have been Beaufort 1 |
| `wind_scale` | real | Beaufort number derived from `wind_speed` |
| `uv` | real | 9 changes, 0 to 7, rising with the sun |
| `timestamp`, `created_at`, `updated_at` | real | advance every 5 minutes |
| `latitude`, `longitude`, `elevation`, `location_name`, `address` | real, static | |
| `rain` | **unknown** | 0 throughout; it did not rain during the observation. Please report a non-zero value with the rainfall you measured |
| `temperature_min`, `temperature_max`, `feels_like`, `wet_bulb` | dead | constant 0 |
| `luminance` | dead | constant 0 in full sunshine |
| `wind_direction` | dead | constant 0 while `wind_speed` took 12 distinct values |
| `condition`, `condition_desc`, `condition_icon` | dead | empty string |
| `condition_code` | dead | constant 0 |
| `wind_speed_list`, `wind_scale_list` | unused | `null` |
| `is_online` | **unreliable** | `false` while readings were arriving on schedule |
| `is_malfunction` | unknown | `false` throughout; never seen `true` |
| `is_rewards_eligible` | informational | `true` |

## Polling

The Home Assistant package polls every 600 seconds. The station produces one reading per 300 seconds, so 600 s means you see every other reading in real time and never miss a trend; 300 s would show every reading at twice the request volume. Nubila support explicitly said polling more often than every 5 minutes gives nothing fresher. Be a good citizen: this is an app backend, not a bulk data feed.

## Token renewal

1. `bash scripts/nubila_get_token.sh`
2. Replace the `nubila_bearer:` line in `secrets.yaml`.
3. Developer tools → YAML → "REST entities and notify services" (reload), or restart Home Assistant.

A calendar reminder a week before expiry saves you a silent gap in your history. The watchdog in the package will also tell you, 3 hours and 10 minutes after the last successful reading.
