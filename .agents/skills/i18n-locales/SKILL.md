---
name: i18n-locales
description: "Use esta skill para adicionar novos idiomas (locales), atualizar traduções ou auditar a internacionalização (UI GTK4, artefatos HTML, relatório ELI5 e testes) no SeedShield / bip84-offline-vault."
---

# Skill: Internacionalização e Adição de Locales (`i18n-locales`)

Siga este procedimento passo a passo sempre que adicionar um novo idioma ou alterar chaves de tradução no projeto.

## 🛡️ Invariantes Inquebráveis
1. **Wordlist BIP39 sempre em inglês (CA-02):** Nunca traduza as 2048 palavras BIP39 nem os índices `0001–2048`.
2. **Confirmação destrutiva universal:** A palavra digitada nos diálogos de wipe/saída (`BITCOIN`) permanece sempre `BITCOIN` (ASCII).
3. **Zero rede e persistência XDG:** O motor `src/bip84_vault/i18n.py` usa apenas stdlib (`json`, `os`, `pathlib`) e grava preferências em `$XDG_CONFIG_HOME/bip84-vault/settings.json` (fallback `~/.config/bip84-vault/settings.json`).
4. **Cuidado com Pango Markup em GTK4/libadwaita:** `Adw.ComboRow(title=...)` e `Adw.ActionRow(title=...)` interpretam Pango markup — evite `&` não escapado em títulos de rows (`settings.language_row`, etc.).
5. **Isolamento de testes:** `tests/conftest.py` isola `XDG_CONFIG_HOME` para que o `settings.json` do host nunca afete `pytest`.

---

## Passo 1 — Registrar o Locale em `src/bip84_vault/i18n.py`
1. Adicione o código do locale (ex.: `"ru"`) em `SUPPORTED_LOCALES`.
2. Adicione o rótulo nativo em `LOCALE_LABELS` (ex.: `"ru": "Русский (Russian)"`).
3. Atualize `normalize_locale(raw)` para mapear prefixos POSIX/BCP47 (ex.: `if cleaned.startswith("ru"): return "ru"`).

---

## Passo 2 — Criar `src/bip84_vault/locales/<locale>.json`
1. Use `src/bip84_vault/locales/en.json` como referência canônica.
2. Traduza **100% das chaves**, mantendo:
   - Exatamente o mesmo conjunto de chaves que `en.json`.
   - Exatamente os mesmos placeholders `{ifaces}`, `{lang}`, `{pos:02d}`, `{wrong}`, `{dest}`, `{count}`, `{mean:.1f}`, `{min:.1f}`, `{max:.1f}`, `{healthy:.1f}`.
   - `export.html_lang` com o código BCP47 correto (ex.: `"ru"`, `"zh-CN"`, `"pt-BR"`).
   - `export.yes` / `export.no` traduzidos (usados no badge de passphrase do `cold_backup_<fp>.html`).
   - Todas as 6 métricas ELI5 (`metric.H2.*`, `metric.Runs.*`, `metric.BIP39.*`, `metric.Edge.*`, `metric.NAF.*`, `metric.KS.*`).
3. Verifique suporte de fontes para o alfabeto nos HTMLs em `src/bip84_vault/exporter.py`:
   - `DejaVu Sans Mono` cobre Latin, Cirílico e Grego.
   - `Noto Sans CJK SC` / `WenQuanYi Zen Hei` cobrem CJK.
   - `_audit_html_text()` valida `export.passphrase_enabled` automaticamente para todo locale em `SUPPORTED_LOCALES`.

---

## Passo 3 — Cobrir em `tests/test_i18n.py`
1. Adicione casos do novo locale em `test_normalize_locale` (ex.: `"ru_RU.UTF-8"` → `"ru"`).
2. Adicione a tupla `(loc, html_lang, yes_badge, no_badge)` em `test_exported_html_artifacts_in_all_locales_without_leaks` — isso testa automaticamente:
   - Paridade 100% de chaves e placeholders (`test_all_locale_catalogs_have_identical_keys_and_placeholders`).
   - Geração de `cold_backup_<fp>.html` (com e sem passphrase) e `entropy_report_<fp>.html`.
   - Auditoria via `exporter.audit_exported_artifact()` no novo idioma.
   - Zero vazamento de passphrase e `zprv`.

---

## Passo 4 — Validação Completa (Testes + Smoke Test GTK4 + AppImage)
Execute:
```bash
.venv/bin/ruff format --check src tests && \
.venv/bin/ruff check src tests && \
bash scripts/verify_wordlist.sh --allow-missing && \
.venv/bin/pytest -q
```

Smoke test GTK4 em todos os idiomas suportados (garante zero warnings de Pango/markup):
```bash
PYTHONPATH=src /usr/bin/python3 -c "
from bip84_vault import i18n
from bip84_vault.ui._gtk import GLib
from bip84_vault.ui.app import VaultApplication

for loc in i18n.SUPPORTED_LOCALES:
    i18n.set_locale(loc, persist=False)
    app = VaultApplication()
    app.connect_after('activate', lambda a, l=loc: (print(l, a._window.get_title()), a._window._on_open_settings(), GLib.idle_add(a.quit)))
    assert app.run([]) == 0
"
```

Reconstrua o AppImage para teste manual:
```bash
bash packaging/appimage/build_appimage.sh
```
