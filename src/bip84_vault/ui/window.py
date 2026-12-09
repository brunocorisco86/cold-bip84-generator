"""Janela principal GTK4 + libadwaita (Adw.ApplicationWindow) do BIP84 Offline Vault."""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from bip84_vault import __version__, crypto_engine, exporter, i18n, network_guard
from bip84_vault.memory_sanitizer import clear_clipboard
from bip84_vault.ui._gtk import Adw, Gdk, Gio, GLib, Gtk
from bip84_vault.ui.dialogs.info_dialogs import (
    show_constellation_dialog,
    show_donations_dialog,
    show_eli5_dialog,
)
from bip84_vault.ui.dialogs.multimodal import show_multimodal_dialog
from bip84_vault.ui.dialogs.sanity import show_sanity_dialog
from bip84_vault.ui.state import VaultState
from bip84_vault.ui.views.quantum_audit_view import QuantumAuditView
from bip84_vault.ui.views.recovery_view import RecoveryView
from bip84_vault.ui.views.usb_writer_view import UsbWriterView
from bip84_vault.ui.widgets.action_bar import ActionBar
from bip84_vault.ui.widgets.airgap_banner import AirGapBanner
from bip84_vault.ui.widgets.airgap_indicator import AirGapIndicator
from bip84_vault.ui.widgets.config_panel import ConfigPanel
from bip84_vault.ui.widgets.results_panel import ResultsPanel


class VaultWindow(Adw.ApplicationWindow):
    """Janela principal em Dark Mode com 4 zonas Poka-Yoke e ViewStack."""

    def __init__(self, application: Adw.Application) -> None:
        super().__init__(application=application)
        self.set_title(f"{i18n.t('app.name')} v{__version__}")
        self.set_default_size(1240, 820)
        self.set_size_request(1024, 720)

        self.state = VaultState()
        self._busy = False
        self._polling = False
        self._allow_close = False
        self._poll_source_id: int | None = None

        # ToastOverlay envolvendo todo o conteúdo
        self._toast_overlay = Adw.ToastOverlay()
        self.set_content(self._toast_overlay)

        toolbar_view = Adw.ToolbarView()
        self._toast_overlay.set_child(toolbar_view)

        # ---- HeaderBar + ViewSwitcher ----
        header = Adw.HeaderBar()
        toolbar_view.add_top_bar(header)

        brand_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        brand_icon = Gtk.Image.new_from_icon_name("io.github.brunocorisco86.seedaegis")
        brand_icon.set_pixel_size(24)
        brand_lbl = Gtk.Label(label="SeedAegis")
        brand_lbl.add_css_class("heading")
        brand_box.append(brand_icon)
        brand_box.append(brand_lbl)
        header.pack_start(brand_box)

        self._airgap_indicator = AirGapIndicator()
        header.pack_start(self._airgap_indicator)

        self._stack = Adw.ViewStack()
        switcher = Adw.ViewSwitcher()
        switcher.set_stack(self._stack)
        switcher.set_policy(Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)

        donate_btn = Gtk.Button(label=i18n.t("nav.donate"))
        donate_btn.set_tooltip_text(i18n.t("nav.donate_tooltip"))
        donate_btn.connect("clicked", lambda _b: self._on_open_donations())
        header.pack_end(donate_btn)

        # Menu principal único (Configurações + Sobre) — sem redundância de engrenagem
        menu = Gio.Menu()
        menu.append(f"⚙ {i18n.t('nav.settings')}…", "win.open-settings")
        menu.append(i18n.t("nav.about"), "win.about")
        menu_btn = Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu)
        menu_btn.set_tooltip_text(i18n.t("nav.settings_tooltip"))
        header.pack_end(menu_btn)

        self._register_window_actions()

        # ---- Aba 1: Cofre (4 Zonas Poka-Yoke) ----
        vault_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        self._banner = AirGapBanner(
            on_go_offline=self._on_go_offline,
            on_toggle_simulation=self._on_toggle_simulation,
        )
        vault_page.append(self._banner)

        main_content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        main_content.set_margin_top(10)
        main_content.set_margin_bottom(10)
        main_content.set_margin_start(14)
        main_content.set_margin_end(14)
        main_content.set_vexpand(True)
        vault_page.append(main_content)

        self._config = ConfigPanel(
            on_generate=self._on_generate,
            on_open_multimodal=self._on_open_multimodal,
            on_open_multimodal_help=self._on_open_multimodal_help,
        )
        main_content.append(self._config)

        self._results = ResultsPanel(
            on_toggle_seed=self._on_toggle_seed,
            on_copy_seed_table=self._on_copy_seed_table,
            on_copy_seed_codes=self._on_copy_seed_codes,
            on_copy_zpub=self._on_copy_zpub,
            on_copy_public_text=self._on_copy_public_text,
            on_toggle_zprv=self._on_toggle_zprv,
            on_export_qr_png=self._on_export_qr_png,
            on_open_eli5=self._on_open_eli5,
            on_open_constellation=self._on_open_constellation,
        )
        main_content.append(self._results)

        self._actions = ActionBar(
            on_validate=self._on_open_sanity_modal,
            on_export_bundle=self._on_export_bundle,
            on_export_cold=self._on_export_cold,
            on_export_watch_only=self._on_export_watch_only,
            on_export_wordlist=self._on_export_wordlist,
            on_export_entropy_report=self._on_export_entropy_report,
            on_wipe_and_reconnect=self._on_wipe_and_reconnect,
        )
        vault_page.append(self._actions)

        p1 = self._stack.add_titled_with_icon(
            vault_page, "vault", i18n.t("nav.vault"), "security-high-symbolic"
        )
        p1.set_badge_number(0)

        # ---- Aba 2: Recuperar & Auditar ----
        self._recovery_view = RecoveryView(
            parent_window=self,
            state=self.state,
            run_async=self._run_async,
            on_toast=self.show_toast,
        )
        self._stack.add_titled_with_icon(
            self._recovery_view,
            "recovery",
            i18n.t("nav.recovery"),
            "edit-find-symbolic",
        )

        # ---- Aba 3: Gravar em USB / Disco ----
        self._usb_view = UsbWriterView(
            parent_window=self,
            state=self.state,
            run_async=self._run_async,
            on_toast=self.show_toast,
        )
        self._stack.add_titled_with_icon(
            self._usb_view,
            "usb",
            i18n.t("nav.usb"),
            "drive-removable-media-symbolic",
        )

        # ---- Aba 4: Auditoria Quântica (BL-1905) ----
        self._quantum_view = QuantumAuditView(
            parent_window=self,
            state=self.state,
            run_async=self._run_async,
            on_toast=self.show_toast,
        )
        self._stack.add_titled_with_icon(
            self._quantum_view,
            "quantum",
            i18n.t("nav.quantum"),
            "security-medium-symbolic",
        )
        self._stack.connect("notify::visible-child-name", self._on_tab_changed)

        toolbar_view.set_content(self._stack)

        # Guarda de fechamento com segredos em RAM
        self.connect("close-request", self._on_close_request)

        # Sincronização inicial e polling não-bloqueante de rede
        self._sync_ui()
        self._trigger_network_check()
        self._poll_source_id = GLib.timeout_add_seconds(3, self._on_poll_tick)

    # ------------------------------------------------------------------
    # Ações da janela, Toasts e Clipboard
    # ------------------------------------------------------------------
    def _register_window_actions(self) -> None:
        open_settings = Gio.SimpleAction.new("open-settings", None)
        open_settings.connect("activate", lambda _a, _p: self._on_open_settings())
        self.add_action(open_settings)

        about = Gio.SimpleAction.new("about", None)
        about.connect("activate", lambda _a, _p: self._on_show_about())
        self.add_action(about)

    def show_toast(self, message: str, timeout: int = 3) -> None:
        toast = Adw.Toast.new(message)
        toast.set_timeout(timeout)
        self._toast_overlay.add_toast(toast)

    def _show_alert(self, heading: str, body: str) -> None:
        dlg = Adw.AlertDialog(heading=heading, body=body)
        dlg.add_response("ok", i18n.t("dialog.ok"))
        dlg.set_default_response("ok")
        dlg.present(self)

    def _copy_text(self, text: str, toast_msg: str) -> None:
        display = Gdk.Display.get_default()
        if display is not None:
            display.get_clipboard().set(text)
        self.show_toast(toast_msg)

    def _set_busy(self, busy: bool, label: str | None = None) -> None:
        self._busy = busy
        self._actions.set_busy(busy, label)
        self._sync_ui()

    def _sync_ui(self) -> None:
        self._airgap_indicator.sync(self.state)
        self._banner.sync(self.state, busy=self._busy)
        self._config.sync(self.state, busy=self._busy)
        self._results.sync(self.state)
        self._actions.sync(self.state, busy=self._busy)
        self._usb_view.sync(self.state, busy=self._busy)

    # ------------------------------------------------------------------
    # Execução assíncrona (zero freeze na main thread GTK)
    # ------------------------------------------------------------------
    def _run_async(
        self,
        label: str,
        work: Callable[[], Any],
        on_done: Callable[[Any], None],
        on_error: Callable[[Exception], None] | None = None,
    ) -> None:
        if self._busy:
            return
        self._set_busy(True, label)

        def _worker() -> None:
            try:
                result = work()
            except Exception as exc:

                def _fail(err: Exception = exc) -> bool:
                    self._set_busy(False)
                    if on_error is not None:
                        on_error(err)
                    else:
                        self._show_alert("Erro na operação", str(err))
                    return False

                GLib.idle_add(_fail)
                return

            def _finish(res: Any = result) -> bool:
                self._set_busy(False)
                on_done(res)
                return False

            GLib.idle_add(_finish)

        threading.Thread(target=_worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Monitoramento de rede (Air-Gap Guard)
    # ------------------------------------------------------------------
    def _on_tab_changed(self, stack: Adw.ViewStack, _param: Any) -> None:
        if stack.get_visible_child_name() != "quantum":
            return
        if not self.state.quantum_tab_allowed:
            stack.set_visible_child_name("vault")

            def _after_wipe() -> None:
                self.state.wipe_all()
                clear_clipboard(self)
                self.state.quantum_hot_acknowledged = True
                self._sync_ui()
                stack.set_visible_child_name("quantum")

            self._confirm_destructive_bitcoin(
                heading=i18n.t("quantum.ram_interlock_title"),
                body=i18n.t("quantum.ram_interlock_body"),
                confirm_label=i18n.t("quantum.ram_interlock_wipe"),
                on_confirm=_after_wipe,
            )
            return

        if not self.state.quantum_hot_acknowledged:
            stack.set_visible_child_name("vault")
            dlg = Adw.AlertDialog(
                heading=i18n.t("quantum.hot_ack_title"),
                body=i18n.t("quantum.hot_ack_body"),
            )
            dlg.add_response("stay", i18n.t("quantum.ram_interlock_stay"))
            dlg.add_response("enter", i18n.t("quantum.hot_ack_confirm"))
            dlg.set_response_appearance("enter", Adw.ResponseAppearance.SUGGESTED)
            dlg.set_default_response("stay")

            def _on_ack(_d: Adw.AlertDialog, resp: str) -> None:
                if resp == "enter":
                    self.state.quantum_hot_acknowledged = True
                    stack.set_visible_child_name("quantum")

            dlg.connect("response", _on_ack)
            dlg.present(self)

    def _on_poll_tick(self) -> bool:
        self._trigger_network_check()
        return True

    def _trigger_network_check(self) -> None:
        if self._polling:
            return
        self._polling = True

        def _check() -> None:
            try:
                net_state = network_guard.get_state()
            except Exception:
                net_state = self.state.network

            def _apply() -> bool:
                self._polling = False
                if net_state != self.state.network:
                    self.state.network = net_state
                    self._sync_ui()
                return False

            GLib.idle_add(_apply)

        threading.Thread(target=_check, daemon=True).start()

    def _on_go_offline(self) -> None:
        def _done(net_state: network_guard.NetworkState) -> None:
            self.state.network = net_state
            self._sync_ui()
            if net_state.online:
                self._show_alert(
                    i18n.t("airgap.still_online_title"),
                    i18n.t("airgap.still_online_body"),
                )
            else:
                self.show_toast(i18n.t("airgap.offline_toast"))

        self._run_async(i18n.t("airgap.disabling_progress"), network_guard.go_offline, _done)

    def _on_toggle_simulation(self, active: bool) -> None:
        self.state.simulation_mode = active
        self._sync_ui()
        if active:
            self.show_toast(i18n.t("airgap.simulation_toast"), timeout=4)

    # ------------------------------------------------------------------
    # Geração de Carteira BIP84 + 6 Métricas
    # ------------------------------------------------------------------
    def _on_generate(self) -> None:
        if not self.state.can_generate:
            self._show_alert(
                "Geração bloqueada (CA-03)",
                "Desligue a rede (Modo Offline) ou ative o Modo Simulação para testes.",
            )
            return

        passphrase, err = self._config.get_passphrase_checked()
        if err is not None or passphrase is None:
            self._show_alert("Passphrase inválida", err or "Verifique a passphrase.")
            return

        words_count = self._config.word_count
        extra_bytes = self.state.get_multimodal_entropy_bytes()
        if extra_bytes is None:
            raw_extra = self._config.extra_entropy_text
            extra_bytes = raw_extra.encode("utf-8") if raw_extra else None

        def _work() -> tuple[str, crypto_engine.WalletInfo, list[crypto_engine.WordEntry], Any]:
            mnemonic = crypto_engine.generate_mnemonic(words_count, extra_entropy=extra_bytes)
            wallet, metrics = crypto_engine.derive_bip84_with_metrics(
                mnemonic, passphrase=passphrase
            )
            words = crypto_engine.word_indices(mnemonic)
            return mnemonic, wallet, words, metrics

        def _done(
            res: tuple[str, crypto_engine.WalletInfo, list[crypto_engine.WordEntry], Any],
        ) -> None:
            mnemonic, wallet, words, metrics = res
            self.state.load_generated_wallet(mnemonic, passphrase, wallet, words, metrics)
            self._config.set_extra_entropy_text("")
            self._sync_ui()
            if metrics.overall_score < 70.0:
                self._show_alert(
                    f"Alerta de Saúde ({metrics.overall_score:.1f}/100)",
                    " ".join(metrics.recommendations),
                )
            else:
                self.show_toast(
                    f"⚡ Carteira [{wallet.master_fingerprint}] gerada — "
                    "agora valide o backup (Passo 3)."
                )

        self._run_async("Gerando carteira BIP84 e 6 métricas…", _work, _done)

    # ------------------------------------------------------------------
    # Ações da Zona 3 (visibilidade, cópia, QR PNG)
    # ------------------------------------------------------------------
    def _on_toggle_seed(self) -> None:
        self.state.seed_hidden = not self.state.seed_hidden
        self._results.sync(self.state)

    def _on_copy_seed_table(self) -> None:
        md = self.state.format_seed_markdown(respect_hidden=False)
        if md:
            self._copy_text(md, "Tabela mnemônica copiada — lembre de sanitizar antes de religar.")

    def _on_copy_seed_codes(self) -> None:
        codes = self.state.format_seed_codes_line()
        if codes:
            self._copy_text(
                codes,
                "Seed Numbers (0001–2048) copiados — lembre de sanitizar antes de religar.",
            )

    def _on_copy_zpub(self) -> None:
        if self.state.wallet:
            self._copy_text(self.state.wallet.zpub, "zpub copiada para a área de transferência.")

    def _on_copy_public_text(self) -> None:
        txt = self.state.format_public_artifacts()
        if txt:
            self._copy_text(txt, "Artefatos Watch-Only copiados.")

    def _on_toggle_zprv(self) -> None:
        self.state.zprv_visible = not self.state.zprv_visible
        self._results.sync(self.state)

    def _on_export_qr_png(self) -> None:
        if not self.state.wallet:
            return
        fp = self.state.wallet.master_fingerprint
        out = self.state.export_dir / f"zpub_qr_{fp}.png"
        out.write_bytes(exporter.render_zpub_qr_png_bytes(self.state.wallet.zpub, size=360))
        self.show_toast(f"QR PNG salvo em {out.name}")

    # ------------------------------------------------------------------
    # Exportações (Zona 4)
    # ------------------------------------------------------------------
    def _on_export_cold(self) -> None:
        if not (self.state.can_export and self.state.wallet):
            return
        out = exporter.export_cold_backup(
            self.state.wallet,
            self.state.words,
            passphrase_enabled=self.state.has_passphrase,
            outdir=self.state.export_dir,
            account_zprv=self.state.current_account_zprv(),
        )
        self.show_toast(f"Ficha Cold salva: {out.name}")

    def _on_export_watch_only(self) -> None:
        if not (self.state.can_export and self.state.wallet):
            return
        out = exporter.export_watch_only_json(self.state.wallet, outdir=self.state.export_dir)
        self.show_toast(f"Watch-Only JSON salvo: {out.name}")

    def _on_export_wordlist(self) -> None:
        out = exporter.render_wordlist_a4(outdir=self.state.export_dir)
        self.show_toast(f"Wordlist A4 salva: {out.name}")

    def _on_export_entropy_report(self) -> None:
        if not (self.state.can_export and self.state.wallet and self.state.metrics):
            return
        out = exporter.export_entropy_report(
            self.state.wallet,
            self.state.metrics,
            outdir=self.state.export_dir,
        )
        self.show_toast(f"Relatório ELI5 salvo: {out.name}")

    def _on_export_bundle(self) -> None:
        if not (self.state.can_export and self.state.wallet):
            return

        dlg = Adw.AlertDialog(
            heading=i18n.t("dialog.bundle_heading"),
            body=i18n.t("dialog.bundle_body", dest=self.state.export_dir),
        )
        extra_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        pwd_entry = Gtk.PasswordEntry(placeholder_text=i18n.t("dialog.bundle_pwd_placeholder"))
        pwd_entry.set_show_peek_icon(True)
        extra_box.append(pwd_entry)

        include_zprv = Gtk.CheckButton(label=i18n.t("dialog.bundle_include_zprv"))
        include_zprv.set_active(False)
        extra_box.append(include_zprv)

        include_pass: Gtk.CheckButton | None = None
        if self.state.has_passphrase:
            include_pass = Gtk.CheckButton(label=i18n.t("dialog.bundle_include_passphrase"))
            include_pass.set_active(False)
            include_pass.set_sensitive(False)

            def _sync_pass_chk(
                entry: Gtk.PasswordEntry, chk: Gtk.CheckButton = include_pass
            ) -> None:
                has_pwd = bool(entry.get_text())
                chk.set_sensitive(has_pwd)
                if not has_pwd:
                    chk.set_active(False)

            pwd_entry.connect("changed", _sync_pass_chk)
            extra_box.append(include_pass)

        dlg.set_extra_child(extra_box)

        dlg.add_response("cancel", i18n.t("dialog.cancel"))
        dlg.add_response("export", i18n.t("dialog.bundle_confirm"))
        dlg.set_response_appearance("export", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("export")

        def _on_resp(_d: Adw.AlertDialog, resp: str) -> None:
            if resp != "export" or self.state.wallet is None:
                return
            pwd = pwd_entry.get_text() or None
            wallet = self.state.wallet
            words = list(self.state.words)
            metrics = self.state.metrics
            has_pass = self.state.has_passphrase
            out_dir = self.state.export_dir
            account_zprv = self.state.current_account_zprv() if include_zprv.get_active() else None
            account_pass = (
                self.state.current_passphrase()
                if (pwd and include_pass is not None and include_pass.get_active())
                else None
            )

            def _work() -> Path:
                return exporter.export_cold_bundle(
                    wallet,
                    words,
                    passphrase_enabled=has_pass,
                    outdir=out_dir,
                    bundle_password=pwd,
                    account_zprv=account_zprv,
                    account_passphrase=account_pass,
                    metrics=metrics,
                )

            def _done(path: Path) -> None:
                kind = "criptografado (.tar.gz.gpg)" if pwd else "(.zip)"
                self.show_toast(f"📦 Pacote {kind} salvo em {path.name}", timeout=5)

            self._run_async("Gerando pacote completo Air-Gapped…", _work, _done)

        dlg.connect("response", _on_resp)
        dlg.present(self)

    def _confirm_destructive_bitcoin(
        self,
        *,
        heading: str,
        body: str,
        confirm_label: str,
        on_confirm: Callable[[], None],
    ) -> None:
        """Exige digitar BITCOIN para liberar uma ação irreversível de sanitização."""
        dlg = Adw.AlertDialog(heading=heading, body=body)
        confirm_entry = Gtk.Entry()
        confirm_entry.set_placeholder_text(i18n.t("dialog.type_bitcoin"))
        confirm_entry.add_css_class("mono")
        dlg.set_extra_child(confirm_entry)

        dlg.add_response("cancel", i18n.t("dialog.cancel"))
        dlg.add_response("confirm", confirm_label)
        dlg.set_response_appearance("confirm", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_response_enabled("confirm", False)
        dlg.set_default_response("cancel")

        def _on_changed(entry: Gtk.Entry) -> None:
            dlg.set_response_enabled("confirm", entry.get_text().strip() == "BITCOIN")

        def _on_activate(entry: Gtk.Entry) -> None:
            if entry.get_text().strip() == "BITCOIN":
                dlg.close()
                on_confirm()

        confirm_entry.connect("changed", _on_changed)
        confirm_entry.connect("activate", _on_activate)

        def _on_resp(_d: Adw.AlertDialog, resp: str) -> None:
            if resp == "confirm" and confirm_entry.get_text().strip() == "BITCOIN":
                on_confirm()

        dlg.connect("response", _on_resp)
        self.present()
        dlg.present(self)

        def _focus_entry() -> bool:
            if confirm_entry.get_mapped():
                confirm_entry.grab_focus()
            return False

        GLib.idle_add(_focus_entry)
        GLib.timeout_add(80, _focus_entry)

    # ------------------------------------------------------------------
    # Interlock: Sanitizar RAM/Clipboard & Religar Rede (CA-03)
    # ------------------------------------------------------------------
    def _on_wipe_and_reconnect(self) -> None:
        self._confirm_destructive_bitcoin(
            heading=i18n.t("dialog.wipe_heading"),
            body=i18n.t("dialog.wipe_body"),
            confirm_label=i18n.t("dialog.wipe_confirm"),
            on_confirm=self._execute_wipe_and_reconnect,
        )

    def _execute_wipe_and_reconnect(self) -> None:
        self.state.wipe_all()
        self._config.clear_sensitive_inputs()
        clear_clipboard()
        self._sync_ui()

        def _work() -> network_guard.NetworkState:
            return network_guard.go_online(self.state.session)

        def _done(net_state: network_guard.NetworkState) -> None:
            self.state.network = net_state
            self._sync_ui()
            self.show_toast("🧹 RAM e clipboard sanitizados; rede religada.")

        self._run_async("Sanitizando e religando rede…", _work, _done)

    # ------------------------------------------------------------------
    # Configurações (⚙), Pasta Padrão, Sobre e Guarda de Fechamento
    # ------------------------------------------------------------------
    def _on_open_settings(self) -> None:
        dlg = Adw.PreferencesDialog(title=i18n.t("settings.title"))
        page = Adw.PreferencesPage(
            title=i18n.t("settings.general"),
            icon_name="emblem-system-symbolic",
        )

        # Grupo 1: Idioma / Locale (BL-1401 / BL-1402)
        lang_group = Adw.PreferencesGroup(
            title=i18n.t("settings.language_group"),
            description=i18n.t("settings.language_desc"),
        )
        lang_row = Adw.ComboRow(
            title=i18n.t("settings.language_row"),
            subtitle=i18n.t("settings.language_subtitle"),
        )
        locales = list(i18n.SUPPORTED_LOCALES)
        labels = [i18n.LOCALE_LABELS[loc] for loc in locales]
        lang_row.set_model(Gtk.StringList.new(labels))
        current_loc = i18n.get_locale()
        lang_row.set_selected(locales.index(current_loc) if current_loc in locales else 0)

        def _on_lang_changed(row: Adw.ComboRow, _param: Any) -> None:
            idx = row.get_selected()
            if 0 <= idx < len(locales):
                chosen = locales[idx]
                if chosen != i18n.get_locale():
                    i18n.set_locale(chosen, persist=True)
                    self.show_toast(
                        i18n.t("settings.language_changed", lang=i18n.LOCALE_LABELS[chosen]),
                        timeout=5,
                    )

        lang_row.connect("notify::selected", _on_lang_changed)
        lang_group.add(lang_row)
        page.add(lang_group)

        # Grupo 2: Exportação
        exp_group = Adw.PreferencesGroup(title=i18n.t("settings.export_group"))
        dir_row = Adw.ActionRow(
            title=i18n.t("settings.export_dir_row"),
            subtitle=str(self.state.export_dir),
        )
        choose_btn = Gtk.Button(label=i18n.t("settings.change_btn"))
        choose_btn.set_valign(Gtk.Align.CENTER)
        choose_btn.connect("clicked", lambda _b: self._on_choose_export_dir(dir_row))
        dir_row.add_suffix(choose_btn)
        exp_group.add(dir_row)
        page.add(exp_group)

        dlg.add(page)
        dlg.present(self)

    def _on_choose_export_dir(self, row: Adw.ActionRow | None = None) -> None:
        dlg = Gtk.FileDialog(title="Escolher pasta padrão de exportação")
        dlg.set_initial_folder(Gio.File.new_for_path(str(self.state.export_dir)))

        def _on_finish(source: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
            try:
                folder = source.select_folder_finish(res)
            except GLib.Error:
                return
            if folder is not None and folder.get_path():
                self.state.export_dir = Path(folder.get_path())
                i18n.save_settings({"export_dir": str(self.state.export_dir)})
                if row is not None:
                    row.set_subtitle(str(self.state.export_dir))
                self.show_toast(f"Pasta de exportação: {self.state.export_dir}")

        dlg.select_folder(self, None, _on_finish)

    def _on_show_about(self) -> None:
        about = Adw.AboutDialog(
            application_name=i18n.t("app.name"),
            application_icon="io.github.brunocorisco86.seedaegis",
            developer_name="Bruno Conter",
            version=__version__,
            comments=i18n.t("app.tagline"),
            website="https://brunoconter.tech/SeedAegis",
            issue_url="https://github.com/brunocorisco86/seedaegis/issues",
            license_type=Gtk.License.MIT_X11,
        )
        about.present(self)

    def _on_close_request(self, _win: Gtk.Window) -> bool:
        if self._allow_close or not self.state.has_secrets:
            if self._poll_source_id is not None:
                GLib.source_remove(self._poll_source_id)
                self._poll_source_id = None
            return False

        def _wipe_and_exit() -> None:
            self.state.wipe_all()
            self._config.clear_sensitive_inputs()
            clear_clipboard()
            self._allow_close = True
            self.close()

        self._confirm_destructive_bitcoin(
            heading=i18n.t("dialog.close_heading"),
            body=i18n.t("dialog.close_body"),
            confirm_label=i18n.t("dialog.close_confirm"),
            on_confirm=_wipe_and_exit,
        )
        return True

    # ------------------------------------------------------------------
    # Diálogos Modais (Sanidade, Multimodal, ELI5, Constelação, Doações)
    # ------------------------------------------------------------------
    def _on_open_sanity_modal(self) -> None:
        if not self.state.words:
            return

        def _on_ok() -> None:
            self.state.mark_backup_validated()
            self._sync_ui()
            self.show_toast("✅ Backup validado! Exportação liberada (Passo 4).")

        show_sanity_dialog(
            self,
            self.state.words,
            on_success=_on_ok,
            expected_passphrase=self.state.current_passphrase(),
        )

    def _on_open_multimodal(self) -> None:
        def _on_apply(digest: bytes, code: str) -> None:
            self.state.set_multimodal_entropy(digest, code)
            self._config.set_extra_entropy_text(code)
            self._sync_ui()
            self.show_toast(f"🎲 Entropia multimodal aplicada ({code}).")

        show_multimodal_dialog(self, on_apply=_on_apply)

    def _on_open_multimodal_help(self) -> None:
        raw_digest = self.state.get_multimodal_entropy_bytes()
        current = self._config.extra_entropy_text
        if raw_digest is not None:
            status = i18n.t(
                "multimodal.help_active_ram",
                hex=raw_digest.hex(),
                label=current,
            )
        elif current:
            status = i18n.t("multimodal.help_active_text", label=current)
        else:
            status = i18n.t("multimodal.help_inactive")
        self._show_alert(
            i18n.t("multimodal.help_title"),
            i18n.t("multimodal.help_body", status=status),
        )

    def _on_open_eli5(self) -> None:
        if self.state.metrics is not None:
            show_eli5_dialog(self, self.state.metrics)

    def _on_open_constellation(self) -> None:
        if self.state.wallet is not None and self.state.words:
            show_constellation_dialog(
                self,
                self.state.wallet,
                self.state.words,
                self.state.export_dir,
                on_toast=self.show_toast,
            )

    def _on_open_donations(self) -> None:
        show_donations_dialog(self, on_copy=self._copy_text)
