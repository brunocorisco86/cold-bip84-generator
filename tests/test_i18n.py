"""Testes do motor i18n, persistência XDG e paridade de chaves (BL-1401 / BL-1405)."""

from __future__ import annotations

import string

import pytest

from bip84_vault import i18n


def _placeholder_names(template: str) -> set[str]:
    return {
        field_name
        for _lit, field_name, _spec, _conv in string.Formatter().parse(template)
        if field_name is not None
    }


def test_all_locale_catalogs_have_identical_keys_and_placeholders():
    base = i18n.load_catalog("en")
    assert len(base) >= 70

    for loc in i18n.SUPPORTED_LOCALES:
        cat = i18n.load_catalog(loc)
        assert set(cat.keys()) == set(base.keys()), f"Chaves divergentes em {loc}"
        for key, en_val in base.items():
            assert cat[key].strip(), f"Tradução vazia em {loc}.{key}"
            assert _placeholder_names(cat[key]) == _placeholder_names(en_val), (
                f"Placeholders divergentes em {loc}.{key}"
            )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("pt_BR.UTF-8", "pt_BR"),
        ("pt-PT", "pt_BR"),
        ("es_ES.UTF-8", "es"),
        ("zh_CN.UTF-8", "zh_CN"),
        ("zh-Hans", "zh_CN"),
        ("ru_RU.UTF-8", "ru"),
        ("ru-RU", "ru"),
        ("en_US.UTF-8", "en"),
        ("C", "en"),
        ("", "en"),
        (None, "en"),
    ],
)
def test_normalize_locale(raw: str | None, expected: str):
    assert i18n.normalize_locale(raw) == expected


def test_settings_persistence_and_fallback(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("LANG", "es_AR.UTF-8")
    monkeypatch.delenv("LC_ALL", raising=False)
    monkeypatch.delenv("LC_MESSAGES", raising=False)
    i18n.reset_locale_cache()

    # Sem arquivo salvo -> detecta do ambiente
    assert i18n.get_locale() == "es"
    assert i18n.t("nav.donate") == "💛 Donar"

    # Salva preferência em zh_CN e recarrega do disco
    assert i18n.set_locale("zh_CN", persist=True) == "zh_CN"
    assert (tmp_path / "bip84-vault" / "settings.json").is_file()

    i18n.reset_locale_cache()
    assert i18n.get_locale() == "zh_CN"
    assert i18n.t("nav.donate") == "💛 捐赠"
    assert "3" in i18n.t("dialog.sanity_pos", pos=3)

    # Chave inexistente cai no próprio nome da chave sem levantar exceção
    assert i18n.t("non.existent.key") == "non.existent.key"

    # Restaura cache limpo
    i18n.reset_locale_cache()


@pytest.mark.parametrize(
    ("loc", "html_lang", "yes_badge", "no_badge"),
    [
        ("en", "en", "YES", "NO"),
        ("pt_BR", "pt-BR", "SIM", "NÃO"),
        ("es", "es", "SÍ", "NO"),
        ("zh_CN", "zh-CN", "是", "否"),
        ("ru", "ru", "ДА", "НЕТ"),
    ],
)
def test_exported_html_artifacts_in_all_locales_without_leaks(
    tmp_path, loc: str, html_lang: str, yes_badge: str, no_badge: str
):
    from bip84_vault import crypto_engine, exporter

    mnemonic = "abandon " * 11 + "about"
    wallet, metrics = crypto_engine.derive_bip84_with_metrics(mnemonic, passphrase="TREZOR")
    words = crypto_engine.word_indices(mnemonic)

    cold_path = exporter.export_cold_backup(
        wallet, words, passphrase_enabled=True, outdir=tmp_path / f"{loc}_y", locale=loc
    )
    cold_yes = cold_path.read_text(encoding="utf-8")
    assert f'<html lang="{html_lang}">' in cold_yes
    assert yes_badge in cold_yes
    assert "TREZOR" not in cold_yes
    audit_lines = exporter.audit_exported_artifact(cold_path)
    assert any("Cold" in line for line in audit_lines)

    cold_no = exporter.export_cold_backup(
        wallet, words, passphrase_enabled=False, outdir=tmp_path / f"{loc}_n", locale=loc
    ).read_text(encoding="utf-8")
    assert no_badge in cold_no

    report = exporter.export_entropy_report(
        wallet, metrics, outdir=tmp_path / f"{loc}_r", locale=loc
    ).read_text(encoding="utf-8")
    assert f'<html lang="{html_lang}">' in report
    assert "ELI5" in report
    assert "TREZOR" not in report
    assert crypto_engine.derive_account_zprv(mnemonic, passphrase="TREZOR") not in report
    if loc != "pt_BR":
        assert "Relatório Matemático" not in report
        assert "(SAUDÁVEL)" not in report
        assert "Carteira saudável" not in report

    metal_path = exporter.export_metal_punch_guide(
        wallet, words, passphrase_enabled=True, outdir=tmp_path / f"{loc}_m", locale=loc
    )
    metal_html = metal_path.read_text(encoding="utf-8")
    assert f'<html lang="{html_lang}">' in metal_html
    assert yes_badge in metal_html
    assert "TREZOR" not in metal_html
    assert exporter.audit_exported_artifact(metal_path)
    if loc != "pt_BR":
        assert "Manual de Punção" not in metal_html

    playbook_path = exporter.export_recovery_playbook(
        wallet, passphrase_enabled=True, outdir=tmp_path / f"{loc}_p", locale=loc
    )
    playbook_html = playbook_path.read_text(encoding="utf-8")
    assert f'<html lang="{html_lang}">' in playbook_html
    assert yes_badge in playbook_html
    assert "TREZOR" not in playbook_html
    assert exporter.audit_exported_artifact(playbook_path)
    if loc != "pt_BR":
        assert "Playbook de Recuperação" not in playbook_html


def test_multimodal_categories_and_state_format_are_translated_in_all_locales():
    from bip84_vault import crypto_engine, network_guard
    from bip84_vault.multimodal_catalog import MULTIMODAL_OPTIONS, MULTIMODAL_THEMES
    from bip84_vault.ui.state import VaultState

    mnemonic = "abandon " * 11 + "about"
    wallet, metrics = crypto_engine.derive_bip84_with_metrics(mnemonic)
    words = crypto_engine.word_indices(mnemonic)
    offline = network_guard.NetworkState(
        online=False, active_interfaces=[], nm_networking="disabled", radios_blocked=True
    )

    for loc in i18n.SUPPORTED_LOCALES:
        i18n.set_locale(loc, persist=False)
        # Todas as 41 categorias e 6 temas têm tradução no locale
        for cat_key in MULTIMODAL_OPTIONS:
            assert i18n.t(f"multimodal.cat.{cat_key}") != f"multimodal.cat.{cat_key}"
        for idx in range(len(MULTIMODAL_THEMES)):
            assert i18n.t(f"multimodal.theme.{idx}") != f"multimodal.theme.{idx}"

        state = VaultState(network=offline)
        state.load_generated_wallet(mnemonic, "", wallet, words, metrics)
        md = state.format_seed_markdown()
        assert i18n.t("results.md_col_word") in md
        pub = state.format_public_artifacts()
        assert i18n.t("results.addresses_heading") in pub
        # M6 (Disp) deve estar traduzido em todos os idiomas (nunca cair em português fora de pt_BR)
        assert i18n.t("metric.Disp.title") in pub
        if loc != "pt_BR":
            assert "Dispersão Grupo" not in pub
        state.simulation_mode = True
        sim_pub = state.format_public_artifacts()
        assert i18n.t("warning.simulation_ascii") in sim_pub
        if loc != "pt_BR":
            assert "ATENÇÃO — MODO SIMULAÇÃO" not in sim_pub
        _lvl, health = state.format_health_summary()
        assert i18n.t(f"status.{metrics.status}") in health


def test_multimodal_localized_options_in_all_locales():
    from bip84_vault.multimodal_catalog import MULTIMODAL_OPTIONS, get_localized_options

    for loc in i18n.SUPPORTED_LOCALES:
        for cat in ("materia", "estacoes", "cardeais", "cores", "animal"):
            opts = get_localized_options(cat, locale=loc)
            assert len(opts) == len(MULTIMODAL_OPTIONS[cat])
            if loc != "pt_BR":
                assert opts != MULTIMODAL_OPTIONS[cat]


def test_recovery_output_keys_and_recommendations_are_localized() -> None:
    from bip84_vault import crypto_engine
    from bip84_vault.ui.state import VaultState

    mnemonic = " ".join(["abandon"] * 11 + ["about"])
    _, metrics = crypto_engine.derive_bip84_with_metrics(mnemonic)

    i18n.set_locale("en", persist=False)
    recs = VaultState.localized_recommendations(metrics)
    assert recs
    joined_recs = "\n".join(recs)
    assert "Carteira" not in joined_recs
    assert "Saudável" not in joined_recs

    for loc in i18n.SUPPORTED_LOCALES:
        i18n.set_locale(loc, persist=False)
        status_txt = i18n.t(f"status.{metrics.status}")
        health_line = i18n.t("recovery.health_line", score=metrics.overall_score, status=status_txt)
        assert f"{metrics.overall_score:.1f}/100" in health_line
        assert status_txt in health_line
        addr_line = i18n.t(
            "recovery.addresses_evaluated",
            count=100,
            mean=96.5,
            min=92.7,
            max=99.8,
            healthy=100.0,
        )
        assert "100" in addr_line
        assert "96.5" in addr_line
