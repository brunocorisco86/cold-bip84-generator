# 🤖 AGENTS.md — Diretrizes Globais para Agentes de IA e Colaboradores

Este repositório (**SeedShield** / pacote Python `bip84-offline-vault`) é um gerador 100% offline de carteiras Bitcoin BIP84 (`bc1q...`) com tradução para índices numéricos (`0001–2048`) e controle ativo de isolamento de rede (*Air-Gap Switch*) para Linux.

Qualquer agente de IA ou desenvolvedor humano que atue neste projeto **DEVE** seguir rigorosamente as regras abaixo.

---

## 🛡️ 1. Invariantes de Segurança (Inquebráveis)

1. **Zero Rede no Código de Produção (`src/`):**
   - É **estritamente proibido** importar ou usar bibliotecas de rede em `src/bip84_vault/` (`socket`, `requests`, `urllib`, `http`, `httpx`, `aiohttp`, `ftplib`, `smtplib`, `websocket`, etc.).
   - O teste `test_policy_no_network_or_weak_rng_imports` valida isso via AST em todo commit.
2. **Entropia Criptográfica Exclusiva (CSPRNG):**
   - Toda geração aleatória em `src/` deve usar `secrets` ou `os.urandom`.
   - O módulo `random` é **proibido** em `src/` (bloqueado por AST e pela regra Ruff `S311`).
3. **Subprocessos Seguros:**
   - Chamadas a `nmcli`, `rfkill` e `pkexec` devem passar apenas por `network_guard._run_cmd(args)` como lista de argumentos fixos (`shell=False`).
4. **Proibição Absoluta de Seeds/Chaves Reais:**
   - Testes, exemplos, docstrings e fixtures devem usar **exclusivamente** vetores públicos do BIP39/BIP84 (ex.: `abandon abandon ... about`, passphrase `TREZOR`).
   - Jamais gere, salve ou faça commit de seeds reais, `xprv`, `zprv`, `wif` ou arquivos dentro de `exports/`.
5. **Isolamento Cold vs. Watch-Only (CA-05):**
   - O pacote Watch-Only (`watch_only_<fp>.json` e QR Code) nunca pode conter palavras da seed, índices `0001–2048`, `passphrase` ou chaves privadas.
   - A ficha Cold (`cold_backup_<fp>.html`) exibe apenas `Passphrase Ativada: SIM / NÃO`, nunca o valor da passphrase.

---

## 🧭 2. Mapa de Agentes Especializados (`.agents/agents/`)

| Agente | Sprint Principal | Escopo de Escrita | Critérios / Responsabilidade |
|---|---|---|---|
| `crypto-engineer` | S1 | `src/bip84_vault/crypto_engine.py`, `assets/bip39_english.txt` | CA-01, CA-02 — Derivação BIP39/32/84, índices `0001–2048`, cruzamento com oráculo Ian Coleman |
| `airgap-engineer` | S2 | `src/bip84_vault/network_guard.py`, `memory_sanitizer.py`, `docs/adr/` | CA-03 — Monitoramento `/sys/class/net`, `nmcli`/`rfkill`, sanitização de RAM/clipboard e interlock |
| `ui-engineer` | S3 | `src/bip84_vault/ui_main.py`, `main.py`, `backup_check.py` | CA-04, `UI_GUIDELINES.md` — Tkinter Dark Mode, 4 zonas, modal de validação de 3 posições |
| `export-engineer` | S3 | `src/bip84_vault/exporter.py`, `templates/` | CA-05, CA-06 — Ficha Cold HTML, Wordlist A4 8 colunas, JSON Watch-Only e QR Code |
| `qa-acceptance` | S1–S4 | `tests/` | CA-01..CA-06 — Suíte `pytest`, vetores do oráculo, testes anti-vazamento |
| `security-auditor` | S1–S4 (Gate) | **Somente leitura** (ou relatórios em `docs/audit/`) | `AUDIT_CHECKLIST.md` — Revisão estática, entropia, supply chain e conformidade |
| `release-engineer` | S4 | `packaging/`, `pyproject.toml`, `CHANGELOG.md`, `.github/` | Lock de hashes, AppImage, Flatpak sem rede, preparação `v0.1.0` |

---

## 🛠️ 3. Skills e Workflows do Repositório

- **Skill [`bip39-oracle`](.agents/skills/bip39-oracle/SKILL.md):** Como consultar e extrair vetores do submódulo `vendor/iancoleman-bip39` (`de71c22`) para validar `crypto_engine.py`.
- **Skill [`i18n-locales`](.agents/skills/i18n-locales/SKILL.md):** Procedimento completo para adicionar novos idiomas (locales), auditar paridade de chaves/placeholders, validar artefatos HTML e testar a UI GTK4.
- **Skill [`sprint-workflow`](.agents/skills/sprint-workflow/SKILL.md):** Ciclo padrão para assumir um item `BL-xxx` do [BACKLOG.md](BACKLOG.md), implementar, remover `@todo` (`xfail`), validar e commitar.
- **Workflow [`sprint-review`](.agents/workflows/sprint-review.md):** Ritual de fechamento de sprint (checklist de CAs, auditoria e atualização do `CHANGELOG.md`).

---

## ✅ 4. Comandos Obrigatórios Antes de Qualquer Commit

```bash
.venv/bin/ruff format --check src tests
.venv/bin/ruff check src tests
bash scripts/verify_wordlist.sh --allow-missing
.venv/bin/pytest -q
git status --short
```
