"""Diálogos informativos Adw.Dialog: ELI5 das 6 métricas, Constelação BIP39 e Doações."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from bip84_vault import crypto_engine, exporter, i18n
from bip84_vault.ui._gtk import Adw, Gdk, GLib, Gtk
from bip84_vault.wallet_metrics import ELI5_METRIC_DOCS, WalletMetrics

DONATION_CHANNELS: tuple[tuple[str, str, str, str], ...] = (
    (
        "Bitcoin On-Chain",
        "bc1qryfqec5axtpu0wtce75wfkkdj62kecrpl6a2a0",
        "bitcoin:bc1qryfqec5axtpu0wtce75wfkkdj62kecrpl6a2a0",
        "seedshield-bitcoin-onchain",
    ),
    (
        "Lightning (WoS)",
        "joyousend53@walletofsatoshi.com",
        "lightning:joyousend53@walletofsatoshi.com",
        "seedshield-lightning",
    ),
    (
        "Liquid Network",
        "lq1qq07l4j0cp22zkfak0c3mhws0k52w8mm4csqk6j00rjutpveav20h9x0vlhmzvsynrr6ya3dg9fcg3y8kwkhnggguplp2wg4sw",
        "liquidnetwork:lq1qq07l4j0cp22zkfak0c3mhws0k52w8mm4csqk6j00rjutpveav20h9x0vlhmzvsynrr6ya3dg9fcg3y8kwkhnggguplp2wg4sw",
        "seedshield-liquid",
    ),
)


def show_eli5_dialog(parent: Gtk.Window, metrics: WalletMetrics) -> None:
    """Abre modal explicando em linguagem simples (ELI5) cada uma das 6 métricas."""
    dlg = Adw.Dialog(title="Explicação das 6 Métricas (ELI5)")
    dlg.set_content_width(680)
    dlg.set_content_height(560)

    toolbar = Adw.ToolbarView()
    toolbar.add_top_bar(Adw.HeaderBar())

    scroll = Gtk.ScrolledWindow()
    scroll.set_vexpand(True)

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    box.set_margin_top(14)
    box.set_margin_bottom(14)
    box.set_margin_start(16)
    box.set_margin_end(16)

    header_lbl = Gtk.Label(
        label=(
            f"Nota Geral da Carteira: {metrics.overall_score:.1f}/100 ({metrics.status})\n"
            + " ".join(metrics.recommendations)
        ),
        xalign=0.0,
        wrap=True,
    )
    header_lbl.add_css_class("health-banner")
    if metrics.status == "SAUDÁVEL":
        header_lbl.add_css_class("health-good")
    elif metrics.status == "ATENÇÃO":
        header_lbl.add_css_class("health-warn")
    else:
        header_lbl.add_css_class("health-danger")
    box.append(header_lbl)

    scores_map = dict(metrics.axes)
    for code, (default_title, default_eli5) in ELI5_METRIC_DOCS.items():
        score = scores_map.get(code, 0.0)
        title = i18n.t(f"metric.{code}.title")
        if title == f"metric.{code}.title":
            title = default_title
        eli5_text = i18n.t(f"metric.{code}.body")
        if eli5_text == f"metric.{code}.body":
            eli5_text = default_eli5
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        card.add_css_class("vault-card")
        lbl_t = Gtk.Label(label=f"{title} — {score:.1f}/100", xalign=0.0, wrap=True)
        lbl_t.add_css_class("section-heading")
        card.append(lbl_t)
        lbl_b = Gtk.Label(label=eli5_text, xalign=0.0, wrap=True)
        card.append(lbl_b)
        box.append(card)

    if metrics.address_summary is not None:
        s = metrics.address_summary
        addr_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        addr_card.add_css_class("vault-card")
        lbl_at = Gtk.Label(
            label=f"Auditoria de {s.evaluated_count} Endereços Derivados",
            xalign=0.0,
        )
        lbl_at.add_css_class("section-heading")
        addr_card.append(lbl_at)
        addr_card.append(
            Gtk.Label(
                label=(
                    f"Média NAF: {s.mean_naf_score:.1f}/100 · "
                    f"Mínimo: {s.min_naf_score:.1f} · Máximo: {s.max_naf_score:.1f} · "
                    f"{s.healthy_ratio_pct:.1f}% saudáveis."
                ),
                xalign=0.0,
                wrap=True,
            )
        )
        box.append(addr_card)

    scroll.set_child(box)
    toolbar.set_content(scroll)
    dlg.set_child(toolbar)
    dlg.present(parent)


def show_constellation_dialog(
    parent: Gtk.Window,
    wallet: crypto_engine.WalletInfo,
    words: list[crypto_engine.WordEntry],
    export_dir: Path,
    on_toast: Callable[[str], None],
) -> None:
    """Abre modal com o Mapa Visual de Dispersão BIP39 (64×32) e download PNG."""
    dlg = Adw.Dialog(title=f"Mapa de Dispersão BIP39 — [{wallet.master_fingerprint}]")
    dlg.set_content_width(680)
    dlg.set_content_height(600)

    toolbar = Adw.ToolbarView()
    header = Adw.HeaderBar()
    toolbar.add_top_bar(header)

    png_bytes = exporter.render_seed_constellation_png_bytes(wallet, words)

    dl_btn = Gtk.Button(label="💾 Baixar PNG")
    dl_btn.add_css_class("suggested-action")

    def _download(_btn: Gtk.Button) -> None:
        out = exporter.export_seed_constellation_png(wallet, words, outdir=export_dir)
        on_toast(f"Mapa de Dispersão salvo em {out}")

    dl_btn.connect("clicked", _download)
    header.pack_end(dl_btn)

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    box.set_margin_top(12)
    box.set_margin_bottom(12)
    box.set_margin_start(14)
    box.set_margin_end(14)

    warn = Gtk.Label(
        label=(
            "⚠ ARTEFATO COLD: este diagrama codifica as posições exatas da sua seed na grade "
            "64×32 = 2048. Guarde apenas em cofre offline."
        ),
        xalign=0.0,
        wrap=True,
    )
    warn.add_css_class("warning-label")
    box.append(warn)

    pic = Gtk.Picture()
    pic.set_vexpand(True)
    pic.set_hexpand(True)
    pic.set_can_shrink(True)
    texture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(png_bytes))
    pic.set_paintable(texture)
    box.append(pic)

    toolbar.set_content(box)
    dlg.set_child(toolbar)
    dlg.present(parent)


def show_donations_dialog(
    parent: Gtk.Window,
    on_copy: Callable[[str, str], None],
) -> None:
    """Abre modal de doações com logo SeedShield, propósito, Don't Trust Verify e canais."""
    dlg = Adw.Dialog(title="💛 Apoie o SeedShield")
    dlg.set_content_width(600)
    dlg.set_content_height(660)

    toolbar = Adw.ToolbarView()
    header = Adw.HeaderBar()

    stack = Adw.ViewStack()
    switcher = Adw.ViewSwitcher()
    switcher.set_stack(stack)
    header.set_title_widget(switcher)
    toolbar.add_top_bar(header)

    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    outer.set_margin_top(14)
    outer.set_margin_bottom(14)
    outer.set_margin_start(18)
    outer.set_margin_end(18)

    # Cabeçalho com Logo + Propósito + Apelo humano
    hero = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
    hero.add_css_class("vault-card")
    logo = Gtk.Image.new_from_icon_name("org.zerotrustblock.Bip84Vault")
    logo.set_pixel_size(64)
    logo.set_valign(Gtk.Align.START)
    hero.append(logo)

    hero_text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    hero_text.set_hexpand(True)
    title_lbl = Gtk.Label(
        label="SeedShield — Soberania Financeira 100% Offline",
        xalign=0.0,
        wrap=True,
    )
    title_lbl.add_css_class("section-heading")
    hero_text.append(title_lbl)

    appeal_lbl = Gtk.Label(
        label=(
            "Este software nasceu para tornar a geração de seeds Bitcoin simples, "
            "segura (Air-Gap real e pacotes criptografados com senha), auditável e conferível — "
            "100% gratuito, código aberto e sem nenhum rastreador.\n\n"
            "Se o SeedShield te trouxe paz de espírito para proteger seu patrimônio e o futuro "
            "da sua família, qualquer satoshi doado ajuda a manter este trabalho independente, "
            "evoluindo e livre para toda a comunidade."
        ),
        xalign=0.0,
        wrap=True,
    )
    hero_text.append(appeal_lbl)
    hero.append(hero_text)
    outer.append(hero)

    # Box Don't Trust, Verify
    verify_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    verify_box.add_css_class("vault-card")
    verify_lbl = Gtk.Label(
        label=(
            '₿ "Don\'t trust, verify." — "Not your keys, not your coins."\n'
            "Antes de movimentar valores relevantes, importe sua zpub (Watch-Only) no Electrum "
            "ou Sparrow, envie uma pequena quantia de teste e confirme a recuperação usando "
            "apenas seu backup offline."
        ),
        xalign=0.0,
        wrap=True,
    )
    verify_lbl.add_css_class("warning-label")
    verify_box.append(verify_lbl)
    outer.append(verify_box)

    for label, addr, qr_uri, icon_name in DONATION_CHANNELS:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.set_margin_top(10)
        page.set_margin_bottom(6)
        page.set_halign(Gtk.Align.CENTER)

        try:
            qr_png = exporter.render_zpub_qr_png_bytes(qr_uri, size=176)
            qr_box = Gtk.Box()
            qr_box.add_css_class("qr-box")
            qr_box.set_halign(Gtk.Align.CENTER)
            pic = Gtk.Picture()
            pic.set_size_request(176, 176)
            pic.set_paintable(Gdk.Texture.new_from_bytes(GLib.Bytes.new(qr_png)))
            qr_box.append(pic)
            page.append(qr_box)
        except Exception:
            page.append(Gtk.Label(label="[QR indisponível]"))

        addr_lbl = Gtk.Label(label=addr, wrap=True, selectable=True)
        addr_lbl.add_css_class("mono-sm")
        addr_lbl.set_max_width_chars(56)
        page.append(addr_lbl)

        copy_btn = Gtk.Button(label=f"📋 Copiar {label}")
        copy_btn.add_css_class("suggested-action")
        copy_btn.set_halign(Gtk.Align.CENTER)
        copy_btn.connect(
            "clicked",
            lambda _b, a=addr, lbl=label: on_copy(a, f"Endereço {lbl} copiado. Muito obrigado!"),
        )
        page.append(copy_btn)

        stack.add_titled_with_icon(page, label.lower().replace(" ", "_"), label, icon_name)

    outer.append(stack)

    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroll.set_vexpand(True)
    scroll.set_child(outer)

    toolbar.set_content(scroll)
    dlg.set_child(toolbar)
    dlg.present(parent)
