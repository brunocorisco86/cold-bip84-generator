"""Interface gráfica principal (Tkinter, dark mode, 4 zonas).

Responsável: agente ``ui-engineer`` · Sprint 3 · Referência: docs/UI_GUIDELINES.md.
"""

from __future__ import annotations

import sys
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import backup_check, crypto_engine, exporter, network_guard
from .memory_sanitizer import SecretSession, clear_clipboard

BG_DARK = "#0f1419"
BG_PANEL = "#161d24"
FG_TEXT = "#e6edf3"
FG_MUTED = "#8b949e"
RED_BANNER = "#b91c1c"
GREEN_BANNER = "#15803d"
ACCENT = "#f7931a"
MONO_FONT = ("DejaVu Sans Mono", 10)
MONO_BOLD = ("DejaVu Sans Mono", 10, "bold")
SIMULATION_ASCII_WARNING = (
    "╔══════════════════════════════════════════════════════╗\n"
    "║   /!\\  MODO TESTE / SIMULACAO ATIVO (CONECTADO!)     ║\n"
    "║  VOCE ESTA ONLINE COM RISCO DE EXPOSICAO NA REDE!    ║\n"
    "║  NAO UTILIZE ESTA zpub/ENDERECOS PARA FUNDOS REAIS!  ║\n"
    "╚══════════════════════════════════════════════════════╝\n\n"
)

MULTIMODAL_OPTIONS: dict[str, tuple[str, ...]] = {
    "animal": (
        "Cachorro",
        "Gato",
        "Coruja",
        "Lobo",
        "Raposa",
        "Falcão",
        "Águia",
        "Leão",
        "Tigre",
        "Urso",
        "Golfinho",
        "Baleia",
        "Polvo",
        "Tartaruga",
        "Cavalo",
        "Cervo",
        "Pantera",
        "Lince",
        "Pinguim",
        "Tucano",
        "Arara",
        "Camaleão",
        "Elefante",
        "Rinoceronte",
    ),
    "pais": (
        "Brasil",
        "Portugal",
        "Argentina",
        "Uruguai",
        "Chile",
        "México",
        "Canadá",
        "Estados Unidos",
        "Japão",
        "Coreia do Sul",
        "Suíça",
        "Noruega",
        "Suécia",
        "Finlândia",
        "Islândia",
        "Alemanha",
        "França",
        "Itália",
        "Espanha",
        "Irlanda",
        "Reino Unido",
        "Austrália",
        "Nova Zelândia",
        "Índia",
    ),
    "musica": (
        "Rock",
        "Jazz",
        "Blues",
        "MPB",
        "Samba",
        "Bossa Nova",
        "Clássica",
        "Eletrônica",
        "Lo-Fi",
        "Synthwave",
        "Metal",
        "Punk",
        "Reggae",
        "Soul",
        "Funk",
        "Hip-Hop",
        "Folk",
        "Country",
        "Indie",
        "Sertanejo",
        "Forró",
        "Choro",
        "Ópera",
        "Ambient",
    ),
    "pintura": (
        "Impressionismo",
        "Expressionismo",
        "Barroco",
        "Rococó",
        "Renascimento",
        "Cubismo",
        "Surrealismo",
        "Realismo",
        "Romantismo",
        "Neoclassicismo",
        "Art Nouveau",
        "Art Déco",
        "Pop Art",
        "Minimalismo",
        "Abstracionismo",
        "Futurismo",
        "Dadaísmo",
        "Fauvismo",
        "Pontilhismo",
        "Simbolismo",
        "Construtivismo",
        "Gótico",
        "Ukiyo-e",
        "Street Art",
    ),
}


class VaultApp:
    """Aplicação desktop Tkinter em 4 zonas (BL-301, BL-302, BL-303, BL-308, BL-309)."""

    def __init__(self, root: Any) -> None:
        import tkinter as tk
        from tkinter import ttk

        self.tk = tk
        self.root = root
        self.root.title("BIP84 Offline Vault — Cold Storage & Air-Gap Switch")
        self.root.minsize(1024, 720)
        self.root.configure(bg=BG_DARK)
        self._icon_photo: Any = None
        icon_path = Path(__file__).resolve().parent / "assets" / "airgap_vault_icon.png"
        if icon_path.is_file():
            try:
                self._icon_photo = tk.PhotoImage(file=str(icon_path))
                self.root.iconphoto(True, self._icon_photo)
            except tk.TclError:
                pass

        downloads = Path.home() / "Downloads"
        self.default_export_dir = downloads if downloads.is_dir() else Path.home()

        self.session = SecretSession()
        self.current_wallet: crypto_engine.WalletInfo | None = None
        self.current_words: list[crypto_engine.WordIndex] = []
        self.current_passphrase_enabled = False
        self.current_passphrase_value = ""
        self.backup_validated = False
        self.has_exported = False
        self.seed_hidden = False
        self.zprv_visible = False
        self.net_state = network_guard.NetworkState(online=True)
        self._qr_photo: Any = None
        self.loaded_bundle_files: dict[str, bytes] = {}
        self.multimodal_entropy_bytes = bytearray()
        self._cached_host_signals: dict[str, str] = {
            "mac_address": "desconhecido",
            "ssid": "offline/nenhum",
        }
        self._poll_in_flight = False
        self._closing = False
        threading.Thread(target=self._prefetch_host_signals, daemon=True).start()

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TNotebook", background=BG_DARK, borderwidth=0)
        style.configure("TNotebook.Tab", background=BG_PANEL, foreground=FG_TEXT, padding=[12, 5])
        style.map(
            "TNotebook.Tab", background=[("selected", ACCENT)], foreground=[("selected", "#000")]
        )
        style.configure(
            "TProgressbar",
            troughcolor=BG_DARK,
            background=ACCENT,
            bordercolor=BG_DARK,
            lightcolor=ACCENT,
            darkcolor=ACCENT,
        )
        style.configure(
            "TCombobox",
            fieldbackground=BG_DARK,
            background=BG_PANEL,
            foreground=FG_TEXT,
            arrowcolor=ACCENT,
        )

        self._build_zone1_banner()
        self._build_zone2_config()
        self._build_zone3_results()
        self._build_zone4_actions()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._poll_network()

    # ------------------------------------------------------------------ Zona 1
    def _build_zone1_banner(self) -> None:
        tk = self.tk
        self.banner = tk.Frame(self.root, bg=RED_BANNER, padx=12, pady=8)
        self.banner.pack(fill="x")

        self.banner_label = tk.Label(
            self.banner,
            text="STATUS: VERIFICANDO REDE...",
            bg=RED_BANNER,
            fg="#ffffff",
            font=MONO_BOLD,
        )
        self.banner_label.pack(side="left")

        self.sim_var = tk.BooleanVar(value=False)
        self.sim_chk = tk.Checkbutton(
            self.banner,
            text="Modo Teste/Simulação",
            variable=self.sim_var,
            command=self._on_toggle_simulation,
            bg=RED_BANNER,
            fg="#ffffff",
            selectcolor=BG_DARK,
            activebackground=RED_BANNER,
            font=MONO_FONT,
        )
        self.sim_chk.pack(side="right", padx=(8, 0))

        tk.Button(
            self.banner,
            text="⚙ Pasta Padrão",
            command=self._on_configure_export_dir,
            bg=BG_DARK,
            fg=FG_TEXT,
            font=MONO_FONT,
        ).pack(side="right", padx=(6, 0))

        self.reconnect_btn = tk.Button(
            self.banner,
            text="🧹 Limpar RAM & Religar Rede",
            command=self._on_wipe_and_reconnect,
            bg=BG_DARK,
            fg="#ffffff",
            font=MONO_BOLD,
        )
        self.reconnect_btn.pack(side="right", padx=(6, 0))

        self.offline_btn = tk.Button(
            self.banner,
            text="Desligar Rede (Modo Offline)",
            command=self._on_go_offline,
            bg=BG_DARK,
            fg="#ffffff",
            font=MONO_BOLD,
        )
        self.offline_btn.pack(side="right")

    # ------------------------------------------------------------------ Zona 2
    def _build_zone2_config(self) -> None:
        tk = self.tk
        frame = tk.Frame(self.root, bg=BG_PANEL, padx=12, pady=10)
        frame.pack(fill="x", padx=10, pady=(8, 4))

        row1 = tk.Frame(frame, bg=BG_PANEL)
        row1.pack(fill="x")

        tk.Label(row1, text="Tamanho:", bg=BG_PANEL, fg=FG_TEXT, font=MONO_BOLD).pack(side="left")
        self.word_count_var = tk.IntVar(value=12)
        for count in (12, 24):
            tk.Radiobutton(
                row1,
                text=f"{count} Palavras",
                variable=self.word_count_var,
                value=count,
                bg=BG_PANEL,
                fg=FG_TEXT,
                selectcolor=BG_DARK,
                font=MONO_FONT,
            ).pack(side="left", padx=6)

        tk.Label(
            row1, text="| Entropia extra (dados/moedas):", bg=BG_PANEL, fg=FG_MUTED, font=MONO_FONT
        ).pack(side="left", padx=(12, 4))
        entry_style: dict[str, Any] = {
            "bg": BG_DARK,
            "fg": FG_TEXT,
            "insertbackground": FG_TEXT,
            "disabledbackground": "#11161c",
            "disabledforeground": FG_MUTED,
            "relief": "flat",
            "highlightthickness": 1,
            "highlightbackground": "#2b3643",
            "highlightcolor": ACCENT,
            "font": MONO_FONT,
        }
        self.extra_entropy_entry = tk.Entry(row1, width=22, **entry_style)
        self.extra_entropy_entry.pack(side="left", fill="x", expand=True)
        tk.Button(
            row1,
            text="🎲 Multimodal...",
            command=self._on_open_entropy_modal,
            bg=BG_DARK,
            fg=ACCENT,
            font=MONO_BOLD,
        ).pack(side="left", padx=(6, 0))

        row2 = tk.Frame(frame, bg=BG_PANEL)
        row2.pack(fill="x", pady=(6, 0))

        self.use_pass_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            row2,
            text="Ativar BIP39 Passphrase",
            variable=self.use_pass_var,
            command=self._refresh_controls,
            bg=BG_PANEL,
            fg=FG_TEXT,
            selectcolor=BG_DARK,
            font=MONO_FONT,
        ).pack(side="left")

        tk.Label(row2, text="Passphrase:", bg=BG_PANEL, fg=FG_MUTED, font=MONO_FONT).pack(
            side="left", padx=(8, 2)
        )
        self.pass_entry = tk.Entry(row2, show="•", width=18, **entry_style)
        self.pass_entry.pack(side="left")

        tk.Label(row2, text="Confirmar:", bg=BG_PANEL, fg=FG_MUTED, font=MONO_FONT).pack(
            side="left", padx=(8, 2)
        )
        self.pass_confirm_entry = tk.Entry(row2, show="•", width=18, **entry_style)
        self.pass_confirm_entry.pack(side="left")

        self.show_pass = False
        self.toggle_pass_btn = tk.Button(
            row2,
            text="👁",
            command=self._toggle_pass_visibility,
            bg=BG_DARK,
            fg=FG_TEXT,
            font=MONO_FONT,
        )
        self.toggle_pass_btn.pack(side="left", padx=4)

        self.generate_btn = tk.Button(
            row2,
            text="⚡ GERAR NOVA CARTEIRA BIP84",
            command=self._on_generate,
            bg=ACCENT,
            fg="#000000",
            font=MONO_BOLD,
        )
        self.generate_btn.pack(side="right")

    # ------------------------------------------------------------------ Zona 3
    def _build_zone3_results(self) -> None:
        tk = self.tk
        from tkinter import ttk

        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True, padx=10, pady=4)

        # Aba 1: Carteira Gerada
        tab_wallet = tk.Frame(notebook, bg=BG_DARK)
        notebook.add(tab_wallet, text="Carteira Gerada (Cold × Watch-Only)")

        left = tk.Frame(
            tab_wallet,
            bg=BG_PANEL,
            padx=10,
            pady=10,
            highlightthickness=1,
            highlightbackground="#26303d",
        )
        left.pack(side="left", fill="y", expand=False, padx=(0, 6))

        tk.Label(
            left, text="TABELA MNEMÔNICA (COLD STORAGE)", bg=BG_PANEL, fg=ACCENT, font=MONO_BOLD
        ).pack(anchor="w")
        self.seed_text = tk.Text(
            left, bg=BG_DARK, fg=FG_TEXT, font=MONO_FONT, state="disabled", width=54, height=15
        )
        self.seed_text.pack(fill="both", expand=True, pady=4)
        self.toggle_seed_btn = tk.Button(
            left,
            text="👁 Ocultar / Revelar Tabela",
            command=self._toggle_seed_visibility,
            bg=BG_DARK,
            fg=FG_TEXT,
            font=MONO_FONT,
        )
        self.toggle_seed_btn.pack(anchor="w")

        right = tk.Frame(
            tab_wallet,
            bg=BG_PANEL,
            padx=10,
            pady=10,
            highlightthickness=1,
            highlightbackground="#26303d",
        )
        right.pack(side="right", fill="both", expand=True, padx=(4, 0))

        tk.Label(
            right, text="ARTEFATOS (WATCH-ONLY & CHAVE)", bg=BG_PANEL, fg=ACCENT, font=MONO_BOLD
        ).pack(anchor="w", pady=(0, 4))

        right_body = tk.Frame(right, bg=BG_PANEL)
        right_body.pack(fill="both", expand=True)

        info_col = tk.Frame(right_body, bg=BG_PANEL)
        info_col.pack(side="left", fill="both", expand=True, padx=(0, 8))

        self.public_text = tk.Text(
            info_col, bg=BG_DARK, fg=FG_TEXT, font=MONO_FONT, state="disabled", height=16, width=48
        )
        self.public_text.tag_configure("warn", foreground="#f87171", font=MONO_BOLD)
        self.public_text.pack(fill="both", expand=True)

        priv_bar = tk.Frame(info_col, bg=BG_PANEL)
        priv_bar.pack(fill="x", pady=(6, 0))
        self.toggle_zprv_btn = tk.Button(
            priv_bar,
            text="👁 Mostrar zprv",
            command=self._toggle_zprv_visibility,
            bg=BG_DARK,
            fg=FG_TEXT,
            font=MONO_FONT,
        )
        self.toggle_zprv_btn.pack(side="left", padx=(0, 8))
        self.include_zprv_var = tk.BooleanVar(value=False)
        self.include_zprv_chk = tk.Checkbutton(
            priv_bar,
            text="Enviar zprv na Ficha Cold (HTML)",
            variable=self.include_zprv_var,
            bg=BG_PANEL,
            fg=FG_MUTED,
            selectcolor=BG_DARK,
            activebackground=BG_PANEL,
            font=MONO_FONT,
        )
        self.include_zprv_chk.pack(side="left")

        qr_col = tk.Frame(right_body, bg=BG_PANEL)
        qr_col.pack(side="right", fill="y", padx=(4, 0))
        self.qr_label = tk.Label(
            qr_col, bg=BG_DARK, fg=FG_MUTED, text="[QR Code da zpub]", padx=24, pady=24
        )
        self.qr_label.pack(pady=(0, 6))
        self.export_qr_btn = tk.Button(
            qr_col,
            text="🖼 Baixar QR (PNG)",
            command=self._on_export_qr_png,
            bg=BG_DARK,
            fg=FG_TEXT,
            font=MONO_FONT,
        )
        self.export_qr_btn.pack(fill="x", pady=(0, 4))
        self.copy_zpub_btn = tk.Button(
            qr_col,
            text="📋 Copiar zpub",
            command=self._on_copy_zpub,
            bg=BG_DARK,
            fg=FG_TEXT,
            font=MONO_FONT,
        )
        self.copy_zpub_btn.pack(fill="x")

        # Aba 2: Auditoria / Recuperação Inversa (BL-308)
        tab_recover = tk.Frame(notebook, bg=BG_DARK, padx=10, pady=10)
        notebook.add(tab_recover, text="Auditoria / Recuperação Inversa (0001-2048)")

        tk.Label(
            tab_recover,
            text="Códigos 0001–2048 (separados por espaço):",
            bg=BG_DARK,
            fg=FG_TEXT,
            font=MONO_BOLD,
        ).pack(anchor="w")
        self.recover_codes_entry = tk.Entry(
            tab_recover, bg=BG_PANEL, fg=FG_TEXT, insertbackground=FG_TEXT, font=MONO_FONT
        )
        self.recover_codes_entry.pack(fill="x", pady=4)

        rec_row = tk.Frame(tab_recover, bg=BG_DARK)
        rec_row.pack(fill="x", pady=4)
        tk.Label(
            rec_row, text="Passphrase (opcional):", bg=BG_DARK, fg=FG_MUTED, font=MONO_FONT
        ).pack(side="left")
        self.recover_pass_entry = tk.Entry(
            rec_row,
            show="•",
            bg=BG_PANEL,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            font=MONO_FONT,
            width=28,
        )
        self.recover_pass_entry.pack(side="left", padx=6)
        tk.Button(
            rec_row,
            text="Reconstruir & Auditar",
            command=self._on_recover_audit,
            bg=ACCENT,
            fg="#000",
            font=MONO_BOLD,
        ).pack(side="left")
        tk.Button(
            rec_row,
            text="Auditar Arquivo / Pacote",
            command=self._on_audit_file,
            bg=BG_PANEL,
            fg=FG_TEXT,
            font=MONO_FONT,
        ).pack(side="left", padx=6)

        self.bundle_bar = tk.Frame(tab_recover, bg=BG_DARK)
        tk.Label(
            self.bundle_bar,
            text="Arquivos do pacote:",
            bg=BG_DARK,
            fg=FG_MUTED,
            font=MONO_FONT,
        ).pack(side="left", padx=(0, 6))
        self.bundle_var = tk.StringVar()
        self.bundle_combo = ttk.Combobox(
            self.bundle_bar,
            textvariable=self.bundle_var,
            state="readonly",
            width=30,
            font=MONO_FONT,
        )
        self.bundle_combo.pack(side="left", padx=(0, 6))
        tk.Button(
            self.bundle_bar,
            text="Exportar Selecionado...",
            command=self._on_export_bundle_member,
            bg=ACCENT,
            fg="#000",
            font=MONO_BOLD,
        ).pack(side="left", padx=(0, 6))
        tk.Button(
            self.bundle_bar,
            text="Exportar Todos...",
            command=self._on_export_bundle_all,
            bg=BG_PANEL,
            fg=FG_TEXT,
            font=MONO_FONT,
        ).pack(side="left")

        self.recover_output = tk.Text(
            tab_recover, bg=BG_PANEL, fg=FG_TEXT, font=MONO_FONT, state="disabled"
        )
        self.recover_output.tag_configure("warn", foreground="#f87171", font=MONO_BOLD)
        self.recover_output.pack(fill="both", expand=True, pady=(6, 0))

    # ------------------------------------------------------------------ Zona 4
    def _build_zone4_actions(self) -> None:
        tk = self.tk
        from tkinter import ttk

        outer = tk.Frame(self.root, bg=BG_PANEL, padx=12, pady=8)
        outer.pack(fill="x", padx=10, pady=(4, 10))

        step_bar = tk.Frame(outer, bg=BG_PANEL)
        step_bar.pack(fill="x", pady=(0, 6))
        self.step_labels: list[Any] = []
        for title in (
            "1. Air-Gap / Simulação",
            "2. Gerar Seed",
            "3. Validar Backup",
            "4. Exportar Artefatos",
        ):
            lbl = tk.Label(step_bar, text=title, bg=BG_PANEL, fg=FG_MUTED, font=MONO_FONT)
            lbl.pack(side="left", padx=(0, 14))
            self.step_labels.append(lbl)

        bar = tk.Frame(outer, bg=BG_PANEL)
        bar.pack(fill="x")

        self.validate_btn = tk.Button(
            bar,
            text="1. Validar Backup (Obrigatório)",
            command=self._on_open_sanity_modal,
            bg=BG_DARK,
            fg=FG_TEXT,
            font=MONO_BOLD,
        )
        self.validate_btn.pack(side="left", padx=(0, 6))

        self.export_cold_btn = tk.Button(
            bar,
            text="2. Exportar Cold (HTML)",
            command=self._on_export_cold,
            bg=BG_DARK,
            fg=FG_TEXT,
            font=MONO_FONT,
        )
        self.export_cold_btn.pack(side="left", padx=4)

        self.export_json_btn = tk.Button(
            bar,
            text="3. Exportar Watch-Only (JSON)",
            command=self._on_export_watch_only,
            bg=BG_DARK,
            fg=FG_TEXT,
            font=MONO_FONT,
        )
        self.export_json_btn.pack(side="left", padx=4)

        self.export_wordlist_btn = tk.Button(
            bar,
            text="Wordlist A4",
            command=self._on_export_wordlist,
            bg=BG_DARK,
            fg=FG_TEXT,
            font=MONO_FONT,
        )
        self.export_wordlist_btn.pack(side="left", padx=4)

        self.export_bundle_btn = tk.Button(
            bar,
            text="4. Pacote Completo",
            command=self._on_export_bundle,
            bg=BG_DARK,
            fg=FG_TEXT,
            font=MONO_FONT,
        )
        self.export_bundle_btn.pack(side="left", padx=4)

        status_box = tk.Frame(bar, bg=BG_PANEL)
        status_box.pack(side="right")
        self.status_var = tk.StringVar(value="● Pronto")
        self.status_label = tk.Label(
            status_box,
            textvariable=self.status_var,
            bg=BG_PANEL,
            fg=FG_MUTED,
            font=MONO_FONT,
        )
        self.status_label.pack(side="left", padx=(0, 8))
        self.progress = ttk.Progressbar(status_box, mode="indeterminate", length=110)
        self.progress.pack(side="left")

    # ------------------------------------------------------------------ Helpers
    def _prefetch_host_signals(self) -> None:
        signals = network_guard.collect_local_entropy_signals()
        if not self._closing:
            self._cached_host_signals = signals

    def _set_busy(self, busy: bool, label: str = "● Pronto") -> None:
        if self._closing:
            return
        self.status_var.set(f"⏳ {label}" if busy else label)
        self.status_label.configure(fg=ACCENT if busy else FG_MUTED)
        self.root.configure(cursor="watch" if busy else "")
        if busy:
            self.progress.start(12)
        else:
            self.progress.stop()

    def _run_async(
        self,
        label: str,
        work: Callable[[], Any],
        on_done: Callable[[Any], None],
        on_error: Callable[[Exception], None] | None = None,
    ) -> None:
        self._set_busy(True, label)

        def runner() -> None:
            try:
                result = work()
            except Exception as exc:

                def fail(err: Exception = exc) -> None:
                    self._set_busy(False)
                    if on_error is not None:
                        on_error(err)

                if not self._closing:
                    self.root.after(0, fail)
                return

            def finish() -> None:
                self._set_busy(False)
                on_done(result)

            if not self._closing:
                self.root.after(0, finish)

        threading.Thread(target=runner, daemon=True).start()

    def _poll_network(self) -> None:
        if self._closing:
            return
        if not self._poll_in_flight:
            self._poll_in_flight = True

            def check() -> None:
                state = network_guard.get_state()

                def apply() -> None:
                    self._poll_in_flight = False
                    if not self._closing:
                        self.net_state = state
                        self._refresh_controls()

                if not self._closing:
                    self.root.after(0, apply)
                else:
                    self._poll_in_flight = False

            threading.Thread(target=check, daemon=True).start()
        self.root.after(3000, self._poll_network)

    def _refresh_controls(self) -> None:
        tk = self.tk
        if self.net_state.online:
            ifaces = ", ".join(self.net_state.active_interfaces) or self.net_state.nm_networking
            banner_bg = RED_BANNER
            banner_txt = f"🔴 STATUS: ONLINE — RISCO ({ifaces})"
        else:
            banner_bg = GREEN_BANNER
            banner_txt = "🟢 AIR-GAP ATIVO — OFFLINE"

        self.banner.configure(bg=banner_bg)
        self.banner_label.configure(bg=banner_bg, text=banner_txt)
        self.sim_chk.configure(bg=banner_bg, activebackground=banner_bg)

        allowed = network_guard.generation_allowed(self.net_state, self.sim_var.get())
        self.generate_btn.configure(state=tk.NORMAL if allowed else tk.DISABLED)

        pass_state = tk.NORMAL if self.use_pass_var.get() else tk.DISABLED
        self.pass_entry.configure(state=pass_state)
        self.pass_confirm_entry.configure(state=pass_state)

        has_wallet = self.current_wallet is not None
        self.validate_btn.configure(state=tk.NORMAL if has_wallet else tk.DISABLED)
        self.copy_zpub_btn.configure(state=tk.NORMAL if has_wallet else tk.DISABLED)
        self.export_qr_btn.configure(state=tk.NORMAL if has_wallet else tk.DISABLED)
        self.toggle_zprv_btn.configure(state=tk.NORMAL if has_wallet else tk.DISABLED)
        export_state = tk.NORMAL if (has_wallet and self.backup_validated) else tk.DISABLED
        self.export_cold_btn.configure(state=export_state)
        self.export_json_btn.configure(state=export_state)
        self.export_bundle_btn.configure(state=export_state)

        steps_done = [
            allowed,
            has_wallet,
            self.backup_validated,
            self.has_exported,
        ]
        titles = (
            "1. Air-Gap / Simulação",
            "2. Gerar Seed",
            "3. Validar Backup",
            "4. Exportar Artefatos",
        )
        active_set = False
        for lbl, title, done in zip(self.step_labels, titles, steps_done, strict=True):
            if done:
                lbl.configure(text=f"✓ {title}", fg="#22c55e", font=MONO_BOLD)
            elif not active_set:
                lbl.configure(text=f"▶ {title}", fg=ACCENT, font=MONO_BOLD)
                active_set = True
            else:
                lbl.configure(text=title, fg=FG_MUTED, font=MONO_FONT)

    def _toggle_pass_visibility(self) -> None:
        self.show_pass = not self.show_pass
        mask = "" if self.show_pass else "•"
        self.pass_entry.configure(show=mask)
        self.pass_confirm_entry.configure(show=mask)

    def _toggle_seed_visibility(self) -> None:
        self.seed_hidden = not self.seed_hidden
        self._render_seed_table()

    def _current_account_zprv(self) -> str | None:
        if not (self.current_wallet and self.session.has_secrets):
            return None
        return crypto_engine.derive_account_zprv(
            self.session._mnemonic.decode("utf-8"),
            passphrase=self.current_passphrase_value,
        )

    def _toggle_zprv_visibility(self) -> None:
        self.zprv_visible = not self.zprv_visible
        self.toggle_zprv_btn.configure(
            text="🙈 Ocultar zprv" if self.zprv_visible else "👁 Mostrar zprv"
        )
        self._render_public_panel()

    def _set_text(self, widget: Any, content: str) -> None:
        tk = self.tk
        widget.configure(state=tk.NORMAL)
        widget.delete("1.0", tk.END)
        widget.insert("1.0", content)
        if content.startswith(SIMULATION_ASCII_WARNING):
            end_line = SIMULATION_ASCII_WARNING.count("\n") + 1
            widget.tag_add("warn", "1.0", f"{end_line}.0")
        widget.configure(state=tk.DISABLED)

    def _render_seed_table(self) -> None:
        if not self.current_words:
            self._set_text(self.seed_text, "")
            return
        if self.seed_hidden:
            self._set_text(self.seed_text, "[Tabela oculta — clique em Revelar para visualizar]")
            return
        lines = ["Pos | Palavra        | Cód.  | Binário 11-bits", "-" * 52]
        for w in self.current_words:
            lines.append(f"{w.position:02d}  | {w.word:<14} | {w.code_1b}  | {w.bits}")
        self._set_text(self.seed_text, "\n".join(lines))

    def _on_toggle_simulation(self) -> None:
        self._refresh_controls()
        if self.current_wallet is not None:
            self._render_public_panel()

    def _with_simulation_warning(self, text: str) -> str:
        return (SIMULATION_ASCII_WARNING + text) if self.sim_var.get() else text

    def _render_public_panel(self) -> None:
        if not self.current_wallet:
            self._set_text(self.public_text, "")
            self.qr_label.configure(
                image="", text="[QR Code da zpub]", width=0, height=0, padx=24, pady=24
            )
            self._qr_photo = None
            return
        w = self.current_wallet
        zprv_display = "•••••••••••••••••••••••••••••••• (oculta)"
        if self.zprv_visible:
            zprv_display = self._current_account_zprv() or zprv_display
        addrs = "\n".join(f"#{a.index}: {a.address}" for a in w.addresses)
        info = self._with_simulation_warning(
            f"Fingerprint: [{w.master_fingerprint}]\n"
            f"Path:        {w.derivation_path}\n"
            f"zpub:        {w.zpub}\n"
            f"zprv:        {zprv_display}\n\n"
            f"Endereços:\n{addrs}"
        )
        self._set_text(self.public_text, info)
        try:
            import base64

            png_bytes = exporter.render_zpub_qr_png_bytes(w.zpub, size=220)
            self._qr_photo = self.tk.PhotoImage(data=base64.b64encode(png_bytes))
            self.qr_label.configure(
                image=self._qr_photo, text="", width=0, height=0, padx=4, pady=4
            )
        except Exception:
            self.qr_label.configure(
                image="", text="[QR indisponível]", width=0, height=0, padx=24, pady=24
            )

    def _on_copy_zpub(self) -> None:
        from tkinter import messagebox

        if not self.current_wallet:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(self.current_wallet.zpub)
        self.root.update()
        messagebox.showinfo("Watch-Only", "zpub copiada para a área de transferência.")

    def _on_export_qr_png(self) -> None:
        from tkinter import filedialog, messagebox

        if not self.current_wallet:
            return
        w = self.current_wallet
        dest = filedialog.asksaveasfilename(
            initialdir=str(self.default_export_dir),
            initialfile=f"watch_only_qr_{w.master_fingerprint}.png",
            defaultextension=".png",
            filetypes=[("Imagem PNG", "*.png")],
            title="Salvar QR Code da zpub (PNG)",
        )
        if not dest:
            return
        try:
            Path(dest).write_bytes(exporter.render_zpub_qr_png_bytes(w.zpub))
            messagebox.showinfo("QR Code PNG", f"Salvo em:\n{dest}")
        except Exception as exc:
            messagebox.showerror("Erro ao salvar QR PNG", str(exc))

    # ------------------------------------------------------------------ Actions
    def _on_go_offline(self) -> None:
        from tkinter import messagebox

        if not messagebox.askyesno(
            "Desligar Rede",
            "Wi-Fi, Bluetooth e conexões de rede serão desativados "
            "para isolar a geração da seed.\nContinuar?",
        ):
            return

        def done(state: network_guard.NetworkState) -> None:
            self.net_state = state
            self._refresh_controls()

        self._run_async("Desligando rede (Air-Gap)...", network_guard.go_offline, done)

    def _on_generate(self) -> None:
        from tkinter import messagebox

        if not network_guard.generation_allowed(self.net_state, self.sim_var.get()):
            messagebox.showerror("Bloqueado", "Desligue a rede ou ative o Modo Simulação.")
            return

        passphrase = ""
        pass_enabled = self.use_pass_var.get()
        if pass_enabled:
            passphrase = self.pass_entry.get()
            if passphrase != self.pass_confirm_entry.get():
                messagebox.showerror("Erro", "As passphrases digitadas não coincidem.")
                return

        extra_raw = self.extra_entropy_entry.get().strip()
        if self.multimodal_entropy_bytes:
            extra_bytes: bytes | None = bytes(self.multimodal_entropy_bytes) + extra_raw.encode(
                "utf-8"
            )
        else:
            extra_bytes = extra_raw.encode("utf-8") if extra_raw else None
        word_count = self.word_count_var.get()

        def work() -> tuple[str, crypto_engine.WalletInfo, list[crypto_engine.WordIndex]]:
            mnemonic = crypto_engine.generate_mnemonic(word_count, extra_entropy=extra_bytes)
            wallet = crypto_engine.derive_bip84(mnemonic, passphrase=passphrase)
            words = crypto_engine.word_indices(mnemonic)
            return mnemonic, wallet, words

        def done(
            res: tuple[str, crypto_engine.WalletInfo, list[crypto_engine.WordIndex]],
        ) -> None:
            mnemonic, wallet, words = res
            self.session.load(mnemonic, passphrase)
            self.current_wallet = wallet
            self.current_words = words
            self.current_passphrase_enabled = pass_enabled
            self.current_passphrase_value = passphrase
            self.backup_validated = False
            self.has_exported = False
            self.seed_hidden = False
            self._wipe_multimodal_entropy()
            self._render_seed_table()
            self._render_public_panel()
            self._refresh_controls()

        self._run_async(
            "Gerando carteira BIP84...",
            work,
            done,
            lambda exc: messagebox.showerror("Erro na geração", str(exc)),
        )

    def _on_open_sanity_modal(self) -> None:
        from tkinter import messagebox

        if not self.current_words:
            return
        tk = self.tk
        positions = backup_check.challenge_positions(len(self.current_words))
        modal = tk.Toplevel(self.root)
        modal.title("Teste de Sanidade do Backup (CA-04)")
        modal.configure(bg=BG_PANEL, padx=16, pady=12)
        modal.transient(self.root)
        modal.grab_set()

        tk.Label(
            modal,
            text="Confirme 3 posições (palavra OU código 0001-2048):",
            bg=BG_PANEL,
            fg=ACCENT,
            font=MONO_BOLD,
        ).pack(anchor="w", pady=(0, 8))

        entries: dict[int, Any] = {}
        for pos in positions:
            row = tk.Frame(modal, bg=BG_PANEL)
            row.pack(fill="x", pady=3)
            tk.Label(
                row, text=f"Posição #{pos:02d}:", bg=BG_PANEL, fg=FG_TEXT, font=MONO_FONT, width=14
            ).pack(side="left")
            ent = tk.Entry(
                row, bg=BG_DARK, fg=FG_TEXT, insertbackground=FG_TEXT, font=MONO_FONT, width=22
            )
            ent.pack(side="left")
            entries[pos] = ent

        pass_confirm: Any = None
        if self.current_passphrase_enabled:
            prow = tk.Frame(modal, bg=BG_PANEL)
            prow.pack(fill="x", pady=(8, 3))
            tk.Label(
                prow, text="Passphrase:", bg=BG_PANEL, fg=FG_TEXT, font=MONO_FONT, width=14
            ).pack(side="left")
            pass_confirm = tk.Entry(
                prow,
                show="•",
                bg=BG_DARK,
                fg=FG_TEXT,
                insertbackground=FG_TEXT,
                font=MONO_FONT,
                width=22,
            )
            pass_confirm.pack(side="left")

        def submit() -> None:
            mnemonic = self.session._mnemonic.decode("utf-8")
            answers = {p: e.get() for p, e in entries.items()}
            if not backup_check.verify_answers(mnemonic, answers):
                messagebox.showerror(
                    "Falha", "Resposta incorreta. Confira sua anotação.", parent=modal
                )
                return
            if (
                self.current_passphrase_enabled
                and pass_confirm.get() != self.current_passphrase_value
            ):
                messagebox.showerror("Falha", "Passphrase não confere.", parent=modal)
                return
            self.backup_validated = True
            self._refresh_controls()
            modal.destroy()
            messagebox.showinfo("Validado", "Backup confirmado! Exportação liberada.")

        tk.Button(
            modal, text="Confirmar", command=submit, bg=ACCENT, fg="#000", font=MONO_BOLD
        ).pack(pady=(10, 0))

    def _choose_export_dir(self, title: str = "Escolha a pasta de destino") -> Path | None:
        from tkinter import filedialog

        chosen = filedialog.askdirectory(initialdir=str(self.default_export_dir), title=title)
        return Path(chosen) if chosen else None

    def _on_configure_export_dir(self) -> None:
        from tkinter import filedialog, messagebox

        chosen = filedialog.askdirectory(
            initialdir=str(self.default_export_dir),
            title="Configurações — Pasta padrão de exportação",
        )
        if chosen:
            self.default_export_dir = Path(chosen)
            messagebox.showinfo(
                "Configurações", f"Pasta padrão atualizada:\n{self.default_export_dir}"
            )

    def _on_export_cold(self) -> None:
        from tkinter import messagebox

        if not (self.current_wallet and self.backup_validated):
            return
        outdir = self._choose_export_dir("Salvar Ficha Cold (HTML)")
        if outdir is None:
            return
        zprv = self._current_account_zprv() if self.include_zprv_var.get() else None
        path = exporter.export_cold_backup(
            self.current_wallet,
            self.current_words,
            self.current_passphrase_enabled,
            outdir,
            account_zprv=zprv,
        )
        self.has_exported = True
        messagebox.showinfo("Cold Backup", f"Salvo em:\n{path}")

    def _on_export_watch_only(self) -> None:
        from tkinter import messagebox

        if not (self.current_wallet and self.backup_validated):
            return
        outdir = self._choose_export_dir("Salvar Watch-Only (JSON)")
        if outdir is None:
            return
        path = exporter.export_watch_only_json(self.current_wallet, outdir)
        messagebox.showinfo("Watch-Only JSON", f"Salvo em:\n{path}")

    def _on_export_wordlist(self) -> None:
        from tkinter import messagebox

        outdir = self._choose_export_dir("Salvar Wordlist A4 (HTML)")
        if outdir is None:
            return
        path = exporter.render_wordlist_a4(outdir)
        messagebox.showinfo("Wordlist A4", f"Salvo em:\n{path}")

    def _on_export_bundle(self) -> None:
        from tkinter import messagebox, simpledialog

        if not (self.current_wallet and self.backup_validated):
            return
        outdir = self._choose_export_dir("Salvar Pacote Completo (Cold + Watch-Only + Wordlist)")
        if outdir is None:
            return
        pwd = simpledialog.askstring(
            "Criptografar Pacote (Opcional)",
            "Digite uma senha para criptografar em AES-256 (.tar.gz.gpg)\n"
            "ou deixe em branco para gerar .zip sem senha:",
            show="•",
            parent=self.root,
        )
        if pwd is None:
            return
        zprv = self._current_account_zprv() if self.include_zprv_var.get() else None
        wallet = self.current_wallet
        words = list(self.current_words)
        pass_enabled = self.current_passphrase_enabled

        def work() -> Path:
            return exporter.export_cold_bundle(
                wallet,
                words,
                pass_enabled,
                outdir,
                bundle_password=pwd or None,
                account_zprv=zprv,
            )

        def done(path: Path) -> None:
            self.has_exported = True
            messagebox.showinfo("Pacote Completo", f"Salvo em:\n{path}")

        self._run_async(
            "Empacotando arquivos...",
            work,
            done,
            lambda exc: messagebox.showerror("Erro ao exportar pacote", str(exc)),
        )

    def _on_audit_file(self) -> None:
        from tkinter import filedialog, simpledialog

        chosen = filedialog.askopenfilename(
            initialdir=str(self.default_export_dir),
            title="Auditar Arquivo ou Pacote Exportado",
            filetypes=[
                ("Artefatos BIP84", "*.zip *.gpg *.json *.html"),
                ("Todos os arquivos", "*.*"),
            ],
        )
        if not chosen:
            return
        target = Path(chosen)
        pwd: str | None = None
        if target.suffix.lower() == ".gpg":
            pwd = simpledialog.askstring(
                "Senha do Pacote",
                f"Digite a senha para descriptografar {target.name}:",
                show="•",
                parent=self.root,
            )
            if pwd is None:
                return
        secret_words = {w.word for w in self.current_words} if self.current_words else None
        self.loaded_bundle_files.clear()
        self._refresh_bundle_bar()

        def work() -> tuple[list[str], dict[str, bytes]]:
            if target.suffix.lower() in {".gpg", ".zip"}:
                lines, files_map = exporter.audit_and_extract_bundle(
                    target,
                    password=pwd,
                    known_secret_words=secret_words,
                )
                lines.append(
                    f"\n📦 {len(files_map)} arquivo(s) carregado(s) para exportação individual."
                )
                return lines, files_map
            return (
                exporter.audit_exported_artifact(
                    target,
                    password=pwd,
                    known_secret_words=secret_words,
                ),
                {},
            )

        def done(res: tuple[list[str], dict[str, bytes]]) -> None:
            lines, files_map = res
            self.loaded_bundle_files = files_map
            self._set_text(self.recover_output, "\n".join(lines))
            self._refresh_bundle_bar()

        def fail(exc: Exception) -> None:
            self.loaded_bundle_files.clear()
            self._set_text(self.recover_output, f"❌ Falha na auditoria: {exc}")
            self._refresh_bundle_bar()

        self._run_async("Descriptografando e auditando...", work, done, fail)

    def _refresh_bundle_bar(self) -> None:
        names = list(self.loaded_bundle_files.keys())
        self.bundle_combo["values"] = names
        if names:
            self.bundle_var.set(names[0])
            self.bundle_bar.pack(fill="x", pady=(6, 0), before=self.recover_output)
        else:
            self.bundle_var.set("")
            self.bundle_bar.pack_forget()

    def _on_export_bundle_member(self) -> None:
        from tkinter import filedialog, messagebox

        selected = self.bundle_var.get()
        if selected not in self.loaded_bundle_files:
            return
        dest = filedialog.asksaveasfilename(
            initialdir=str(self.default_export_dir),
            initialfile=selected,
            title=f"Salvar {selected}",
        )
        if not dest:
            return
        try:
            Path(dest).write_bytes(self.loaded_bundle_files[selected])
            messagebox.showinfo("Arquivo Exportado", f"Salvo em:\n{dest}")
        except Exception as exc:
            messagebox.showerror("Erro ao salvar arquivo", str(exc))

    def _on_export_bundle_all(self) -> None:
        from tkinter import filedialog, messagebox

        if not self.loaded_bundle_files:
            return
        chosen = filedialog.askdirectory(
            initialdir=str(self.default_export_dir),
            title="Escolha a pasta para extrair todos os arquivos do pacote",
        )
        if not chosen:
            return
        outdir = Path(chosen)
        try:
            saved = []
            for name, data in self.loaded_bundle_files.items():
                target = outdir / name
                target.write_bytes(data)
                saved.append(str(target))
            messagebox.showinfo("Pacote Extraído", "Arquivos salvos:\n" + "\n".join(saved))
        except Exception as exc:
            messagebox.showerror("Erro ao extrair pacote", str(exc))

    def _on_recover_audit(self) -> None:
        raw = self.recover_codes_entry.get().replace(",", " ").split()
        try:
            mnemonic = crypto_engine.mnemonic_from_indices(raw)
            wallet = crypto_engine.derive_bip84(mnemonic, passphrase=self.recover_pass_entry.get())
            addrs = "\n".join(f"  #{a.index} {a.path} -> {a.address}" for a in wallet.addresses)
            self._set_text(
                self.recover_output,
                self._with_simulation_warning(
                    f"Fingerprint: [{wallet.master_fingerprint}]\n"
                    f"zpub: {wallet.zpub}\n"
                    f"Descriptor: {wallet.output_descriptor}\n"
                    f"Endereços:\n{addrs}"
                ),
            )
        except Exception as exc:
            self._set_text(self.recover_output, f"Erro na recuperação: {exc}")

    def _on_wipe_and_reconnect(self) -> None:
        from tkinter import messagebox

        if not messagebox.askyesno(
            "Limpar RAM & Religar Rede",
            "A seed e a passphrase serão apagadas da memória e da área de transferência "
            "antes de religar a rede.\nContinuar?",
        ):
            return
        self.net_state = network_guard.go_online(self.session)
        clear_clipboard(self.root)
        self.current_wallet = None
        self.current_words = []
        self.current_passphrase_value = ""
        self.current_passphrase_enabled = False
        self.backup_validated = False
        self.has_exported = False
        self.zprv_visible = False
        self.include_zprv_var.set(False)
        self.toggle_zprv_btn.configure(text="👁 Mostrar zprv")
        self.pass_entry.delete(0, self.tk.END)
        self.pass_confirm_entry.delete(0, self.tk.END)
        self.extra_entropy_entry.delete(0, self.tk.END)
        self.loaded_bundle_files.clear()
        self._wipe_multimodal_entropy()
        self._refresh_bundle_bar()
        self._render_seed_table()
        self._render_public_panel()
        self._refresh_controls()

    def _wipe_multimodal_entropy(self) -> None:
        for idx in range(len(self.multimodal_entropy_bytes)):
            self.multimodal_entropy_bytes[idx] = 0
        self.multimodal_entropy_bytes.clear()
        self.extra_entropy_entry.delete(0, self.tk.END)

    def _on_close(self) -> None:
        from tkinter import messagebox

        if self.current_wallet is not None and not self.has_exported:
            discard = messagebox.askyesno(
                "⚠ Chaves sem Backup!",
                "Você gerou uma carteira, mas ainda NÃO exportou/baixou o backup "
                "(Ficha Cold HTML ou Pacote Completo).\n\n"
                "Se fechar agora, a seed será perdida permanentemente da memória.\n"
                "Antes de sair, salve o backup em um disco externo ou gere o Pacote "
                "Completo criptografado (.gpg).\n\n"
                "Tem certeza que deseja continuar e encerrar?",
                icon="warning",
                parent=self.root,
            )
            if not discard:
                return

        if self.current_wallet is not None or self.session.has_secrets or not self.net_state.online:
            reconnect = messagebox.askyesno(
                "🧹 Limpeza de RAM & Reconexão à Internet",
                "Ao fechar o programa, a seed e a passphrase serão apagadas da memória RAM "
                "e a internet será religada em seguida.\n\n"
                "Antes disso, certifique-se de já ter salvo o backup em disco externo "
                "ou deixado o pacote criptografado (.gpg).\n\n"
                "Deseja apagar a memória, religar a internet e sair?",
                icon="warning",
                parent=self.root,
            )
            if not reconnect:
                return
            network_guard.go_online(self.session)
            clear_clipboard(self.root)

        self._closing = True
        self.root.destroy()

    def _on_open_entropy_modal(self) -> None:
        import secrets
        import time
        from datetime import datetime
        from tkinter import messagebox, ttk

        tk = self.tk
        live = network_guard.collect_local_entropy_signals()
        if live["ssid"] != "offline/nenhum":
            self._cached_host_signals["ssid"] = live["ssid"]
        if live["mac_address"] != "desconhecido":
            self._cached_host_signals["mac_address"] = live["mac_address"]

        modal = tk.Toplevel(self.root)
        modal.title("Entropia Híbrida Multimodal (BL-501)")
        modal.configure(bg=BG_PANEL, padx=16, pady=14)
        modal.transient(self.root)
        modal.grab_set()

        tk.Label(
            modal,
            text="Combine sinais locais e escolhas pessoais (misturados via SHA-256 ao CSPRNG):",
            bg=BG_PANEL,
            fg=FG_TEXT,
            font=MONO_BOLD,
        ).pack(anchor="w", pady=(0, 8))

        def now_str() -> str:
            return f"{datetime.now().isoformat(timespec='microseconds')}|{time.time_ns()}"

        fields: dict[str, Any] = {}
        specs = [
            ("mac_address", "MAC-Address:", self._cached_host_signals.get("mac_address", "")),
            ("ssid", "SSID conectado:", self._cached_host_signals.get("ssid", "")),
            ("tempo_atual", "TempoAtual (ns):", now_str()),
            ("animal", "Animal de estimação (tipo):", ""),
            ("pais", "País:", ""),
            ("musica", "Estilo de música:", ""),
            ("pintura", "Estilo de pintura:", ""),
            ("random_salt", "Sal aleatório (CSPRNG):", secrets.token_hex(8)),
        ]
        for key, label, initial in specs:
            row = tk.Frame(modal, bg=BG_PANEL)
            row.pack(fill="x", pady=3)
            tk.Label(
                row, text=label, width=28, anchor="w", bg=BG_PANEL, fg=FG_MUTED, font=MONO_FONT
            ).pack(side="left")
            if key in MULTIMODAL_OPTIONS:
                widget: Any = ttk.Combobox(
                    row,
                    values=list(MULTIMODAL_OPTIONS[key]),
                    state="normal",
                    font=MONO_FONT,
                    width=40,
                )
            else:
                widget = tk.Entry(
                    row, bg=BG_DARK, fg=FG_TEXT, insertbackground=FG_TEXT, font=MONO_FONT, width=42
                )
            widget.insert(0, initial)
            widget.pack(side="left", fill="x", expand=True)
            if key == "ssid":
                tk.Button(
                    row,
                    text="📡 Último SSID",
                    command=lambda: (
                        fields["ssid"].delete(0, tk.END),
                        fields["ssid"].insert(
                            0, network_guard.collect_local_entropy_signals()["ssid"]
                        ),
                        refresh_preview(),
                    ),
                    bg=BG_DARK,
                    fg=FG_TEXT,
                    font=MONO_FONT,
                ).pack(side="left", padx=(6, 0))
            fields[key] = widget

        preview_var = tk.StringVar(value="")
        tk.Label(modal, textvariable=preview_var, bg=BG_PANEL, fg=ACCENT, font=MONO_FONT).pack(
            anchor="w", pady=(8, 6)
        )

        def refresh_preview() -> bytes:
            signals = {k: e.get() for k, e in fields.items()}
            digest, hex_digest = crypto_engine.build_multimodal_entropy(signals)
            preview_var.set(f"SHA-256 Preview: {hex_digest[:32]}...")
            return digest

        def on_random_select() -> None:
            for k, pool in MULTIMODAL_OPTIONS.items():
                fields[k].set(secrets.choice(pool))
            fields["tempo_atual"].delete(0, tk.END)
            fields["tempo_atual"].insert(0, now_str())
            fields["random_salt"].delete(0, tk.END)
            fields["random_salt"].insert(0, secrets.token_hex(8))
            refresh_preview()

        def on_apply() -> None:
            try:
                digest = refresh_preview()
            except ValueError as exc:
                messagebox.showerror("Entropia inválida", str(exc), parent=modal)
                return
            self.multimodal_entropy_bytes = bytearray(digest)
            self.extra_entropy_entry.delete(0, tk.END)
            self.extra_entropy_entry.insert(0, f"multimodal:{digest.hex()[:16]}")
            modal.destroy()

        btn_row = tk.Frame(modal, bg=BG_PANEL)
        btn_row.pack(fill="x", pady=(6, 0))
        tk.Button(
            btn_row,
            text="🎲 Random Select",
            command=on_random_select,
            bg=BG_DARK,
            fg=FG_TEXT,
            font=MONO_FONT,
        ).pack(side="left", padx=(0, 6))
        tk.Button(
            btn_row,
            text="⏱ Atualizar Tempo",
            command=lambda: (
                fields["tempo_atual"].delete(0, tk.END),
                fields["tempo_atual"].insert(0, now_str()),
                refresh_preview(),
            ),
            bg=BG_DARK,
            fg=FG_TEXT,
            font=MONO_FONT,
        ).pack(side="left", padx=(0, 6))
        tk.Button(
            btn_row,
            text="✅ Aplicar Entropia",
            command=on_apply,
            bg=ACCENT,
            fg="#000",
            font=MONO_BOLD,
        ).pack(side="right")

        refresh_preview()


def run_app() -> int:
    """Constrói a janela (mín. 1024x720) e inicia o mainloop (BL-301)."""
    try:
        import tkinter as tk
    except ImportError:
        print(
            "Erro: tkinter não encontrado. Instale com: sudo apt install -y python3-tk",
            file=sys.stderr,
        )
        return 1

    root = tk.Tk()
    VaultApp(root)
    root.mainloop()
    return 0
