"""4ª Aba GTK4: Auditoria de Exposição Quântica & Reuso de Endereços (BL-1905)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from bip84_vault import crypto_engine, exporter, quantum_audit
from bip84_vault.i18n import t
from bip84_vault.quantum_audit import (
    AddressSnapshot,
    QuantumAuditResult,
    QuantumRiskState,
    classify_address,
)
from bip84_vault.ui._gtk import Adw, Gdk, Gio, GLib, Gtk
from bip84_vault.ui.state import VaultState
from bip84_vault.wallet_metrics import ZpubEntropyMetrics

RunAsyncFn = Callable[
    [str, Callable[[], Any], Callable[[Any], None], Callable[[Exception], None] | None],
    None,
]


class QuantumAuditView(Gtk.Box):
    """Aba interativa para auditar exposição quântica, entropia da zpub e migração."""

    def __init__(
        self,
        *,
        parent_window: Gtk.Window,
        state: VaultState,
        run_async: RunAsyncFn,
        on_toast: Callable[[str], None],
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.set_margin_top(12)
        self.set_margin_bottom(12)
        self.set_margin_start(16)
        self.set_margin_end(16)

        self._parent = parent_window
        self._state = state
        self._run_async = run_async
        self._on_toast = on_toast
        self._result: QuantumAuditResult | None = None
        self._active_filter: QuantumRiskState | None = None
        self._led_timer_id: int | None = None
        self._led_toggle = False
        self._live_rows: dict[tuple[int, int], tuple[Gtk.Box, Gtk.Label, Gtk.Label]] = {}

        # Tarja vermelha persistente de Ambiente Quente (Conectado)
        hot_banner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        hot_banner.add_css_class("hot-area-bar")
        hot_lbl = Gtk.Label(label=t("quantum.hot_banner"), xalign=0.0, wrap=True)
        hot_lbl.set_hexpand(True)
        hot_banner.append(hot_lbl)
        self.append(hot_banner)

        # Card 1: Entrada Pública (zpub / Esplora / Tor / GPG)
        in_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        in_card.add_css_class("vault-card")
        self.append(in_card)

        in_title = Gtk.Label(label=t("quantum.input_heading"), xalign=0.0)
        in_title.add_css_class("section-heading")
        in_card.append(in_title)

        self._zpub_entry = Gtk.Entry()
        self._zpub_entry.set_placeholder_text(t("quantum.zpub_placeholder"))
        self._zpub_entry.add_css_class("mono")
        in_card.append(self._zpub_entry)

        api_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        in_card.append(api_row)

        self._api_entry = Gtk.Entry()
        self._api_entry.set_text("https://mempool.space/api")
        self._api_entry.set_placeholder_text(t("quantum.api_url_placeholder"))
        self._api_entry.add_css_class("mono")
        self._api_entry.set_hexpand(True)
        api_row.append(self._api_entry)

        self._tor_switch = Gtk.Switch()
        self._tor_switch.set_valign(Gtk.Align.CENTER)
        api_row.append(self._tor_switch)
        api_row.append(Gtk.Label(label=t("quantum.tor_switch"), xalign=0.0))

        api_row.append(Gtk.Label(label=t("quantum.count_per_branch_label"), xalign=0.0))
        self._count_spin = Gtk.SpinButton.new_with_range(10, 500, 10)
        self._count_spin.set_value(50)
        self._count_spin.set_digits(0)
        self._count_spin.set_valign(Gtk.Align.CENTER)
        api_row.append(self._count_spin)

        gpg_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        in_card.append(gpg_row)

        self._gpg_switch = Gtk.Switch()
        self._gpg_switch.set_valign(Gtk.Align.CENTER)
        gpg_row.append(self._gpg_switch)
        gpg_row.append(Gtk.Label(label=t("quantum.gpg_switch"), xalign=0.0))

        self._gpg_pass = Gtk.PasswordEntry(placeholder_text=t("quantum.gpg_placeholder"))
        self._gpg_pass.set_show_peek_icon(True)
        self._gpg_pass.set_hexpand(True)
        gpg_row.append(self._gpg_pass)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        in_card.append(btn_row)

        self._fetch_btn = Gtk.Button(label=t("quantum.fetch_online_btn"))
        self._fetch_btn.add_css_class("suggested-action")
        self._fetch_btn.connect("clicked", lambda _b: self._on_fetch_online_zpub())
        btn_row.append(self._fetch_btn)

        import_watch_btn = Gtk.Button(label=t("quantum.import_watch_btn"))
        import_watch_btn.connect("clicked", lambda _b: self._on_pick_watch_only())
        btn_row.append(import_watch_btn)

        export_query_btn = Gtk.Button(label=t("quantum.export_query_btn"))
        export_query_btn.connect("clicked", lambda _b: self._on_export_watch_query())
        btn_row.append(export_query_btn)

        import_snap_btn = Gtk.Button(label=t("quantum.import_snapshot_btn"))
        import_snap_btn.connect("clicked", lambda _b: self._on_pick_snapshot())
        btn_row.append(import_snap_btn)

        export_rep_btn = Gtk.Button(label=t("quantum.export_report_btn"))
        export_rep_btn.connect("clicked", lambda _b: self._on_export_report())
        btn_row.append(export_rep_btn)

        # Barra de progresso + LED piscante + status em tempo real
        prog_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        in_card.append(prog_row)

        self._led = Gtk.Box()
        self._led.set_size_request(14, 14)
        self._led.set_valign(Gtk.Align.CENTER)
        self._led.add_css_class("status-led")
        self._led.add_css_class("status-led-idle")
        prog_row.append(self._led)

        self._status_lbl = Gtk.Label(label=t("quantum.status_ready"), xalign=0.0, wrap=True)
        self._status_lbl.add_css_class("dim-label")
        self._status_lbl.set_hexpand(True)
        prog_row.append(self._status_lbl)

        self._progress = Gtk.ProgressBar()
        self._progress.set_show_text(True)
        self._progress.set_fraction(0.0)
        self._progress.set_visible(False)
        in_card.append(self._progress)

        legend_lbl = Gtk.Label(label=t("quantum.legend"), xalign=0.0, wrap=True)
        legend_lbl.add_css_class("dim-label")
        in_card.append(legend_lbl)

        # Card de Saúde da Entropia da zpub (50 + 50 endereços)
        self._entropy_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self._entropy_card.add_css_class("vault-card")
        self._entropy_card.set_visible(False)
        self.append(self._entropy_card)

        ent_title = Gtk.Label(label=t("quantum.entropy_heading"), xalign=0.0)
        ent_title.add_css_class("section-heading")
        self._entropy_card.append(ent_title)

        self._entropy_lbl = Gtk.Label(label="—", xalign=0.0, wrap=True)
        self._entropy_lbl.add_css_class("health-banner")
        self._entropy_lbl.add_css_class("health-idle")
        self._entropy_card.append(self._entropy_lbl)

        # Cards de KPIs
        kpi_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        kpi_row.set_homogeneous(True)
        self.append(kpi_row)

        self._kpi_score_val = self._make_kpi_card(kpi_row, t("quantum.kpi_score"), "—")
        self._kpi_exposed_val = self._make_kpi_card(kpi_row, t("quantum.kpi_exposed"), "—")
        self._kpi_protected_val = self._make_kpi_card(kpi_row, t("quantum.kpi_protected"), "—")
        self._kpi_reused_val = self._make_kpi_card(kpi_row, t("quantum.kpi_reused"), "—")

        # Card de Sugestões de Migração para Endereços Virgens
        mig_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        mig_card.add_css_class("vault-card")
        self.append(mig_card)

        mig_title = Gtk.Label(label=t("quantum.migration_heading"), xalign=0.0)
        mig_title.add_css_class("section-heading")
        mig_card.append(mig_title)

        mig_scroll = Gtk.ScrolledWindow()
        mig_scroll.set_min_content_height(90)
        mig_scroll.set_max_content_height(150)
        self._mig_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        mig_scroll.set_child(self._mig_list)
        mig_card.append(mig_scroll)

        # Card de Tabela Filtrável / Streaming 50+50
        tbl_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        tbl_card.add_css_class("vault-card")
        tbl_card.set_vexpand(True)
        self.append(tbl_card)

        hdr_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        tbl_card.append(hdr_row)
        tbl_title = Gtk.Label(label=t("quantum.table_heading"), xalign=0.0)
        tbl_title.add_css_class("section-heading")
        tbl_title.set_hexpand(True)
        hdr_row.append(tbl_title)

        self._filter_btns: dict[QuantumRiskState | None, Gtk.ToggleButton] = {}
        for st_key, i18n_key in (
            (None, "quantum.filter_all"),
            (QuantumRiskState.CRITICAL, "quantum.filter_critical"),
            (QuantumRiskState.EXPOSED_EMPTY, "quantum.filter_exposed"),
            (QuantumRiskState.PROTECTED, "quantum.filter_protected"),
            (QuantumRiskState.VIRGIN, "quantum.filter_virgin"),
        ):
            btn = Gtk.ToggleButton(label=t(i18n_key, count=0))
            btn.set_active(st_key is None)
            btn.connect("toggled", self._on_filter_toggled, st_key)
            hdr_row.append(btn)
            self._filter_btns[st_key] = btn

        self._tbl_scroll = Gtk.ScrolledWindow()
        self._tbl_scroll.set_vexpand(True)
        self._addr_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        self._tbl_scroll.set_child(self._addr_list)
        tbl_card.append(self._tbl_scroll)

    # ------------------------------------------------------------------
    # Helpers de UI & LED
    # ------------------------------------------------------------------
    @staticmethod
    def _make_kpi_card(parent: Gtk.Box, title: str, initial: str) -> Gtk.Label:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        card.add_css_class("vault-card")
        lbl = Gtk.Label(label=title, xalign=0.0)
        lbl.add_css_class("dim-label")
        val = Gtk.Label(label=initial, xalign=0.0)
        val.add_css_class("title-3")
        val.add_css_class("mono")
        card.append(lbl)
        card.append(val)
        parent.append(card)
        return val

    def _set_led_mode(self, mode: str) -> None:
        """Controla LED: 'idle', 'blink', 'ok', 'error'."""
        if self._led_timer_id is not None:
            GLib.source_remove(self._led_timer_id)
            self._led_timer_id = None
        for cls in ("status-led-idle", "status-led-green", "status-led-red"):
            self._led.remove_css_class(cls)

        if mode == "idle":
            self._led.add_css_class("status-led-idle")
        elif mode == "ok":
            self._led.add_css_class("status-led-green")
        elif mode == "error":
            self._led.add_css_class("status-led-red")
        elif mode == "blink":
            self._led_toggle = False
            self._led.add_css_class("status-led-green")

            def _tick() -> bool:
                self._led_toggle = not self._led_toggle
                self._led.remove_css_class("status-led-green")
                self._led.remove_css_class("status-led-red")
                self._led.add_css_class(
                    "status-led-red" if self._led_toggle else "status-led-green"
                )
                return True

            self._led_timer_id = GLib.timeout_add(260, _tick)

    def _show_error(self, msg: str) -> None:
        dlg = Adw.AlertDialog(heading=t("error.title"), body=msg)
        dlg.add_response("ok", t("dialog.ok"))
        dlg.present(self._parent)

    def _prompt_gpg_passphrase(self, filename: str, on_done: Callable[[str], None]) -> None:
        dlg = Adw.AlertDialog(
            heading=t("quantum.gpg_prompt_title"),
            body=t("quantum.gpg_prompt_body", name=filename),
        )
        entry = Gtk.PasswordEntry()
        entry.set_show_peek_icon(True)
        dlg.set_extra_child(entry)
        dlg.add_response("cancel", t("dialog.cancel"))
        dlg.add_response("ok", t("dialog.ok"))
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)

        def _resp(_d: Adw.AlertDialog, resp: str) -> None:
            if resp == "ok":
                on_done(entry.get_text())

        dlg.connect("response", _resp)
        dlg.present(self._parent)

    def _effective_gpg_passphrase(self) -> str | None:
        if self._gpg_switch.get_active():
            pw = self._gpg_pass.get_text()
            return pw if pw else None
        return None

    def _copy_address(self, addr: str) -> None:
        display = Gdk.Display.get_default()
        if display is not None:
            display.get_clipboard().set(addr)
        self._on_toast(t("quantum.copied_virgin_toast", addr=addr))

    def _render_zpub_entropy(self, metrics: ZpubEntropyMetrics) -> None:
        self._entropy_card.set_visible(True)
        for cls in ("health-idle", "health-good", "health-warn", "health-danger"):
            self._entropy_lbl.remove_css_class(cls)
        if metrics.status == "SAUDÁVEL":
            self._entropy_lbl.add_css_class("health-good")
        elif metrics.status == "ATENÇÃO":
            self._entropy_lbl.add_css_class("health-warn")
        else:
            self._entropy_lbl.add_css_class("health-danger")

        s = metrics.address_summary
        self._entropy_lbl.set_label(
            t(
                "quantum.entropy_banner",
                score=metrics.overall_score,
                status=metrics.status,
                m5=metrics.m5_pubkey_naf,
                m6=metrics.m6_group_dispersion,
                count=s.evaluated_count,
                mean=s.mean_naf_score,
                min=s.min_naf_score,
                max=s.max_naf_score,
                healthy=s.healthy_ratio_pct,
            )
        )

    # ------------------------------------------------------------------
    # Consulta Interativa 50+50 (1 a 1 com parada em 3 vazios)
    # ------------------------------------------------------------------
    @staticmethod
    def _find_watch_fetch_script() -> Path | None:
        here = Path(__file__).resolve()
        for parent in here.parents:
            cand = parent / "tools" / "seedaegis-watch-fetch.py"
            if cand.is_file():
                return cand
        return None

    @staticmethod
    def _format_coins_utxos(
        path: str, address: str, balance_sats: int, utxo_count: int, spent_count: int
    ) -> str:
        btc = balance_sats / 100_000_000
        utxo_word = "UTXO" if utxo_count == 1 else "UTXOs"
        return (
            f"{path or '-':16s}  {address}  {btc:.8f} BTC ({balance_sats:,} sats) · "
            f"{utxo_count} {utxo_word} · spent={spent_count}"
        )

    def _scroll_to_row(self, row: Gtk.Box) -> None:
        vadj = self._tbl_scroll.get_vadjustment()
        if vadj is None:
            return
        ok, rect = row.compute_bounds(self._addr_list)
        if not ok:
            return
        y = float(rect.origin.y)
        page = float(vadj.get_page_size())
        upper = float(vadj.get_upper())
        target = max(0.0, min(y - page * 0.35, max(0.0, upper - page)))
        vadj.set_value(target)

    def _build_address_row(
        self, branch: int, status_text: str, detail_text: str
    ) -> tuple[Gtk.Box, Gtk.Label, Gtk.Label]:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.add_css_class("addr-row")
        row.add_css_class("addr-branch-recv" if branch == 0 else "addr-branch-chg")

        tag_lbl = Gtk.Label(
            label=t("quantum.tag_recv") if branch == 0 else t("quantum.tag_chg"),
            xalign=0.0,
        )
        tag_lbl.add_css_class("branch-tag-recv" if branch == 0 else "branch-tag-chg")
        tag_lbl.set_size_request(110, -1)

        st_lbl = Gtk.Label(label=status_text, xalign=0.0)
        st_lbl.set_size_request(130, -1)

        detail_lbl = Gtk.Label(label=detail_text, xalign=0.0)
        detail_lbl.add_css_class("mono")
        detail_lbl.set_selectable(True)
        detail_lbl.set_hexpand(True)

        row.append(tag_lbl)
        row.append(st_lbl)
        row.append(detail_lbl)
        return row, st_lbl, detail_lbl

    def _populate_pending_50_50(
        self, recv: list[crypto_engine.Address], chg: list[crypto_engine.Address]
    ) -> None:
        self._clear_box(self._addr_list)
        self._live_rows.clear()
        pending_txt = t("quantum.state_pending")
        for branch, addrs in ((0, recv), (1, chg)):
            for a in addrs:
                row, st_lbl, detail_lbl = self._build_address_row(
                    branch, pending_txt, f"{a.path:16s}  {a.address}"
                )
                self._addr_list.append(row)
                self._live_rows[(branch, a.index)] = (row, st_lbl, detail_lbl)

    def _on_fetch_online_zpub(self) -> None:
        zpub = self._zpub_entry.get_text().strip()
        if not zpub:
            self._show_error(t("quantum.err_need_zpub"))
            return
        per_branch = int(self._count_spin.get_value())
        try:
            self._status_lbl.set_label(t("quantum.progress_deriving"))
            info, recv, chg, z_metrics = crypto_engine.derive_zpub_addresses_with_metrics(
                zpub, count_per_branch=per_branch
            )
        except Exception as exc:
            self._set_led_mode("error")
            self._show_error(str(exc))
            return

        script = self._find_watch_fetch_script()
        if script is None:
            self._set_led_mode("error")
            self._show_error("Utilitário tools/seedaegis-watch-fetch.py não encontrado.")
            return

        self._render_zpub_entropy(z_metrics)
        self._populate_pending_50_50(recv, chg)

        api_url = self._api_entry.get_text().strip() or "https://mempool.space/api"
        use_tor = self._tor_switch.get_active()
        total_slots = len(recv) + len(chg)

        self._fetch_btn.set_sensitive(False)
        self._progress.set_visible(True)
        self._progress.set_fraction(0.0)
        self._set_led_mode("blink")
        self._status_lbl.remove_css_class("warning")
        self._status_lbl.add_css_class("dim-label")
        self._status_lbl.set_label(t("quantum.fetching_progress"))

        state_badges = {
            QuantumRiskState.CRITICAL: "🔴 CRITICAL",
            QuantumRiskState.EXPOSED_EMPTY: "🟡 EXPOSED",
            QuantumRiskState.PROTECTED: "🟢 PROTECTED",
            QuantumRiskState.VIRGIN: "⚪ VIRGIN",
        }

        def _handle_event(ev: dict[str, Any], collected: list[AddressSnapshot]) -> None:
            kind = ev.get("event")
            if kind == "checking":
                br = int(ev["branch"])
                idx = int(ev["index"])
                entry = self._live_rows.get((br, idx))
                if entry is not None:
                    row, st_lbl, _ = entry
                    row.add_css_class("addr-row-active")
                    st_lbl.set_label(t("quantum.state_checking"))
                    self._scroll_to_row(row)
                br_lbl = t("quantum.branch_recv") if br == 0 else t("quantum.branch_chg")
                self._status_lbl.set_label(
                    t(
                        "quantum.progress_checking",
                        branch=br_lbl,
                        idx=idx,
                        done=len(collected),
                        total=total_slots,
                        empty=0,
                    )
                )
            elif kind == "result":
                raw_e = ev["entry"]
                snap = AddressSnapshot(
                    address=str(raw_e["address"]),
                    path=str(raw_e.get("path", "")),
                    branch=int(raw_e.get("branch", 0)),
                    index=int(raw_e.get("index", 0)),
                    balance_sats=int(raw_e.get("balance_sats", 0)),
                    funded_txo_count=int(raw_e.get("funded_txo_count", 0)),
                    spent_txo_count=int(raw_e.get("spent_txo_count", 0)),
                    tx_count=int(raw_e.get("tx_count", 0)),
                    utxo_count=(
                        int(raw_e["utxo_count"])
                        if "utxo_count" in raw_e
                        else max(
                            0,
                            int(raw_e.get("funded_txo_count", 0))
                            - int(raw_e.get("spent_txo_count", 0)),
                        )
                    ),
                )
                collected.append(snap)
                qstate = classify_address(snap)
                entry = self._live_rows.get((snap.branch, snap.index))
                if entry is not None:
                    row, st_lbl, detail_lbl = entry
                    row.remove_css_class("addr-row-active")
                    st_lbl.set_label(state_badges[qstate])
                    detail_lbl.set_label(
                        self._format_coins_utxos(
                            snap.path,
                            snap.address,
                            snap.balance_sats,
                            snap.active_utxos,
                            snap.spent_txo_count,
                        )
                    )
                self._progress.set_fraction(min(1.0, len(collected) / max(1, total_slots)))
                br_lbl = t("quantum.branch_recv") if snap.branch == 0 else t("quantum.branch_chg")
                self._status_lbl.set_label(
                    t(
                        "quantum.progress_checking",
                        branch=br_lbl,
                        idx=snap.index,
                        done=len(collected),
                        total=total_slots,
                        empty=int(ev.get("consecutive_empty", 0)),
                    )
                )
            elif kind == "branch_switch":
                self._status_lbl.set_label(t("quantum.progress_switch"))

        def _work() -> tuple[QuantumAuditResult, int]:
            collected: list[AddressSnapshot] = []
            with tempfile.TemporaryDirectory() as tmp:
                out_json = Path(tmp) / f"blockchain_snapshot_{info.zpub_fingerprint}.json"
                cmd = [
                    sys.executable,
                    str(script),
                    "--zpub",
                    zpub,
                    "--api-url",
                    api_url,
                    "--max-per-branch",
                    str(per_branch),
                    "--empty-stop",
                    "3",
                    "--delay",
                    "0.05",
                    "--stream",
                    "--output",
                    str(out_json),
                ]
                if use_tor:
                    cmd.append("--tor")
                proc = subprocess.Popen(  # noqa: S603
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                if proc.stdout is None:
                    raise RuntimeError("Falha ao abrir pipe de saída do watch-fetch.")
                for raw_line in proc.stdout:
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        ev = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if ev.get("event") in ("checking", "result", "branch_switch"):
                        GLib.idle_add(lambda e=ev: (_handle_event(e, collected), False)[1])
                stderr_txt = proc.stderr.read() if proc.stderr is not None else ""
                rc = proc.wait()
                if rc != 0 or not out_json.is_file():
                    raise RuntimeError(stderr_txt.strip() or f"exit {rc}")
                zpub_file, fp, fmt, scanned_at, snaps = quantum_audit.load_snapshot_file(out_json)
                res = quantum_audit.audit_snapshots(
                    snaps,
                    zpub=zpub_file or zpub,
                    master_fingerprint=fp or info.zpub_fingerprint,
                    source_format=fmt,
                    scanned_at=scanned_at,
                )
                return res, len(snaps)

        def _done(payload: tuple[QuantumAuditResult, int]) -> None:
            res, checked_count = payload
            self._fetch_btn.set_sensitive(True)
            self._progress.set_fraction(1.0)
            self._set_led_mode("ok")
            pending_txt = t("quantum.state_pending")
            skipped_txt = t("quantum.state_skipped")
            for row, st_lbl, _ in self._live_rows.values():
                row.remove_css_class("addr-row-active")
                if st_lbl.get_label() == pending_txt:
                    st_lbl.set_label(skipped_txt)
            self._apply_result(res, preserve_live_list=True)
            self._status_lbl.set_label(t("quantum.progress_done", checked=checked_count))

        def _err(exc: Exception) -> None:
            self._fetch_btn.set_sensitive(True)
            self._set_led_mode("error")
            self._progress.set_visible(False)
            self._status_lbl.set_label(str(exc))
            self._show_error(str(exc))

        self._run_async(t("quantum.fetching_progress"), _work, _done, _err)

    # ------------------------------------------------------------------
    # Importação / Exportação de arquivos Watch-Only & Snapshots
    # ------------------------------------------------------------------
    def _on_pick_watch_only(self) -> None:
        dlg = Gtk.FileDialog(title=t("quantum.import_watch_btn"))

        def _done(source: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
            try:
                gfile = source.open_finish(res)
            except Exception:
                return
            if gfile and gfile.get_path():
                self._load_watch_only_path(Path(gfile.get_path()))

        dlg.open(self._parent, None, _done)

    def _load_watch_only_path(self, path: Path) -> None:
        try:
            if quantum_audit.is_gpg_file(path):
                pw = self._gpg_pass.get_text()
                if not pw:
                    self._prompt_gpg_passphrase(
                        path.name, lambda p: self._decode_and_load_watch(path, p)
                    )
                    return
                self._decode_and_load_watch(path, pw)
            else:
                self._decode_and_load_watch(path, None)
        except Exception as exc:
            self._show_error(str(exc))

    def _decode_and_load_watch(self, path: Path, passphrase: str | None) -> None:
        try:
            if passphrase is not None:
                raw = quantum_audit.decrypt_file_gpg(path, passphrase).decode("utf-8")
            else:
                raw = path.read_text(encoding="utf-8")
            data = json.loads(raw)
            quantum_audit._assert_no_secret_keys(data)
            zpub = str(data.get("zpub", "")).strip()
            if not zpub:
                raise ValueError("Arquivo não contém campo 'zpub'.")
            _, recv, chg, z_metrics = crypto_engine.derive_zpub_addresses_with_metrics(
                zpub, count_per_branch=50
            )
            self._zpub_entry.set_text(zpub)
            self._render_zpub_entropy(z_metrics)
            self._populate_pending_50_50(recv, chg)
            self._status_lbl.set_label(
                t("quantum.status_preview_offline", total=len(recv) + len(chg))
            )
        except Exception as exc:
            self._show_error(str(exc))

    def _on_export_watch_query(self) -> None:
        zpub = self._zpub_entry.get_text().strip()
        if not zpub:
            self._show_error(t("quantum.err_need_zpub"))
            return
        try:
            info = crypto_engine.parse_zpub(zpub)
            use_gpg = self._gpg_switch.get_active()
            pw = self._gpg_pass.get_text() if use_gpg else None
            if use_gpg and not pw:
                raise ValueError(t("quantum.gpg_prompt_body", name="watch_query.json.gpg"))
            ext = ".json.gpg" if pw else ".json"
            out = self._state.export_dir / f"watch_query_{info.zpub_fingerprint}{ext}"
            quantum_audit.export_watch_query_file(
                zpub,
                out,
                master_fingerprint=info.zpub_fingerprint,
                gpg_passphrase=pw,
            )
            self._on_toast(t("quantum.query_exported_toast", path=str(out)))
        except Exception as exc:
            self._show_error(str(exc))

    def _on_pick_snapshot(self) -> None:
        dlg = Gtk.FileDialog(title=t("quantum.import_snapshot_btn"))

        def _done(source: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
            try:
                gfile = source.open_finish(res)
            except Exception:
                return
            if gfile and gfile.get_path():
                self._load_snapshot_path(Path(gfile.get_path()))

        dlg.open(self._parent, None, _done)

    def _load_snapshot_path(self, path: Path) -> None:
        if quantum_audit.is_gpg_file(path):
            pw = self._gpg_pass.get_text()
            if not pw:
                self._prompt_gpg_passphrase(path.name, lambda p: self._run_snapshot_audit(path, p))
                return
            self._run_snapshot_audit(path, pw)
        else:
            self._run_snapshot_audit(path, None)

    def _run_snapshot_audit(self, path: Path, gpg_passphrase: str | None) -> None:
        try:
            zpub_file, fp, fmt, scanned_at, snaps = quantum_audit.load_snapshot_file(
                path, gpg_passphrase=gpg_passphrase
            )
            zpub = zpub_file or self._zpub_entry.get_text().strip()
            if zpub:
                if not self._zpub_entry.get_text().strip():
                    self._zpub_entry.set_text(zpub)
                _, _, _, z_metrics = crypto_engine.derive_zpub_addresses_with_metrics(
                    zpub, count_per_branch=50
                )
                self._render_zpub_entropy(z_metrics)
            res = quantum_audit.audit_snapshots(
                snaps,
                zpub=zpub,
                master_fingerprint=fp,
                source_format=fmt,
                scanned_at=scanned_at,
            )
            self._set_led_mode("ok")
            self._apply_result(res)
        except Exception as exc:
            self._set_led_mode("error")
            self._show_error(str(exc))

    def _on_export_report(self) -> None:
        if self._result is None:
            self._show_error(t("quantum.err_need_audit"))
            return
        try:
            pw = self._effective_gpg_passphrase()
            if self._gpg_switch.get_active() and not pw:
                raise ValueError(t("quantum.gpg_prompt_body", name="quantum_audit.html.gpg"))
            out = exporter.export_quantum_audit_report(
                self._result,
                outdir=self._state.export_dir,
                gpg_passphrase=pw,
            )
            self._on_toast(t("quantum.exported_toast", path=str(out)))
        except Exception as exc:
            self._show_error(str(exc))

    # ------------------------------------------------------------------
    # Renderização de Resultados e Filtros
    # ------------------------------------------------------------------
    def _apply_result(self, res: QuantumAuditResult, *, preserve_live_list: bool = False) -> None:
        self._result = res
        self._kpi_score_val.set_label(f"{res.hygiene_score}/100")
        self._kpi_exposed_val.set_label(
            f"{res.exposed_balance_sats:,} sats ({res.exposed_pct:.1f}%)"
        )
        self._kpi_protected_val.set_label(f"{res.protected_balance_sats:,} sats")
        self._kpi_reused_val.set_label(str(res.reused_addresses_count))

        self._status_lbl.remove_css_class("warning")
        self._status_lbl.add_css_class("dim-label")
        self._status_lbl.set_label(
            t(
                "quantum.status_audited",
                total=res.total_addresses,
                score=res.hygiene_score,
                crit=res.counts[QuantumRiskState.CRITICAL],
                prot=res.counts[QuantumRiskState.PROTECTED],
                virg=res.counts[QuantumRiskState.VIRGIN],
            )
        )

        self._filter_btns[None].set_label(t("quantum.filter_all", count=res.total_addresses))
        self._filter_btns[QuantumRiskState.CRITICAL].set_label(
            t("quantum.filter_critical", count=res.counts[QuantumRiskState.CRITICAL])
        )
        self._filter_btns[QuantumRiskState.EXPOSED_EMPTY].set_label(
            t("quantum.filter_exposed", count=res.counts[QuantumRiskState.EXPOSED_EMPTY])
        )
        self._filter_btns[QuantumRiskState.PROTECTED].set_label(
            t("quantum.filter_protected", count=res.counts[QuantumRiskState.PROTECTED])
        )
        self._filter_btns[QuantumRiskState.VIRGIN].set_label(
            t("quantum.filter_virgin", count=res.counts[QuantumRiskState.VIRGIN])
        )

        self._render_migration_plan(res)
        if not preserve_live_list:
            self._render_address_table()

    @staticmethod
    def _clear_box(box: Gtk.Box) -> None:
        child = box.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            box.remove(child)
            child = nxt

    def _render_migration_plan(self, res: QuantumAuditResult) -> None:
        self._clear_box(self._mig_list)
        if not res.migration_plan:
            lbl = Gtk.Label(label=t("quantum.migration_empty"), xalign=0.0, wrap=True)
            lbl.add_css_class("success")
            self._mig_list.append(lbl)
            if res.virgin_destinations:
                v = res.virgin_destinations[0]
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                v_lbl = Gtk.Label(label=f"⚪ {v.path} · {v.address}", xalign=0.0)
                v_lbl.add_css_class("mono")
                v_lbl.set_hexpand(True)
                copy_btn = Gtk.Button(label=t("quantum.copy_virgin_btn"))
                copy_btn.connect("clicked", lambda _b, a=v.address: self._copy_address(a))
                row.append(v_lbl)
                row.append(copy_btn)
                self._mig_list.append(row)
            return

        for step in res.migration_plan:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            txt = t(
                "quantum.migration_step",
                sats=f"{step.source_balance_sats:,}",
                src=step.source_address,
                src_path=step.source_path,
                dst=step.destination_address,
                dst_path=step.destination_path,
            )
            lbl = Gtk.Label(label=f"🔴 {txt}", xalign=0.0, wrap=True)
            lbl.add_css_class("mono")
            lbl.set_hexpand(True)
            row.append(lbl)
            if step.destination_address.startswith("bc1q"):
                copy_btn = Gtk.Button(label=t("quantum.copy_virgin_btn"))
                copy_btn.connect(
                    "clicked", lambda _b, a=step.destination_address: self._copy_address(a)
                )
                row.append(copy_btn)
            self._mig_list.append(row)

    def _on_filter_toggled(
        self, btn: Gtk.ToggleButton, state_filter: QuantumRiskState | None
    ) -> None:
        if not btn.get_active():
            return
        self._active_filter = state_filter
        for key, other in self._filter_btns.items():
            if key is not state_filter and other.get_active():
                other.set_active(False)
        self._render_address_table()

    def _render_address_table(self) -> None:
        self._clear_box(self._addr_list)
        if self._result is None:
            return
        badges = {
            QuantumRiskState.CRITICAL: "🔴",
            QuantumRiskState.EXPOSED_EMPTY: "🟡",
            QuantumRiskState.PROTECTED: "🟢",
            QuantumRiskState.VIRGIN: "⚪",
        }
        for it in self._result.items:
            if self._active_filter is not None and it.state != self._active_filter:
                continue
            detail = self._format_coins_utxos(
                it.path, it.address, it.balance_sats, it.utxo_count, it.spent_txo_count
            )
            row, _, _ = self._build_address_row(it.branch, badges[it.state], detail)
            self._addr_list.append(row)
