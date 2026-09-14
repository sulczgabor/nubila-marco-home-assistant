#!/usr/bin/env bash
# Nubila Marco API probe: log in, list your devices, show the latest reading.
#
# Safe by design:
#   * e-mail and password are asked interactively (password hidden)
#   * neither is passed as a command line argument, so they never show up in
#     `ps` or in your shell history; the JSON body goes to curl on stdin
#   * the token is never printed, only its field name, length and expiry
#
# Requirements: bash, curl, python3 (macOS, Linux, WSL). No pip packages.
set -uo pipefail

read -r -p "Nubila app e-mail: " NB_EMAIL
[ -z "${NB_EMAIL}" ] && { echo "No e-mail given, exiting." >&2; exit 1; }
read -r -s -p "Nubila app password: " NB_PASSWORD
echo
[ -z "${NB_PASSWORD}" ] && { echo "Empty password, exiting." >&2; exit 1; }

NB_EMAIL="$NB_EMAIL" NB_PASSWORD="$NB_PASSWORD" python3 - <<'PY'
import os, sys, json, base64, datetime, subprocess

BASE = "https://api.nubila.ai/api/v1"
# Cloudflare in front of the API rejects non-browser user agents (403, error 1010).
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36")
EMAIL = os.environ["NB_EMAIL"]
PW = os.environ["NB_PASSWORD"]


def call(path, payload=None, token=None):
    cmd = ["curl", "-sS", "-m", "25", "-w", "\n__HTTP__%{http_code}",
           "-H", "Accept: application/json",
           "-H", f"User-Agent: {UA}"]
    if token:
        cmd += ["-H", f"Authorization: Bearer {token}"]
    body = None
    if payload is not None:
        cmd += ["-H", "Content-Type: application/json", "--data-binary", "@-"]
        body = json.dumps(payload).encode()
    cmd.append(BASE + path)
    r = subprocess.run(cmd, input=body, capture_output=True)
    out = r.stdout.decode(errors="replace")
    text, _, code = out.rpartition("\n__HTTP__")
    try:
        return int(code), json.loads(text or "null")
    except ValueError:
        return (int(code) if code.isdigit() else None), text


def explain(res):
    if isinstance(res, dict):
        for k in ("detail", "message", "msg", "error", "cloudflare_error", "what_you_should_do"):
            if res.get(k):
                print(f"    {k}: {res[k]}")
    else:
        print("   ", str(res)[:400])


def find_token(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            p = f"{path}.{k}" if path else k
            if isinstance(v, str) and len(v) > 40 and any(s in k.lower() for s in ("token", "jwt", "access")):
                return p, v
            r = find_token(v, p)
            if r:
                return r
    elif isinstance(o, list):
        for i, v in enumerate(o):
            r = find_token(v, f"{path}[{i}]")
            if r:
                return r
    return None


def walk_devices(o):
    out = []
    if isinstance(o, dict):
        if any(k in o for k in ("id", "device_id", "deviceId")) and any(k in o for k in ("name", "device_name", "alias")):
            out.append(o)
        for v in o.values():
            out += walk_devices(v)
    elif isinstance(o, list):
        for v in o:
            out += walk_devices(v)
    return out


print("\n=== 1. LOGIN ===")
st, res = call("/login", {"email": EMAIL, "password": PW})
print(f"  HTTP {st}")
if st == 403 and isinstance(res, dict) and res.get("cloudflare_error"):
    print("  Cloudflare blocked the request (not a Nubila answer). Try again with curl installed from your OS packages.")
    explain(res); sys.exit(2)
if st != 200 or not isinstance(res, dict):
    print("  login rejected:"); explain(res); sys.exit(1)
found = find_token(res)
if not found:
    print("  no token-like field found. Top-level shape:",
          json.dumps({k: type(v).__name__ for k, v in res.items()}))
    sys.exit(1)
tpath, token = found
print(f"  token field: {tpath}  ({len(token)} chars)")
if token.count(".") == 2:
    try:
        seg = token.split(".")[1]
        seg += "=" * (-len(seg) % 4)
        claims = json.loads(base64.urlsafe_b64decode(seg))
        if "exp" in claims:
            exp = datetime.datetime.fromtimestamp(claims["exp"])
            print(f"  token expires: {exp:%Y-%m-%d %H:%M}  (in {(exp - datetime.datetime.now()).days} days)")
    except Exception:
        print("  (token is not a decodable JWT, expiry unknown)")

print("\n=== 2. DEVICES ===")
st, res = call("/devices", token=token)
print(f"  HTTP {st}")
if st != 200:
    explain(res); sys.exit(1)
devs = walk_devices(res)
if not devs:
    print("  could not find device objects automatically. Raw shape (first 400 chars):")
    print("  ", json.dumps(res)[:400]); sys.exit(1)
dev_id = None
for d in devs:
    i = d.get("id") or d.get("device_id") or d.get("deviceId")
    n = d.get("name") or d.get("device_name") or d.get("alias")
    print(f"  DEVICE_ID = {i}    name = {n}")
    dev_id = dev_id or i
if len(devs) > 1:
    print("  (several devices: the first one is probed below, use the ID you want in the HA package)")

print(f"\n=== 3. LATEST READING (device {dev_id}) ===")
st, res = call(f"/weather/device/{dev_id}", token=token)
print(f"  HTTP {st}")
if st != 200 or not isinstance(res, dict):
    explain(res); sys.exit(1)
data = res.get("data")
if isinstance(data, list) and data:
    ts = [r.get("timestamp") for r in data if isinstance(r, dict) and isinstance(r.get("timestamp"), int)]
    spacing = f", {ts[0] - ts[1]} s apart" if len(ts) >= 2 else ""
    print(f"  readings returned: {len(data)} (newest first{spacing})")
    latest = data[0]
elif isinstance(data, dict):
    print("  single reading object")
    latest = data
else:
    print("  unexpected shape:", json.dumps(res)[:400]); sys.exit(1)
for k, v in latest.items():
    print(f"    {k:<20} = {v}")
print("\nDone. Put the DEVICE_ID into homeassistant/packages/nubila_marco.yaml,")
print("then run scripts/nubila_get_token.sh for the secrets.yaml line.")
PY
