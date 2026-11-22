"""Sanitização de segredos em memória e área de transferência.

Responsável: agente ``airgap-engineer`` · Sprint 2 · Critério CA-03 (interlock).

Limitação conhecida (documentar no ADR): em CPython, ``str`` é imutável e pode
deixar cópias no heap. Segredos devem viver em ``bytearray`` sobrescritos com
zeros no ``wipe()``; a garantia é de *melhor esforço*.
"""

from __future__ import annotations


class SecretSession:
    """Contêiner único para seed/passphrase da sessão corrente (BL-203)."""

    def __init__(self) -> None:
        self._mnemonic = bytearray()
        self._passphrase = bytearray()

    @property
    def has_secrets(self) -> bool:
        return bool(self._mnemonic) or bool(self._passphrase)

    def load(self, mnemonic: str, passphrase: str = "") -> None:
        raise NotImplementedError("BL-203")

    def wipe(self) -> None:
        """Sobrescreve buffers com zeros e esvazia a sessão."""
        raise NotImplementedError("BL-203")


def clear_clipboard() -> None:
    """Limpa CLIPBOARD e PRIMARY (X11/Wayland) via toolkit da UI (BL-203)."""
    raise NotImplementedError("BL-203")
