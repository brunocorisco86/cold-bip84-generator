"""Motor de internacionalização (i18n) e persistência local de preferências (BL-1401).

Suporta quatro idiomas:
- ``en``    — English (Standard)
- ``pt_BR`` — Português (Brasil)
- ``es``    — Español
- ``zh_CN`` — 简体中文 (Chinês Simplificado)

Regra criptográfica (CA-02): a wordlist BIP39 (``0001–2048``) permanece sempre
em inglês; este módulo traduz apenas interface, diálogos, artefatos e relatórios.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

SUPPORTED_LOCALES: tuple[str, ...] = ("en", "pt_BR", "es", "zh_CN", "ru")
DEFAULT_LOCALE = "en"

LOCALE_LABELS: dict[str, str] = {
    "en": "English (Standard)",
    "pt_BR": "Português (Brasil)",
    "es": "Español",
    "zh_CN": "简体中文 (Chinese)",
    "ru": "Русский (Russian)",
}

_LOCALES_DIR = Path(__file__).resolve().parent / "locales"
_CURRENT_LOCALE: str | None = None


def normalize_locale(raw: str | None) -> str:
    """Normaliza códigos POSIX/BCP47 (ex.: ``pt_BR.UTF-8``, ``zh-Hans``) para locale suportado."""
    if not raw:
        return DEFAULT_LOCALE
    cleaned = raw.split(".", 1)[0].split("@", 1)[0].replace("-", "_").strip().lower()
    if cleaned.startswith("pt"):
        return "pt_BR"
    if cleaned.startswith("es"):
        return "es"
    if cleaned.startswith("zh"):
        return "zh_CN"
    if cleaned.startswith("ru"):
        return "ru"
    if cleaned.startswith("en"):
        return "en"
    return DEFAULT_LOCALE


def detect_system_locale() -> str:
    """Detecta o idioma do ambiente (``LC_ALL`` > ``LC_MESSAGES`` > ``LANG``), fallback ``en``."""
    for env_key in ("LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(env_key)
        if val:
            return normalize_locale(val)
    return DEFAULT_LOCALE


def settings_file_path() -> Path:
    """Caminho do arquivo de preferências local (respeita ``XDG_CONFIG_HOME`` para Flatpak)."""
    base = os.environ.get("XDG_CONFIG_HOME")
    cfg_root = Path(base) if base else (Path.home() / ".config")
    return cfg_root / "bip84-vault" / "settings.json"


def load_settings() -> dict[str, Any]:
    """Lê preferências locais sem rede; retorna dict vazio se inexistente ou inválido."""
    path = settings_file_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(updates: dict[str, Any]) -> Path:
    """Mescla e persiste preferências locais em ``settings.json``."""
    path = settings_file_path()
    current = load_settings()
    current.update(updates)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(current, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


@lru_cache(maxsize=8)
def load_catalog(locale: str) -> dict[str, str]:
    """Carrega o catálogo JSON de traduções para o locale informado."""
    norm = normalize_locale(locale)
    path = _LOCALES_DIR / f"{norm}.json"
    if not path.is_file():
        path = _LOCALES_DIR / f"{DEFAULT_LOCALE}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(k): str(v) for k, v in data.items()}


def get_locale() -> str:
    """Retorna o locale ativo (preferência salva > detecção do sistema > ``en``)."""
    global _CURRENT_LOCALE
    if _CURRENT_LOCALE is not None:
        return _CURRENT_LOCALE
    saved = load_settings().get("locale")
    if isinstance(saved, str) and saved in SUPPORTED_LOCALES:
        _CURRENT_LOCALE = saved
    else:
        _CURRENT_LOCALE = detect_system_locale()
    return _CURRENT_LOCALE


def set_locale(locale: str, *, persist: bool = True) -> str:
    """Define o locale ativo (e opcionalmente persiste em ``settings.json``)."""
    global _CURRENT_LOCALE
    norm = normalize_locale(locale)
    _CURRENT_LOCALE = norm
    if persist:
        save_settings({"locale": norm})
    return norm


def reset_locale_cache() -> None:
    """Limpa o estado em memória (útil para testes unitários)."""
    global _CURRENT_LOCALE
    _CURRENT_LOCALE = None
    load_catalog.cache_clear()


def t(key: str, *, locale: str | None = None, **kwargs: Any) -> str:
    """Traduz ``key`` para o locale ativo (ou especificado), com fallback para ``en`` e ``key``."""
    active = normalize_locale(locale) if locale else get_locale()
    catalog = load_catalog(active)
    template = catalog.get(key)
    if template is None and active != DEFAULT_LOCALE:
        template = load_catalog(DEFAULT_LOCALE).get(key)
    if template is None:
        return key
    if not kwargs:
        return template
    try:
        return template.format(**kwargs)
    except (KeyError, ValueError):
        return template
