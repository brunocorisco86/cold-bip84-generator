"""Extrai screenshots e especificacao JSON do layout atual da GUI (BL-601)."""

from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))

from PIL import Image  # noqa: E402

from bip84_vault import crypto_engine  # noqa: E402
from bip84_vault.ui_main import (  # noqa: E402
    ACCENT,
    BG_DARK,
    BG_PANEL,
    FG_MUTED,
    FG_TEXT,
    GREEN_BANNER,
    MONO_BOLD,
    MONO_FONT,
    RED_BANNER,
    VaultApp,
)

TEST_MNEMONIC = (
    "abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about"
)


def _capture_xwd_png(win_id: int, out_path: Path) -> bool:
    res = subprocess.run(  # noqa: S603
        ["xwd", "-id", hex(win_id), "-silent"],
        capture_output=True,
        check=False,
    )
    if res.returncode != 0 or len(res.stdout) < 100:
        return False
    raw = res.stdout
    hdr = struct.unpack(">25I", raw[:100])
    hdr_size, width, height, bytes_per_line, ncolors = hdr[0], hdr[4], hdr[5], hdr[12], hdr[19]
    offset = hdr_size + (ncolors * 12)
    pixels = raw[offset : offset + (bytes_per_line * height)]
    if len(pixels) < width * height * 4:
        return False
    img = Image.frombytes("RGBX", (width, height), pixels, "raw", "BGRX", bytes_per_line, 1)
    img.convert("RGB").save(out_path, format="PNG")
    return True


def _dump_widget_tree(widget: Any) -> dict[str, Any]:
    info: dict[str, Any] = {
        "class": widget.winfo_class(),
        "geom": {
            "x": widget.winfo_x(),
            "y": widget.winfo_y(),
            "w": widget.winfo_width(),
            "h": widget.winfo_height(),
        },
    }
    try:
        txt = widget.cget("text")
        if txt:
            info["text"] = str(txt)
    except Exception:
        pass
    children = [_dump_widget_tree(ch) for ch in widget.winfo_children()]
    if children:
        info["children"] = children
    return info


def main() -> int:
    if not os.environ.get("DISPLAY"):
        print("Execute via: xvfb-run -a python3 scripts/extract_ui_layout.py", file=sys.stderr)
        return 1

    import tkinter as tk

    out_dir = ROOT_DIR / "docs" / "ui"
    shots_dir = out_dir / "screenshots"
    shots_dir.mkdir(parents=True, exist_ok=True)

    root = tk.Tk()
    root.geometry("1180x780+20+20")
    app = VaultApp(root)

    # Estado 1: Carteira gerada (vetor oficial de teste) + Simulação ativa
    app.sim_var.set(True)
    app.current_wallet = crypto_engine.derive_bip84(TEST_MNEMONIC, passphrase="TREZOR")
    app.current_words = crypto_engine.word_indices(TEST_MNEMONIC)
    app.session.load(TEST_MNEMONIC, "TREZOR")
    app.current_passphrase_enabled = True
    app.current_passphrase_value = "TREZOR"
    app._render_seed_table()
    app._render_public_panel()
    app._refresh_controls()
    root.update()
    _capture_xwd_png(root.winfo_id(), shots_dir / "01_wallet_online_sim.png")

    # Captura arvore completa de widgets
    widget_tree = _dump_widget_tree(root)

    # Estado 2: Modal Entropia Multimodal
    app._on_open_entropy_modal()
    root.update()
    modals = [w for w in root.winfo_children() if w.winfo_class() == "Toplevel"]
    if modals:
        _capture_xwd_png(modals[-1].winfo_id(), shots_dir / "02_multimodal_entropy_modal.png")
        modals[-1].destroy()
    root.update()

    # Estado 3: Modal Teste de Sanidade
    app._on_open_sanity_modal()
    root.update()
    modals = [w for w in root.winfo_children() if w.winfo_class() == "Toplevel"]
    if modals:
        _capture_xwd_png(modals[-1].winfo_id(), shots_dir / "03_sanity_modal.png")
        modals[-1].destroy()
    root.update()

    # Estado 4: Aba Recuperacao / Auditoria
    notebook = next(w for w in root.winfo_children() if w.winfo_class() == "TNotebook")
    notebook.select(1)
    app.recover_codes_entry.insert(0, "0001 0001 0001 0001 0001 0001 0001 0001 0001 0001 0001 0004")
    app._on_recover_audit()
    root.update()
    _capture_xwd_png(root.winfo_id(), shots_dir / "04_recovery_audit_tab.png")

    spec = {
        "schema_version": "1.0",
        "baseline_release": "v0.1.0+S5",
        "window_minsize": [1024, 720],
        "captured_geometry": "1180x780",
        "palette": {
            "bg_dark": BG_DARK,
            "bg_panel": BG_PANEL,
            "fg_text": FG_TEXT,
            "fg_muted": FG_MUTED,
            "red_banner": RED_BANNER,
            "green_banner": GREEN_BANNER,
            "accent": ACCENT,
        },
        "typography": {
            "mono_font": list(MONO_FONT),
            "mono_bold": list(MONO_BOLD),
        },
        "zones": [
            "Zona 1: Banner Air-Gap + Controles de Sessao/Pasta/Simulacao",
            "Zona 2: Configuracao de Seed, Entropia Multimodal e Passphrase",
            "Zona 3: Notebook (Aba Carteira Cold x Watch-Only | Aba Recuperacao/Auditoria)",
            "Zona 4: Barra de Fluxo 1->2->3->4 (Validar Backup & Exportacoes)",
        ],
        "ux_friction_points_for_bl602": [
            "Zona 1 acumula status + 4 controles na mesma linha em telas 1024px.",
            "Falta indicador visual de progresso das etapas 1->2->3->4 na Zona 4.",
            "Aba Carteira combina tabela Cold e artefatos sem cards ou separacao visual clara de risco.",
            "Passphrase e Entropia na Zona 2 podem virar cards compactos com hierarquia de espacamento.",
        ],
        "screenshots": sorted(p.name for p in shots_dir.glob("*.png")),
        "widget_tree": widget_tree,
    }
    (out_dir / "layout_spec.json").write_text(
        json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    root.destroy()
    print("Screenshots:", spec["screenshots"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
