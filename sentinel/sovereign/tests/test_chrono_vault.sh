#!/bin/bash
set -eu
umask 077

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
REPO_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/../../.." && pwd)"

LOCK="$REPO_ROOT/security/vaults/pq_lock.sh"
UNLOCK="$REPO_ROOT/security/vaults/pq_unlock.sh"

PASS=0
FAIL=0

ok() {
    echo "[PASS] $1"
    PASS=$((PASS + 1))
}

fail() {
    echo "[FAIL] $1"
    FAIL=$((FAIL + 1))
}

echo "=== CHRONO VAULT SECURITY TESTS ==="

for cmd in openssl od awk dd mv rm stat cp tr shred mktemp cmp \
           head sed grep chmod cat; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "[FAIL] Dependencia ausente: $cmd"
        exit 1
    fi
done

if ! bash -n "$LOCK" || ! bash -n "$UNLOCK"; then
    echo "[FAIL] Sintaxis de scripts Vault"
    exit 1
fi
ok "Sintaxis de scripts Vault"

TEST_DIR="$(mktemp -d "$HOME/chrono-vault-sentinel.XXXXXX")"
trap 'rm -rf "$TEST_DIR"' EXIT HUP INT TERM

mkdir -p "$TEST_DIR/auth" "$TEST_DIR/vault" "$TEST_DIR/tmp"
chmod 700 "$TEST_DIR" "$TEST_DIR/auth" "$TEST_DIR/vault" "$TEST_DIR/tmp"

export CHRONO_KEY_FILE="$TEST_DIR/auth/master.key"
export VAULT_PATH="$TEST_DIR/vault"
export TMPDIR="$TEST_DIR/tmp"

openssl rand 32 > "$CHRONO_KEY_FILE"
chmod 600 "$CHRONO_KEY_FILE"

SOURCE="$VAULT_PATH/core_data.db"
ENCRYPTED="$VAULT_PATH/core_data.enc"
RECOVERED="$TEST_DIR/recovered"

printf 'Chrono Vault Sentinel isolated test\n' > "$SOURCE"
cp "$SOURCE" "$TEST_DIR/original.reference"

if bash "$LOCK"; then
    if [ ! -e "$SOURCE" ] && [ -s "$ENCRYPTED" ]; then
        ok "Lock y verificación previa al retiro del original"
    else
        fail "Lock: estado de archivos inesperado"
    fi
else
    fail "Lock real"
    exit 1
fi

if bash "$UNLOCK" "$ENCRYPTED" "$RECOVERED" &&
   cmp -s "$TEST_DIR/original.reference" "$RECOVERED"; then
    ok "Unlock y recuperación exacta"
else
    fail "Recuperación exacta"
fi

openssl rand 32 > "$TEST_DIR/auth/wrong.key"
chmod 600 "$TEST_DIR/auth/wrong.key"

if CHRONO_KEY_FILE="$TEST_DIR/auth/wrong.key" \
   bash "$UNLOCK" "$ENCRYPTED" "$TEST_DIR/wrong.out" >/dev/null 2>&1; then
    fail "Rechazo de clave incorrecta"
else
    if [ ! -e "$TEST_DIR/wrong.out" ]; then
        ok "Clave incorrecta rechazada sin crear salida"
    else
        fail "Clave incorrecta dejó una salida"
    fi
fi

cp "$ENCRYPTED" "$TEST_DIR/tampered.enc"
printf '\001' | dd of="$TEST_DIR/tampered.enc" \
    bs=1 seek=20 conv=notrunc 2>/dev/null

if bash "$UNLOCK" "$TEST_DIR/tampered.enc" \
   "$TEST_DIR/tampered.out" >/dev/null 2>&1; then
    fail "Rechazo de archivo manipulado"
else
    if [ ! -e "$TEST_DIR/tampered.out" ]; then
        ok "Archivo manipulado rechazado sin crear salida"
    else
        fail "Archivo manipulado dejó una salida"
    fi
fi

# Lock no debe sobrescribir una salida cifrada existente.
mkdir -p "$TEST_DIR/lock-existing"
printf 'original que debe conservarse\n' > "$TEST_DIR/lock-existing/core_data.db"
printf 'marcador existente\n' > "$TEST_DIR/lock-existing/core_data.enc"
cp "$TEST_DIR/lock-existing/core_data.enc" "$TEST_DIR/lock-marker"

if VAULT_PATH="$TEST_DIR/lock-existing" bash "$LOCK" >/dev/null 2>&1; then
    fail "Lock aceptó sobrescribir salida existente"
else
    if [ -f "$TEST_DIR/lock-existing/core_data.db" ] &&
       cmp -s "$TEST_DIR/lock-existing/core_data.enc" "$TEST_DIR/lock-marker"; then
        ok "Lock conserva original y salida preexistente"
    else
        fail "Lock alteró archivos preexistentes"
    fi
fi

# Unlock no debe sobrescribir un destino existente.
printf 'destino protegido\n' > "$TEST_DIR/protected.out"
cp "$TEST_DIR/protected.out" "$TEST_DIR/protected.reference"

if bash "$UNLOCK" "$ENCRYPTED" "$TEST_DIR/protected.out" >/dev/null 2>&1; then
    fail "Unlock aceptó sobrescribir destino existente"
else
    if cmp -s "$TEST_DIR/protected.out" "$TEST_DIR/protected.reference"; then
        ok "Unlock conserva destino preexistente"
    else
        fail "Unlock alteró destino preexistente"
    fi
fi

echo
echo "=== CHRONO VAULT: $PASS pasaron / $FAIL fallaron ==="

[ "$FAIL" -eq 0 ]
