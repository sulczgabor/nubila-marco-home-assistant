#!/usr/bin/env bash
# Log in to the Nubila API and print the one line you paste into Home
# Assistant's secrets.yaml:
#
#   nubila_bearer: "Bearer eyJ..."
#
# The password is asked interactively (hidden) and sent to curl on stdin, so
# it never appears in your shell history or process list. The token IS
# printed, that is the point; do not run this in a shared terminal session.
#
# Requirements: bash, curl, python3.
set -uo pipefail

read -r -p "Nubila app e-mail: " NB_EMAIL
[ -z "${NB_EMAIL}" ] && { echo "No e-mail given, exiting." >&2; exit 1; }
read -r -s -p "Nubila app password: " NB_PASSWORD
echo
[ -z "${NB_PASSWORD}" ] && { echo "Empty password, exiting." >&2; exit 1; }

UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"

RESPONSE=$(printf '{"email":%s,"password":%s}' \
    "$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1]))' "$NB_EMAIL")" \
    "$(NB_PASSWORD="$NB_PASSWORD" python3 -c 'import json,os; print(json.dumps(os.environ["NB_PASSWORD"]))')" \
  | curl -sS -m 25 \
      -H "Content-Type: application/json" \
      -H "Accept: application/json" \
      -H "User-Agent: ${UA}" \
      --data-binary @- \
      https://api.nubila.ai/api/v1/login)
unset NB_PASSWORD

# The response is handed over in an environment variable: the heredoc below
# occupies stdin, so a pipe would be silently ignored.
NB_RESPONSE="$RESPONSE" python3 - <<'PY'
import os, sys, json, base64, datetime
raw = os.environ.get("NB_RESPONSE", "")
try:
    res = json.loads(raw)
except ValueError:
    print("Unexpected non-JSON answer (Cloudflare block or network problem):", raw[:300], file=sys.stderr)
    sys.exit(1)
if isinstance(res, dict) and res.get("cloudflare_error"):
    print("Cloudflare blocked the request:", res, file=sys.stderr); sys.exit(2)
token = (res.get("data") or {}).get("token") if isinstance(res, dict) else None
if not token:
    msg = res.get("message") if isinstance(res, dict) else None
    print("Login failed:", msg or json.dumps(res)[:300], file=sys.stderr); sys.exit(1)
try:
    seg = token.split(".")[1]; seg += "=" * (-len(seg) % 4)
    exp = datetime.datetime.fromtimestamp(json.loads(base64.urlsafe_b64decode(seg))["exp"])
    print(f"# token expires {exp:%Y-%m-%d %H:%M} (in {(exp - datetime.datetime.now()).days} days), set a reminder", file=sys.stderr)
except Exception:
    pass
print(f'nubila_bearer: "Bearer {token}"')
PY
