"""Testes unitários headless da máquina de estados Poka-Yoke (src/bip84_vault/ui/state.py).

Usa exclusivamente vetores públicos BIP39/BIP84 (nunca seeds reais).
"""

from __future__ import annotations

import pytest

from bip84_vault import crypto_engine, memory_sanitizer, network_guard
from bip84_vault.ui.state import SIMULATION_ASCII_WARNING, VaultState

TEST_MNEMONIC = "abandon " * 11 + "about"


def _offline_state() -> network_guard.NetworkState:
    return network_guard.NetworkState(
        online=False,
        active_interfaces=[],
        nm_networking="disabled",
        radios_blocked=True,
    )


def _online_state() -> network_guard.NetworkState:
    return network_guard.NetworkState(
        online=True,
        active_interfaces=["wlo1"],
        nm_networking="enabled",
        radios_blocked=False,
    )


def test_poka_yoke_steps_and_guards():
    state = VaultState(network=_online_state())

    # Passo 1: online -> não pode gerar nem exportar
    assert state.current_step == 1
    assert state.can_go_offline is True
    assert state.can_generate is False
    assert state.can_validate is False
    assert state.can_export is False

    # Modo simulação libera geração mesmo online
    state.simulation_mode = True
    assert state.can_generate is True
    assert state.current_step == 2

    # Sem simulação, ficar offline também libera geração
    state.simulation_mode = False
    state.network = _offline_state()
    assert state.can_go_offline is False
    assert state.can_generate is True
    assert state.current_step == 2

    # Tentar validar sem carteira deve falhar
    with pytest.raises(RuntimeError):
        state.mark_backup_validated()


def test_wallet_lifecycle_formatting_and_wipe():
    state = VaultState(network=_offline_state())
    state.set_multimodal_entropy(b"\xaa" * 32, "multimodal:aaaaaaaaaaaaaaaa")
    assert state.has_multimodal_entropy is True
    assert state.get_multimodal_entropy_bytes() == b"\xaa" * 32

    wallet, metrics = crypto_engine.derive_bip84_with_metrics(
        TEST_MNEMONIC,
        passphrase="TREZOR",
    )
    words = crypto_engine.word_indices(TEST_MNEMONIC)
    state.load_generated_wallet(TEST_MNEMONIC, "TREZOR", wallet, words, metrics)

    # Entropia multimodal foi consumida e zerada imediatamente
    assert state.has_multimodal_entropy is False
    assert state.multimodal_code == ""
    assert state.has_secrets is True
    assert state.has_passphrase is True

    # Passo 3: carteira carregada, aguardando teste de sanidade
    assert state.current_step == 3
    assert state.can_validate is True
    assert state.can_export is False

    # Formatação Markdown GFM e ocultação
    md = state.format_seed_markdown()
    assert "| Pos | Palavra" in md
    assert "| 01  | abandon" in md
    assert "| 12  | about" in md
    state.seed_hidden = True
    assert "Tabela oculta" in state.format_seed_markdown()
    assert "| 01  | abandon" in state.format_seed_markdown(respect_hidden=False)

    # Artefatos públicos: zprv oculto por padrão, passphrase nunca exibida
    pub_masked = state.format_public_artifacts()
    assert "b4e3f5ed" in pub_masked
    assert "(oculta)" in pub_masked
    assert "zprv" in pub_masked
    assert "TREZOR" not in pub_masked
    assert SIMULATION_ASCII_WARNING not in pub_masked

    # Revelar zprv sob demanda
    state.zprv_visible = True
    pub_revealed = state.format_public_artifacts()
    assert "zprv" in pub_revealed
    assert "(oculta)" not in pub_revealed

    # Aviso de modo simulação aparece no topo quando ativo
    state.simulation_mode = True
    assert state.format_public_artifacts().startswith(SIMULATION_ASCII_WARNING)

    # Saúde da carteira
    level, summary = state.format_health_summary()
    assert level in {"good", "warn", "danger"}
    assert "NOTA DE SAÚDE:" in summary

    # Passo 4: após validação de backup, exportação liberada
    state.mark_backup_validated()
    assert state.current_step == 4
    assert state.can_validate is False
    assert state.can_export is True

    # Wipe total sanitiza tudo e retorna ao passo 2 (offline sem carteira)
    state.wipe_all()
    assert state.has_secrets is False
    assert state.wallet is None
    assert state.words == []
    assert state.metrics is None
    assert state.backup_validated is False
    assert state.current_mnemonic() is None
    assert state.current_account_zprv() is None
    assert state.format_seed_markdown() == ""
    assert state.format_public_artifacts() == ""
    assert state.format_health_summary()[0] == "idle"
    assert state.current_step == 2


def test_clear_clipboard_uses_gdk4_when_available(monkeypatch):
    called = {"gdk4": 0}

    def fake_gdk4() -> bool:
        called["gdk4"] += 1
        return True

    monkeypatch.setattr(memory_sanitizer, "_clear_gdk4_clipboard", fake_gdk4)
    memory_sanitizer.clear_clipboard()
    assert called["gdk4"] == 1


def test_seed_codes_line_in_state_and_cold_backup_html(tmp_path):
    from bip84_vault import exporter

    state = VaultState(network=_offline_state())
    wallet, metrics = crypto_engine.derive_bip84_with_metrics(TEST_MNEMONIC)
    words = crypto_engine.word_indices(TEST_MNEMONIC)
    state.load_generated_wallet(TEST_MNEMONIC, "", wallet, words, metrics)

    expected_line = " ".join(["0001"] * 11 + ["0004"])
    assert state.format_seed_codes_line() == expected_line
    assert crypto_engine.mnemonic_from_indices(expected_line.split()) == TEST_MNEMONIC

    html_path = exporter.export_cold_backup(
        wallet, words, passphrase_enabled=False, outdir=tmp_path
    )
    content = html_path.read_text(encoding="utf-8")
    assert f'<pre id="seed-codes" class="seed-codes">{expected_line}</pre>' in content
    assert "copySeedCodes()" in content


def test_airgap_indicator_status_all_states_and_locales():
    from bip84_vault import i18n

    original_locale = i18n.get_locale()
    try:
        for loc in i18n.SUPPORTED_LOCALES:
            i18n.set_locale(loc, persist=False)

            state = VaultState(network=_online_state(), simulation_mode=False)
            level, label, tooltip = state.airgap_indicator_status()
            assert level == "online"
            assert label and not label.startswith("airgap.")
            assert "wlo1" in tooltip

            state.simulation_mode = True
            level, label, tooltip = state.airgap_indicator_status()
            assert level == "sim"
            assert label and not label.startswith("airgap.")
            assert "wlo1" in tooltip

            state.simulation_mode = False
            state.network = _offline_state()
            level, label, tooltip = state.airgap_indicator_status()
            assert level == "offline"
            assert label and not label.startswith("airgap.")
            assert tooltip and not tooltip.startswith("airgap.")
    finally:
        i18n.set_locale(original_locale, persist=False)
