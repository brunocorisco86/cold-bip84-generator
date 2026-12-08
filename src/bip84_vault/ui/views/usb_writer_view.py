"""Aba Gravar em USB/Disco: gravação discreta e redundante (1–10 cópias) em mídia removível."""

from __future__ import annotations

import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from bip84_vault import exporter, usb_writer
from bip84_vault.i18n import t
from bip84_vault.ui._gtk import Gio, GLib, Gtk
from bip84_vault.ui.state import VaultState

RunAsyncFn = Callable[
    [str, Callable[[], Any], Callable[[Any], None], Callable[[Exception], None] | None],
    None,
]


class UsbWriterView(Gtk.Box):
    """Aba de gravação segura em USB/disco removível com verificação SHA-256 pós-sync."""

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
        self._devices: list[usb_writer.RemovableDevice] = []
        self._manual_mountpoint: Path | None = None
        self._selected_bundle_path: Path | None = None
        self._pulse_id: int | None = None

        self._build_device_card()
        self._build_folder_card()
        self._build_source_card()

        self._progress = Gtk.ProgressBar()
        self._progress.set_visible(False)
        self.append(self._progress)

        self._build_output_card()
        self._refresh_devices()

    # ------------------------------------------------------------------
    # Construção dos cards
    # ------------------------------------------------------------------
    def _build_device_card(self) -> None:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("vault-card")
        self.append(card)

        heading = Gtk.Label(label=t("usb.device_heading"), xalign=0.0)
        heading.add_css_class("section-heading")
        card.append(heading)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        card.append(row)

        self._dev_dropdown = Gtk.DropDown.new_from_strings([t("usb.no_devices")])
        self._dev_dropdown.set_hexpand(True)
        self._dev_dropdown.connect("notify::selected", lambda _d, _p: self._update_device_status())
        row.append(self._dev_dropdown)

        self._mount_btn = Gtk.Button(label=t("usb.mount_btn"))
        self._mount_btn.set_visible(False)
        self._mount_btn.connect("clicked", lambda _b: self._on_mount_device())
        row.append(self._mount_btn)

        self._refresh_btn = Gtk.Button(label=t("usb.refresh_btn"))
        self._refresh_btn.connect("clicked", lambda _b: self._refresh_devices())
        row.append(self._refresh_btn)

        self._choose_folder_btn = Gtk.Button(label=t("usb.choose_folder_btn"))
        self._choose_folder_btn.connect("clicked", lambda _b: self._on_choose_folder())
        row.append(self._choose_folder_btn)

        self._dev_status_lbl = Gtk.Label(label=t("usb.no_devices"), xalign=0.0)
        self._dev_status_lbl.set_wrap(True)
        self._dev_status_lbl.add_css_class("dim-label")
        card.append(self._dev_status_lbl)

    def _build_folder_card(self) -> None:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("vault-card")
        self.append(card)

        heading = Gtk.Label(label=t("usb.folder_heading"), xalign=0.0)
        heading.add_css_class("section-heading")
        card.append(heading)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        card.append(row)

        row.append(Gtk.Label(label=t("usb.folder_label")))
        self._folder_entry = Gtk.Entry()
        self._folder_entry.set_hexpand(True)
        self._folder_entry.add_css_class("mono")
        self._folder_entry.set_text(usb_writer.default_timestamp_folder_name())
        row.append(self._folder_entry)

        ts_btn = Gtk.Button(label=t("usb.new_timestamp_btn"))
        ts_btn.connect(
            "clicked",
            lambda _b: self._folder_entry.set_text(usb_writer.default_timestamp_folder_name()),
        )
        row.append(ts_btn)

        hint = Gtk.Label(label=t("usb.folder_hint"), xalign=0.0)
        hint.add_css_class("dim-label")
        hint.set_wrap(True)
        card.append(hint)

    def _build_source_card(self) -> None:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("vault-card")
        self.append(card)

        heading = Gtk.Label(label=t("usb.source_heading"), xalign=0.0)
        heading.add_css_class("section-heading")
        card.append(heading)

        self._wallet_status_lbl = Gtk.Label(label=t("usb.source_no_wallet"), xalign=0.0)
        self._wallet_status_lbl.set_wrap(True)
        card.append(self._wallet_status_lbl)

        mode_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        card.append(mode_row)

        self._mode_active_rb = Gtk.CheckButton(label=t("usb.source_mode_active"))
        self._mode_file_rb = Gtk.CheckButton(
            label=t("usb.source_mode_file"), group=self._mode_active_rb
        )
        self._mode_active_rb.connect("toggled", lambda _b: self._sync_source_controls())
        self._mode_file_rb.connect("toggled", lambda _b: self._sync_source_controls())
        mode_row.append(self._mode_active_rb)
        mode_row.append(self._mode_file_rb)

        # Opções quando usar carteira ativa
        self._active_opts_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        card.append(self._active_opts_box)

        enc_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._active_opts_box.append(enc_row)

        self._encrypt_switch = Gtk.Switch()
        self._encrypt_switch.set_active(True)
        self._encrypt_switch.connect("notify::active", lambda _s, _p: self._sync_source_controls())
        enc_row.append(self._encrypt_switch)
        enc_row.append(Gtk.Label(label=t("usb.encrypt_switch"), xalign=0.0))

        self._pwd_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._active_opts_box.append(self._pwd_box)

        self._pwd_entry = Gtk.PasswordEntry(placeholder_text=t("usb.password_placeholder"))
        self._pwd_entry.set_show_peek_icon(True)
        self._pwd_entry.set_hexpand(True)
        self._pwd_box.append(self._pwd_entry)

        self._pwd_confirm = Gtk.PasswordEntry(
            placeholder_text=t("usb.password_confirm_placeholder")
        )
        self._pwd_confirm.set_show_peek_icon(True)
        self._pwd_confirm.set_hexpand(True)
        self._pwd_box.append(self._pwd_confirm)

        extras_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self._active_opts_box.append(extras_row)

        self._include_zprv_cb = Gtk.CheckButton(label=t("usb.include_zprv"))
        self._include_pass_cb = Gtk.CheckButton(label=t("usb.include_passphrase"))
        extras_row.append(self._include_zprv_cb)
        extras_row.append(self._include_pass_cb)

        # Opções quando escolher pacote já existente
        self._file_opts_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        card.append(self._file_opts_box)

        pick_btn = Gtk.Button(label=t("usb.pick_bundle_btn"))
        pick_btn.connect("clicked", lambda _b: self._on_pick_bundle())
        self._file_opts_box.append(pick_btn)

        self._picked_file_lbl = Gtk.Label(label=t("usb.no_bundle_selected"), xalign=0.0)
        self._picked_file_lbl.set_hexpand(True)
        self._picked_file_lbl.add_css_class("mono-sm")
        self._file_opts_box.append(self._picked_file_lbl)

        # Linha inferior: Cópias (1..10) + Botão Gravar
        action_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        card.append(action_row)

        action_row.append(Gtk.Label(label=t("usb.copies_label")))
        self._copies_spin = Gtk.SpinButton.new_with_range(1, 10, 1)
        self._copies_spin.set_value(3)
        action_row.append(self._copies_spin)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        action_row.append(spacer)

        self._write_btn = Gtk.Button(label=t("usb.write_btn"))
        self._write_btn.add_css_class("suggested-action")
        self._write_btn.connect("clicked", lambda _b: self._on_write_clicked())
        action_row.append(self._write_btn)

    def _build_output_card(self) -> None:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        card.add_css_class("vault-card")
        card.set_vexpand(True)
        self.append(card)

        heading = Gtk.Label(label=t("usb.output_heading"), xalign=0.0)
        heading.add_css_class("section-heading")
        card.append(heading)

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
        card.append(scroll)

    # ------------------------------------------------------------------
    # Sincronização de estado & UI
    # ------------------------------------------------------------------
    def sync(self, state: VaultState, *, busy: bool = False) -> None:
        self._state = state
        if state.has_secrets and state.wallet is not None:
            self._wallet_status_lbl.set_text(
                t(
                    "usb.source_active_wallet",
                    fp=state.wallet.master_fingerprint,
                    count=len(state.words),
                )
            )
            self._mode_active_rb.set_sensitive(True)
            if not self._mode_file_rb.get_active():
                self._mode_active_rb.set_active(True)
        else:
            self._wallet_status_lbl.set_text(t("usb.source_no_wallet"))
            self._mode_active_rb.set_sensitive(False)
            self._mode_file_rb.set_active(True)

        self._include_pass_cb.set_visible(state.has_passphrase)
        self._write_btn.set_sensitive(not busy)
        self._refresh_btn.set_sensitive(not busy)
        self._choose_folder_btn.set_sensitive(not busy)
        self._mount_btn.set_sensitive(not busy)
        self._sync_source_controls()

    def _sync_source_controls(self) -> None:
        use_active = self._mode_active_rb.get_active() and self._state.has_secrets
        self._active_opts_box.set_visible(use_active)
        self._file_opts_box.set_visible(not use_active)
        enc = self._encrypt_switch.get_active()
        self._pwd_box.set_visible(use_active and enc)
        self._include_pass_cb.set_sensitive(use_active and enc and self._state.has_passphrase)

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

    # ------------------------------------------------------------------
    # Dispositivos removíveis
    # ------------------------------------------------------------------
    def _selected_device(self) -> usb_writer.RemovableDevice | None:
        idx = self._dev_dropdown.get_selected()
        if 0 <= idx < len(self._devices):
            return self._devices[idx]
        return None

    def _refresh_devices(self, select_dev_path: str | None = None) -> None:
        self._manual_mountpoint = None
        self._devices = usb_writer.list_removable_devices()
        if not self._devices:
            self._dev_dropdown.set_model(Gtk.StringList.new([t("usb.no_devices")]))
            self._update_device_status()
            return

        labels = [
            f"{d.dev_path} — {d.model} ({usb_writer.format_size(d.size_bytes)})"
            for d in self._devices
        ]
        self._dev_dropdown.set_model(Gtk.StringList.new(labels))
        if select_dev_path:
            for i, d in enumerate(self._devices):
                if d.dev_path == select_dev_path:
                    self._dev_dropdown.set_selected(i)
                    break
        self._update_device_status()

    def _update_device_status(self) -> None:
        if self._manual_mountpoint is not None:
            is_empty, count = usb_writer.inspect_volume_empty(self._manual_mountpoint)
            self._mount_btn.set_visible(False)
            self._dev_status_lbl.set_text(
                t(
                    "usb.manual_folder_status",
                    path=self._manual_mountpoint,
                    state=t("usb.manual_empty") if is_empty else t("usb.manual_items", count=count),
                )
            )
            return

        dev = self._selected_device()
        if dev is None:
            self._dev_status_lbl.set_text(t("usb.no_devices"))
            self._mount_btn.set_visible(False)
            return

        size_str = usb_writer.format_size(dev.size_bytes)
        if dev.mountpoint is None:
            self._dev_status_lbl.set_text(t("usb.status_unmounted", fs=dev.fstype, size=size_str))
            self._mount_btn.set_visible(True)
            return

        self._mount_btn.set_visible(False)
        if dev.is_empty:
            self._dev_status_lbl.set_text(t("usb.status_empty", fs=dev.fstype, size=size_str))
        else:
            self._dev_status_lbl.set_text(
                t(
                    "usb.status_nonempty",
                    count=dev.item_count,
                    fs=dev.fstype,
                    size=size_str,
                )
            )

    def _on_mount_device(self) -> None:
        dev = self._selected_device()
        if dev is None:
            return
        self._start_pulse()

        def _work() -> Path:
            return usb_writer.mount_device(dev.dev_path)

        def _done(mp: Path) -> None:
            self._stop_pulse()
            if self._manual_mountpoint is not None:
                self._update_device_status()
            elif dev is not None:
                self._refresh_devices(select_dev_path=dev.dev_path)
            self._on_toast(t("usb.mounted_toast", path=mp))

        def _fail(exc: Exception) -> None:
            self._stop_pulse()
            self._set_output(t("usb.error_log", exc=exc))

        self._run_async(t("usb.mounting_progress", dev=dev.dev_path), _work, _done, _fail)

    def _on_choose_folder(self) -> None:
        dlg = Gtk.FileDialog(title=t("usb.choose_folder_dialog"))

        def _on_folder(source: Gtk.FileDialog, res: Any) -> None:
            try:
                folder = source.select_folder_finish(res)
            except GLib.Error:
                return
            if folder is None or not folder.get_path():
                return
            self._manual_mountpoint = Path(folder.get_path())
            self._update_device_status()

        dlg.select_folder(self._parent, None, _on_folder)

    # ------------------------------------------------------------------
    # Seleção de pacote existente & Gravação redundante
    # ------------------------------------------------------------------
    def _on_pick_bundle(self) -> None:
        dlg = Gtk.FileDialog(title=t("usb.pick_dialog_title"))
        dlg.set_initial_folder(Gio.File.new_for_path(str(self._state.export_dir)))

        def _on_chosen(source: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
            try:
                gfile = source.open_finish(res)
            except GLib.Error:
                return
            if gfile is None or not gfile.get_path():
                return
            self._selected_bundle_path = Path(gfile.get_path())
            self._picked_file_lbl.set_text(self._selected_bundle_path.name)

        dlg.open(self._parent, None, _on_chosen)

    def _on_write_clicked(self) -> None:
        dev = self._selected_device()
        mountpoint = self._manual_mountpoint or (dev.mountpoint if dev is not None else None)
        if mountpoint is None:
            self._set_output(t("usb.error_log", exc=t("usb.err_no_device")))
            return

        use_active = self._mode_active_rb.get_active() and self._state.has_secrets
        copies = int(self._copies_spin.get_value())
        folder_name = self._folder_entry.get_text().strip()

        if use_active:
            wallet = self._state.wallet
            words = list(self._state.words)
            if wallet is None or not words:
                self._set_output(t("usb.error_log", exc=t("usb.err_no_bundle")))
                return
            encrypt = self._encrypt_switch.get_active()
            pwd: str | None = None
            if encrypt:
                p1 = self._pwd_entry.get_text()
                p2 = self._pwd_confirm.get_text()
                if not p1 or not p2:
                    self._set_output(t("usb.error_log", exc=t("usb.err_password_required")))
                    return
                if p1 != p2:
                    self._set_output(t("usb.error_log", exc=t("usb.err_password_mismatch")))
                    return
                pwd = p1

            account_zprv = (
                self._state.current_account_zprv() if self._include_zprv_cb.get_active() else None
            )
            account_pass = (
                self._state.current_passphrase()
                if (pwd and self._include_pass_cb.get_active())
                else None
            )
            has_pass = self._state.has_passphrase
            metrics = self._state.metrics

            def _work() -> usb_writer.UsbWriteResult:
                with tempfile.TemporaryDirectory() as tmp:
                    bundle = exporter.export_cold_bundle(
                        wallet,
                        words,
                        passphrase_enabled=has_pass,
                        outdir=Path(tmp),
                        bundle_password=pwd,
                        account_zprv=account_zprv,
                        account_passphrase=account_pass,
                        metrics=metrics,
                    )
                    return usb_writer.write_redundant_copies(
                        bundle, mountpoint, copies=copies, folder_name=folder_name
                    )

        else:
            bundle_path = self._selected_bundle_path
            if bundle_path is None or not bundle_path.is_file():
                self._set_output(t("usb.error_log", exc=t("usb.err_no_bundle")))
                return

            def _work() -> usb_writer.UsbWriteResult:
                return usb_writer.write_redundant_copies(
                    bundle_path, mountpoint, copies=copies, folder_name=folder_name
                )

        self._start_pulse()

        def _done(res: usb_writer.UsbWriteResult) -> None:
            self._stop_pulse()
            files_txt = "\n".join(f"  - {p.name} (SHA-256 OK)" for p in res.copy_paths)
            self._set_output(
                t(
                    "usb.log_success",
                    target=res.target_dir,
                    verified=res.copies_verified,
                    requested=res.copies_requested,
                    sha256=res.bundle_sha256,
                    files=files_txt,
                    checksums=res.checksums_path.name,
                )
            )
            if self._manual_mountpoint is not None:
                self._update_device_status()
            elif dev is not None:
                self._refresh_devices(select_dev_path=dev.dev_path)
            self._on_toast(t("usb.written_toast", count=res.copies_verified))

        def _fail(exc: Exception) -> None:
            self._stop_pulse()
            self._set_output(t("usb.error_log", exc=exc))

        self._run_async(t("usb.writing_progress", copies=copies), _work, _done, _fail)
