# Auditoria Criptográfica Cruzada (Oráculo Ian Coleman) — Sprint 4 (`BL-405` / `AUDIT §2`)

- **Data:** 2026-12-03T22:46:19-03:00
- **Oráculo:** `vendor/iancoleman-bip39` (commit `de71c22`, v0.5.6, somente-leitura)
- **Status:** ✅ APROVADO (`17 passed` em `.venv/bin/pytest -k "iancoleman or ca01 or ca02" -v`)

## Cobertura Validada

1. **Sem Passphrase (`CA-01`, vetores `v01`, `v03`, `v05`, `v06`, `v07`):**
   - `Master Fingerprint` (`73c5da0a` para vetor zero 12 palavras), `zpub`, `output_descriptor` e endereços `m/84'/0'/0'/0/0..4` (`bc1q...`) 100% idênticos ao `bip39-standalone.html`.
2. **Com BIP39 Passphrase (`TREZOR` e Unicode `NFKD`, vetores `v02`, `v04`, `v08`, `v09`, `v10`):**
   - `Master Fingerprint` (`b4e3f5ed`), `zpub` e endereços `bc1q...` 100% idênticos após normalização `NFKD`.
3. **Mapeamento Numérico `0001–2048` (`CA-02`):**
   - Wordlist SHA-256 `2f5eed53...`, `0001 = abandon (00000000000)`, `2048 = zoo (11111111111)` e recuperação inversa validados sem erro *off-by-one*.
