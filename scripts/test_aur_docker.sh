#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="$(sed -n 's/^version = "\(.*\)"/\1/p' "${ROOT_DIR}/pyproject.toml" | head -n1)"
TMP_CTX="$(mktemp -d)"
trap 'rm -rf "$TMP_CTX"' EXIT

# Prepara tarball local da árvore atual para testar o PKGBUILD sem depender do GitHub
tar -czf "${TMP_CTX}/seedaegis-${VERSION}.tar.gz" \
  --exclude='.git' \
  --exclude='.venv' \
  --exclude='build' \
  --exclude='dist' \
  --exclude='exports' \
  --exclude='__pycache__' \
  --transform="s,^\.,seedaegis-${VERSION}," \
  -C "$ROOT_DIR" .

cp "${ROOT_DIR}/packaging/aur/PKGBUILD" "${TMP_CTX}/PKGBUILD"
cp "${ROOT_DIR}/packaging/aur/seedaegis.install" "${TMP_CTX}/seedaegis.install"

# Ajusta source local e SKIP para teste local no container
sed -i "s|source=.*|source=(\"seedaegis-${VERSION}.tar.gz\")|" "${TMP_CTX}/PKGBUILD"
sed -i "s|sha256sums=.*|sha256sums=('SKIP')|" "${TMP_CTX}/PKGBUILD"

docker run --rm -v "${TMP_CTX}:/work" archlinux:latest bash -euo pipefail -c '
  pacman -Syu --noconfirm --needed base-devel namcap git \
    gtk4 libadwaita python python-cairo python-gobject python-qrcode \
    python-build python-installer python-setuptools python-wheel python-pytest

  useradd -m builder
  echo "builder ALL=(ALL) NOPASSWD: ALL" >> /etc/sudoers
  cp -a /work /home/builder/pkg
  chown -R builder:builder /home/builder/pkg

  su - builder -c "cd ~/pkg && makepkg -s --noconfirm"
  su - builder -c "cd ~/pkg && makepkg --printsrcinfo > .SRCINFO.gen && head -n 15 .SRCINFO.gen"
  namcap /home/builder/pkg/PKGBUILD /home/builder/pkg/*.pkg.tar.zst

  pacman -U --noconfirm /home/builder/pkg/*.pkg.tar.zst
  python3 -c "import bip84_vault, bip84_vault.quantum_audit; print(\"AUR package OK:\", bip84_vault.__version__)"
  test -f /usr/share/doc/seedaegis/90-bip84-vault-network.rules
  test -f /usr/share/applications/io.github.brunocorisco86.seedaegis.desktop
  echo "✅ AUR container validation passed!"
'
