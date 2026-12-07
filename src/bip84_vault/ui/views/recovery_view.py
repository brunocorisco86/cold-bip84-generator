"""Aba Recuperar & Auditar: recuperação por códigos 0001–2048 e auditoria de pacotes."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from bip84_vault import crypto_engine, exporter
from bip84_vault.i18n import t
from bip84_vault.ui._gtk import Adw, Gio, GLib, Gtk
from bip84_vault.ui.state import VaultState
from bip84_vault.wallet_metrics import WalletMetrics

RunAsyncFn = Callable[
    [str, Callable[[], Any], Callable[[Any], None], Callable[[Exception], None] | None],
    None,
]


class RecoveryView(Gtk.Box):
    """Aba de recuperação inversa BIP39 (0001–2048) e auditoria de artefatos/pacotes."""

    def __init__(
        self,
        *,
        parent_window: Gtk.Window,
        state: VaultState,
        run_async: RunAsyncFn,
        on_toast: Callable[[str], None],
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.set_margin_top(14)
        self.set_margin_bottom(14)
        self.set_margin_start(16)
        self.set_margin_end(16)

        self._parent = parent_window
        self._state = state
        self._run_async = run_async
        self._on_toast = on_toast
        self._loaded_bundle_files: dict[str, bytes] = {}
        self._pulse_id: int | None = None

        # Card 1: Recuperação Inversa
        rec_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        rec_card.add_css_class("vault-card")
        self.append(rec_card)

        rec_title = Gtk.Label(
            label=t("recovery.heading"),
            xalign=0.0,
        )
        rec_title.add_css_class("section-heading")
        rec_card.append(rec_title)

        self._codes_entry = Gtk.Entry()
        self._codes_entry.set_placeholder_text(t("recovery.codes_placeholder"))
        self._codes_entry.add_css_class("mono")
        rec_card.append(self._codes_entry)

        rec_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        rec_card.append(rec_row)

        self._pass_entry = Gtk.PasswordEntry(placeholder_text=t("recovery.pass_placeholder"))
        self._pass_entry.set_show_peek_icon(True)
        self._pass_entry.set_hexpand(True)
        rec_row.append(self._pass_entry)

        recover_btn = Gtk.Button(label=t("recovery.recover_btn"))
        recover_btn.add_css_class("suggested-action")
        recover_btn.connect("clicked", lambda _b: self._on_recover())
        rec_row.append(recover_btn)

        audit_btn = Gtk.Button(label=t("recovery.audit_btn"))
        audit_btn.connect("clicked", lambda _b: self._on_pick_audit_file())
        rec_row.append(audit_btn)

        # Progress bar assíncrona (visível apenas durante operações)
        self._progress = Gtk.ProgressBar()
        self._progress.set_visible(False)
        self.append(self._progress)

        # Barra de extração de pacote (oculta até um .zip/.gpg ser carregado)
        self._bundle_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._bundle_bar.add_css_class("vault-card")
        self._bundle_bar.set_visible(False)
        self.append(self._bundle_bar)

        self._bundle_bar.append(Gtk.Label(label=t("recovery.bundle_file_label")))
        self._bundle_dropdown = Gtk.DropDown.new_from_strings([])
        self._bundle_dropdown.set_hexpand(True)
        self._bundle_bar.append(self._bundle_dropdown)

        extract_one = Gtk.Button(label=t("recovery.extract_one"))
        extract_one.connect("clicked", lambda _b: self._on_extract_selected())
        self._bundle_bar.append(extract_one)

        extract_all = Gtk.Button(label=t("recovery.extract_all"))
        extract_all.add_css_class("suggested-action")
        extract_all.connect("clicked", lambda _b: self._on_extract_all())
        self._bundle_bar.append(extract_all)

        # Área de resultado / relatório de auditoria
        out_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        out_card.add_css_class("vault-card")
        out_card.set_vexpand(True)
        self.append(out_card)

        out_title = Gtk.Label(label=t("recovery.output_heading"), xalign=0.0)
        out_title.add_css_class("section-heading")
        out_card.append(out_title)

        self._output_view = Gtk.TextView()
        self._output_view.set_editable(False)
        self._output_view.set_cursor_visible(False)
        self._output_view.set_monospace(True)
        self._output_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self._output_view.add_css_class("mono-sm")
        self._output_view.add_css_class("code-view")

        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)
        scroll.set_child(self._output_view)
        out_card.append(scroll)

    def _set_output(self, text: str) -> None:
        self._output_view.get_buffer().set_text(text)

    def _start_pulse(self) -> None:
        self._progress.set_visible(True)
        if self._pulse_id is None:
            self._pulse_id = GLib.timeout_add(80, self._tick_pulse)

    def _tick_pulse(self) -> bool:
        self._progress.pulse()
        return True

    def _stop_pulse(self) -> None:
        if self._pulse_id is not None:
            GLib.source_remove(self._pulse_id)
            self._pulse_id = None
        self._progress.set_visible(False)

    def _refresh_bundle_bar(self) -> None:
        names = list(self._loaded_bundle_files.keys())
        self._bundle_dropdown.set_model(Gtk.StringList.new(names))
        self._bundle_bar.set_visible(bool(names))

    # ------------------------------------------------------------------
    # Recuperação Inversa (0001-2048)
    # ------------------------------------------------------------------
    def _on_recover(self) -> None:
        raw = self._codes_entry.get_text().replace(",", " ").split()
        passphrase = self._pass_entry.get_text()

        self._loaded_bundle_files.clear()
        self._refresh_bundle_bar()
        self._start_pulse()

        def _work() -> tuple[crypto_engine.WalletInfo, WalletMetrics]:
            mnemonic = crypto_engine.mnemonic_from_indices(raw)
            return crypto_engine.derive_bip84_with_metrics(mnemonic, passphrase=passphrase)

        def _done(res: tuple[crypto_engine.WalletInfo, WalletMetrics]) -> None:
            self._stop_pulse()
            wallet, metrics = res
            addrs = "\n".join(
                f"  #{a.index} {a.path} -> {a.address}\n     pubkey: {a.pubkey}"
                for a in wallet.addresses
            )
            axes_str = " | ".join(f"{lbl}: {sc:.1f}" for lbl, sc in metrics.axes)
            recs_str = "\n".join(f"  - {r}" for r in VaultState.localized_recommendations(metrics))
            addr_stats = ""
            if metrics.address_summary is not None:
                s = metrics.address_summary
                addr_stats = t(
                    "recovery.addresses_evaluated",
                    count=s.evaluated_count,
                    mean=s.mean_naf_score,
                    min=s.min_naf_score,
                    max=s.max_naf_score,
                    healthy=s.healthy_ratio_pct,
                )
            loc_status = t(f"status.{metrics.status}")
            self._set_output(
                self._state.with_simulation_warning(
                    t(
                        "recovery.health_line",
                        score=metrics.overall_score,
                        status=loc_status,
                    )
                    + "\n"
                    + t("recovery.metrics_line", axes=axes_str)
                    + "\n"
                    + f"{addr_stats}"
                    + t("recovery.recommendations_heading")
                    + f"\n{recs_str}\n\n"
                    + f"Fingerprint: [{wallet.master_fingerprint}]\n"
                    + f"zpub: {wallet.zpub}\n"
                    + f"Descriptor: {wallet.output_descriptor}\n"
                    + t("recovery.addresses_heading")
                    + f"\n{addrs}"
                )
            )
            self._on_toast(t("recovery.reconstructed_toast", fp=wallet.master_fingerprint))

        def _fail(exc: Exception) -> None:
            self._stop_pulse()
            self._set_output(t("recovery.error", exc=exc))

        self._run_async(t("recovery.reconstructing_progress"), _work, _done, _fail)

    # ------------------------------------------------------------------
    # Auditoria & Extração de Pacotes (.zip / .gpg / .json / .html)
    # ------------------------------------------------------------------
    def _on_pick_audit_file(self) -> None:
        dlg = Gtk.FileDialog(title=t("recovery.audit_dialog_title"))
        dlg.set_initial_folder(Gio.File.new_for_path(str(self._state.export_dir)))

        def _on_chosen(source: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
            try:
                gfile = source.open_finish(res)
            except GLib.Error:
                return
            if gfile is None or not gfile.get_path():
                return
            target = Path(gfile.get_path())
            if target.suffix.lower() == ".gpg":
                self._ask_gpg_password(target)
            else:
                self._audit_target(target, password=None)

        dlg.open(self._parent, None, _on_chosen)

    def _ask_gpg_password(self, target: Path) -> None:
        dlg = Adw.AlertDialog(
            heading=t("audit.gpg_title"),
            body=t("audit.gpg_body", name=target.name),
        )
        entry = Gtk.PasswordEntry()
        entry.set_show_peek_icon(True)
        dlg.set_extra_child(entry)
        dlg.add_response("cancel", t("dialog.cancel"))
        dlg.add_response("open", t("audit.gpg_decrypt_btn"))
        dlg.set_response_appearance("open", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("open")

        def _on_resp(_d: Adw.AlertDialog, resp: str) -> None:
            if resp == "open":
                self._audit_target(target, password=entry.get_text())

        dlg.connect("response", _on_resp)
        dlg.present(self._parent)

    def _audit_target(self, target: Path, password: str | None) -> None:
        secret_words = {w.word for w in self._state.words} if self._state.words else None
        self._loaded_bundle_files.clear()
        self._refresh_bundle_bar()
        self._start_pulse()

        def _work() -> tuple[list[str], dict[str, bytes]]:
            if target.suffix.lower() in {".gpg", ".zip"}:
                lines, files_map = exporter.audit_and_extract_bundle(
                    target,
                    password=password,
                    known_secret_words=secret_words,
                )
                lines.append(t("audit.loaded_count", count=len(files_map)))
                return lines, files_map
            return (
                exporter.audit_exported_artifact(
                    target,
                    password=password,
                    known_secret_words=secret_words,
                ),
                {},
            )

        def _done(res: tuple[list[str], dict[str, bytes]]) -> None:
            self._stop_pulse()
            lines, files_map = res
            self._loaded_bundle_files = files_map
            self._set_output("\n".join(lines))
            self._refresh_bundle_bar()
            self._on_toast(t("audit.done_toast", name=target.name))

        def _fail(exc: Exception) -> None:
            self._stop_pulse()
            self._loaded_bundle_files.clear()
            self._refresh_bundle_bar()
            self._set_output(t("recovery.audit_error", exc=exc))

        self._run_async(t("recovery.auditing_progress"), _work, _done, _fail)

    def _on_extract_selected(self) -> None:
        item = self._bundle_dropdown.get_selected_item()
        if item is None:
            return
        name = item.get_string()
        if name not in self._loaded_bundle_files:
            return
        dest = self._state.export_dir / name
        dest.write_bytes(self._loaded_bundle_files[name])
        self._on_toast(t("recovery.extracted_one_toast", name=dest.name))

    def _on_extract_all(self) -> None:
        if not self._loaded_bundle_files:
            return
        dlg = Gtk.FileDialog(title=t("recovery.extract_all_title"))
        dlg.set_initial_folder(Gio.File.new_for_path(str(self._state.export_dir)))

        def _on_folder(source: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
            try:
                folder = source.select_folder_finish(res)
            except GLib.Error:
                return
            if folder is None or not folder.get_path():
                return
            outdir = Path(folder.get_path())
            for fname, data in self._loaded_bundle_files.items():
                (outdir / fname).write_bytes(data)
            self._on_toast(
                t(
                    "recovery.extracted_all_toast",
                    count=len(self._loaded_bundle_files),
                    outdir=outdir,
                )
            )

        dlg.select_folder(self._parent, None, _on_folder)
