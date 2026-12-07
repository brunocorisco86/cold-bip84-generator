"""Modal Adw.Dialog de Teste de Sanidade de Backup (CA-04: 3 posições aleatórias)."""

from __future__ import annotations

from collections.abc import Callable

from bip84_vault import backup_check, crypto_engine
from bip84_vault.ui._gtk import Adw, Gtk


def show_sanity_dialog(
    parent: Gtk.Window,
    words: list[crypto_engine.WordEntry],
    on_success: Callable[[], None],
) -> None:
    """Abre modal exigindo 3 posições aleatórias (palavra ou código 0001–2048)."""
    positions = backup_check.challenge_positions(len(words), k=3)
    mnemonic = " ".join(w.word for w in words)

    dlg = Adw.Dialog(title="Teste de Sanidade de Backup (CA-04)")
    dlg.set_content_width(480)

    toolbar = Adw.ToolbarView()
    header = Adw.HeaderBar()
    toolbar.add_top_bar(header)

    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    body.set_margin_top(16)
    body.set_margin_bottom(16)
    body.set_margin_start(18)
    body.set_margin_end(18)

    intro = Gtk.Label(
        label=(
            "Confirme que você transcreveu a seed corretamente antes de liberar "
            "a exportação.\nInforme a palavra BIP39 ou o código numérico (0001–2048) "
            "para cada posição sorteada:"
        ),
        xalign=0.0,
        wrap=True,
    )
    body.append(intro)

    group = Adw.PreferencesGroup()
    entries: dict[int, Adw.EntryRow] = {}
    for pos in positions:
        row = Adw.EntryRow(title=f"Posição #{pos:02d} (palavra ou 0001–2048)")
        row.add_css_class("mono")
        group.add(row)
        entries[pos] = row
    body.append(group)

    error_lbl = Gtk.Label(label="", xalign=0.0, wrap=True)
    error_lbl.add_css_class("warning-label")
    error_lbl.set_visible(False)
    body.append(error_lbl)

    btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    btn_row.set_halign(Gtk.Align.END)

    cancel_btn = Gtk.Button(label="Cancelar")
    cancel_btn.connect("clicked", lambda _b: dlg.close())
    btn_row.append(cancel_btn)

    confirm_btn = Gtk.Button(label="✓ Validar Transcrição")
    confirm_btn.add_css_class("suggested-action")
    btn_row.append(confirm_btn)
    body.append(btn_row)

    def _submit(*_args: object) -> None:
        answers = {pos: row.get_text().strip() for pos, row in entries.items()}
        if backup_check.verify_answers(mnemonic, answers):
            dlg.close()
            on_success()
        else:
            wrong = [
                pos
                for pos, ans in answers.items()
                if not backup_check.verify_answers(mnemonic, {pos: ans})
            ]
            wrong_str = ", ".join(f"#{p:02d}" for p in wrong)
            error_lbl.set_label(
                f"❌ Resposta incorreta nas posições: {wrong_str}. Revise sua transcrição."
            )
            error_lbl.set_visible(True)

    confirm_btn.connect("clicked", _submit)
    for row in entries.values():
        row.connect("entry-activated", _submit)

    toolbar.set_content(body)
    dlg.set_child(toolbar)
    dlg.present(parent)
