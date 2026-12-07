<p align="center">
  <img src="images/logos/logo-candidate-07.png" alt="Logo SeedShield — Escudo Cold Storage com Semente Bitcoin" width="180">
</p>

<h1 align="center">🛡️ SeedShield</h1>

> **SeedShield** (`bip84-offline-vault`) é um gerador **100% offline** de carteiras Bitcoin **BIP84 (Native SegWit — `bc1q…`)** para Linux, com tradução da seed em **índices numéricos `0001–2048`** para gravação em aço, *Air-Gap Switch* nativo e separação estrita entre artefatos **Cold** e **Watch-Only**.

### 🛡️ Significado da Identidade Visual
- **Escudo bipartido escuro (`#212b33` / `#182127`):** representa a blindagem de autocustódia offline e a separação estrita entre artefatos **Cold** (segredos) e **Watch-Only** (públicos).
- **Broto / Semente em Laranja Bitcoin (`#ef8f15`):** simboliza a **Seed Phrase BIP39**, a semente criptográfica da qual deriva toda a árvore determinística BIP84 (`m/84'/0'/0'`).
- **Raiz e losango verdes (`#5d8b59`):** a raiz simboliza a entropia ancorada offline (*CSPRNG + Multimodal*) e o losango no topo remete ao indicador **Air-Gap ativo (verde = seguro)** e à saúde matemática auditada.

> [!IMPORTANT]
> **Release `v0.1.0`:** Auditoria estática, cruzamento com o oráculo Ian Coleman (`de71c22`), teste físico de *Air-Gap* (`BL-207`) e validação Watch-Only/recuperação no Electrum (`BL-406`) concluídos conforme o [Roteiro de Auditoria](docs/AUDIT_CHECKLIST.md). Para fundos reais, execute sempre com o *Air-Gap Switch* ativo (ou máquina Linux dedicada offline).

---

## ✨ Funcionalidades planejadas

| Pilar | Descrição | Critério |
|---|---|---|
| Motor criptográfico | BIP39 (12/24 palavras) → BIP32 → BIP84 `m/84'/0'/0'`, com passphrase opcional | [CA-01](docs/ACCEPTANCE_CRITERIA.md) |
| Índices numéricos | Palavra + código `0001–2048` + binário de 11 bits + wordlist A4 | CA-02 / CA-06 |
| Air-Gap Switch | Monitora a rede, desliga via `nmcli`/`rfkill`, interlock antes de religar | CA-03 |
| Teste de sanidade | Exportação travada até confirmar 3 posições aleatórias | CA-04 |
| Cold vs. Watch-Only | Ficha HTML offline × `watch_only.json` + QR da `zpub` (sem segredos) | CA-05 |
| Auditoria Matemática (6 Métricas) | Rényi $H_2$, Runs/Autocorr., Dispersão BIP39, Bordas `secp256k1`, NAF e Dispersão KS (100 endereços) + Gráfico Radar & Banner de Saúde | Sprint 8–9 |
| Entropia Multimodal Air-Gapped | Telemetria local (`/sys`, `/proc`: MAC, firmware, CPU, RAM, temp. CPU) + 31 categorias em 6 temas com presets | Sprint 11 |
| Pacote de Backup Completo | Ficha Cold, Watch-Only JSON/QR, Wordlist A4, Relatório ELI5, Mapa Dispersão BIP39 (`64×32`), Manual de Punção em Metal, Playbook de Recuperação, `descriptor_<fp>.txt`, `seed_qr_<fp>.png`, `bip84_spec_summary.txt`, `bitcoin.pdf` e `CHECKSUMS.sha256` | Sprint 9–12 |

Oráculo de validação: [**iancoleman/bip39**](https://github.com/iancoleman/bip39), versionado como submódulo em [`vendor/iancoleman-bip39`](vendor/iancoleman-bip39).

---

## 🗂️ Estrutura

```text
.agents/     Agentes, regras e skills de IA para cada fase do desenvolvimento
docs/        Ideação, especificação, critérios de aceite, auditoria, UI, ADRs
src/         Pacote Python bip84_vault
templates/   Templates HTML de impressão (ficha cold + wordlist A4)
tests/       Suíte pytest de aceitação (CA-01 a CA-06)
packaging/   AppImage e Flatpak (sem permissão de rede)
scripts/     Utilitários (verificação da wordlist etc.)
vendor/      iancoleman/bip39 (oráculo de referência, fixado em commit)
```

Detalhes: [docs/FILE_TREE.md](docs/FILE_TREE.md) · Planejamento: [ROADMAP.md](ROADMAP.md) · [BACKLOG.md](BACKLOG.md)

---

## 🚀 Desenvolvimento

```bash
git clone --recurse-submodules <repo>      # ou: git submodule update --init
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q                                  # critérios de aceite (xfail até serem implementados)
./scripts/verify_wordlist.sh               # SHA-256 da wordlist oficial BIP39
```

Regras para colaboradores (humanos e agentes de IA): [AGENTS.md](AGENTS.md).

### Permissões Linux (Air-Gap Switch / Polkit)

O `network_guard` tenta executar `nmcli networking off/on` e `rfkill block/unblock all` diretamente e faz *fallback* automático para `pkexec` caso falte permissão. Para evitar prompts repetidos de senha em sessões locais de desktop:

```bash
sudo install -m 0644 packaging/polkit/90-bip84-vault-network.rules /etc/polkit-1/rules.d/
```

Para remover a regra: `sudo rm -f /etc/polkit-1/rules.d/90-bip84-vault-network.rules`.

---

## 📚 Documentação

- [Ideação](docs/IDEA.md) · [Especificação técnica](docs/SPEC.md) · [Critérios de aceite](docs/ACCEPTANCE_CRITERIA.md)
- [Roteiro de auditoria](docs/AUDIT_CHECKLIST.md) · [Diretrizes de UI](docs/UI_GUIDELINES.md)
- [Decisões de arquitetura (ADR)](docs/adr/) · [Financiamento e doações](docs/FUNDING_AND_DONATIONS.md)

## 🙏 Créditos

Dedicado a **Ian Coleman** — veja [docs/CREDITS.md](docs/CREDITS.md).

## 📄 Licença e Isenção de Responsabilidade (License & Disclaimer)

- **Licença:** [MIT License](LICENSE)
- **Aviso Legal / Isenção de Responsabilidade:** Leia o [DISCLAIMER.md](DISCLAIMER.md) antes de utilizar o **SeedShield** com fundos reais. Este software é fornecido *"AS IS"*, sem garantias; a autocustódia de Bitcoin é irreversível e de responsabilidade exclusiva do usuário.

---

## ☕ Apoie este Projeto (Donate)

Este software é 100% gratuito, livre de rastreadores e de código aberto. Se ele ajudou você a proteger seus bitcoins com segurança e privacidade, considere apoiar a manutenção do projeto (também acessível pelo botão **💛 Doar** na interface):

* ₿ **Bitcoin (On-Chain BIP84):** `bc1qryfqec5axtpu0wtce75wfkkdj62kecrpl6a2a0`
* ⚡ **Lightning Network (Wallet of Satoshi):** `joyousend53@walletofsatoshi.com`
* 🌊 **Liquid Network (L-BTC):** `lq1qq07l4j0cp22zkfak0c3mhws0k52w8mm4csqk6j00rjutpveav20h9x0vlhmzvsynrr6ya3dg9fcg3y8kwkhnggguplp2wg4sw`
