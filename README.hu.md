# Nubila Marco időjárás-állomás a Home Assistantban

A **saját Nubila Marco állomásod** élő méréseit húzhatod be a Home Assistantba azzal a fiókkal, ami már megvan a Nubila appban. Nem kell fizetős API-csomag, nem kell custom component, nem kell add-on: egy sima `rest` szenzorblokk, egy kb. 3 havonta frissítendő token, és egy kis őrszem, ami szól, ha elakad az adat.

[English README here](README.md)

> Közösségi projekt egy Marco-tulajdonostól, nem a Nubila hivatalos anyaga. Az itt használt API-út az, amit a Nubila support 2026 szeptemberében a device-tulajdonosoknak javasolt; a publikus, kulcsos adat-API egy másik, fizetős termék.

## Telepítés HACS-szal (ajánlott)

Az integrációval nem kell kézzel tokent frissíteni: egyszer bejelentkezel a Home Assistant felületén, és a lejárat előtt magától újra belép.

1. HACS → hárompontos menü → **Custom repositories**, add hozzá: `https://github.com/sulczgabor/nubila-marco-home-assistant`, típus: **Integration**.
2. Keresd meg a HACS-ban a **Nubila Marco**-t, töltsd le, és indítsd újra a Home Assistantot.
3. **Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → Nubila Marco**, és add meg a Nubila app-fiókod e-mail címét és jelszavát. Ha több állomásod van, válassz egyet; a többihez add hozzá újra az integrációt.

Legalább Home Assistant 2025.2 kell. Az entitásnevek az appban megadott állomásnévből jönnek (pl. `sensor.nubila_mic_temperature`). Az értesítő automatizmust itt magadnak kell hozzáadni a `binary_sensor.<állomás>_stale` entitásra; példa az [angol leírásban](README.md#watchdog-notification-optional).

Ha nem szeretnél custom componentet, az alábbi YAML-package megoldás továbbra is működik.

## Mit kapsz

| Entitás | API-mező | Egység | Megjegyzés |
|---|---|---|---|
| `sensor.nubila_marco_temperature` | `temperature` | °C | |
| `sensor.nubila_marco_humidity` | `humidity` | % | |
| `sensor.nubila_marco_pressure` | `pressure` | hPa | |
| `sensor.nubila_marco_wind_speed` | `wind_speed` | m/s | a HA át tudja váltani km/h-ra, lásd lent |
| `sensor.nubila_marco_uv_index` | `uv` | (index) | |
| `sensor.nubila_marco_rain` | `rain` | mm (feltételezett) | lásd a mezők részt |
| `sensor.nubila_marco_last_reading` | `timestamp` | időbélyeg | mikor jelentett utoljára az állomás |
| `binary_sensor.nubila_marco_stale` | származtatott | problem | bekapcsol, ha 3 órája nincs új mérés |

Plusz egy automatizmus, ami értesítést ad, ha elnémul az állomás, és visszavonja, ha helyreáll.

Az állomás kb. 5 percenként riportol, a konfiguráció 10 percenként kérdez. Sűrűbb lekérdezés nem ad frissebb adatot.

## Gyors indulás

Kell hozzá: egy online Marco, a Nubila **app**-fiókod e-mail címe és jelszava, és írási hozzáférés a Home Assistant `configuration.yaml` és `secrets.yaml` fájljához (File editor add-on, Samba, SSH, ami nálad van).

### 1. Device ID kiderítése és API-ellenőrzés

Futtasd a felderítő scriptet bármilyen gépen, ahol van `bash`, `curl` és `python3` (macOS, Linux, WSL). Interaktívan kéri az e-mailt és a jelszót, egyiket sem írja ki, és megmutatja, mit ad vissza az API:

```bash
git clone https://github.com/sulczgabor/nubila-marco-home-assistant.git
cd nubila-marco-home-assistant
bash scripts/nubila_probe.sh
```

Jegyezd fel a kiírt `DEVICE_ID`-t.

### 2. Token szerzése a `secrets.yaml`-be

```bash
bash scripts/nubila_get_token.sh
```

Pontosan egy sort ír ki, amit a Home Assistant `secrets.yaml`-jébe kell másolni:

```yaml
nubila_bearer: "Bearer eyJhbGciOi..."
```

A token egy JWT, a tesztünkkor kb. 90 napig volt érvényes. Írd be a naptárba: lejáratkor a szenzorok `unavailable` állapotba mennek és az őrszem riaszt. A megújítás ugyanez az egy sor, plusz a REST-entitások újratöltése.

### 3. A Home Assistant package hozzáadása

Másold a [`homeassistant/packages/nubila_marco.yaml`](homeassistant/packages/nubila_marco.yaml) fájlt a `/config/packages/` mappába, és a `resource:` sorban írd át a `YOUR_DEVICE_ID`-t az 1. lépésben kapott azonosítóra.

Ha még nem használtál package-eket, ezt egyszer be kell tenni a `configuration.yaml`-be:

```yaml
homeassistant:
  packages: !include_dir_named packages
```

Utána **indítsd újra a Home Assistantot** (az első alkalommal a sima "REST entitások újratöltése" nem elég: az újratöltés a meglévő entitásokat frissíti, újat nem hoz létre).

### 4. Ellenőrzés

Beállítások → Eszközök és szolgáltatások → Entitások, keresés: `nubila`. 10 percen belül a `sensor.nubila_marco_last_reading` pár perces időbélyeget kell mutasson.

## Hogyan működik az API

Minden alábbi állítást élő hívásokkal ellenőriztünk 2026-09-02-án, és azóta élesben fut. Részletek, válaszminták és mezőnkénti táblázat: [docs/API.md](docs/API.md) (angolul).

1. **Login**: `POST https://api.nubila.ai/api/v1/login`, törzs `{"email": ..., "password": ...}`, válasz `{"ok": true, "data": {"token": "<JWT>"}}`.
2. **Saját eszközök**: `GET https://api.nubila.ai/api/v1/devices` `Authorization: Bearer <token>` fejléccel, listázza az állomásaidat `id` és `name` mezővel.
3. **Mérések**: `GET https://api.nubila.ai/api/v1/weather/device/<DEVICE_ID>` ugyanazzal a fejléccel, válasz `{"ok": true, "data": [ ...mérések, a legfrissebb elöl... ]}`.

**Az egyetlen csapda:** az API Cloudflare mögött van, és a Cloudflare elutasítja a nem böngészős `User-Agent`-tel érkező kéréseket (HTTP 403, Cloudflare 1010-es hiba). A `curl` átmegy, a Python alap `urllib`-je nem, és a Home Assistant `rest` integrációja sem, hacsak nem adsz meg böngészős `User-Agent` fejlécet. A package ezt beállítja helyetted.

## Melyik mező valódi

11 órán át naplóztuk az összes mezőt egy napsütéses napon, és összevetettük az előzményeket. Csak ezek változtak az időjárással: `temperature`, `humidity`, `pressure`, `wind_speed`, `uv`, `timestamp`. Ezek végig nulla vagy üres értéket adtak, a `luminance` teljes napsütésben is, a `wind_direction` pedig akkor is, amikor a `wind_speed` 0 és 5.3 között mozgott: `temperature_min`, `temperature_max`, `feels_like`, `wet_bulb`, `luminance`, `wind_direction`, `condition*`. A package ezért csak a valódi adatot hordozó mezőkből csinál szenzort. A `rain` mezőt az íráskor még nem láttuk esőben, ezért egység és hosszú távú statisztika nélkül szerepel, amíg valaki meg nem erősíti. Ha nem nulla `rain` értéket látsz, nyiss egy issue-t az értékkel és azzal, hogy mennyi eső esett.

A `wind_speed` m/s-ben jön: 2.3-as értéknél az API `wind_scale` = 2-t adott, ami Beaufort 2 (1,6 és 3,3 m/s között). Ha km/h-t szeretnél, nyisd meg az entitást a Home Assistantban, fogaskerék, egység átállítása; a HA átszámolja, mert a szenzoron `device_class: wind_speed` van.

Az `is_online` `false` volt, miközben az állomás bizonyíthatóan friss adatot küldött, ezért nem használjuk. Az őrszem ehelyett az utolsó mérés korát nézi, ami egyetlen szabállyal elkapja az offline állomást, a lejárt tokent és egy esetleges Cloudflare-változást is.

## Reward és wallet

Nem a Home Assistant része, de ez a másik dolog, amit minden tulajdonos kérdez: a Marco rewardok claimelése a webes dashboardon történik, nem az appban, és ott össze kell kötni az app-fiókot a wallettel. A Nubila support lépésről lépésre adott válasza: [docs/REWARDS-CLAIM.md](docs/REWARDS-CLAIM.md) (angolul).

## Közreműködés

Issue és pull request jöhet, különösen: megerősített `rain` érték egységgel, megfigyelés egy második állomásról (a `wind_direction` mindenhol halott, vagy csak egyes példányokon?), és a nálad látott pontos token-élettartam. Tokent, jelszót vagy device ID-t soha ne illessz be issue-ba.

## Licenc

MIT, lásd [LICENSE](LICENSE).
