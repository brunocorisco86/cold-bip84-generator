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
