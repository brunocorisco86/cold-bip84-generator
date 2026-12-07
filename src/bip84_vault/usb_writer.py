"""Módulo de detecção segura de discos removíveis e gravação redundante (BL-1501..BL-1503).

Responsável: agentes ``airgap-engineer`` + ``export-engineer`` · Sprint 15.
Usa exclusivamente ``/sys/block`` e ``network_guard._run_cmd`` (``lsblk``, ``udisksctl``)
com ``shell=False``, nunca expondo discos de sistema/raiz e garantindo ``os.fsync()`` +
verificação SHA-256 de cada cópia gravada.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import network_guard

_SYSTEM_MOUNTPOINTS = frozenset({"/", "/boot", "/boot/efi", "/home", "/usr", "/var", "[SWAP]"})
_IGNORED_VOLUME_ENTRIES = frozenset({"System Volume Information", "lost+found", "$RECYCLE.BIN"})
_VALID_FOLDER_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_DEV_PATH_RE = re.compile(r"^/dev/[A-Za-z0-9._-]+$")
_SYS_BLOCK_DIR = Path("/sys/block")


@dataclass(frozen=True)
class RemovableDevice:
    """Representa uma partição ou dispositivo removível seguro para backup."""

    dev_path: str
    name: str
    size_bytes: int
    model: str
    fstype: str
    mountpoint: Path | None
    is_empty: bool | None
    item_count: int


@dataclass(frozen=True)
class UsbWriteResult:
    """Resultado da gravação redundante e verificação SHA-256."""

    target_dir: Path
    copies_requested: int
    copies_verified: int
    bundle_sha256: str
    copy_paths: list[Path]
    checksums_path: Path


def default_timestamp_folder_name() -> str:
    """Retorna nome de pasta discreto baseado em timestamp UTC (sem termos sensíveis)."""
    return datetime.now(timezone.utc).strftime("backup_%Y%m%d_%H%M%S")


def format_size(size_bytes: int) -> str:
    """Formata tamanho em bytes para leitura humana (GB/MB/KB)."""
    if size_bytes >= 1024**3:
        return f"{size_bytes / (1024**3):.1f} GB"
    if size_bytes >= 1024**2:
        return f"{size_bytes / (1024**2):.1f} MB"
    if size_bytes >= 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes} B"


def _is_sys_block_removable(dev_name: str, sys_block_dir: Path = _SYS_BLOCK_DIR) -> bool:
    rem_file = sys_block_dir / dev_name / "removable"
    try:
        return rem_file.read_text(encoding="utf-8").strip() == "1"
    except OSError:
        return False


def _has_system_mount(node: dict[str, Any]) -> bool:
    mp = str(node.get("mountpoint") or "").strip()
    if mp in _SYSTEM_MOUNTPOINTS:
        return True
    mps = node.get("mountpoints") or []
    if any(str(m or "").strip() in _SYSTEM_MOUNTPOINTS for m in mps):
        return True
    return any(_has_system_mount(ch) for ch in (node.get("children") or []))


def inspect_volume_empty(mountpoint: Path) -> tuple[bool, int]:
    """Verifica se o volume montado está vazio, ignorando metadados padrão de SO."""
    if not mountpoint.is_dir():
        return (False, 0)
    visible = 0
    try:
        for entry in mountpoint.iterdir():
            name = entry.name
            if name in _IGNORED_VOLUME_ENTRIES or name.startswith(".Trash-"):
                continue
            visible += 1
    except OSError:
        return (False, 0)
    return (visible == 0, visible)


def _collect_partitions(
    node: dict[str, Any],
    *,
    parent_model: str,
    parent_removable: bool,
    out: list[RemovableDevice],
) -> None:
    children = node.get("children") or []
    dev_type = str(node.get("type") or "").lower()
    name = str(node.get("name") or "").strip()
    model = str(node.get("model") or parent_model).strip() or "USB"
    rm_flag = bool(node.get("rm")) or str(node.get("tran") or "").lower() == "usb"
    is_rem = parent_removable or rm_flag

    if children:
        for child in children:
            _collect_partitions(
                child,
                parent_model=model,
                parent_removable=is_rem,
                out=out,
            )
        return

    if not name or not is_rem or dev_type not in {"part", "disk"}:
        return

    fstype = str(node.get("fstype") or "").strip()
    mp_raw = str(node.get("mountpoint") or "").strip()
    if mp_raw in _SYSTEM_MOUNTPOINTS:
        return
    if not fstype and not mp_raw:
        return

    try:
        size_bytes = int(node.get("size") or 0)
    except (TypeError, ValueError):
        size_bytes = 0

    mp: Path | None = Path(mp_raw) if mp_raw else None
    is_empty: bool | None = None
    item_count = 0
    if mp is not None and mp.is_dir():
        is_empty, item_count = inspect_volume_empty(mp)

    out.append(
        RemovableDevice(
            dev_path=f"/dev/{name}",
            name=name,
            size_bytes=size_bytes,
            model=model,
            fstype=fstype or "unknown",
            mountpoint=mp,
            is_empty=is_empty,
            item_count=item_count,
        )
    )


def list_removable_devices(sys_block_dir: Path = _SYS_BLOCK_DIR) -> list[RemovableDevice]:
    """Lista exclusivamente partições/discos removíveis seguros (nunca discos de sistema)."""
    res = network_guard._run_cmd(
        [
            "lsblk",
            "-J",
            "-b",
            "-o",
            "NAME,PKNAME,TYPE,SIZE,FSTYPE,MOUNTPOINT,MOUNTPOINTS,RM,TRAN,MODEL",
        ]
    )
    if res.returncode != 0 or not res.stdout.strip():
        return []
    try:
        payload = json.loads(res.stdout)
    except json.JSONDecodeError:
        return []

    devices: list[RemovableDevice] = []
    for top in payload.get("blockdevices", []):
        top_name = str(top.get("name") or "").strip()
        top_type = str(top.get("type") or "").lower()
        if not top_name or top_type in {"loop", "zram", "rom"}:
            continue
        if _has_system_mount(top):
            continue
        is_rem = (
            _is_sys_block_removable(top_name, sys_block_dir)
            or bool(top.get("rm"))
            or str(top.get("tran") or "").lower() == "usb"
        )
        if not is_rem:
            continue
        _collect_partitions(
            top,
            parent_model=str(top.get("model") or "").strip(),
            parent_removable=is_rem,
            out=devices,
        )
    return devices


def mount_device(dev_path: str, sys_block_dir: Path = _SYS_BLOCK_DIR) -> Path:
    """Monta dispositivo removível validado via ``udisksctl`` e retorna o ponto de montagem."""
    if not _DEV_PATH_RE.match(dev_path):
        raise ValueError(f"Caminho de dispositivo inválido: {dev_path}")
    safe_devs = {d.dev_path: d for d in list_removable_devices(sys_block_dir)}
    if dev_path not in safe_devs:
        raise ValueError(f"Dispositivo bloqueado ou não removível: {dev_path}")
    existing = safe_devs[dev_path]
    if existing.mountpoint is not None and existing.mountpoint.is_dir():
        return existing.mountpoint

    res = network_guard._run_cmd(["udisksctl", "mount", "--no-user-interaction", "-b", dev_path])
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or res.stdout.strip() or "udisksctl mount failed")

    # Reconsulta lsblk para obter o ponto de montagem exato independente do idioma do udisksctl
    refreshed = {d.dev_path: d for d in list_removable_devices(sys_block_dir)}
    dev = refreshed.get(dev_path)
    if dev is not None and dev.mountpoint is not None:
        return dev.mountpoint

    match = re.search(r"\bat\s+(/[^\s.]+)", res.stdout or "")
    if match:
        return Path(match.group(1))
    raise RuntimeError(f"Dispositivo montado, mas ponto de montagem não encontrado: {dev_path}")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def _fsync_dir(path: Path) -> None:
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _validate_folder_name(folder_name: str) -> str:
    cleaned = folder_name.strip()
    if not cleaned or cleaned in {".", ".."} or not _VALID_FOLDER_RE.match(cleaned):
        raise ValueError(
            "Nome da pasta inválido: use apenas letras, números, '.', '_' e '-' (sem '/')."
        )
    return cleaned


def write_redundant_copies(
    bundle_path: Path,
    mountpoint: Path,
    copies: int = 3,
    folder_name: str | None = None,
) -> UsbWriteResult:
    """Grava de 1 a 10 cópias redundantes em subpasta discreta com ``os.fsync()`` + SHA-256."""
    if not bundle_path.is_file():
        raise FileNotFoundError(f"Pacote não encontrado: {bundle_path}")
    if not mountpoint.is_dir():
        raise NotADirectoryError(f"Ponto de montagem inacessível: {mountpoint}")
    if not (1 <= copies <= 10):
        raise ValueError("Quantidade de cópias deve estar entre 1 e 10.")

    safe_folder = _validate_folder_name(folder_name or default_timestamp_folder_name())
    target_dir = mountpoint / safe_folder
    target_dir.mkdir(parents=True, exist_ok=True)

    source_bytes = bundle_path.read_bytes()
    expected_sha = hashlib.sha256(source_bytes).hexdigest()

    copy_paths: list[Path] = []
    checksum_lines: list[str] = []
    for idx in range(1, copies + 1):
        copy_name = f"copy_{idx:02d}_{bundle_path.name}"
        dest = target_dir / copy_name
        with dest.open("wb") as f:
            f.write(source_bytes)
            f.flush()
            os.fsync(f.fileno())
        copy_paths.append(dest)
        checksum_lines.append(f"{expected_sha}  {copy_name}")

    checksums_path = target_dir / "CHECKSUMS.sha256"
    with checksums_path.open("w", encoding="utf-8") as cf:
        cf.write("\n".join(checksum_lines) + "\n")
        cf.flush()
        os.fsync(cf.fileno())

    _fsync_dir(target_dir)

    verified = 0
    for dest in copy_paths:
        actual_sha = _sha256_file(dest)
        if actual_sha != expected_sha:
            raise RuntimeError(
                f"Falha de verificação SHA-256 em {dest.name}: "
                f"esperado {expected_sha}, obtido {actual_sha}"
            )
        verified += 1

    return UsbWriteResult(
        target_dir=target_dir,
        copies_requested=copies,
        copies_verified=verified,
        bundle_sha256=expected_sha,
        copy_paths=copy_paths,
        checksums_path=checksums_path,
    )
