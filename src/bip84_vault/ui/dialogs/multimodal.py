"""Modal Adw.Dialog de Entropia Híbrida Multimodal Air-Gapped (6 abas · 31 categorias)."""

from __future__ import annotations

import secrets
import time
from collections.abc import Callable
from datetime import datetime

from bip84_vault import crypto_engine, network_guard
from bip84_vault.multimodal_catalog import MULTIMODAL_OPTIONS, MULTIMODAL_THEMES
from bip84_vault.ui._gtk import Adw, Gtk


def _now_str() -> str:
    return f"{datetime.now().isoformat(timespec='microseconds')}|{time.time_ns()}"


def show_multimodal_dialog(
    parent: Gtk.Window,
    on_apply: Callable[[bytes, str], None],
) -> None:
    """Abre modal combinando telemetria local (/sys, /proc) e 31 categorias temáticas."""
    live = network_guard.collect_local_entropy_signals()

    dlg = Adw.Dialog(title="Entropia Multimodal Air-Gapped")
    dlg.set_content_width(920)
    dlg.set_content_height(640)

    toolbar = Adw.ToolbarView()
    header = Adw.HeaderBar()
    toolbar.add_top_bar(header)

    root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    root_box.set_margin_top(12)
    root_box.set_margin_bottom(12)
    root_box.set_margin_start(14)
    root_box.set_margin_end(14)

    # Corpo em 2 colunas: Hardware/Tempo à esquerda | 6 Abas Temáticas à direita
    cols = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
    cols.set_vexpand(True)
    root_box.append(cols)

    # Coluna esquerda: Telemetria de Hardware & Tempo
    hw_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    hw_card.add_css_class("vault-card")
    hw_card.set_size_request(330, -1)
    cols.append(hw_card)

    hw_title = Gtk.Label(label="TELEMETRIA DE HARDWARE & TEMPO", xalign=0.0)
    hw_title.add_css_class("section-heading")
    hw_card.append(hw_title)

    fields: dict[str, Gtk.Entry] = {}
    hw_specs = [
        ("mac_address", "MAC-Address", live.get("mac_address", "")),
        ("firmware", "Firmware / BIOS / Placa", live.get("firmware", "")),
        ("uefi_certs", "UEFI / Certificados", live.get("uefi_certs", "")),
        ("storage_fw", "Armazenamento / FW", live.get("storage_fw", "")),
        ("pci_ids", "Hardware PCI IDs", live.get("pci_ids", "")),
        ("processor", "Processador", live.get("processor", "")),
        ("memory", "Memória RAM", live.get("memory", "")),
        ("cpu_temp", "Temp. CPU", live.get("cpu_temp", "")),
        ("tempo_atual", "TempoAtual (ns)", _now_str()),
        ("random_salt", "Sal CSPRNG", secrets.token_hex(8)),
    ]

    hw_scroll = Gtk.ScrolledWindow()
    hw_scroll.set_vexpand(True)
    hw_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    hw_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    hw_scroll.set_child(hw_list)
    hw_card.append(hw_scroll)

    for key, label, initial in hw_specs:
        lbl = Gtk.Label(label=label, xalign=0.0)
        lbl.add_css_class("dim-label")
        lbl.add_css_class("mono-sm")
        entry = Gtk.Entry()
        entry.set_text(initial)
        entry.add_css_class("mono-sm")
        hw_list.append(lbl)
        hw_list.append(entry)
        fields[key] = entry

    # Coluna direita: 6 abas temáticas (31 categorias)
    themes_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    themes_card.add_css_class("vault-card")
    themes_card.set_hexpand(True)
    cols.append(themes_card)

    themes_title = Gtk.Label(label=f"TEMAS & CATEGORIAS ({len(MULTIMODAL_OPTIONS)})", xalign=0.0)
    themes_title.add_css_class("section-heading")
    themes_card.append(themes_title)

    stack = Gtk.Stack()
    stack.set_vexpand(True)
    switcher = Gtk.StackSwitcher()
    switcher.set_stack(stack)
    themes_card.append(switcher)
    themes_card.append(stack)

    for theme_name, cat_items in MULTIMODAL_THEMES:
        tab_scroll = Gtk.ScrolledWindow()
        tab_scroll.set_vexpand(True)
        tab_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        tab_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        tab_box.set_margin_top(6)
        tab_box.set_margin_bottom(6)
        tab_box.set_margin_start(4)
        tab_box.set_margin_end(4)

        for key, label in cat_items:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            lbl = Gtk.Label(label=label, xalign=0.0)
            lbl.set_size_request(155, -1)
            lbl.add_css_class("mono-sm")
            entry = Gtk.Entry()
            entry.set_hexpand(True)
            entry.set_placeholder_text("Livre ou clique em 🎲")
            entry.add_css_class("mono-sm")

            roll_btn = Gtk.Button(label="🎲")
            roll_btn.set_tooltip_text(f"Sortear opção de {label} via CSPRNG")
            roll_btn.connect(
                "clicked",
                lambda _b, k=key, e=entry: _roll_single(k, e),
            )

            row.append(lbl)
            row.append(entry)
            row.append(roll_btn)
            tab_box.append(row)
            fields[key] = entry

        tab_scroll.set_child(tab_box)
        stack.add_titled(tab_scroll, theme_name, theme_name)

    # Preview SHA-256 completo (64 hex = 256 bits) + botão Inspecionar Composição
    preview_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    root_box.append(preview_row)

    preview_lbl = Gtk.Label(label="SHA-256 (256 bits): ...", xalign=0.0, selectable=True)
    preview_lbl.set_hexpand(True)
    preview_lbl.set_wrap(True)
    preview_lbl.add_css_class("mono-sm")
    preview_row.append(preview_lbl)

    inspect_btn = Gtk.Button(label="🔍 Inspecionar Composição")
    inspect_btn.set_tooltip_text("Ver todos os sinais que compõem os 256 bits e a fórmula final")
    preview_row.append(inspect_btn)

    def _collect_signals() -> dict[str, str]:
        return {k: e.get_text() for k, e in fields.items()}

    def _refresh_preview() -> bytes:
        signals = _collect_signals()
        digest, hex_digest = crypto_engine.build_multimodal_entropy(signals)
        preview_lbl.set_label(f"SHA-256 (256 bits completos): {hex_digest}")
        return digest

    def _show_composition(_btn: Gtk.Button) -> None:
        signals = _collect_signals()
        try:
            digest, hex_digest = crypto_engine.build_multimodal_entropy(signals)
        except ValueError as exc:
            err = Adw.AlertDialog(heading="Entropia inválida", body=str(exc))
            err.add_response("ok", "OK")
            err.present(parent)
            return

        active_items = [(k, v.strip()) for k, v in sorted(signals.items()) if v.strip()]
        ordered_payload = "|".join(f"{k}={signals.get(k, '').strip()}" for k in sorted(signals))
        payload_bytes = ordered_payload.encode("utf-8")

        lines = [
            "=== RESUMO CRIPTOGRÁFICO (256 BITS COMPLETOS) ===",
            f"SHA-256 (64 hex = 32 bytes = 256 bits):\n  {hex_digest}",
            (
                f"Entrada bruta combinada: {len(payload_bytes)} bytes "
                f"({len(active_items)} sinais ativos)"
            ),
            "",
            "=== COMO COLABORA NA GERAÇÃO DA SEED ===",
            "1. Todos os 32 bytes (256 bits) do SHA-256 acima são mantidos em bytearray efêmero.",
            "2. O gerador criptográfico do sistema (secrets.token_bytes) gera 128 ou 256 bits.",
            "3. A mistura anti-viés aplica:",
            "     mixed = SHA-256(os_entropy || digest_256b || attempt)",
            "     entropia_final = os_entropy XOR mixed[:16 ou :32]",
            "4. O rótulo 'multimodal:<16 hex>' no campo principal é apenas um resumo visual;",
            "   na geração entram TODOS os 256 bits (e o bytearray é zerado imediatamente após).",
            "",
            f"=== SINAIS ATIVOS QUE COLABORARAM ({len(active_items)}) ===",
        ]
        for key, val in active_items:
            lines.append(f"  • {key}: {val}")

        comp_dlg = Adw.Dialog(title="Composição da Entropia Multimodal (256 bits)")
        comp_dlg.set_content_width(720)
        comp_dlg.set_content_height(560)
        comp_tb = Adw.ToolbarView()
        comp_tb.add_top_bar(Adw.HeaderBar())

        tv = Gtk.TextView()
        tv.set_editable(False)
        tv.set_cursor_visible(False)
        tv.set_monospace(True)
        tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        tv.add_css_class("mono-sm")
        tv.add_css_class("code-view")
        tv.get_buffer().set_text("\n".join(lines))

        sc = Gtk.ScrolledWindow()
        sc.set_vexpand(True)
        sc.set_margin_top(10)
        sc.set_margin_bottom(10)
        sc.set_margin_start(12)
        sc.set_margin_end(12)
        sc.set_child(tv)
        comp_tb.set_content(sc)
        comp_dlg.set_child(comp_tb)
        comp_dlg.present(parent)
        _ = digest

    inspect_btn.connect("clicked", _show_composition)

    def _roll_single(key: str, entry: Gtk.Entry) -> None:
        if key in MULTIMODAL_OPTIONS:
            entry.set_text(secrets.choice(MULTIMODAL_OPTIONS[key]))
            _refresh_preview()

    def _refresh_hardware() -> None:
        fresh = network_guard.collect_local_entropy_signals()
        for hw_key in (
            "mac_address",
            "firmware",
            "uefi_certs",
            "storage_fw",
            "pci_ids",
            "processor",
            "memory",
            "cpu_temp",
        ):
            fields[hw_key].set_text(fresh[hw_key])
        fields["tempo_atual"].set_text(_now_str())
        _refresh_preview()

    def _apply_preset(keys: tuple[str, ...] | None) -> None:
        target_keys = keys if keys is not None else tuple(MULTIMODAL_OPTIONS.keys())
        for k in target_keys:
            if k in fields and k in MULTIMODAL_OPTIONS:
                fields[k].set_text(secrets.choice(MULTIMODAL_OPTIONS[k]))
        fields["random_salt"].set_text(secrets.token_hex(8))
        _refresh_hardware()

    def _submit(_btn: Gtk.Button) -> None:
        try:
            digest = _refresh_preview()
        except ValueError as exc:
            err = Adw.AlertDialog(heading="Entropia inválida", body=str(exc))
            err.add_response("ok", "OK")
            err.present(parent)
            return
        code = f"multimodal:{digest.hex()[:16]}"
        dlg.close()
        on_apply(digest, code)

    # Barra de Presets & Aplicar
    btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    root_box.append(btn_row)

    presets: list[tuple[str, tuple[str, ...] | None]] = [
        (f"🎲 Random Select ({len(MULTIMODAL_OPTIONS)})", None),
        (
            "🧬 Bio & Ciência",
            ("organelas", "histologia", "aminoacidos", "medicamentos", "materia", "estacoes"),
        ),
        (
            "🏛 História & Ficção",
            (
                "historia",
                "papas",
                "presidentes_eua",
                "dinastias_china",
                "faraos",
                "biblia",
                "corao",
                "tribos_povos",
                "lotr",
                "duna",
            ),
        ),
    ]
    for label, keys in presets:
        b = Gtk.Button(label=label)
        b.connect("clicked", lambda _b, ks=keys: _apply_preset(ks))
        btn_row.append(b)

    hw_btn = Gtk.Button(label="🔄 Atualizar Hardware")
    hw_btn.connect("clicked", lambda _b: _refresh_hardware())
    btn_row.append(hw_btn)

    btn_row.append(Gtk.Box(hexpand=True))

    apply_btn = Gtk.Button(label="✅ Aplicar Entropia")
    apply_btn.add_css_class("suggested-action")
    apply_btn.connect("clicked", _submit)
    btn_row.append(apply_btn)

    _refresh_preview()

    toolbar.set_content(root_box)
    dlg.set_child(toolbar)
    dlg.present(parent)
