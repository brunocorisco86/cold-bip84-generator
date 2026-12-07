"""Zona 4: Barra de Ações, Validação de Sanidade, Exportações e Interlock."""

from __future__ import annotations

from collections.abc import Callable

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

        self._validate_btn = Gtk.Button(label="1. Validar Backup (Obrigatório)")
        self._validate_btn.add_css_class("suggested-action")
        self._validate_btn.connect("clicked", lambda _b: on_validate())
        self.append(self._validate_btn)

        self._bundle_btn = Gtk.Button(label="2. Exportar Pacote Completo")
        self._bundle_btn.add_css_class("suggested-action")
        self._bundle_btn.connect("clicked", lambda _b: on_export_bundle())
        self.append(self._bundle_btn)

        # Popover para exportações individuais
        self._export_menu_btn = Gtk.MenuButton(label="Exportar Individual ▾")
        pop = Gtk.Popover()
        pop_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        pop_box.set_margin_top(6)
        pop_box.set_margin_bottom(6)
        pop_box.set_margin_start(6)
        pop_box.set_margin_end(6)

        items = [
            ("📄 Ficha Cold (HTML A4)", on_export_cold),
            ("👁 Watch-Only (JSON Sparrow/Electrum)", on_export_watch_only),
            ("📊 Relatório de Entropia (ELI5 HTML)", on_export_entropy_report),
            ("📖 Wordlist BIP39 A4 (8 colunas)", on_export_wordlist),
        ]
        self._individual_btns: list[tuple[Gtk.Button, bool]] = []
        for label, cb in items:
            btn = Gtk.Button(label=label)
            btn.add_css_class("flat")
            btn.set_halign(Gtk.Align.FILL)
            btn.connect("clicked", self._make_popover_handler(pop, cb))
            pop_box.append(btn)
            # Wordlist A4 não exige carteira validada; os demais exigem
            requires_wallet = "Wordlist" not in label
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

        self._busy_label = Gtk.Label(label="● Pronto")
        self._busy_label.add_css_class("mono-sm")
        self._busy_label.add_css_class("dim-label")
        self.append(self._busy_label)

        # Botão Interlock (Limpar RAM & Religar Rede)
        self._wipe_btn = Gtk.Button(label="🧹 Limpar RAM & Religar Rede")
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

    def set_busy(self, busy: bool, label: str = "● Pronto") -> None:
        self._spinner.set_visible(busy)
        if busy:
            self._spinner.start()
        else:
            self._spinner.stop()
        self._busy_label.set_label(label)

    def sync(self, state: VaultState, *, busy: bool = False) -> None:
        self._validate_btn.set_sensitive(state.can_validate and not busy)
        if state.backup_validated:
            self._validate_btn.set_label("✓ Backup Validado")
            self._validate_btn.remove_css_class("suggested-action")
        else:
            self._validate_btn.set_label("1. Validar Backup (Obrigatório)")
            if state.can_validate:
                self._validate_btn.add_css_class("suggested-action")

        self._bundle_btn.set_sensitive(state.can_export and not busy)
        self._export_menu_btn.set_sensitive(not busy)
        for btn, requires_wallet in self._individual_btns:
            btn.set_sensitive((state.can_export if requires_wallet else True) and not busy)
        self._wipe_btn.set_sensitive(not busy)
