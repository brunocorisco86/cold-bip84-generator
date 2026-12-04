# 🔐 bip84-offline-vault

> Gerador **100% offline** de carteiras Bitcoin **BIP84 (Native SegWit — `bc1q…`)** para Linux, com tradução da seed em **índices numéricos `0001–2048`** para gravação em aço, *Air-Gap Switch* nativo e separação estrita entre artefatos **Cold** e **Watch-Only**.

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

## 📄 Licença

[MIT](LICENSE)

---

## ☕ Apoie este Projeto (Donate)

Este software é 100% gratuito, livre de rastreadores e de código aberto. Se ele ajudou você a proteger seus bitcoins com segurança e privacidade, considere apoiar a manutenção do projeto:

* ⚡ **Lightning Network:** `seuuser@getalby.com`
* ₿ **Bitcoin (Silent Payment - BIP352):** `sp1q...`
* ₿ **Bitcoin (On-Chain BIP84):** `bc1q...` *(ou link do seu BTCPay Server)*
* 💜 **Nostr (`npub`):** `npub1...`
