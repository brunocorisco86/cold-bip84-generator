<p align="center">
  <img src="images/logos/logo-candidate-07.png" alt="Logo SeedAegis — Escudo Cold Storage com Semente Bitcoin" width="180">
</p>

<h1 align="center">🛡️ SeedAegis</h1>

<p align="center">
  <strong>Gerador 100% Offline de Carteiras Bitcoin BIP84, Auditoria Matemática &amp; Air-Gap Switch para Linux</strong>
</p>

<p align="center">
  <a href="https://brunoconter.tech/SeedAegis">Site Oficial</a> ·
  <a href="README.md">🇺🇸 English</a> ·
  <a href="CHANGELOG.md">Changelog</a> ·
  <a href="docs/AUDIT_CHECKLIST.md">Roteiro de Auditoria</a>
</p>

---

> **SeedAegis** (`bip84-offline-vault`, App-ID `io.github.brunocorisco86.seedaegis`) é uma aplicação desktop Linux **100% offline** construída em **GTK4 + libadwaita** para gerar carteiras **Bitcoin BIP84 (Native SegWit — `bc1q…`)**, traduzir seeds BIP39 para **índices numéricos `0001–2048`** para gravação em placas de aço, auditar entropia e parâmetros `secp256k1` e gravar backups redundantes criptografados em pendrives.

---

## ✨ Principais Recursos (`v0.4.1`)

- **Criptografia Pure-Stdlib:** BIP39 (12/24 palavras) → PBKDF2-HMAC-SHA512 → BIP32 → BIP84 `m/84'/0'/0'` + passphrase opcional, validado contra o oráculo [`iancoleman/bip39`](https://github.com/iancoleman/bip39).
- **Índices Numéricos `0001–2048` & Binário 11-bits:** Wordlist A4 em 8 colunas (`SHA-256` verificado) e Manual de Punção em Metal.
- **Air-Gap Switch Linux & Indicador Global Persistente:** Monitora `/sys/class/net`, desliga rede via `nmcli`/`rfkill`, exibe um **indicador luminoso (LED verde/vermelho/âmbar + texto aceso)** fixo no `HeaderBar` visível em **todas as abas**, e impõe interlock de limpeza de RAM/clipboard antes de religar.
- **Auditoria Matemática em 6 Eixos:** Rényi $H_2$, Runs/Autocorrelação, Dispersão BIP39, Bordas `secp256k1`, NAF e Dispersão KS (100 endereços) com gráfico radar Cairo e relatório ELI5.
- **Entropia Multimodal Air-Gapped:** Telemetria local (`/sys`, `/proc`) + 31 categorias em 6 temas misturados via SHA-256.
- **Gravação Redundante em USB:** Gravação não-destrutiva de **1 a 10 cópias de fallback** (`.tar.gz.gpg` AES-256 ou `.zip`) em subpasta com timestamp discreto, com `os.fsync()` e verificação SHA-256 pós-gravação.
- **Auditoria Quântica & Reuso de Endereços (ELI5):** Aba de Área Quente com tarja vermelha e trava de RAM (`BITCOIN`) que usa apenas sua `zpub` pública para detectar endereços com chave pública exposta (🔴) e sugerir a migração para endereços virgens (⚪) protegidos por `HASH160` — veja o [Guia ELI5 completo](docs/QUANTUM_AUDIT_ELI5.md) e o [screenshot](docs/screenshots/06_Quantum_Risk_Audit.png).
- **5 Idiomas Nativos:** Inglês, Português (BR), Espanhol, Russo e Chinês Simplificado.

---

## 📦 Instalação

### AppImage (Linux x86_64)
Baixe `BIP84OfflineVault-x86_64.AppImage` e `.sha256` em [GitHub Releases](https://github.com/brunocorisco86/seedaegis/releases):
```bash
sha256sum -c BIP84OfflineVault-x86_64.AppImage.sha256
chmod +x BIP84OfflineVault-x86_64.AppImage
./BIP84OfflineVault-x86_64.AppImage
```

### Fedora Linux (COPR)
[![Copr build status](https://copr.fedorainfracloud.org/coprs/brunocorisco86/SeedAegis/package/seedaegis/status_image/last_build.png)](https://copr.fedorainfracloud.org/coprs/brunocorisco86/SeedAegis/)

```bash
sudo dnf copr enable brunocorisco86/SeedAegis
sudo dnf install seedaegis
bip84-vault
```

### Arch Linux e Derivados (AUR)
```bash
yay -S seedaegis
# ou: paru -S seedaegis
bip84-vault
```

### Flatpak (Sandbox 100% Offline)
```bash
flatpak install flathub io.github.brunocorisco86.seedaegis
flatpak run io.github.brunocorisco86.seedaegis
```

---

## 🧪 Verificações de Segurança & Testes

```bash
.venv/bin/ruff format --check src tests
.venv/bin/ruff check src tests
bash scripts/verify_wordlist.sh --allow-missing
.venv/bin/pytest -q
```
