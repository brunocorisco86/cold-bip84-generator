---
name: bip39-oracle
description: "Use esta skill para validar derivações BIP39/BIP32/BIP84, wordlists e vetores de teste contra o oráculo offline vendor/iancoleman-bip39."
---

# Skill: Oráculo Criptográfico Ian Coleman (`bip39-oracle`)

O submódulo `vendor/iancoleman-bip39` (fixado no commit `de71c22`, tag `0.5.6`) é a referência matemática para validar o motor `src/bip84_vault/crypto_engine.py`.

## 1. Arquivos-Fonte Relevantes no Submódulo

- `vendor/iancoleman-bip39/src/js/wordlist_english.js`: Lista oficial de 2048 palavras em inglês.
- `vendor/iancoleman-bip39/src/js/index.js` e `segwit-parameters.js`: Lógica de derivação BIP84 (`m/84'/0'/0'`) e prefixos SLIP-132 (`zpub` / `zprv`).
- `vendor/iancoleman-bip39/tests/`: Testes oficiais do projeto Ian Coleman.

## 2. Como Extrair e Cruzar a Wordlist Oficial (BL-101 / CA-02)

Para gerar ou auditar `src/bip84_vault/assets/bip39_english.txt` a partir do submódulo e verificar o hash SHA-256 oficial (`2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda`):

```bash
python3 - <<'EOF'
from pathlib import Path
import hashlib, re

lines = Path("vendor/iancoleman-bip39/src/js/wordlist_english.js").read_text().splitlines()
words = re.findall(r'"([a-z]+)"', "\n".join(lines[2:]))
assert len(words) == 2048, f"Esperado 2048 palavras, obtido {len(words)}"
payload = ("\n".join(words) + "\n").encode()
sha = hashlib.sha256(payload).hexdigest()
print("SHA-256:", sha)
assert sha == "2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda"
EOF
```

## 3. Vetores Canônicos Obrigatórios (CA-01)

Sempre valide qualquer alteração em `crypto_engine.py` contra estes dois vetores:

### Vetor A — Sem Passphrase
- **Mnemonic:** `abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about`
- **Passphrase:** `""` (vazia)
- **Path:** `m/84'/0'/0'`
- **Master Fingerprint:** `73c5da0a`
- **Account `zpub`:** `zpub6rFR7y4Q2AijBEqTUquhVz398htDFrtymD9xYYfG1m4wAcvPhXNfE3EfH1r1ADqtfSdVCToUG868RvUUkgDKf31mGDtKsAYz2oz2AGutZYs`
- **Endereço `m/84'/0'/0'/0/0`:** `bc1qcr8te4kr609gcawutmrza0j4xv80jy8z306fyu`

### Vetor B — Com Passphrase `"TREZOR"`
- **Mnemonic:** `abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about`
- **Passphrase:** `"TREZOR"`
- **Path:** `m/84'/0'/0'`
- **Master Fingerprint:** `c61368bb`
- **Endereço `m/84'/0'/0'/0/0`:** `bc1q34aq5drpuwy3wgl9lhup9892qp6svr8ldzyy7c`

## 4. Compilação Opcional do `bip39-standalone.html`

Caso precise abrir o arquivo HTML standalone para auditoria visual cruzada (AUDIT_CHECKLIST §2):

```bash
python3 vendor/iancoleman-bip39/compile.py
# Gera bip39-standalone.html (não faça commit do arquivo gerado fora de vendor/)
```
