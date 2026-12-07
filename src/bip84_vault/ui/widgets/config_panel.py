"""Zona 2: Configuração de Entropia, Passphrase BIP39 e Botão de Geração."""

from __future__ import annotations

from collections.abc import Callable

from bip84_vault.i18n import t
from bip84_vault.ui._gtk import Adw, Gtk
from bip84_vault.ui.state import VaultState


class ConfigPanel(Gtk.Box):
    """Painel compacto de configuração de tamanho, entropia extra e passphrase."""

    def __init__(
        self,
        *,
        on_generate: Callable[[], None],
        on_open_multimodal: Callable[[], None],
        on_open_multimodal_help: Callable[[], None],
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.add_css_class("vault-card")

        # Linha 1: Tamanho (12/24) + Entropia Extra + Multimodal + Botão Gerar
        row1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.append(row1)

        size_lbl = Gtk.Label(label=t("config.size"))
        size_lbl.add_css_class("mono-bold")
        row1.append(size_lbl)

        self._btn12 = Gtk.ToggleButton(label=t("config.words_12"))
        self._btn12.set_tooltip_text(
            "ELI5: 128 bits de aleatoriedade — muito seguro e mais rápido "
            "de gravar em chapa de aço."
        )
        self._btn24 = Gtk.ToggleButton(label=t("config.words_24"))
        self._btn24.set_tooltip_text(
            "ELI5: 256 bits de aleatoriedade — segurança máxima e resistência "
            "pós-quântica (Grover)."
        )
        self._btn24.set_group(self._btn12)
        self._btn12.set_active(True)
        linked = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        linked.add_css_class("linked")
        linked.append(self._btn12)
        linked.append(self._btn24)
        row1.append(linked)

        ent_lbl = Gtk.Label(label=t("config.extra_entropy"))
        ent_lbl.set_margin_start(8)
        row1.append(ent_lbl)

        self._extra_entry = Gtk.Entry()
        self._extra_entry.set_placeholder_text(t("config.extra_placeholder"))
        self._extra_entry.set_hexpand(True)
        self._extra_entry.add_css_class("mono-sm")
        row1.append(self._extra_entry)

        self._multimodal_btn = Gtk.Button(label=t("config.multimodal_btn"))
        self._multimodal_btn.set_tooltip_text(
            "ELI5: Mistura dados do seu hardware + suas escolhas pessoais ao gerador do sistema "
            "via SHA-256 (256 bits completos, sem enfraquecer a entropia)."
        )
        self._multimodal_btn.connect("clicked", lambda _b: on_open_multimodal())
        row1.append(self._multimodal_btn)

        help_btn = Gtk.Button(label="❓")
        help_btn.set_tooltip_text(t("config.multimodal_help_tooltip"))
        help_btn.connect("clicked", lambda _b: on_open_multimodal_help())
        row1.append(help_btn)

        self._gen_btn = Gtk.Button(label=t("config.generate_btn"))
        self._gen_btn.set_tooltip_text(
            "ELI5: Cria uma nova carteira Bitcoin 100% offline com auditoria "
            "matemática de 6 métricas."
        )
        self._gen_btn.add_css_class("suggested-action")
        self._gen_btn.connect("clicked", lambda _b: on_generate())
        row1.append(self._gen_btn)

        # Linha 2: BIP39 Passphrase (25ª palavra) opcional
        row2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.append(row2)

        self._pass_check = Gtk.CheckButton(label=t("config.passphrase_check"))
        self._pass_check.set_tooltip_text(
            "ELI5: Uma senha extra (25ª palavra) que cria um cofre secreto diferente para a mesma "
            "seed. Jamais é gravada nos arquivos — se esquecer, os fundos são irrecuperáveis."
        )
        self._pass_check.connect("toggled", self._on_pass_toggled)
        row2.append(self._pass_check)

        self._pass_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._pass_box.set_hexpand(True)
        self._pass_box.set_visible(False)
        row2.append(self._pass_box)

        self._pass_entry = Gtk.PasswordEntry(placeholder_text=t("config.passphrase_placeholder"))
        self._pass_entry.set_show_peek_icon(True)
        self._pass_entry.set_hexpand(True)
        self._pass_entry.connect("changed", self._on_pass_changed)
        self._pass_box.append(self._pass_entry)

        self._confirm_entry = Gtk.PasswordEntry(placeholder_text=t("config.passphrase_confirm"))
        self._confirm_entry.set_show_peek_icon(True)
        self._confirm_entry.set_hexpand(True)
        self._confirm_entry.connect("changed", self._on_pass_changed)
        self._pass_box.append(self._confirm_entry)

        self._pass_match_lbl = Gtk.Label(label="")
        self._pass_match_lbl.add_css_class("mono-sm")
        self._pass_box.append(self._pass_match_lbl)

    def _on_pass_toggled(self, btn: Gtk.CheckButton) -> None:
        active = btn.get_active()
        self._pass_box.set_visible(active)
        if not active:
            self._pass_entry.set_text("")
            self._confirm_entry.set_text("")
            self._pass_match_lbl.set_label("")

    def _on_pass_changed(self, _entry: Gtk.PasswordEntry) -> None:
        p1 = self._pass_entry.get_text()
        p2 = self._confirm_entry.get_text()
        if not p1 and not p2:
            self._pass_match_lbl.set_label("")
            return
        if p1 == p2:
            self._pass_match_lbl.set_label(t("config.passphrase_ok"))
            self._pass_match_lbl.remove_css_class("warning-label")
        else:
            self._pass_match_lbl.set_label(t("config.passphrase_mismatch"))
            self._pass_match_lbl.add_css_class("warning-label")

    @property
    def word_count(self) -> int:
        return 24 if self._btn24.get_active() else 12

    @property
    def extra_entropy_text(self) -> str:
        return self._extra_entry.get_text().strip()

    def set_extra_entropy_text(self, value: str) -> None:
        self._extra_entry.set_text(value)

    def get_passphrase_checked(self) -> tuple[str | None, str | None]:
        """Retorna ``(passphrase, erro)`` validando confirmação quando ativada."""
        if not self._pass_check.get_active():
            return ("", None)
        p1 = self._pass_entry.get_text()
        p2 = self._confirm_entry.get_text()
        if not p1:
            return (None, "A opção de passphrase está marcada, mas o campo está vazio.")
        if p1 != p2:
            return (None, "As passphrases digitadas não conferem.")
        return (p1, None)

    def clear_sensitive_inputs(self) -> None:
        self._pass_entry.set_text("")
        self._confirm_entry.set_text("")
        self._pass_check.set_active(False)
        self._extra_entry.set_text("")
        self._pass_match_lbl.set_label("")

    def sync(self, state: VaultState, *, busy: bool = False) -> None:
        self._gen_btn.set_sensitive(state.can_generate and not busy)
        self._multimodal_btn.set_sensitive(not busy)
        self._btn12.set_sensitive(not busy)
        self._btn24.set_sensitive(not busy)
        if state.multimodal_code and self._extra_entry.get_text().strip() != state.multimodal_code:
            self._extra_entry.set_text(state.multimodal_code)
        # Mantém referência ao Adw disponível para futuras extensões de PreferencesGroup
        _ = Adw.StyleManager.get_default()
