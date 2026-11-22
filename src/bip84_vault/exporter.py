"""Exportação de artefatos Cold (HTML) e Watch-Only (JSON/QR).

Responsável: agente ``export-engineer`` · Sprint 3 · Critérios CA-05, CA-06.
Saída padrão: ``exports/`` (ignorado pelo git).
"""

from __future__ import annotations

from pathlib import Path

from .crypto_engine import WalletInfo, WordIndex

DEFAULT_EXPORT_DIR = Path("exports")

#: Chaves/termos que JAMAIS podem aparecer no pacote Watch-Only (CA-05).
FORBIDDEN_PUBLIC_KEYS = frozenset(
    {"mnemonic", "seed", "words", "indices", "passphrase", "xprv", "zprv", "tprv", "wif"}
)


def build_watch_only_payload(wallet: WalletInfo, label: str = "Cold_Vault_BIP84") -> dict:
    """Monta o dicionário público conforme SPEC §5 Grupo B (BL-306)."""
    raise NotImplementedError("BL-306")


def export_watch_only_json(wallet: WalletInfo, outdir: Path = DEFAULT_EXPORT_DIR) -> Path:
    raise NotImplementedError("BL-306")


def export_cold_backup(
    wallet: WalletInfo,
    words: list[WordIndex],
    passphrase_enabled: bool,
    outdir: Path = DEFAULT_EXPORT_DIR,
) -> Path:
    """Ficha ``cold_backup_<fingerprint>.html``; imprime só SIM/NÃO da passphrase (BL-304)."""
    raise NotImplementedError("BL-304")


def render_wordlist_a4(outdir: Path = DEFAULT_EXPORT_DIR) -> Path:
    """``bip39_wordlist_0001_2048.html`` em 8 colunas com SHA-256 no cabeçalho (BL-305)."""
    raise NotImplementedError("BL-305")
