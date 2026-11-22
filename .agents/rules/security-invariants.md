---
name: security-invariants
description: Invariantes obrigatórias de segurança offline, entropia CSPRNG, isolamento Cold vs Watch-Only e proteção contra vazamento de segredos.
trigger: always_on
---

# Regras Inquebráveis de Segurança (`bip84-offline-vault`)

1. **Zero Rede em `src/`:** Nunca importe `socket`, `requests`, `urllib`, `http`, `httpx`, `aiohttp` ou similares em `src/bip84_vault/`.
2. **CSPRNG Exclusivo:** Nunca importe `random` em `src/`. Use apenas `secrets` (`secrets.token_bytes`, `secrets.SystemRandom`) ou `os.urandom`.
3. **Comandos Externos Seguros:** Em `network_guard.py`, execute binários (`nmcli`, `rfkill`, `pkexec`) exclusivamente via `_run_cmd(args: list[str])` com `shell=False`.
4. **Sem Segredos Reais no Repositório:** Use apenas o mnemônico oficial de teste (`abandon abandon ... about`) e a passphrase `"TREZOR"`. Nunca faça commit de `exports/`, `*.seed`, `*.mnemonic`, `*.zprv`, `*.xprv` ou `*.wif`.
5. **Separação Cold vs. Watch-Only (CA-05):**
   - `watch_only_<fp>.json` e QR Codes contêm apenas `master_fingerprint`, `derivation_path`, `xpub`/`zpub`, `output_descriptor` e endereços `bc1q...`.
   - `cold_backup_<fp>.html` jamais imprime o texto da passphrase (apenas `SIM` ou `NÃO`).
6. **Oráculo Imutável:** Nunca modifique arquivos dentro de `vendor/iancoleman-bip39`. Ele é um submódulo somente-leitura fixado no commit `de71c22`.
