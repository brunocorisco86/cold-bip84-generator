# ADR-0002 — Limites de sanitização de memória em CPython

- **Status:** Aceito
- **Data:** 2026-12-03
- **Decisores:** Bruno Conter
- **Refs:** BL-203, CA-03

## Contexto

O `bip84-offline-vault` implementa o MVP em Python ≥ 3.10 (conforme [ADR-0001](0001-stack-python-and-oracle.md)). Em CPython, objetos `str` e `bytes` são imutáveis: após criados (por exemplo, ao ler um widget Tkinter ou passar um mnemônico para `derive_bip84()`), suas cópias na heap não podem ser sobrescritas diretamente em Python puro e dependem da coleta de lixo ou do encerramento do processo.

## Decisão

1. **Contêiner único de sessão (`SecretSession`):** Os segredos mantidos durante a sessão ativa vivem em `bytearray` mutáveis (`_mnemonic`, `_passphrase`), que são sobrescritos byte a byte com `0x00` antes de `clear()` em `SecretSession.wipe()`.
2. **Garantia *best-effort*:** Assumimos explicitamente que a limpeza em CPython mitiga a permanência de segredos em referências de longa duração e no *clipboard* (`clear_clipboard()`), mas não oferece garantia criptográfica absoluta contra cópias transitórias de `str` na heap nem contra *swap* de memória do sistema operacional.
3. **Interlock operacional:** `network_guard.go_online(session)` exige `session.wipe()` e limpeza de `CLIPBOARD`/`PRIMARY` antes de executar `rfkill unblock` e `nmcli networking on`.

## Consequências

- ✅ Elimina referências ativas da sessão e limpa a área de transferência antes de qualquer reconexão de rede.
- ✅ Mantém o código 100% em Python puro e auditável sem dependências nativas extras no MVP.
- ⚠️ Cópias transitórias de `str` em CPython continuam sujeitas ao ciclo do GC; a mitigação definitiva (alocação controlada e `zeroize`) fica registrada como *spike* futuro em Rust (`BL-409`).
