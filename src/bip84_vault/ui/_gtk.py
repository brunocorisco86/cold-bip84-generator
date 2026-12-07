"""Ponto único de inicialização das versões GTK 4.0 / GDK 4.0 / Adw 1 (PyGObject)."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

__all__ = ["Adw", "Gdk", "Gio", "GLib", "Gtk"]
