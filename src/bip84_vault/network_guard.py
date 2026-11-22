"""Linux Air-Gap Guard: monitora e controla a conectividade.

Responsável: agente ``airgap-engineer`` · Sprint 2 · Critério CA-03.
Usa somente leitura de ``/sys/class/net`` e chamadas a ``nmcli``/``rfkill``
(via ``subprocess`` com argumentos fixos, sem shell). Não abre sockets.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from .memory_sanitizer import SecretSession


def _run_cmd(args: list[str]) -> subprocess.CompletedProcess[str]:
    """Único ponto de execução de comandos externos (mockável nos testes)."""
    return subprocess.run(args, check=False, capture_output=True, text=True)  # noqa: S603


class AirGapInterlockError(RuntimeError):
    """Tentativa de religar a rede com segredos ainda carregados na sessão."""


@dataclass(frozen=True)
class NetworkState:
    online: bool
    active_interfaces: list[str] = field(default_factory=list)
    nm_networking: str = "unknown"  # "enabled" | "disabled" | "unknown"
    radios_blocked: bool = False


def get_state() -> NetworkState:
    """Lê ``/sys/class/net/*/operstate`` (ignora ``lo``) e ``nmcli networking`` (BL-201)."""
    raise NotImplementedError("BL-201")


def go_offline() -> NetworkState:
    """``nmcli networking off`` + ``rfkill block all`` com fallback ``pkexec`` (BL-202)."""
    raise NotImplementedError("BL-202")


def go_online(session: SecretSession) -> NetworkState:
    """Sanitiza a sessão (interlock) e só então religa a rede (BL-204)."""
    raise NotImplementedError("BL-204")


def generation_allowed(state: NetworkState, simulation_mode: bool = False) -> bool:
    """Geração só é liberada offline, exceto em "Modo Teste/Simulação" (BL-205)."""
    raise NotImplementedError("BL-205")
