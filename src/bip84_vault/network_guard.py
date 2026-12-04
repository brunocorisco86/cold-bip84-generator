"""Linux Air-Gap Guard: monitora e controla a conectividade.

Responsável: agente ``airgap-engineer`` · Sprint 2 · Critério CA-03.
Usa somente leitura de ``/sys/class/net`` e chamadas a ``nmcli``/``rfkill``
(via ``subprocess`` com argumentos fixos, sem shell). Não abre sockets.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from .memory_sanitizer import clear_clipboard

if TYPE_CHECKING:  # pragma: no cover
    from .memory_sanitizer import SecretSession


def _run_cmd(args: list[str]) -> subprocess.CompletedProcess[str]:
    """Único ponto de execução de comandos externos (mockável nos testes)."""
    try:
        return subprocess.run(args, check=False, capture_output=True, text=True)  # noqa: S603
    except FileNotFoundError:
        return subprocess.CompletedProcess(args, 127, "", "command not found")


_VIRTUAL_IFACE_PREFIXES = ("veth", "docker", "br-", "virbr", "lxcbr", "podman")


def _run_with_pkexec_fallback(args: list[str]) -> None:
    res = _run_cmd(args)
    if res is not None and res.returncode not in (0, 127):
        _run_cmd(["pkexec", *args])


class AirGapInterlockError(RuntimeError):
    """Tentativa de religar a rede com segredos ainda carregados na sessão."""


@dataclass(frozen=True)
class NetworkState:
    online: bool
    active_interfaces: list[str] = field(default_factory=list)
    nm_networking: str = "unknown"  # "enabled" | "disabled" | "unknown"
    radios_blocked: bool = False


def collect_local_entropy_signals(sys_net_path: Path = Path("/sys/class/net")) -> dict[str, str]:
    """Coleta MAC-Address físico e SSID conectado (sem abrir sockets)."""
    macs: list[str] = []
    if sys_net_path.is_dir():
        for iface in sorted(sys_net_path.iterdir(), key=lambda p: p.name):
            if iface.name == "lo" or iface.name.startswith(_VIRTUAL_IFACE_PREFIXES):
                continue
            addr_file = iface / "address"
            if addr_file.is_file():
                mac = addr_file.read_text(encoding="utf-8", errors="ignore").strip()
                if mac and mac != "00:00:00:00:00:00":
                    macs.append(f"{iface.name}={mac}")

    ssid = ""
    res = _run_cmd(["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"])
    if res is not None and res.returncode == 0:
        for line in res.stdout.splitlines():
            if line.startswith("yes:"):
                ssid = line.split(":", 1)[1].strip()
                break

    if not ssid:
        hist = _run_cmd(["nmcli", "-t", "-f", "TIMESTAMP,TYPE,NAME", "connection", "show"])
        if hist is not None and hist.returncode == 0:
            best_ts = -1
            for line in hist.stdout.splitlines():
                parts = line.split(":", 2)
                if len(parts) == 3 and "wireless" in parts[1]:
                    ts = int(parts[0]) if parts[0].isdigit() else 0
                    if ts >= best_ts and parts[2].strip():
                        best_ts = ts
                        ssid = parts[2].strip()

    return {
        "mac_address": ", ".join(macs) or "desconhecido",
        "ssid": ssid or "offline/nenhum",
    }


def get_state(sys_net_path: Path = Path("/sys/class/net")) -> NetworkState:
    """Lê ``/sys/class/net/*/operstate`` (ignora ``lo``) e ``nmcli networking`` (BL-201)."""
    active_interfaces: list[str] = []
    if sys_net_path.exists():
        for iface in sorted(sys_net_path.iterdir(), key=lambda p: p.name):
            if (
                iface.name == "lo"
                or iface.name.startswith(_VIRTUAL_IFACE_PREFIXES)
                or not iface.is_dir()
            ):
                continue
            try:
                state = (iface / "operstate").read_text(encoding="utf-8").strip().lower()
            except OSError:
                continue
            if state == "up":
                active_interfaces.append(iface.name)

    nm_networking = "unknown"
    nm_res = _run_cmd(["nmcli", "networking"])
    if nm_res is not None and nm_res.returncode == 0:
        val = nm_res.stdout.strip().lower()
        if val in {"enabled", "disabled"}:
            nm_networking = val

    radios_blocked = False
    rf_res = _run_cmd(["rfkill", "list"])
    if rf_res is not None and rf_res.returncode == 0:
        soft_lines = [
            line.strip().lower()
            for line in rf_res.stdout.splitlines()
            if "soft blocked:" in line.lower()
        ]
        radios_blocked = bool(soft_lines) and all(line.endswith("yes") for line in soft_lines)

    online = bool(active_interfaces) or nm_networking == "enabled"
    return NetworkState(
        online=online,
        active_interfaces=active_interfaces,
        nm_networking=nm_networking,
        radios_blocked=radios_blocked,
    )


def go_offline() -> NetworkState:
    """``nmcli networking off`` + ``rfkill block all`` com fallback ``pkexec`` (BL-202)."""
    _run_with_pkexec_fallback(["nmcli", "networking", "off"])
    _run_with_pkexec_fallback(["rfkill", "block", "all"])
    return get_state()


def go_online(session: SecretSession) -> NetworkState:
    """Sanitiza a sessão (interlock) e só então religa a rede (BL-204)."""
    session.wipe()
    if session.has_secrets:
        raise AirGapInterlockError("Sessão ainda contém segredos após wipe().")
    clear_clipboard()
    _run_with_pkexec_fallback(["rfkill", "unblock", "all"])
    _run_with_pkexec_fallback(["nmcli", "networking", "on"])
    return get_state()


def generation_allowed(state: NetworkState, simulation_mode: bool = False) -> bool:
    """Geração só é liberada offline, exceto em "Modo Teste/Simulação" (BL-205)."""
    return (not state.online) or simulation_mode
