<p align="center">
  <img src="images/logos/logo-candidate-07.png" alt="SeedAegis Logo — Cold Storage Shield with Bitcoin Seed" width="180">
</p>

<h1 align="center">🛡️ SeedAegis</h1>

<p align="center">
  <strong>100% Offline Bitcoin BIP84 Cold Wallet Generator, Mathematical Entropy Auditor, Quantum Risk Scanner &amp; Linux Air-Gap Switch</strong>
</p>

<p align="center">
  <a href="https://brunoconter.tech/SeedAegis">Official Website</a> ·
  <a href="README.pt-BR.md">🇧🇷 Português (BR)</a> ·
  <a href="docs/QUANTUM_AUDIT_ELI5.md">🛡️ Quantum Audit (ELI5)</a> ·
  <a href="CHANGELOG.md">Changelog</a> ·
  <a href="docs/AUDIT_CHECKLIST.md">Audit Checklist</a>
</p>

---

> **SeedAegis** (`bip84-offline-vault`, App-ID `io.github.brunocorisco86.seedaegis`) is a **GTK4 + libadwaita** Linux desktop suite built with **zero network imports in its core (`src/bip84_vault/`)**. It empowers Bitcoiners to generate **Native SegWit (`bc1q…` / BIP84)** cold storage with steel-ready `0001–2048` numeric codes, mathematically audit entropy, verify physical backups, and protect existing wallets against **address reuse and future quantum computers**.

---

## 🔐 Why Air-Gapped Generation &amp; Air-Gapped Transactions Matter

Most wallet losses happen because private keys touch an internet-connected device—exposing them to infostealers, clipboard hijackers, compromised browser extensions, or silent telemetry.

1. **Air-Gapped Key Generation (Cold Environment):**
   - When your seed (`12` or `24` words) is generated on a machine with **Wi-Fi, Bluetooth, and Ethernet physically/logically disabled** (enforced by SeedAegis's Linux Air-Gap Switch), no remote attacker can exfiltrate your entropy or mnemonic.
   - SeedAegis keeps secrets in wipeable `bytearray` buffers and enforces a destructive **`BITCOIN` confirmation interlock** before re-enabling network interfaces or entering the Hot Quantum Audit tab.
2. **Air-Gapped Transactions (Watch-Only + PSBT Workflow):**
   - You never need your private key on an online computer to check balances or build transactions.
   - SeedAegis exports a strict **Watch-Only bundle** (`watch_only_<fp>.json` + `zpub` QR code) containing **zero secrets**. You import that `zpub` into Sparrow or Electrum on your online machine to monitor UTXOs and construct an unsigned **PSBT** (*Partially Signed Bitcoin Transaction*), sign it on your offline device, and broadcast the signed transaction from the online machine.
   - **Why this matters for Bitcoin's future:** Sovereign self-custody scales only when everyday users can achieve hardware-grade isolation using standard, auditable open-source Linux tools.

---

## ⚛️ Post-Quantum Risk &amp; How SeedAegis Helps Today (ELI5)

A sufficiently powerful quantum computer running **Shor's algorithm** could derive an elliptic-curve private key (`secp256k1`) **if—and only if—its raw public key is already visible on the blockchain**.

In Bitcoin Native SegWit (**BIP84 / `bc1q…`**), every fresh address is protected by **two locks**:
1. **Elliptic Curve Cryptography (`secp256k1`)**
2. **Cryptographic Hashing (`HASH160 = RIPEMD160(SHA256(pubkey))`)**

- **Before you spend from an address:** Only the `HASH160` is public. Your raw public key stays hidden behind the hash—so even a quantum computer cannot attack it.
- **The moment you spend from an address:** Your transaction reveals the raw public key in `scriptWitness`. If you **reuse** that address (or leave funds on it after a partial spend), those coins remain exposed forever.

### How SeedAegis Solves This
SeedAegis's **4th Tab — Quantum Audit** ([ELI5 Guide](docs/QUANTUM_AUDIT_ELI5.md)) bridges to the blockchain **exclusively via your public `zpub`** (never seeds, passphrases, or `zprv`):
- **Red-Banner Hot Area &amp; RAM Interlock:** Clearly warns that blockchain queries use the internet and **blocks accidental entry** if a generated wallet is still in RAM until you type `BITCOIN` to wipe memory and clipboard.
- **1-by-1 Live Audit (`50` receive + `50` change, configurable `10–500`):** Scans addresses sequentially (stopping after 3 consecutive empty addresses per branch), highlights the active address in bold with auto-scroll, shows BTC + sats + active UTXO count, and evaluates **`zpub` public entropy health** (M5 NAF + M6 Dispersion).
- **Actionable Migration Plan:** Classifies every address into 🔴 **Critical** (exposed pubkey with balance), 🟡 **Exposed Empty** (do not reuse), 🟢 **Protected** (`HASH160` intact), or ⚪ **Virgin**, and pairs every 🔴 Critical address with a fresh ⚪ **Virgin** destination to sweep funds safely back under `HASH160` protection.

---

## 🖥️ System Tour — Every Screen &amp; Its Purpose

### 1. Cold Vault, Air-Gap Switch &amp; 6-Axis Mathematical Audit
![Main Vault](docs/screenshots/01_wallet_online_sim.png)
- **What it does:** Monitors `/sys/class/net`, `nmcli`, and `rfkill` to disable all network interfaces before generating a BIP84 wallet (`12` or `24` words + optional passphrase), while a **persistent glowing Air-Gap LED & status label in the top HeaderBar** keeps the connection state (`AIR-GAPPED` green, `ONLINE` red, or `ONLINE · SIM` amber) visible across **every tab** of the app. Translates every word into steel-punch `0001–2048` commercial codes and runs **6 mathematical audits** (Rényi $H_2$, NIST Runs/Autocorrelation, BIP39 Dispersion, `secp256k1` Edge Margins, NAF Balance, and Group Dispersion across 100 derived addresses) with a Cairo radar chart and ELI5 report.
- **Why it matters:** Guarantees that wallets are born offline with verifiable cryptographic quality, eliminating weak RNGs and human transcription mistakes.

### 2. Multimodal Air-Gapped Entropy Mixer
![Multimodal Entropy](docs/screenshots/02_multimodal_entropy_modal.png)
- **What it does:** Collects local hardware telemetry (`/sys`, `/proc`) and up to 31 user-selected environmental/physical categories across 6 themes, mixing them with `secrets.token_bytes` via SHA-256.
- **Why it matters:** Adds defense-in-depth against potentially compromised or predictable system RNGs without relying on external servers.

### 3. Poka-Yoke 3-Position Backup Sanity Check
![Sanity Check](docs/screenshots/03_sanity_modal.png)
- **What it does:** Locks Cold Sheet and bundle exports until the user proves they accurately transcribed 3 randomly chosen word positions from their physical backup.
- **Why it matters:** Prevents the #1 real-world cause of Bitcoin loss: storing a typo on paper or steel and discovering it only years later during recovery.

### 4. Deterministic Recovery (`0001–2048`) &amp; Offline Artifact Auditor
![Recovery &amp; Audit](docs/screenshots/04_recovery_audit_tab.png)
- **What it does:** Reconstructs a full BIP84 wallet from `0001–2048` steel-plate codes and inspects `.zip` / `.tar.gz.gpg` / `.html` / `.json` artifacts offline to verify SHA-256 integrity and confirm **zero private key leakage** in Watch-Only files.
- **Why it matters:** Ensures your steel backup is actually recoverable and lets you audit exported packages before moving them to an online machine.

### 5. Redundant Encrypted USB Backup (`os.fsync` + SHA-256)
![USB Backup](docs/screenshots/05_usb_backup_feature.png)
- **What it does:** Writes **1 to 10 redundant fallback copies** (AES-256 `.tar.gz.gpg` or `.zip`) into a discreet timestamped folder on removable media without touching existing files, flushing buffers with `os.fsync()` and verifying SHA-256 checksums afterward.
- **Why it matters:** Protects against single-drive flash rot and silent USB write corruption.

### 6. Quantum Exposure &amp; Address Reuse Audit (Hot Area — `zpub` Only)
![Quantum Risk Audit](docs/screenshots/06_Quantum_Risk_Audit.png)
- **What it does:** Operates behind a **red Hot Area banner** and strict RAM wipe interlock. Derives `50 + 50` addresses (adjustable `10–500`), scores `zpub` public entropy, queries Esplora (`mempool.space`, `blockstream.info`, own node, or Tor SOCKS5) 1-by-1 via [`tools/seedaegis-watch-fetch.py`](tools/seedaegis-watch-fetch.py) (or offline snapshots / [`site/quantum/index.html`](site/quantum/index.html)), displays BTC + active UTXOs, distinguishes `MAIN 0/*` vs `CHANGE 1/*`, and generates a **migration plan to virgin addresses** + 5-language ELI5 HTML/GPG report.
- **Why it matters:** Gives Bitcoin holders a practical, privacy-conscious way to eliminate address reuse today and keep UTXOs shielded by `HASH160` ahead of the post-quantum era.

---

## 🏗️ Security Invariants &amp; Core Capabilities

| Feature | Implementation | Module |
|---|---|---|
| **Zero-Network Core** | AST-enforced policy forbidding `socket`, `requests`, `urllib`, `http`, etc. inside `src/bip84_vault/` | `tests/test_acceptance_bip84.py` |
| **Pure-Stdlib Crypto** | BIP39 → PBKDF2-HMAC-SHA512 → BIP32/BIP84 (`m/84'/0'/0'`) + `zpub` SLIP-132 public derivation | `crypto_engine.py` |
| **Cold vs. Watch-Only Split** | Printable A4 Cold Sheet + `0001–2048` Wordlist × Sparrow/Electrum `watch_only.json` + `zpub` QR | `exporter.py` |
| **Quantum Audit Engine** | 4-state risk classification, hygiene score (`0–100`), virgin migration plan &amp; optional GPG AES-256 | `quantum_audit.py` |
| **5 Languages Built-In** | Native UI, HTML sheets, and ELI5 reports in **English**, **Português (BR)**, **Español**, **Русский**, and **简体中文** | `i18n.py` / `locales/` |

---

## 📦 Installation &amp; Running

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

### Option 3: Arch Linux &amp; Derivatives (AUR)
```bash
yay -S seedaegis
# or: paru -S seedaegis
bip84-vault
```

### Option 4: Flatpak (100% Offline Sandbox)
```bash
flatpak install flathub io.github.brunocorisco86.seedaegis
flatpak run io.github.brunocorisco86.seedaegis
```

### Option 5: From Source (Development)
```bash
git clone --recursive https://github.com/brunocorisco86/seedaegis.git
cd seedaegis
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
PYTHONPATH=src /usr/bin/python3 -m bip84_vault
```

---

## 🧪 Verification &amp; Security Checks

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
