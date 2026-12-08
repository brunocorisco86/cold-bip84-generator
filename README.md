<p align="center">
  <img src="images/logos/logo-candidate-07.png" alt="SeedAegis Logo — Offline Bitcoin Cold Storage Shield" width="180">
</p>

<h1 align="center">🛡️ SeedAegis</h1>

<p align="center">
  <strong>100% Offline Bitcoin BIP84 Cold Wallet Generator, Mathematical Auditor &amp; Air-Gap Switch for Linux</strong>
</p>

<p align="center">
  <a href="https://brunoconter.tech/SeedAegis">Website</a> ·
  <a href="README.pt-BR.md">🇧🇷 Português (Brasil)</a> ·
  <a href="CHANGELOG.md">Changelog</a> ·
  <a href="docs/AUDIT_CHECKLIST.md">Audit Checklist</a>
</p>

---

> **SeedAegis** (`bip84-offline-vault`, App-ID `io.github.brunocorisco86.seedaegis`) is a **100% offline** Linux desktop application built with **GTK4 + libadwaita** for generating **Bitcoin BIP84 (Native SegWit — `bc1q…`)** cold wallets, translating BIP39 mnemonics into **4-digit numeric indices (`0001–2048`)** for steel plate stamping, auditing cryptographic entropy & `secp256k1` health, and writing redundant encrypted backups to removable USB drives.

### 🛡️ Brand & Visual Identity
- **Split Dark Shield (`#212b33` / `#182127`):** offline self-custody armor and strict separation between **Cold** (secrets) and **Watch-Only** (public) artifacts.
- **Bitcoin Orange Sprout (`#ef8f15`):** the **BIP39 Seed Phrase**, the cryptographic root of the deterministic BIP84 tree (`m/84'/0'/0'`).
- **Green Root & Diamond (`#5d8b59`):** offline entropy (*CSPRNG + Multimodal*) and the active **Air-Gap** indicator.

> [!IMPORTANT]
> **Security First:** Zero network imports in `src/bip84_vault/` (enforced by AST tests), exclusive `secrets`/`os.urandom` CSPRNG (zero `random`), cross-validated against the offline [`iancoleman/bip39`](https://github.com/iancoleman/bip39) oracle (`de71c22`), and Flatpak sandboxed **without `--share=network`**. For real funds, always run with the **Air-Gap Switch** active or on a dedicated air-gapped Linux machine.

---

## ✨ Key Features (`v0.3.0`)

| Pillar | Description | Reference |
|---|---|---|
| **Pure-Stdlib Cryptography** | BIP39 (12/24 words) → PBKDF2-HMAC-SHA512 → BIP32 → BIP84 `m/84'/0'/0'`, optional passphrase | [CA-01](docs/ACCEPTANCE_Criteria.md) / `crypto_engine.py` |
| **Steel-Ready Numeric Indices** | Word + `0001–2048` code + 11-bit binary + printable A4 8-column wordlist (`SHA-256` verified) | `exporter.py` |
| **Linux Air-Gap Switch** | Monitors `/sys/class/net`, disables networking via `nmcli`/`rfkill`, RAM/clipboard wipe interlock | `network_guard.py` / `memory_sanitizer.py` |
| **Poka-Yoke Backup Sanity Check** | Export is locked until the user confirms 3 random seed positions (plus passphrase if enabled) | `backup_check.py` |
| **Cold vs. Watch-Only Split** | Offline Cold Sheet HTML × Sparrow/Electrum `watch_only.json` + `zpub` QR (zero secrets) | `exporter.py` |
| **6-Axis Mathematical Audit** | Rényi $H_2$, Runs/Autocorr., BIP39 Dispersion, `secp256k1` Edges, NAF & KS Dispersion (100 addresses) + Cairo Radar & ELI5 Report | `wallet_metrics.py` |
| **Multimodal Air-Gapped Entropy** | Local `/sys` & `/proc` hardware telemetry + 31 selectable categories across 6 themes mixed via SHA-256 | `multimodal_catalog.py` |
| **Redundant USB Backup** | Non-destructive writing to removable media (`1–10` fallback copies in a discreet timestamp folder) with `os.fsync()` + SHA-256 verification | `usb_writer.py` |
| **5 Languages Built-In** | Native UI, HTML sheets, and ELI5 reports in **English**, **Português (BR)**, **Español**, **Русский**, and **简体中文** | `i18n.py` / `locales/` |

---

## 🖼️ Screenshots

| Vault &amp; 6-Metric Audit Radar | Multimodal Air-Gapped Entropy |
|---|---|
| ![Main Vault](docs/screenshots/01_wallet_online_sim.png) | ![Multimodal Entropy](docs/screenshots/02_multimodal_entropy_modal.png) |

| Sanity Check Modal | Recovery &amp; Audit | Redundant USB Backup |
|---|---|---|
| ![Sanity Check](docs/screenshots/03_sanity_modal.png) | ![Recovery &amp; Audit](docs/screenshots/04_recovery_audit_tab.png) | ![USB Backup](docs/screenshots/05_usb_backup_feature.png) |

---

## 📦 Installation & Running

### Option 1: AppImage (Linux x86_64)
Download `BIP84OfflineVault-x86_64.AppImage` and `.sha256` from [GitHub Releases](https://github.com/brunocorisco86/seedaegis/releases), verify integrity, and run:
```bash
sha256sum -c BIP84OfflineVault-x86_64.AppImage.sha256
chmod +x BIP84OfflineVault-x86_64.AppImage
./BIP84OfflineVault-x86_64.AppImage
```

### Option 2: Fedora Linux (COPR)
[![Copr build status](https://copr.fedorainfracloud.org/coprs/brunocorisco86/SeedAegis/package/seedaegis/status_image/last_build.png)](https://copr.fedorainfracloud.org/coprs/brunocorisco86/SeedAegis/)

```bash
sudo dnf copr enable brunocorisco86/SeedAegis
sudo dnf install seedaegis
bip84-vault
```

### Option 3: Flatpak (100% Offline Sandbox)
```bash
flatpak install flathub io.github.brunocorisco86.seedaegis
flatpak run io.github.brunocorisco86.seedaegis
```

### Option 3: From Source (Development)
```bash
git clone --recursive https://github.com/brunocorisco86/seedaegis.git
cd seedaegis
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
PYTHONPATH=src /usr/bin/python3 -m bip84_vault
```

---

## 🧪 Verification & Security Checks

```bash
.venv/bin/ruff format --check src tests
.venv/bin/ruff check src tests
bash scripts/verify_wordlist.sh --allow-missing
.venv/bin/pytest -q
```

Validation oracle: [**iancoleman/bip39**](https://github.com/iancoleman/bip39) pinned as a read-only submodule at `vendor/iancoleman-bip39` (`de71c22`).

---

## 📄 License

MIT License — see [LICENSE](LICENSE) if present or `pyproject.toml`.
