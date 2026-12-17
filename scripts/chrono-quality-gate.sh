#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

echo "[1/3] Revisando formato del repositorio..."
git diff --check

echo "[2/3] Validando scripts Bash..."
count=0
while IFS= read -r -d '' file; do
  bash -n "$file"
  count=$((count + 1))
done < <(git ls-files -z '*.sh')

echo "Scripts Bash validados: $count"

echo "[3/3] Validando archivos JSON..."
python - <<'PY'
import json
import subprocess
import sys

files = subprocess.check_output(
    ["git", "ls-files", "-z", "*.json"]
).decode().split("\0")

count = 0
for filename in filter(None, files):
    try:
        with open(filename, encoding="utf-8") as f:
            json.load(f)
    except Exception as exc:
        print(f"JSON INVALIDO: {filename}: {exc}", file=sys.stderr)
        sys.exit(1)
    count += 1

print(f"Archivos JSON validados: {count}")
PY

echo "QUALITY GATE: PASS"
