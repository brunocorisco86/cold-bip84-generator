"""Ponto de entrada GTK4 + libadwaita (Adw.Application)."""

from __future__ import annotations

import sys
from pathlib import Path

from bip84_vault.ui._gtk import Adw, Gdk, GLib, Gtk
from bip84_vault.ui.window import VaultWindow

APP_ID = "io.github.brunocorisco86.seedaegis"


class VaultApplication(Adw.Application):
    """Aplicação principal GTK4/libadwaita com Dark Mode nativo."""

    def __init__(self) -> None:
        GLib.set_prgname(APP_ID)
        GLib.set_application_name("SeedAegis")
        super().__init__(application_id=APP_ID)
        self._window: VaultWindow | None = None

    def do_startup(self) -> None:  # noqa: N802
        Adw.Application.do_startup(self)
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        self._register_icons()
        self._load_css()

    def do_activate(self) -> None:  # noqa: N802
        if self._window is None:
            self._window = VaultWindow(application=self)
        self._window.present()

    @staticmethod
    def _register_icons() -> None:
        icons_dir = Path(__file__).resolve().parents[1] / "assets" / "icons"
        display = Gdk.Display.get_default()
        if display is not None and icons_dir.is_dir():
            theme = Gtk.IconTheme.get_for_display(display)
            theme.add_search_path(str(icons_dir))
        Gtk.Window.set_default_icon_name(APP_ID)

    @staticmethod
    def _load_css() -> None:
        css_path = Path(__file__).with_name("style.css")
        if not css_path.is_file():
            return
        provider = Gtk.CssProvider()
        provider.load_from_path(str(css_path))
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display,
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )


def run_gtk_app(argv: list[str] | None = None) -> int:
    """Inicia a aplicação GTK4 + libadwaita e retorna o exit code."""
    app = VaultApplication()
    return int(app.run(argv if argv is not None else sys.argv))
