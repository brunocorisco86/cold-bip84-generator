"""Motor criptográfico BIP39 / BIP32 / BIP84.

Responsável: agente ``crypto-engineer`` · Sprint 1 · Critérios CA-01, CA-02.
Oráculo de validação: ``vendor/iancoleman-bip39`` (skill ``bip39-oracle``).
"""

from __future__ import annotations

from dataclasses import dataclass, field

#: SHA-256 oficial da wordlist inglesa BIP39 (2048 palavras separadas por "\n").
WORDLIST_SHA256 = "2f5eed53a4727b45882c0185604b86d97f718c90261b053c30b569f510832465"

VALID_WORD_COUNTS = (12, 24)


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


def load_wordlist() -> list[str]:
    """Carrega ``assets/bip39_english.txt`` e valida o SHA-256 (BL-101)."""
    raise NotImplementedError("BL-101")


def generate_mnemonic(words: int = 12, extra_entropy: bytes | None = None) -> str:
    """Gera mnemônico via CSPRNG (``secrets``), opcionalmente misturado via SHA-256
    com entropia física do usuário (BL-102)."""
    raise NotImplementedError("BL-102")


def word_indices(mnemonic: str) -> list[WordIndex]:
    """Converte o mnemônico em tabela posição/palavra/índices/binário (BL-105)."""
    raise NotImplementedError("BL-105")


def mnemonic_from_indices(indices_1b: list[int]) -> str:
    """Recupera o mnemônico a partir dos índices ``0001–2048`` validando checksum (BL-106)."""
    raise NotImplementedError("BL-106")


def derive_bip84(mnemonic: str, passphrase: str = "", n_addresses: int = 5) -> WalletInfo:
    """Deriva fingerprint, zpub, descriptor e endereços ``m/84'/0'/0'/0/i`` (BL-103/BL-104)."""
    raise NotImplementedError("BL-103")
