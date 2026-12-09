#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
APP_DIR="${ROOT_DIR}/build/BIP84OfflineVault.AppDir"
OUT_DIR="${1:-${ROOT_DIR}/dist}"
OUT_APPIMAGE="${OUT_DIR}/BIP84OfflineVault-x86_64.AppImage"

rm -rf "$APP_DIR"
mkdir -p "${APP_DIR}/usr/lib/bip84_vault/vendor" "$OUT_DIR"

cp -a "${ROOT_DIR}/src" "${APP_DIR}/usr/lib/bip84_vault/src"
mkdir -p "${APP_DIR}/usr/lib/bip84_vault/tools"
cp "${ROOT_DIR}/tools/seedaegis-watch-fetch.py" "${APP_DIR}/usr/lib/bip84_vault/tools/seedaegis-watch-fetch.py"
chmod +x "${APP_DIR}/usr/lib/bip84_vault/tools/seedaegis-watch-fetch.py"

PIP_PY="python3"
if ! "$PIP_PY" -m pip --version >/dev/null 2>&1 && [[ -x /usr/bin/python3 ]]; then
    PIP_PY="/usr/bin/python3"
fi
QRCODE_REQ="$(mktemp)"
grep -A1 "^qrcode==" "${ROOT_DIR}/requirements.lock" > "$QRCODE_REQ"
"$PIP_PY" -m pip install --quiet --no-deps --require-hashes -r "$QRCODE_REQ" \
    --target "${APP_DIR}/usr/lib/bip84_vault/vendor"
rm -f "$QRCODE_REQ"
cp "${ROOT_DIR}/packaging/appimage/AppRun" "${APP_DIR}/AppRun"
chmod +x "${APP_DIR}/AppRun"
cp "${ROOT_DIR}/packaging/appimage/bip84-vault.desktop" "${APP_DIR}/io.github.brunocorisco86.seedaegis.desktop"
cp "${ROOT_DIR}/src/bip84_vault/assets/seedaegis_icon.png" "${APP_DIR}/io.github.brunocorisco86.seedaegis.png"
cp "${ROOT_DIR}/src/bip84_vault/assets/seedaegis_icon.png" "${APP_DIR}/.DirIcon"
mkdir -p "${APP_DIR}/usr/share/applications" "${APP_DIR}/usr/share/icons/hicolor/256x256/apps" "${APP_DIR}/usr/share/icons/hicolor/512x512/apps" "${APP_DIR}/usr/share/icons/hicolor/scalable/apps" "${APP_DIR}/usr/share/metainfo"
cp "${ROOT_DIR}/packaging/appimage/bip84-vault.desktop" \
   "${APP_DIR}/usr/share/applications/io.github.brunocorisco86.seedaegis.desktop"
cp "${ROOT_DIR}/src/bip84_vault/assets/icons/hicolor/256x256/apps/io.github.brunocorisco86.seedaegis.png" \
   "${APP_DIR}/usr/share/icons/hicolor/256x256/apps/io.github.brunocorisco86.seedaegis.png"
cp "${ROOT_DIR}/src/bip84_vault/assets/icons/hicolor/512x512/apps/io.github.brunocorisco86.seedaegis.png" \
   "${APP_DIR}/usr/share/icons/hicolor/512x512/apps/io.github.brunocorisco86.seedaegis.png"
cp "${ROOT_DIR}/src/bip84_vault/assets/icons/hicolor/scalable/apps/"*.svg \
   "${APP_DIR}/usr/share/icons/hicolor/scalable/apps/"
cp "${ROOT_DIR}/packaging/flatpak/io.github.brunocorisco86.seedaegis.metainfo.xml" \
   "${APP_DIR}/usr/share/metainfo/io.github.brunocorisco86.seedaegis.metainfo.xml"

APPIMAGETOOL=""
for candidate in \
    "$(command -v appimagetool 2>/dev/null || true)" \
    "${HOME}/.local/bin/appimagetool" \
    "${HOME}/Downloads/appimagetool-x86_64.AppImage"; do
    if [[ -n "$candidate" && -x "$candidate" ]]; then
        APPIMAGETOOL="$candidate"
        break
    fi
done

if [[ -z "$APPIMAGETOOL" ]]; then
    echo "AppDir montado em: ${APP_DIR}"
    echo "Instale 'appimagetool' em PATH ou ~/.local/bin/appimagetool para gerar ${OUT_APPIMAGE}."
    [[ $# -ge 1 ]] && exit 1
    exit 0
fi

TMP_APPIMAGE="${OUT_APPIMAGE}.tmp"
rm -f "$TMP_APPIMAGE"
ARCH=x86_64 "$APPIMAGETOOL" "$APP_DIR" "$TMP_APPIMAGE"
mv -f "$TMP_APPIMAGE" "$OUT_APPIMAGE"
(cd "$OUT_DIR" && sha256sum "$(basename "$OUT_APPIMAGE")" > "$(basename "$OUT_APPIMAGE").sha256")
cat "${OUT_APPIMAGE}.sha256"
