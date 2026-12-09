"""Máquina de estados Poka-Yoke headless para a interface gráfica.

Este módulo é 100% independente de toolkit gráfico (não importa ``gi`` nem
``tkinter``), permitindo testar toda a lógica de fluxo Air-Gap, validação de
backup, visibilidade de segredos, formatação de artefatos e interlock de
sanitização via ``pytest`` em ambientes headless.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from bip84_vault import crypto_engine, network_guard
from bip84_vault.i18n import t
from bip84_vault.memory_sanitizer import SecretSession, _zero_bytearray
from bip84_vault.wallet_metrics import WalletMetrics

SIMULATION_ASCII_WARNING = (
    "====================================================================\n"
    "!!!  ATENÇÃO — MODO SIMULAÇÃO ATIVO (MÁQUINA POSSIVELMENTE ONLINE) !!!\n"
    "!!!  CARTEIRA GERADA APENAS PARA TESTES — NÃO ENVIE FUNDOS REAIS   !!!\n"
    "====================================================================\n\n"
)


def default_export_dir() -> Path:
    """Retorna pasta salva em settings.json, ~/Downloads ou home como fallback."""
    from bip84_vault.i18n import load_settings

    saved = load_settings().get("export_dir")
    if isinstance(saved, str) and saved:
        candidate = Path(saved)
        if candidate.is_dir():
            return candidate
    downloads = Path.home() / "Downloads"
    return downloads if downloads.is_dir() else Path.home()


@dataclass
class VaultState:
    """Estado central da sessão do cofre com regras Poka-Yoke (passos 1→4)."""

    network: network_guard.NetworkState = field(
        default_factory=lambda: network_guard.NetworkState(
            online=True,
            active_interfaces=[],
            nm_networking="unknown",
            radios_blocked=False,
        )
    )
    simulation_mode: bool = False
    session: SecretSession = field(default_factory=SecretSession)
    wallet: crypto_engine.WalletInfo | None = None
    words: list[crypto_engine.WordEntry] = field(default_factory=list)
    metrics: WalletMetrics | None = None
    backup_validated: bool = False
    has_passphrase: bool = False
    seed_hidden: bool = False
    zprv_visible: bool = False
    export_dir: Path = field(default_factory=default_export_dir)
    _multimodal_entropy: bytearray = field(default_factory=bytearray)
    multimodal_code: str = ""
    quantum_hot_acknowledged: bool = False

    # ------------------------------------------------------------------
    # Regras derivadas Poka-Yoke (CA-03, CA-04, CA-05)
    # ------------------------------------------------------------------
    @property
    def can_go_offline(self) -> bool:
        return self.network.online

    def airgap_indicator_status(self) -> tuple[str, str, str]:
        """Retorna ``(level, label, tooltip)`` para o indicador global persistente no HeaderBar.

        ``level`` é ``'offline'`` (verde), ``'online'`` (vermelho) ou ``'sim'`` (âmbar).
        """
        if not self.network.online:
            return (
                "offline",
                t("airgap.pill_offline"),
                t("airgap.pill_offline_tooltip"),
            )
        ifaces = ", ".join(self.network.active_interfaces) or "network"
        if self.simulation_mode:
            return (
                "sim",
                t("airgap.pill_sim"),
                t("airgap.pill_sim_tooltip", ifaces=ifaces),
            )
        return (
            "online",
            t("airgap.pill_online"),
            t("airgap.pill_online_tooltip", ifaces=ifaces),
        )

    @property
    def can_generate(self) -> bool:
        return network_guard.generation_allowed(self.network, simulation_mode=self.simulation_mode)

    @property
    def can_validate(self) -> bool:
        return self.wallet is not None and not self.backup_validated

    @property
    def can_export(self) -> bool:
        return self.wallet is not None and self.backup_validated

    @property
    def has_secrets(self) -> bool:
        return self.session.has_secrets or bool(self._multimodal_entropy)

    @property
    def quantum_tab_allowed(self) -> bool:
        """Interlock de RAM (BL-1905): bloqueia entrada na aba Quântica com segredos em RAM."""
        return not self.has_secrets

    @property
    def current_step(self) -> int:
        """Retorna o passo atual do fluxo Poka-Yoke (1..4).

        1: Isolar rede (Air-Gap / Simulação)
        2: Gerar carteira BIP84
        3: Validar transcrição (Teste de Sanidade, 3 posições)
        4: Exportar artefatos & Sanitizar/Religar
        """
        if not self.can_generate and self.wallet is None:
            return 1
        if self.wallet is None:
            return 2
        if not self.backup_validated:
            return 3
        return 4

    # ------------------------------------------------------------------
    # Entropia multimodal efêmera (em bytearray sanitizável)
    # ------------------------------------------------------------------
    @property
    def has_multimodal_entropy(self) -> bool:
        return bool(self._multimodal_entropy)

    def set_multimodal_entropy(self, digest: bytes, code: str) -> None:
        self.wipe_multimodal_entropy()
        self._multimodal_entropy = bytearray(digest)
        self.multimodal_code = code

    def get_multimodal_entropy_bytes(self) -> bytes | None:
        return bytes(self._multimodal_entropy) if self._multimodal_entropy else None

    def wipe_multimodal_entropy(self) -> None:
        _zero_bytearray(self._multimodal_entropy)
        self.multimodal_code = ""

    # ------------------------------------------------------------------
    # Ciclo de vida da carteira na sessão
    # ------------------------------------------------------------------
    def load_generated_wallet(
        self,
        mnemonic: str,
        passphrase: str,
        wallet: crypto_engine.WalletInfo,
        words: list[crypto_engine.WordEntry],
        metrics: WalletMetrics,
    ) -> None:
        """Carrega uma nova carteira na sessão, reiniciando a validação de backup."""
        self.session.load(mnemonic, passphrase)
        self.wallet = wallet
        self.words = list(words)
        self.metrics = metrics
        self.has_passphrase = bool(passphrase)
        self.backup_validated = False
        self.seed_hidden = False
        self.zprv_visible = False
        # Entropia multimodal já foi consumida; limpa da RAM imediatamente.
        self.wipe_multimodal_entropy()

    def mark_backup_validated(self) -> None:
        if self.wallet is None:
            raise RuntimeError("Nenhuma carteira carregada para validar.")
        self.backup_validated = True

    def current_mnemonic(self) -> str | None:
        if not self.session.has_secrets:
            return None
        return self.session._mnemonic.decode("utf-8")

    def current_passphrase(self) -> str:
        if not self.session.has_secrets:
            return ""
        return self.session._passphrase.decode("utf-8")

    def current_account_zprv(self) -> str | None:
        """Deriva a zprv da conta sob demanda sem armazená-la em cache."""
        if not (self.wallet and self.session.has_secrets):
            return None
        return crypto_engine.derive_account_zprv(
            self.session._mnemonic.decode("utf-8"),
            passphrase=self.session._passphrase.decode("utf-8"),
        )

    def wipe_all(self) -> None:
        """Sanitiza todos os segredos e limpa o estado visual da carteira."""
        self.session.wipe()
        self.wipe_multimodal_entropy()
        self.wallet = None
        self.words = []
        self.metrics = None
        self.backup_validated = False
        self.has_passphrase = False
        self.seed_hidden = False
        self.zprv_visible = False

    # ------------------------------------------------------------------
    # Formatação de texto (100% compatível com v0.2.0)
    # ------------------------------------------------------------------
    def with_simulation_warning(self, text: str) -> str:
        return (t("warning.simulation_ascii") + text) if self.simulation_mode else text

    def format_seed_codes_line(self) -> str:
        """Retorna os códigos 0001–2048 separados por espaço para colar na recuperação."""
        if not self.words:
            return ""
        return " ".join(w.code_1b for w in self.words)

    def format_seed_markdown(self, respect_hidden: bool = True) -> str:
        if not self.words:
            return ""
        if respect_hidden and self.seed_hidden:
            return t("results.hidden_placeholder")
        c_pos = t("results.md_col_pos")
        c_word = t("results.md_col_word")
        c_code = t("results.md_col_code")
        c_bits = t("results.md_col_bits")
        lines = [
            f"| {c_pos} | {c_word:<14} | {c_code} | {c_bits} |",
            "| --- | -------------- | ---- | --------------- |",
        ]
        for w in self.words:
            lines.append(f"| {w.position:02d}  | {w.word:<14} | {w.code_1b} | {w.bits:<15} |")
        return "\n".join(lines)

    def format_public_artifacts(self) -> str:
        if self.wallet is None:
            return ""
        w = self.wallet
        zprv_display = t("results.zprv_hidden")
        if self.zprv_visible:
            zprv_display = self.current_account_zprv() or zprv_display
        addrs = "\n".join(f"#{a.index}: {a.address}\n     pubkey: {a.pubkey}" for a in w.addresses)
        metrics_block = ""
        if self.metrics is not None:
            m = self.metrics
            axes_lines_list: list[str] = []
            for short, desc, sc in m.detailed_axes:
                key = f"metric.{short}.title"
                label = t(key)
                if label == key:
                    label = desc
                axes_lines_list.append(f"  - {label}: {sc:.1f}/100")
            axes_lines = "\n".join(axes_lines_list)
            addr_line = ""
            if m.address_summary is not None:
                s = m.address_summary
                addr_line = "\n" + t(
                    "results.addresses_evaluated",
                    count=s.evaluated_count,
                    mean=s.mean_naf_score,
                    healthy=s.healthy_ratio_pct,
                )
            loc_status = t(f"status.{m.status}")
            heading = t("results.metrics_heading", score=m.overall_score, status=loc_status)
            metrics_block = f"\n\n{heading}\n{axes_lines}{addr_line}"
        addr_heading = t("results.addresses_heading")
        pass_line = (
            f"\n{t('results.passphrase_active_note', fp=w.master_fingerprint)}"
            if self.has_passphrase
            else ""
        )
        return self.with_simulation_warning(
            f"Fingerprint: [{w.master_fingerprint}]\n"
            f"Path:        {w.derivation_path}\n"
            f"zpub:        {w.zpub}\n"
            f"zprv:        {zprv_display}"
            f"{pass_line}"
            f"{metrics_block}\n\n"
            f"{addr_heading}\n{addrs}"
        )

    @staticmethod
    def localized_recommendations(m: WalletMetrics) -> list[str]:
        parts: list[str] = []
        if m.m1_renyi_monobit < 70.0:
            parts.append(t("metrics.rec.m1"))
        if m.m2_runs_autocorr < 70.0:
            parts.append(t("metrics.rec.m2"))
        if m.m3_bip39_dispersion < 70.0:
            parts.append(t("metrics.rec.m3"))
        if m.m4_scalar_edge < 70.0:
            parts.append(t("metrics.rec.m4"))
        if m.m5_pubkey_naf < 70.0 or m.m6_group_dispersion < 70.0:
            parts.append(t("metrics.rec.m56"))
        if not parts:
            parts.append(
                t("metrics.rec.healthy") if m.status == "SAUDÁVEL" else t("metrics.rec.moderate")
            )
        return parts

    @classmethod
    def _localized_recommendations(cls, m: WalletMetrics) -> str:
        return " ".join(cls.localized_recommendations(m))

    def format_health_summary(self) -> tuple[str, str]:
        """Retorna (nivel, texto) onde nivel é 'idle'|'good'|'warn'|'danger'."""
        m = self.metrics
        if m is None:
            return ("idle", t("results.health_idle"))
        rec_text = self._localized_recommendations(m)
        loc_status = t(f"status.{m.status}")
        msg = t("results.health_prefix", score=m.overall_score, status=loc_status, rec=rec_text)
        if m.status == "SAUDÁVEL":
            return ("good", f"🟢 {msg}")
        if m.status == "ATENÇÃO":
            return ("warn", f"🟡 {msg}")
        return ("danger", f"🔴 {msg}")
        if m.status == "ATENÇÃO":
            return (
                "warn",
                f"🟡 NOTA DE SAÚDE: {m.overall_score:.1f}/100 ({m.status}) — {rec_text}",
            )
        return ("danger", f"🔴 NOTA DE SAÚDE: {m.overall_score:.1f}/100 ({m.status}) — {rec_text}")
