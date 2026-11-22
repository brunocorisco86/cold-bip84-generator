# ADR-0001 — Stack Python/Tkinter/embit e oráculo Ian Coleman como submódulo

- **Status:** Aceito
- **Data:** 2026-11-22
- **Decisores:** Bruno Conter

## Contexto
A especificação ([SPEC §2](../SPEC.md)) apresenta dois caminhos: **A) Python + Tkinter + embit/bip-utils** e **B) Rust + egui + bip39/bitcoin/zeroize**. O ambiente de desenvolvimento atual tem Python 3.12 e não tem toolchain Rust. O projeto precisa de uma referência criptográfica independente para validar a derivação.

## Decisão
1. **Caminho A (Python ≥ 3.10)** para o MVP `v0.1.0`:
   - GUI: `tkinter` (stdlib, zero dependência de UI).
   - Cripto: **`embit`** (puro Python, sem extensões C, auditável, usado por SeedSigner/Specter).
   - QR: `qrcode` + `Pillow`.
2. **Oráculo:** `iancoleman/bip39` como **submódulo git** em `vendor/iancoleman-bip39`, fixado no commit `de71c22` (v0.5.6). Ele é usado apenas por testes, auditorias e pela skill `bip39-oracle`; **nunca** é importado pelo app.
3. **Rust** fica como *spike* opcional (BL-409) para avaliar a garantia de `zeroize`.

## Consequências
- ✅ Desenvolvimento rápido, código legível linha a linha, CI simples.
- ✅ Oráculo versionado e reprodutível; atualizações viram commits explícitos (`git submodule update --remote` + revisão).
- ⚠️ Limpeza de memória em CPython é *best-effort* → mitigado com `bytearray` e documentado (ADR-0002 no S2).
- ⚠️ Distribuição exige empacotar o runtime Python (AppImage, BL-403).
