"""Modal Adw.Dialog de Teste de Sanidade de Backup (CA-04: 3 posições aleatórias)."""

from __future__ import annotations

import hmac
from collections.abc import Callable

from bip84_vault import backup_check, crypto_engine
from bip84_vault.i18n import t
from bip84_vault.ui._gtk import Adw, Gtk


def show_sanity_dialog(
    parent: Gtk.Window,
    words: list[crypto_engine.WordEntry],
    on_success: Callable[[], None],
    *,
    expected_passphrase: str = "",
) -> None:
    """Abre modal exigindo 3 posições aleatórias (e a passphrase se ativada, CA-04)."""
    positions = backup_check.challenge_positions(len(words), k=3)
    mnemonic = " ".join(w.word for w in words)

    dlg = Adw.Dialog(title=t("dialog.sanity_title"))
    dlg.set_content_width(500)

    toolbar = Adw.ToolbarView()
    header = Adw.HeaderBar()
    toolbar.add_top_bar(header)

    body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    body.set_margin_top(16)
    body.set_margin_bottom(16)
    body.set_margin_start(18)
    body.set_margin_end(18)

    intro = Gtk.Label(
        label=t("dialog.sanity_intro"),
        xalign=0.0,
        wrap=True,
    )
    body.append(intro)

    group = Adw.PreferencesGroup()
    entries: dict[int, Adw.EntryRow] = {}
    for pos in positions:
        row = Adw.EntryRow(title=t("dialog.sanity_pos", pos=pos))
        row.add_css_class("mono")
        group.add(row)
        entries[pos] = row
    body.append(group)

    pass_row: Adw.PasswordEntryRow | None = None
    if expected_passphrase:
        pass_note = Gtk.Label(
            label=t("dialog.sanity_pass_note"),
            xalign=0.0,
            wrap=True,
        )
        pass_note.add_css_class("warning-label")
        body.append(pass_note)

        pass_group = Adw.PreferencesGroup()
        pass_row = Adw.PasswordEntryRow(title=t("dialog.sanity_pass_placeholder"))
        pass_group.add(pass_row)
        body.append(pass_group)

    error_lbl = Gtk.Label(label="", xalign=0.0, wrap=True)
    error_lbl.add_css_class("warning-label")
    error_lbl.set_visible(False)
    body.append(error_lbl)

    btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    btn_row.set_halign(Gtk.Align.END)

    cancel_btn = Gtk.Button(label=t("dialog.cancel"))
    cancel_btn.connect("clicked", lambda _b: dlg.close())
    btn_row.append(cancel_btn)

    confirm_btn = Gtk.Button(label=t("dialog.sanity_confirm"))
    confirm_btn.add_css_class("suggested-action")
    btn_row.append(confirm_btn)
    body.append(btn_row)

    def _submit(*_args: object) -> None:
        answers = {pos: row.get_text().strip() for pos, row in entries.items()}
        if not backup_check.verify_answers(mnemonic, answers):
            wrong = [
                pos
                for pos, ans in answers.items()
                if not backup_check.verify_answers(mnemonic, {pos: ans})
            ]
            wrong_str = ", ".join(f"#{p:02d}" for p in wrong)
            error_lbl.set_label(t("dialog.sanity_wrong", wrong=wrong_str))
            error_lbl.set_visible(True)
            return
        if expected_passphrase and pass_row is not None:
            typed_pass = pass_row.get_text()
            if not hmac.compare_digest(
                typed_pass.encode("utf-8"), expected_passphrase.encode("utf-8")
            ):
                error_lbl.set_label(t("dialog.sanity_pass_wrong"))
                error_lbl.set_visible(True)
                return
        dlg.close()
        on_success()

    confirm_btn.connect("clicked", _submit)
    for row in entries.values():
        row.connect("entry-activated", _submit)
    if pass_row is not None:
        pass_row.connect("entry-activated", _submit)

    toolbar.set_content(body)
    dlg.set_child(toolbar)
    dlg.present(parent)
