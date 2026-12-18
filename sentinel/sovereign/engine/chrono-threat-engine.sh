#!/bin/sh
# ChronoOS - Threat Engine v2.1
# Uso: chrono-threat-engine.sh [--strict]
# --strict sale con 3 sin datos, 2 con criticas, 1 con advertencias.
STRICT=0
[ "$1" = "--strict" ] && STRICT=1
LEDGER=""
for c in "${CHRONO_LEDGER:-}" /mnt/data/chrono_ledger.log \
         security/ledger/chrono_ledger.jsonl ./var/logs/chrono_ledger.log; do
    if [ -n "$c" ] && [ -f "$c" ]; then LEDGER="$c"; break; fi
done
echo "[chrono-threat-engine] Analizando amenazas..."
if [ -z "$LEDGER" ]; then
    echo "[threat-engine] ESTADO: SIN DATOS - no hay registro que analizar"
    [ "$STRICT" = 1 ] && exit 3
    exit 0
fi
echo "[threat-engine] Registro: $LEDGER"
contar() {
    n=$(grep -cE "$1" "$LEDGER" 2>/dev/null) || true
    echo "${n:-0}"
}
CRITICAL=$(contar "CRITICAL|PANIC|BLOCKED")
WARNING=$(contar "WARNING|ANOMALY|FAILED")
echo "[threat-engine] Criticas: $CRITICAL | Advertencias: $WARNING"
if [ "$CRITICAL" -gt 0 ]; then
    echo "[threat-engine] ESTADO: CRITICO"
    [ "$STRICT" = 1 ] && exit 2
elif [ "$WARNING" -gt 0 ]; then
    echo "[threat-engine] ESTADO: ADVERTENCIAS"
    [ "$STRICT" = 1 ] && exit 1
else
    echo "[threat-engine] ESTADO: LIMPIO"
fi
exit 0
