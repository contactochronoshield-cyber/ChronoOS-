#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$DIR/.." && pwd)"
cd "$ROOT"

echo "=== CHRONOOS 1.3 RELEASE VERIFICATION ==="

python -c 'import cryptography' \
  || { echo "Falta python-cryptography"; exit 1; }

python -m py_compile \
  "$DIR/chrono" \
  "$DIR/tests_cli.py" \
  "$DIR/tests_phase4.py"

echo "[1/3] Sintaxis Python: OK"
python "$DIR/tests_cli.py"
echo "[2/3] Pruebas CLI: OK"
python "$DIR/tests_phase4.py"
echo "[3/3] Pruebas de fase 4: OK"

grep -q 'TLS 1.2+' "$DIR/README.md"
grep -q 'server_pin' "$DIR/README.md"
grep -q 'independent security review' "$DIR/SECURITY-AND-READINESS.md"

echo "CHRONOOS 1.3: VALIDACIÓN AUTOMÁTICA COMPLETADA"
