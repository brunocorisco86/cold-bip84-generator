"""Zona 3: Tabela Mnemônica Dual (Cold) + Painel Watch-Only, QR Code & Radar Cairo."""

from __future__ import annotations

from collections.abc import Callable

from bip84_vault import exporter
from bip84_vault.i18n import t
from bip84_vault.ui._gtk import Gdk, GLib, Gtk
from bip84_vault.ui.state import VaultState
from bip84_vault.ui.widgets.radar_canvas import RadarCanvas


class ResultsPanel(Gtk.Paned):
    """Painel dividido (Cold Storage à esquerda | Watch-Only & Auditoria à direita)."""

    def __init__(
        self,
        *,
        on_toggle_seed: Callable[[], None],
        on_copy_seed_table: Callable[[], None],
        on_copy_seed_codes: Callable[[], None],
        on_copy_zpub: Callable[[], None],
        on_copy_public_text: Callable[[], None],
        on_toggle_zprv: Callable[[], None],
        on_export_qr_png: Callable[[], None],
        on_open_eli5: Callable[[], None],
        on_open_constellation: Callable[[], None],
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL)
        self.set_vexpand(True)
        self.set_hexpand(True)
        self.set_wide_handle(True)
        self.set_position(450)

        # ---- ESQUERDA: TABELA MNEMÔNICA (COLD STORAGE) ----
        left_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        left_card.add_css_class("vault-card")
        left_card.set_margin_end(6)

        left_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        left_title = Gtk.Label(
            label=t("results.seed_heading"),
            xalign=0.0,
            hexpand=True,
        )
        left_title.add_css_class("section-heading")
        left_header.append(left_title)
        left_card.append(left_header)

        self._seed_view = Gtk.TextView()
        self._seed_view.set_editable(False)
        self._seed_view.set_cursor_visible(False)
        self._seed_view.set_monospace(True)
        self._seed_view.set_wrap_mode(Gtk.WrapMode.NONE)
        self._seed_view.add_css_class("mono")
        self._seed_view.add_css_class("code-view")

        seed_scroll = Gtk.ScrolledWindow()
        seed_scroll.set_vexpand(True)
        seed_scroll.set_hexpand(True)
        seed_scroll.set_child(self._seed_view)
        left_card.append(seed_scroll)

        left_btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._toggle_seed_btn = Gtk.Button(label=t("results.hide_table"))
        self._toggle_seed_btn.connect("clicked", lambda _b: on_toggle_seed())
        left_btns.append(self._toggle_seed_btn)

        self._copy_seed_btn = Gtk.Button(label=t("results.copy_table"))
        self._copy_seed_btn.connect("clicked", lambda _b: on_copy_seed_table())
        left_btns.append(self._copy_seed_btn)

        self._copy_codes_btn = Gtk.Button(label=t("results.copy_codes"))
        self._copy_codes_btn.set_tooltip_text(t("results.copy_codes_tooltip"))
        self._copy_codes_btn.connect("clicked", lambda _b: on_copy_seed_codes())
        left_btns.append(self._copy_codes_btn)
        left_card.append(left_btns)

        self.set_start_child(left_card)

        # ---- DIREITA: WATCH-ONLY + QR CODE + RADAR + SAÚDE ----
        right_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        right_card.add_css_class("vault-card")
        right_card.set_margin_start(6)

        right_title = Gtk.Label(
            label=t("results.public_heading"),
            xalign=0.0,
            hexpand=True,
        )
        right_title.add_css_class("section-heading")
        right_card.append(right_title)

        # Banner de saúde (0-100)
        self._health_label = Gtk.Label(
            label=t("results.health_idle"),
            xalign=0.0,
            wrap=True,
        )
        self._health_label.add_css_class("health-banner")
        self._health_label.add_css_class("health-idle")
        right_card.append(self._health_label)

        # Corpo da direita: texto Watch-Only à esquerda + coluna visual (QR + Radar) à direita
        right_body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        right_body.set_vexpand(True)
        right_card.append(right_body)

        # Texto Watch-Only + botões
        text_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        text_col.set_hexpand(True)
        text_col.set_vexpand(True)
        right_body.append(text_col)

        self._public_view = Gtk.TextView()
        self._public_view.set_editable(False)
        self._public_view.set_cursor_visible(False)
        self._public_view.set_monospace(True)
        self._public_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self._public_view.add_css_class("mono-sm")
        self._public_view.add_css_class("code-view")

        pub_scroll = Gtk.ScrolledWindow()
        pub_scroll.set_vexpand(True)
        pub_scroll.set_hexpand(True)
        pub_scroll.set_child(self._public_view)
        text_col.append(pub_scroll)

        pub_btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._copy_zpub_btn = Gtk.Button(label=t("results.copy_zpub"))
        self._copy_zpub_btn.set_tooltip_text(
            "ELI5: Chave pública Watch-Only — importe no Electrum/Sparrow para ver saldo e "
            "receber Bitcoin SEM expor sua seed nem permitir gastos."
        )
        self._copy_zpub_btn.connect("clicked", lambda _b: on_copy_zpub())
        pub_btns.append(self._copy_zpub_btn)

        self._copy_pub_btn = Gtk.Button(label=t("results.copy_text"))
        self._copy_pub_btn.set_tooltip_text(
            "ELI5: Copia fingerprint, zpub, notas de saúde e os 10 primeiros endereços públicos."
        )
        self._copy_pub_btn.connect("clicked", lambda _b: on_copy_public_text())
        pub_btns.append(self._copy_pub_btn)

        self._toggle_zprv_btn = Gtk.Button(label=t("results.show_zprv"))
        self._toggle_zprv_btn.set_tooltip_text(
            "⚠ ELI5: Chave PRIVADA da conta — quem tiver a zprv pode gastar seus bitcoins. "
            "Mantenha oculta a menos que precise auditar."
        )
        self._toggle_zprv_btn.connect("clicked", lambda _b: on_toggle_zprv())
        pub_btns.append(self._toggle_zprv_btn)
        text_col.append(pub_btns)

        # Coluna visual (QR + Radar + botões ELI5 / Constelação) com scroll vertical se tela pequena
        vis_scroll = Gtk.ScrolledWindow()
        vis_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        vis_scroll.set_min_content_width(252)
        right_body.append(vis_scroll)

        vis_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        vis_col.set_halign(Gtk.Align.CENTER)
        vis_scroll.set_child(vis_col)

        qr_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        qr_container.add_css_class("qr-box")
        qr_container.set_halign(Gtk.Align.CENTER)
        self._qr_picture = Gtk.Picture()
        self._qr_picture.set_size_request(176, 176)
        self._qr_picture.set_can_shrink(True)
        qr_container.append(self._qr_picture)
        self._qr_placeholder = Gtk.Label(label=t("results.qr_placeholder"))
        self._qr_placeholder.add_css_class("mono-sm")
        qr_container.append(self._qr_placeholder)
        vis_col.append(qr_container)

        self._qr_png_btn = Gtk.Button(label=t("results.download_qr"))
        self._qr_png_btn.connect("clicked", lambda _b: on_export_qr_png())
        vis_col.append(self._qr_png_btn)

        radar_title = Gtk.Label(label=t("results.radar_title"))
        radar_title.add_css_class("mono-sm")
        vis_col.append(radar_title)

        self._radar = RadarCanvas(width=236, height=212)
        vis_col.append(self._radar)

        self._eli5_btn = Gtk.Button(label=t("results.eli5_btn"))
        self._eli5_btn.set_tooltip_text(
            "ELI5: Explica em linguagem simples cada uma das 6 notas matemáticas da sua carteira."
        )
        self._eli5_btn.connect("clicked", lambda _b: on_open_eli5())
        vis_col.append(self._eli5_btn)

        self._constellation_btn = Gtk.Button(label=t("results.constellation_btn"))
        self._constellation_btn.set_tooltip_text(
            "ELI5: Mostra visualmente como suas palavras se espalharam pelas 2048 posições BIP39 "
            "(grade 64×32 — artefato Cold)."
        )
        self._constellation_btn.connect("clicked", lambda _b: on_open_constellation())
        vis_col.append(self._constellation_btn)

        self.set_end_child(right_card)
        self._last_qr_zpub: str | None = None

    def sync(self, state: VaultState) -> None:
        has_wallet = state.wallet is not None

        # Tabela mnemônica
        self._seed_view.get_buffer().set_text(state.format_seed_markdown())
        self._toggle_seed_btn.set_label(
            t("results.reveal_table") if state.seed_hidden else t("results.hide_table")
        )
        self._toggle_seed_btn.set_sensitive(has_wallet)
        self._copy_seed_btn.set_sensitive(has_wallet)
        self._copy_codes_btn.set_sensitive(has_wallet)

        # Artefatos Watch-Only
        self._public_view.get_buffer().set_text(state.format_public_artifacts())
        self._copy_zpub_btn.set_sensitive(has_wallet)
        self._copy_pub_btn.set_sensitive(has_wallet)
        self._toggle_zprv_btn.set_sensitive(has_wallet)
        self._toggle_zprv_btn.set_label(
            t("results.hide_zprv") if state.zprv_visible else t("results.show_zprv")
        )
        self._qr_png_btn.set_sensitive(has_wallet)
        self._eli5_btn.set_sensitive(state.metrics is not None)
        self._constellation_btn.set_sensitive(has_wallet)

        # Radar & Banner de Saúde
        self._radar.set_metrics(state.metrics)
        level, text = state.format_health_summary()
        for cls in ("health-idle", "health-good", "health-warn", "health-danger"):
            self._health_label.remove_css_class(cls)
        self._health_label.add_css_class(f"health-{level}")
        self._health_label.set_label(text)

        # QR Code da zpub (re-renderiza apenas se zpub mudou)
        zpub = state.wallet.zpub if state.wallet else None
        if zpub != self._last_qr_zpub:
            self._last_qr_zpub = zpub
            self._update_qr_texture(zpub)

    def _update_qr_texture(self, zpub: str | None) -> None:
        if not zpub:
            self._qr_picture.set_paintable(None)
            self._qr_picture.set_visible(False)
            self._qr_placeholder.set_label(t("results.qr_placeholder"))
            self._qr_placeholder.set_visible(True)
            return
        try:
            png_bytes = exporter.render_zpub_qr_png_bytes(zpub, size=176)
            texture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(png_bytes))
            self._qr_picture.set_paintable(texture)
            self._qr_picture.set_visible(True)
            self._qr_placeholder.set_visible(False)
        except Exception:
            self._qr_picture.set_paintable(None)
            self._qr_picture.set_visible(False)
            self._qr_placeholder.set_label(t("results.qr_unavailable"))
            self._qr_placeholder.set_visible(True)
