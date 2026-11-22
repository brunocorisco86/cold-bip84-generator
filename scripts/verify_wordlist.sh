#!/usr/bin/env bash
# Verifica o SHA-256 da wordlist BIP39 inglesa embarcada (CA-02 / AUDIT §1).
# Uso: scripts/verify_wordlist.sh [arquivo] [--allow-missing]
set -euo pipefail

EXPECTED="2f5eed53a4727b45882c0185604b86d97f718c90261b053c30b569f510832465"
FILE="src/bip84_vault/assets/bip39_english.txt"
ALLOW_MISSING=0

for arg in "$@"; do
  case "$arg" in
    --allow-missing) ALLOW_MISSING=1 ;;
    *) FILE="$arg" ;;
  esac
done

if [[ ! -f "$FILE" ]]; then
  if [[ $ALLOW_MISSING -eq 1 ]]; then
    echo "⚠️  $FILE ainda não existe (BL-101 pendente) — ignorado."
    exit 0
  fi
  echo "❌ $FILE não encontrado." >&2
  exit 2
fi

ACTUAL="$(sha256sum "$FILE" | awk '{print $1}')"
LINES="$(wc -l < "$FILE" | tr -d ' ')"

if [[ "$ACTUAL" == "$EXPECTED" && "$LINES" == "2048" ]]; then
  echo "✅ Wordlist íntegra: $ACTUAL ($LINES palavras)"
else
  echo "❌ Wordlist divergente!" >&2
  echo "   esperado: $EXPECTED (2048)" >&2
  echo "   obtido:   $ACTUAL ($LINES)" >&2
  exit 1
fi
