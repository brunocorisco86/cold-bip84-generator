"""Indicador global persistente de status Air-Gap no HeaderBar (visível em todas as abas)."""

from __future__ import annotations

from bip84_vault.ui._gtk import Gtk
from bip84_vault.ui.state import VaultState

_INDICATOR_CLASSES = (
    "airgap-indicator-offline",
    "airgap-indicator-online",
    "airgap-indicator-sim",
)
_LED_CLASSES = (
    "airgap-led-offline",
    "airgap-led-online",
    "airgap-led-sim",
)


class AirGapIndicator(Gtk.Box):
    """Pill compacto com LED luminoso (verde/vermelho/âmbar) e texto aceso ao lado."""

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        self.set_valign(Gtk.Align.CENTER)
        self.add_css_class("airgap-indicator")
        self.add_css_class("airgap-indicator-online")

        self._led = Gtk.Box()
        self._led.set_valign(Gtk.Align.CENTER)
        self._led.add_css_class("airgap-led")
        self._led.add_css_class("airgap-led-online")
        self.append(self._led)

        self._label = Gtk.Label(label="ONLINE")
        self._label.set_valign(Gtk.Align.CENTER)
        self._label.add_css_class("airgap-indicator-label")
        self.append(self._label)

    def sync(self, state: VaultState) -> None:
        """Atualiza cor do LED, texto aceso e tooltip conforme o estado da conexão."""
        level, label_text, tooltip_text = state.airgap_indicator_status()

        for cls in _INDICATOR_CLASSES:
            self.remove_css_class(cls)
        for cls in _LED_CLASSES:
            self._led.remove_css_class(cls)

        self.add_css_class(f"airgap-indicator-{level}")
        self._led.add_css_class(f"airgap-led-{level}")
        self._label.set_label(label_text)
        self.set_tooltip_text(tooltip_text)
