#!/bin/sh

set -e

cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
    python -m venv .venv
fi

. .venv/bin/activate

pip install -r requirements.txt

# Token de acceso: se genera una vez y queda legible solo para el dueño.
TOKEN_FILE="${CHRONO_API_TOKEN_FILE:-$HOME/.chrono-5g-api.token}"
if [ -z "${CHRONO_API_TOKEN:-}" ]; then
    if [ ! -s "$TOKEN_FILE" ]; then
        (umask 077; python -c 'import secrets; print(secrets.token_hex(32))' > "$TOKEN_FILE")
    fi
    CHRONO_API_TOKEN="$(cat "$TOKEN_FILE")"
    echo "[Chrono 5G] Token en: $TOKEN_FILE"
fi
export CHRONO_API_TOKEN

# Solo local por defecto. Para exponer en red: CHRONO_API_HOST=0.0.0.0 (usar TLS/VPN).
exec uvicorn api.app:app --host "${CHRONO_API_HOST:-127.0.0.1}" --port 8050
