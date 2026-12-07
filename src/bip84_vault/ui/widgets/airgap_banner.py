"""Zona 1: Banner de Status de Rede (Air-Gap Switch) + Stepper Poka-Yoke (1→4)."""

from __future__ import annotations

from collections.abc import Callable

from bip84_vault.ui._gtk import Gtk
from bip84_vault.ui.state import VaultState

_STEPS = (
    (1, "1. Isolar Rede"),
    (2, "2. Gerar Carteira"),
    (3, "3. Validar Backup"),
    (4, "4. Exportar & Sanitizar"),
)


class AirGapBanner(Gtk.Box):
    """Banner full-width de status de rede + switch de simulação + barra Stepper."""

    def __init__(
        self,
        *,
        on_go_offline: Callable[[], None],
        on_toggle_simulation: Callable[[bool], None],
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._on_toggle_simulation = on_toggle_simulation
        self._updating_sim = False

        # Barra principal de status Air-Gap
        self._bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self._bar.add_css_class("airgap-bar")
        self._bar.add_css_class("airgap-online")
        self.append(self._bar)

        self._status_label = Gtk.Label(
            label="🔴 STATUS: VERIFICANDO REDE...",
            xalign=0.0,
            hexpand=True,
        )
        self._status_label.add_css_class("airgap-title")
        self._bar.append(self._status_label)

        # Switch Modo Simulação
        sim_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        sim_lbl = Gtk.Label(label="Modo Simulação (Testes)")
        sim_lbl.set_tooltip_text(
            "Permite testar a geração mesmo com rede ligada (exibe aviso persistente)."
        )
        self._sim_switch = Gtk.Switch()
        self._sim_switch.set_valign(Gtk.Align.CENTER)
        self._sim_switch.connect("state-set", self._handle_sim_switch)
        sim_box.append(sim_lbl)
        sim_box.append(self._sim_switch)
        self._bar.append(sim_box)

        # Botão Desligar Rede
        self._offline_btn = Gtk.Button(label="Desligar Rede (Modo Offline)")
        self._offline_btn.add_css_class("suggested-action")
        self._offline_btn.connect("clicked", lambda _b: on_go_offline())
        self._bar.append(self._offline_btn)

        # Barra Stepper Poka-Yoke (1 -> 2 -> 3 -> 4)
        stepper = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        stepper.add_css_class("stepper-bar")
        self.append(stepper)

        self._step_labels: dict[int, Gtk.Label] = {}
        for idx, (step_num, title) in enumerate(_STEPS):
            if idx > 0:
                arrow = Gtk.Label(label="→")
                arrow.add_css_class("dim-label")
                stepper.append(arrow)
            pill = Gtk.Label(label=title)
            pill.add_css_class("step-pill")
            pill.add_css_class("step-pending")
            stepper.append(pill)
            self._step_labels[step_num] = pill

    def _handle_sim_switch(self, _switch: Gtk.Switch, active: bool) -> bool:
        if not self._updating_sim:
            self._on_toggle_simulation(active)
        return False

    def sync(self, state: VaultState, *, busy: bool = False) -> None:
        """Atualiza cores, textos, botões e stepper a partir do VaultState."""
        for cls in ("airgap-online", "airgap-offline", "airgap-sim"):
            self._bar.remove_css_class(cls)

        if state.network.online:
            ifaces = ", ".join(state.network.active_interfaces) or "rede ativa"
            if state.simulation_mode:
                self._bar.add_css_class("airgap-sim")
                self._status_label.set_label(
                    f"🟠 STATUS: ONLINE ({ifaces}) — MODO SIMULAÇÃO ATIVO (NÃO USE FUNDOS REAIS)"
                )
            else:
                self._bar.add_css_class("airgap-online")
                self._status_label.set_label(
                    f"🔴 STATUS: ONLINE ({ifaces}) — DESLIGUE A REDE PARA GERAR CARTEIRA REAL"
                )
        else:
            self._bar.add_css_class("airgap-offline")
            self._status_label.set_label(
                "🟢 STATUS: OFFLINE — AIR-GAP ATIVO (AMBIENTE SEGURO PARA GERAÇÃO)"
            )

        self._updating_sim = True
        try:
            if self._sim_switch.get_active() != state.simulation_mode:
                self._sim_switch.set_active(state.simulation_mode)
        finally:
            self._updating_sim = False

        self._offline_btn.set_sensitive(state.can_go_offline and not busy)
        self._sim_switch.set_sensitive(not busy)

        current = state.current_step
        for step_num, lbl in self._step_labels.items():
            for cls in ("step-pending", "step-active", "step-done"):
                lbl.remove_css_class(cls)
            if step_num < current or (step_num == 4 and state.can_export):
                lbl.add_css_class("step-done")
            elif step_num == current:
                lbl.add_css_class("step-active")
            else:
                lbl.add_css_class("step-pending")
