"""Linux Air-Gap Guard: monitora e controla a conectividade.

Responsável: agente ``airgap-engineer`` · Sprint 2 · Critério CA-03.
Usa somente leitura de ``/sys/class/net`` e chamadas a ``nmcli``/``rfkill``
(via ``subprocess`` com argumentos fixos, sem shell). Não abre sockets.
"""

from __future__ import annotations

import hashlib
import os
import platform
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


def _read_text_safe(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return ""


def _read_firmware_info(dmi_path: Path) -> str:
    parts = [
        _read_text_safe(dmi_path / name)
        for name in (
            "sys_vendor",
            "product_name",
            "board_vendor",
            "board_name",
            "bios_vendor",
            "bios_version",
            "bios_date",
        )
    ]
    clean: list[str] = []
    for p in parts:
        if p and p not in clean:
            clean.append(p)
    return " | ".join(clean) if clean else f"kernel-{platform.release()}"


def _read_uefi_certs_info(efi_path: Path) -> str:
    """Lê status UEFI/SecureBoot e hash SHA-256 dos certificados públicos (PK/KEK/db)."""
    if not efi_path.is_dir():
        return "Legacy BIOS (sem UEFI)"
    efivars = efi_path / "efivars"
    if not efivars.is_dir():
        return "UEFI (efivars indisponível)"

    h = hashlib.sha256()
    found_vars: list[str] = []
    secure_boot = "unknown"
    try:
        entries = sorted(efivars.iterdir(), key=lambda p: p.name)
    except OSError:
        return "UEFI (efivars restrito)"

    for item in entries:
        if item.name.startswith("SecureBoot-"):
            try:
                raw = item.read_bytes()
                if raw:
                    secure_boot = "ON" if raw[-1] == 1 else "OFF"
                    h.update(raw)
            except OSError:
                pass
        elif item.name.startswith(("PK-", "KEK-", "db-", "dbx-")):
            try:
                raw = item.read_bytes()
                h.update(item.name.encode("utf-8"))
                h.update(raw)
                found_vars.append(item.name.split("-", 1)[0])
            except OSError:
                pass

    if not found_vars and secure_boot == "unknown":
        return "UEFI (sem efivars públicos)"
    vars_tag = ",".join(sorted(set(found_vars))) or "none"
    return f"UEFI SecureBoot={secure_boot} certs[{vars_tag}] sha256:{h.hexdigest()[:16]}"


def _read_storage_info(block_path: Path) -> str:
    """Lê modelo e revisão de firmware dos discos físicos (NVMe/SATA/MMC/VirtIO)."""
    if not block_path.is_dir():
        return "indisponível"
    ignored = ("loop", "ram", "dm-", "zram", "sr", "fd")
    disks: list[str] = []
    try:
        entries = sorted(block_path.iterdir(), key=lambda p: p.name)
    except OSError:
        return "indisponível"

    for dev in entries:
        if dev.name.startswith(ignored):
            continue
        dev_dir = dev / "device"
        if not dev_dir.is_dir():
            continue
        vendor = _read_text_safe(dev_dir / "vendor")
        model = _read_text_safe(dev_dir / "model")
        fw = _read_text_safe(dev_dir / "firmware_rev") or _read_text_safe(dev_dir / "rev")
        label = " ".join(p for p in (vendor, model) if p)
        if label:
            entry_str = f"{dev.name}:{label}" + (f" (fw:{fw})" if fw else "")
            disks.append(entry_str)
            if len(disks) >= 3:
                break
    return "; ".join(disks) or "indisponível"


def _read_pci_fingerprint(pci_path: Path) -> str:
    """Gera digest SHA-256 curto dos IDs de fabricante/dispositivo PCI do host."""
    if not pci_path.is_dir():
        return "indisponível"
    try:
        devs = sorted(pci_path.iterdir(), key=lambda p: p.name)
    except OSError:
        return "indisponível"

    h = hashlib.sha256()
    count = 0
    for dev in devs:
        vendor = _read_text_safe(dev / "vendor")
        device = _read_text_safe(dev / "device")
        if vendor and device:
            sub_v = _read_text_safe(dev / "subsystem_vendor")
            sub_d = _read_text_safe(dev / "subsystem_device")
            cls = _read_text_safe(dev / "class")
            h.update(f"{dev.name}:{vendor}:{device}:{sub_v}:{sub_d}:{cls}\n".encode())
            count += 1
    if count == 0:
        return "indisponível"
    return f"{count} PCI devs · sha256:{h.hexdigest()[:16]}"


def _read_processor_info(proc_path: Path) -> str:
    cpuinfo = _read_text_safe(proc_path / "cpuinfo")
    model = ""
    for line in cpuinfo.splitlines():
        if line.startswith(("model name", "Hardware")):
            model = line.split(":", 1)[1].strip()
            break
    cores = os.cpu_count() or 1
    return f"{model or platform.machine()} ({cores} cores)"


def _read_memory_info(proc_path: Path) -> str:
    meminfo = _read_text_safe(proc_path / "meminfo")
    vals: dict[str, int] = {}
    for line in meminfo.splitlines():
        if line.startswith(("MemTotal:", "MemAvailable:")):
            key, rest = line.split(":", 1)
            num_str = rest.strip().split()[0]
            if num_str.isdigit():
                vals[key] = int(num_str) // 1024
    if "MemTotal" in vals:
        avail = vals.get("MemAvailable", 0)
        return f"{vals['MemTotal']} MB total / {avail} MB livre"
    return "desconhecido"


def _read_cpu_temp(thermal_path: Path) -> str:
    temps: list[str] = []
    if thermal_path.is_dir():
        for zone in sorted(thermal_path.glob("thermal_zone*"), key=lambda p: p.name):
            raw = _read_text_safe(zone / "temp")
            if raw.lstrip("-").isdigit():
                c_val = int(raw) / 1000.0
                if 0.0 < c_val < 130.0:
                    z_type = _read_text_safe(zone / "type") or zone.name
                    temps.append(f"{z_type}={c_val:.1f}C")
                    if len(temps) >= 2:
                        break
    return ", ".join(temps) or "indisponível"


def collect_local_entropy_signals(
    sys_net_path: Path = Path("/sys/class/net"),
    dmi_path: Path = Path("/sys/class/dmi/id"),
    proc_path: Path = Path("/proc"),
    thermal_path: Path = Path("/sys/class/thermal"),
    efi_path: Path = Path("/sys/firmware/efi"),
    block_path: Path = Path("/sys/block"),
    pci_path: Path = Path("/sys/bus/pci/devices"),
) -> dict[str, str]:
    """Coleta telemetria local de hardware/firmware air-gapped (< 5 ms, zero subprocessos)."""
    macs: list[str] = []
    if sys_net_path.is_dir():
        for iface in sorted(sys_net_path.iterdir(), key=lambda p: p.name):
            if iface.name == "lo" or iface.name.startswith(_VIRTUAL_IFACE_PREFIXES):
                continue
            mac = _read_text_safe(iface / "address")
            if mac and mac != "00:00:00:00:00:00":
                macs.append(f"{iface.name}={mac}")

    return {
        "mac_address": ", ".join(macs) or "desconhecido",
        "firmware": _read_firmware_info(dmi_path),
        "uefi_certs": _read_uefi_certs_info(efi_path),
        "storage_fw": _read_storage_info(block_path),
        "pci_ids": _read_pci_fingerprint(pci_path),
        "processor": _read_processor_info(proc_path),
        "memory": _read_memory_info(proc_path),
        "cpu_temp": _read_cpu_temp(thermal_path),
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
