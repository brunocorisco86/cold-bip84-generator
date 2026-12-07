"""Sanitização de segredos em memória e área de transferência.

Responsável: agente ``airgap-engineer`` · Sprint 2 · Critério CA-03 (interlock).

Limitação conhecida (documentar no ADR): em CPython, ``str`` é imutável e pode
deixar cópias no heap. Segredos devem viver em ``bytearray`` sobrescritos com
zeros no ``wipe()``; a garantia é de *melhor esforço*.
"""

from __future__ import annotations

from contextlib import suppress
from typing import Any


def _zero_bytearray(buf: bytearray) -> None:
    for idx in range(len(buf)):
        buf[idx] = 0
    buf.clear()


class SecretSession:
    """Contêiner único para seed/passphrase da sessão corrente (BL-203)."""

    def __init__(self) -> None:
        self._mnemonic = bytearray()
        self._passphrase = bytearray()

    @property
    def has_secrets(self) -> bool:
        return bool(self._mnemonic) or bool(self._passphrase)

    def load(self, mnemonic: str, passphrase: str = "") -> None:
        self.wipe()
        self._mnemonic = bytearray(mnemonic.encode("utf-8"))
        self._passphrase = bytearray(passphrase.encode("utf-8"))

    def wipe(self) -> None:
        """Sobrescreve buffers com zeros e esvazia a sessão."""
        _zero_bytearray(self._mnemonic)
        _zero_bytearray(self._passphrase)


def _clear_gdk4_clipboard() -> bool:
    """Tenta limpar CLIPBOARD e PRIMARY via GDK4 (Wayland/X11) se GTK4 estiver ativo."""
    try:
        import gi

        gi.require_version("Gdk", "4.0")
        from gi.repository import Gdk
    except Exception:
        return False

    display = Gdk.Display.get_default()
    if display is None:
        return False
    with suppress(Exception):
        display.get_clipboard().set("")
    with suppress(Exception):
        display.get_primary_clipboard().set("")
    return True


def clear_clipboard(root: Any = None) -> None:
    """Limpa CLIPBOARD e PRIMARY (X11/Wayland) via GTK4/GDK4 ou Tkinter (BL-203)."""
    if root is None and _clear_gdk4_clipboard():
        return

    try:
        import tkinter as tk
    except ImportError:
        return

    owns_root = root is None
    try:
        target = tk.Tk() if owns_root else root
        if owns_root:
            target.withdraw()
        target.clipboard_clear()
        target.clipboard_append("")
        try:
            target.selection_clear(selection="PRIMARY")
        except tk.TclError:
            pass
        target.update()
        if owns_root:
            target.destroy()
    except tk.TclError:
        return
