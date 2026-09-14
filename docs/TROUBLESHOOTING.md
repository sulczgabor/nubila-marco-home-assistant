# Troubleshooting

## HTTP 403 on login or on the device endpoint

Not a wrong password. Look at the body: if it contains `cloudflare_error`, `ray_id` or mentions error 1010, Cloudflare rejected your `User-Agent` before Nubila saw the request. Send a browser-like UA. The package sets one in the `rest:` headers; the scripts do too. If you wrote your own client, add the header.

## HTTP 401

The token is missing, malformed or expired.

* The secret must contain the word `Bearer` and a space before the token: `nubila_bearer: "Bearer eyJ..."`. The package puts the secret straight into the `Authorization` header.
* Tokens expired after about 90 days for us. Run `scripts/nubila_get_token.sh`, replace the line in `secrets.yaml`, reload REST entities.
* After a password change in the Nubila app the old token may stop working earlier.

## Entities do not appear after adding the package

Restart Home Assistant. "Reload REST entities" and other targeted reloads update entities that already exist; they do not create new ones. This applies the first time you add the package and any time you add a sensor to it. Renewing the token, on the other hand, only needs the REST reload.

## Entities exist but show `unavailable` or `unknown`

* Check `sensor.nubila_marco_last_reading`. If it has a value, the API works and the problem is in one template.
* Developer tools → Template, paste `{{ states('sensor.nubila_marco_last_reading') }}`.
* If everything is unavailable, the request itself fails: token (401) or Cloudflare (403). The Home Assistant log line from the `rest` integration shows the status code. Test the same URL with `curl` and your token to separate HA problems from API problems.

## The watchdog fired but the station is fine

`binary_sensor.nubila_marco_stale` turns on when `sensor.nubila_marco_last_reading` is older than 3 hours, whatever the cause. In practice the cause is one of: token expired (most common), station lost power or Wi-Fi, Cloudflare started blocking. Check them in that order. If the station is reporting to the Nubila app but HA shows old data, it is one of the first or the third.

## Wind speed in km/h or mph

The sensor is created in m/s because that is what the API sends. Do not change the YAML: open the entity in HA, click the gear icon, and pick the unit. Home Assistant converts values and keeps the statistics consistent because the sensor has `device_class: wind_speed`.

## Pasting YAML into the File editor add-on garbles accented characters

Observed on a Raspberry Pi install: pasting via the clipboard turned `°C` into `¬¡C`. Type the degree sign by hand, or paste the file through Samba/SSH instead of the browser editor. Check `unit_of_measurement: "°C"` after saving.

## `is_online` is `false` but data is fresh

Known. The field does not reflect the station's actual reporting state, which is why the package does not use it. Trust the timestamp.

## `rain` never moves

It did not move for us either, but only because it did not rain in the observation window. If you see a non-zero value, please open an issue with the value, the duration and what fell, so the unit can be confirmed and `device_class: precipitation` added for everyone.

## I have more than one Marco

Run the probe script; it lists every device with its ID. Duplicate the `rest:` list item in the package once per device with a different `resource:` and different `unique_id`s (for example suffix them with the station name).
