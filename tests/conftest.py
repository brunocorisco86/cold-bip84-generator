"""Fixtures globais da suíte pytest: isolamento de preferências XDG do usuário."""

from __future__ import annotations

import pytest

from bip84_vault import i18n


@pytest.fixture(autouse=True)
def _isolated_xdg_config(monkeypatch: pytest.MonkeyPatch, tmp_path):
    """Isola ~/.config/bip84-vault/settings.json para testes determinísticos."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg_cfg"))
    monkeypatch.setenv("LANG", "pt_BR.UTF-8")
    monkeypatch.delenv("LC_ALL", raising=False)
    monkeypatch.delenv("LC_MESSAGES", raising=False)
    i18n.reset_locale_cache()
    yield
    i18n.reset_locale_cache()
