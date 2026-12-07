"""Zona 4: Barra de Ações, Validação de Sanidade, Exportações e Interlock."""

from __future__ import annotations

from collections.abc import Callable

from bip84_vault.i18n import t
from bip84_vault.ui._gtk import Gtk
from bip84_vault.ui.state import VaultState


class ActionBar(Gtk.Box):
    """Barra inferior fixa com fluxo Poka-Yoke de validação, exportação e sanitização."""

    def __init__(
        self,
        *,
        on_validate: Callable[[], None],
        on_export_bundle: Callable[[], None],
        on_export_cold: Callable[[], None],
        on_export_watch_only: Callable[[], None],
        on_export_wordlist: Callable[[], None],
        on_export_entropy_report: Callable[[], None],
        on_wipe_and_reconnect: Callable[[], None],
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.add_css_class("action-bar")

        self._validate_btn = Gtk.Button(label=t("action.validate"))
        self._validate_btn.set_tooltip_text(
            "ELI5 (Don't trust, verify): Pede 3 posições aleatórias para provar que você "
            "anotou a seed sem erros antes de liberar a exportação."
        )
        self._validate_btn.add_css_class("suggested-action")
        self._validate_btn.connect("clicked", lambda _b: on_validate())
        self.append(self._validate_btn)

        self._bundle_btn = Gtk.Button(label=t("action.export_bundle"))
        self._bundle_btn.set_tooltip_text(
            "ELI5: Gera um pacote completo (.zip ou criptografado AES-256 com senha) contendo "
            "Ficha Cold, Watch-Only JSON, Relatório ELI5, Manual de Metal e checksums SHA-256."
        )
        self._bundle_btn.add_css_class("suggested-action")
        self._bundle_btn.connect("clicked", lambda _b: on_export_bundle())
        self.append(self._bundle_btn)

        # Popover para exportações individuais
        self._export_menu_btn = Gtk.MenuButton(label=t("action.export_individual"))
        pop = Gtk.Popover()
        pop_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        pop_box.set_margin_top(6)
        pop_box.set_margin_bottom(6)
        pop_box.set_margin_start(6)
        pop_box.set_margin_end(6)

        items = [
            (t("action.export_cold"), on_export_cold, True),
            (t("action.export_watch_only"), on_export_watch_only, True),
            (t("action.export_entropy_report"), on_export_entropy_report, True),
            (t("action.export_wordlist"), on_export_wordlist, False),
        ]
        self._individual_btns: list[tuple[Gtk.Button, bool]] = []
        for label, cb, requires_wallet in items:
            btn = Gtk.Button(label=label)
            btn.add_css_class("flat")
            btn.set_halign(Gtk.Align.FILL)
            btn.connect("clicked", self._make_popover_handler(pop, cb))
            pop_box.append(btn)
            self._individual_btns.append((btn, requires_wallet))

        pop.set_child(pop_box)
        self._export_menu_btn.set_popover(pop)
        self.append(self._export_menu_btn)

        # Espaçador + indicador de progresso discreto
        spacer = Gtk.Box(hexpand=True)
        self.append(spacer)

        self._spinner = Gtk.Spinner()
        self._spinner.set_visible(False)
        self.append(self._spinner)

        self._busy_label = Gtk.Label(label=t("action.ready"))
        self._busy_label.add_css_class("mono-sm")
        self._busy_label.add_css_class("dim-label")
        self.append(self._busy_label)

        # Botão Interlock (Limpar RAM & Religar Rede)
        self._wipe_btn = Gtk.Button(label=t("action.wipe_reconnect"))
        self._wipe_btn.set_tooltip_text(
            "ELI5: Apaga a seed e a área de transferência da memória RAM antes de religar a "
            "internet. Só clique depois de salvar e conferir seu backup!"
        )
        self._wipe_btn.add_css_class("destructive-action")
        self._wipe_btn.connect("clicked", lambda _b: on_wipe_and_reconnect())
        self.append(self._wipe_btn)

    @staticmethod
    def _make_popover_handler(
        pop: Gtk.Popover, cb: Callable[[], None]
    ) -> Callable[[Gtk.Button], None]:
        def _handler(_btn: Gtk.Button) -> None:
            pop.popdown()
            cb()

        return _handler

    def set_busy(self, busy: bool, label: str | None = None) -> None:
        self._spinner.set_visible(busy)
        if busy:
            self._spinner.start()
        else:
            self._spinner.stop()
        self._busy_label.set_label(label if label is not None else t("action.ready"))

    def sync(self, state: VaultState, *, busy: bool = False) -> None:
        self._validate_btn.set_sensitive(state.can_validate and not busy)
        if state.backup_validated:
            self._validate_btn.set_label(t("action.validated"))
            self._validate_btn.remove_css_class("suggested-action")
        else:
            self._validate_btn.set_label(t("action.validate"))
            if state.can_validate:
                self._validate_btn.add_css_class("suggested-action")

        self._bundle_btn.set_sensitive(state.can_export and not busy)
        self._export_menu_btn.set_sensitive(not busy)
        for btn, requires_wallet in self._individual_btns:
            btn.set_sensitive((state.can_export if requires_wallet else True) and not busy)
        self._wipe_btn.set_sensitive(not busy)
