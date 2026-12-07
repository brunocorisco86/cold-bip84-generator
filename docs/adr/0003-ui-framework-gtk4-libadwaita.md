# ADR-0003 — Migração da Camada de UI para GTK4 + libadwaita (`PyGObject`)

- **Status:** Aceito
- **Data:** 2026-12-06
- **Decisores:** Bruno Conter (`release-engineer`, `ui-engineer`)

## Contexto
No MVP (`v0.1.0`) e na `v0.2.0`, a interface gráfica foi implementada em `tkinter` ([ADR-0001](0001-stack-python-and-oracle.md)) em um arquivo monolítico (`src/bip84_vault/ui_main.py`, ~2.000 linhas). Antes de submeter o aplicativo ao **Flathub** (Sprint 7), foram identificados quatro limitadores estruturais:

1. **Percepção de confiança e aceitação no Flathub:** Aplicativos Tkinter apresentam estética X11 legada (sem antialiasing de cards/bordas ou widgets nativos modernos), reduzindo adoção em lojas Linux (GNOME Software / Discover).
2. **Wayland e HiDPI:** Tkinter não possui backend Wayland nativo (depende de XWayland), gerando texto borrado em monitores com *fractional scaling*.
3. **Empacotamento Flatpak:** O runtime `org.freedesktop.Platform` não fornece Tcl/Tk; seria necessário compilar Tcl/Tk dentro do manifesto Flatpak.
4. **Manutenibilidade e testabilidade:** A lógica de estado Poka-Yoke estava acoplada aos widgets Tkinter, dificultando testes headless e evolução modular.

## Decisão
1. **Migrar a camada de apresentação para GTK4 (`4.14+`) + libadwaita (`1.5+`) via `PyGObject` (`gi`)**, mantendo **100% do core Python intocado** (`crypto_engine.py`, `wallet_metrics.py`, `exporter.py`, `network_guard.py`, `memory_sanitizer.py`, `backup_check.py`, `multimodal_catalog.py`).
2. **Modularizar a UI em `src/bip84_vault/ui/`** separando uma máquina de estados headless (`ui/state.py`, 100% testável em `pytest` sem servidor gráfico) das views/widgets GTK4 (`app.py`, `window.py`, `widgets/`, `dialogs/`, `views/`).
3. **Zero expansão de supply chain Python (`pip`):** No Flathub, GTK4, libadwaita, PyGObject e Cairo são fornecidos e assinados pelo runtime oficial `org.gnome.Platform` (`47`/`48`), mantendo `requirements.lock` mínimo e auditável.
4. **Alvo de compatibilidade API:** Restringir o código a APIs estáveis de **GTK 4.14 + libadwaita 1.5**, garantindo execução idêntica tanto localmente no Ubuntu 24.04 / Linux Mint 22.2 (testes via AppImage) quanto no `org.gnome.Platform` do Flathub.
5. **Estratégia de transição segura:** Desenvolvimento na branch dedicada `feat/ui-gtk4-libadwaita`, mantendo `--legacy-tk` como fallback temporário até a validação completa do AppImage GTK4 e corte da `v0.3.0`.

## Consequências
- ✅ Visual nativo moderno Linux/Flathub (Dark Mode nativo, Wayland/HiDPI cristalinos, `Adw.ViewStack`, `Adw.ToastOverlay`, `Adw.Dialog`, XDG File Portal).
- ✅ Gráfico Radar de 6 métricas renderizado em **Cairo vetorial antialiaseado** (substituindo `tk.Canvas`).
- ✅ Sanitização de clipboard (`memory_sanitizer.clear_clipboard`) compatível com Wayland e X11 via `Gdk.Clipboard`.
- ✅ Performance preservada: startup < 400 ms, RAM < 80 MB, zero freeze via `threading.Thread` + `GLib.idle_add`.
- ⚠️ Desenvolvimento local em Ubuntu/Mint requer pacotes de sistema `gir1.2-gtk-4.0` e `gir1.2-adw-1` (`python3-gi` e `python3-gi-cairo` já vêm pré-instalados).
- ⚠️ Caso no futuro o projeto mire Windows/macOS, seria necessário empacotar GTK4 via MSYS2/Homebrew ou avaliar um frontend alternativo.
