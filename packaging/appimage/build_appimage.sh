#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
APP_DIR="${ROOT_DIR}/build/BIP84OfflineVault.AppDir"
OUT_APPIMAGE="${ROOT_DIR}/dist/BIP84OfflineVault-x86_64.AppImage"

rm -rf "$APP_DIR"
mkdir -p "${APP_DIR}/usr/lib/bip84_vault" "${ROOT_DIR}/dist"

cp -a "${ROOT_DIR}/src" "${APP_DIR}/usr/lib/bip84_vault/src"
cp "${ROOT_DIR}/packaging/appimage/AppRun" "${APP_DIR}/AppRun"
chmod +x "${APP_DIR}/AppRun"
cp "${ROOT_DIR}/packaging/appimage/bip84-vault.desktop" "${APP_DIR}/bip84-vault.desktop"
cp "${ROOT_DIR}/src/bip84_vault/assets/airgap_vault_icon.png" "${APP_DIR}/bip84-vault.png"
cp "${ROOT_DIR}/src/bip84_vault/assets/airgap_vault_icon.svg" "${APP_DIR}/bip84-vault.svg"

if ! command -v appimagetool >/dev/null 2>&1; then
    echo "AppDir montado em: ${APP_DIR}"
    echo "Instale 'appimagetool' para gerar ${OUT_APPIMAGE}."
    exit 0
fi

ARCH=x86_64 appimagetool "$APP_DIR" "$OUT_APPIMAGE"
sha256sum "$OUT_APPIMAGE" > "${OUT_APPIMAGE}.sha256"
cat "${OUT_APPIMAGE}.sha256"
