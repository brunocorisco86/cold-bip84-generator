# Auditoria Estática Completa — Sprint 4 (`BL-401` / `AUDIT §1`)

- **Data:** 2026-12-03T22:45:25-03:00
- **Escopo:** Todos os módulos em `src/bip84_vault/*.py`
- **Status:** ✅ APROVADO (0 violações)

## 1. Varredura AST de Segurança (`src/bip84_vault/`)

| Verificação | Regra / Alvo | Resultado |
|---|---|---|
| Imports de rede | `socket`, `requests`, `urllib`, `http`, `httpx`, `aiohttp`, `ftplib`, `smtplib`, `telnetlib`, `xmlrpc`, `websocket` | ✅ 0 ocorrências |
| RNG fraco | `random` (`S311`) | ✅ 0 ocorrências (uso exclusivo de `secrets` / `os.urandom`) |
| Execução dinâmica | `eval()`, `exec()`, `__import__()` | ✅ 0 ocorrências |
| Subprocessos | `subprocess.run()` | ✅ Apenas 2 pontos (`network_guard.py:24`, `exporter.py:187`), ambos com `shell=False` e lista fixa de argumentos |

## 2. Regras Bandit/Ruff & Integridade da Wordlist

- `.venv/bin/ruff check --select S src` → **`All checks passed!`**
- `sha256sum src/bip84_vault/assets/bip39_english.txt`:
  `2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda` ✅
- `.venv/bin/pytest -q` → **`43 passed`** (incluindo `test_policy_no_network_or_weak_rng_imports` em todos os 9 arquivos de `src/bip84_vault/`).

## 3. Dependências Declaradas (`pyproject.toml`)

- Produção: `qrcode>=7.4`, `Pillow>=10.0` (motor criptográfico 100% stdlib; nenhuma faz telemetria ou consulta de rede).
- Desenvolvimento: `pytest>=8.0`, `ruff>=0.5`.
