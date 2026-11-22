"""Motor criptográfico BIP39 / BIP32 / BIP84.

Responsável: agente ``crypto-engineer`` · Sprint 1 · Critérios CA-01, CA-02.
Oráculo de validação: ``vendor/iancoleman-bip39`` (skill ``bip39-oracle``).
"""

from __future__ import annotations

import hashlib
import secrets
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

#: SHA-256 oficial da wordlist inglesa BIP39 (2048 palavras separadas por "\n").
WORDLIST_SHA256 = "2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda"
WORDLIST_SIZE = 2048
WORDLIST_PATH = Path(__file__).resolve().parent / "assets" / "bip39_english.txt"

VALID_WORD_COUNTS = (12, 24)


class WordlistIntegrityError(RuntimeError):
    """Falha de integridade SHA-256 ou tamanho inválido na wordlist BIP39."""


@dataclass(frozen=True)
class WordIndex:
    """Representação dual de uma palavra da seed (UI e ficha Cold)."""

    position: int  # 1..12 ou 1..24
    word: str
    index_1b: int  # 1..2048 (padrão comercial de chapas de aço)
    index_0b: int  # 0..2047 (índice real de 11 bits)
    bits: str  # "00000000000".."11111111111"


@dataclass(frozen=True)
class Address:
    index: int
    path: str
    address: str


@dataclass(frozen=True)
class WalletInfo:
    """Dados PÚBLICOS derivados da seed. Nunca contém material privado."""

    master_fingerprint: str
    derivation_path: str
    zpub: str
    xpub: str
    output_descriptor: str
    addresses: list[Address] = field(default_factory=list)


def load_wordlist(path: Path | None = None) -> list[str]:
    """Carrega ``assets/bip39_english.txt`` e valida o SHA-256 (BL-101)."""
    target = path if path is not None else WORDLIST_PATH
    if not target.is_file():
        raise WordlistIntegrityError(f"Wordlist BIP39 não encontrada em: {target}")

    raw_bytes = target.read_bytes()
    digest = hashlib.sha256(raw_bytes).hexdigest()
    if digest != WORDLIST_SHA256:
        raise WordlistIntegrityError(
            f"SHA-256 da wordlist inválido: esperado {WORDLIST_SHA256}, obtido {digest}"
        )

    words = raw_bytes.decode("utf-8").splitlines()
    if len(words) != WORDLIST_SIZE:
        raise WordlistIntegrityError(
            f"Contagem de palavras inválida: esperado {WORDLIST_SIZE}, obtido {len(words)}"
        )
    return words


def entropy_to_mnemonic(entropy: bytes) -> str:
    """Converte 16 bytes (128 bits) ou 32 bytes (256 bits) em mnemônico BIP39."""
    if not isinstance(entropy, (bytes, bytearray)) or len(entropy) not in (16, 32):
        raise ValueError("Entropia BIP39 deve ter exatamente 16 bytes (128b) ou 32 bytes (256b).")

    raw = bytes(entropy)
    words = load_wordlist()
    checksum_len = (len(raw) * 8) // 32  # 4 bits (12w) ou 8 bits (24w)
    digest_first_byte = hashlib.sha256(raw).digest()[0]

    ent_bits = "".join(f"{b:08b}" for b in raw)
    cs_bits = f"{digest_first_byte:08b}"[:checksum_len]
    bitstream = ent_bits + cs_bits

    word_count = len(bitstream) // 11
    selected = [words[int(bitstream[i * 11 : (i + 1) * 11], 2)] for i in range(word_count)]
    return " ".join(selected)


def validate_mnemonic(mnemonic: str) -> bool:
    """Valida se o mnemônico possui 12 ou 24 palavras oficiais e checksum BIP39 íntegro."""
    norm = unicodedata.normalize("NFKD", mnemonic).strip()
    tokens = norm.split()
    if len(tokens) not in VALID_WORD_COUNTS:
        return False

    words = load_wordlist()
    word_to_idx = {w: idx for idx, w in enumerate(words)}
    try:
        indices = [word_to_idx[w] for w in tokens]
    except KeyError:
        return False

    bitstream = "".join(f"{idx:011b}" for idx in indices)
    checksum_len = len(tokens) // 3
    ent_bits = bitstream[:-checksum_len]
    cs_bits = bitstream[-checksum_len:]

    entropy = int(ent_bits, 2).to_bytes(len(ent_bits) // 8, "big")
    expected_cs = f"{hashlib.sha256(entropy).digest()[0]:08b}"[:checksum_len]
    return cs_bits == expected_cs


def generate_mnemonic(words: int = 12, extra_entropy: bytes | None = None) -> str:
    """Gera mnemônico via CSPRNG (``secrets``), opcionalmente misturado via SHA-256
    com entropia física do usuário (BL-102)."""
    if words not in VALID_WORD_COUNTS:
        raise ValueError(f"Número de palavras inválido ({words}); use 12 ou 24.")

    entropy_bytes = 16 if words == 12 else 32
    os_entropy = secrets.token_bytes(entropy_bytes)

    if extra_entropy is not None:
        if not isinstance(extra_entropy, (bytes, bytearray)) or len(extra_entropy) == 0:
            raise ValueError("extra_entropy deve ser um objeto bytes não vazio.")
        mixed = hashlib.sha256(os_entropy + bytes(extra_entropy)).digest()
        final_entropy = mixed[:entropy_bytes]
    else:
        final_entropy = os_entropy

    return entropy_to_mnemonic(final_entropy)


def word_indices(mnemonic: str) -> list[WordIndex]:
    """Converte o mnemônico em tabela posição/palavra/índices/binário (BL-105)."""
    raise NotImplementedError("BL-105")


def mnemonic_from_indices(indices_1b: list[int]) -> str:
    """Recupera o mnemônico a partir dos índices ``0001–2048`` validando checksum (BL-106)."""
    raise NotImplementedError("BL-106")


def derive_bip84(mnemonic: str, passphrase: str = "", n_addresses: int = 5) -> WalletInfo:
    """Deriva fingerprint, zpub, descriptor e endereços ``m/84'/0'/0'/0/i`` (BL-103/BL-104)."""
    raise NotImplementedError("BL-103")
