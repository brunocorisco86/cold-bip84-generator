#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_LOCK="${ROOT_DIR}/requirements.lock"
TMP_WHEELS="$(mktemp -d)"
trap 'rm -rf "$TMP_WHEELS"' EXIT

"${ROOT_DIR}/.venv/bin/pip" download -q --dest "$TMP_WHEELS" "qrcode>=7.4" "Pillow>=10.0"

{
  echo "# Gerado por scripts/generate_lock.sh — instalar com:"
  echo "#   pip install --require-hashes -r requirements.lock"
  for whl in "$TMP_WHEELS"/*.whl "$TMP_WHEELS"/*.tar.gz; do
    [ -e "$whl" ] || continue
    base="$(basename "$whl")"
    pkg="${base%%-*}"
    rest="${base#*-}"
    ver="${rest%%-*}"
    hash="$("${ROOT_DIR}/.venv/bin/pip" hash "$whl" | awk '/--hash=/{print $1}')"
    echo "${pkg}==${ver} \\"
    echo "    ${hash}"
  done
} > "$OUT_LOCK"

echo "Gerado: $OUT_LOCK"
cat "$OUT_LOCK"
