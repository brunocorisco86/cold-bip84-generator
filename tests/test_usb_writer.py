"""Testes unitários do módulo usb_writer (Sprint 15 · BL-1501..BL-1504)."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from bip84_vault import network_guard, usb_writer


def _lsblk_cp(payload: dict) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(["lsblk"], 0, json.dumps(payload), "")


def test_list_removable_devices_excludes_system_disks_and_detects_empty_vs_occupied(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sys_block = tmp_path / "sys_block"
    (sys_block / "nvme0n1").mkdir(parents=True)
    (sys_block / "nvme0n1" / "removable").write_text("0\n", encoding="utf-8")
    (sys_block / "sdb").mkdir(parents=True)
    (sys_block / "sdb" / "removable").write_text("1\n", encoding="utf-8")
    (sys_block / "sdc").mkdir(parents=True)
    (sys_block / "sdc" / "removable").write_text("1\n", encoding="utf-8")

    usb_empty = tmp_path / "usb_empty"
    usb_empty.mkdir()
    (usb_empty / "System Volume Information").mkdir()
    (usb_empty / ".Trash-1000").mkdir()

    usb_occupied = tmp_path / "usb_occupied"
    usb_occupied.mkdir()
    (usb_occupied / "fotos").mkdir()
    (usb_occupied / "notas.txt").write_text("ok", encoding="utf-8")

    payload = {
        "blockdevices": [
            {
                "name": "nvme0n1",
                "type": "disk",
                "rm": False,
                "tran": "nvme",
                "model": "SSD Sistema",
                "children": [
                    {
                        "name": "nvme0n1p1",
                        "type": "part",
                        "size": 536870912,
                        "fstype": "vfat",
                        "mountpoint": "/boot/efi",
                    },
                    {
                        "name": "nvme0n1p2",
                        "type": "part",
                        "size": 500000000000,
                        "fstype": "ext4",
                        "mountpoint": "/",
                    },
                ],
            },
            {
                "name": "loop0",
                "type": "loop",
                "rm": True,
                "size": 1000000,
                "mountpoint": "/snap/core",
            },
            {
                "name": "sdb",
                "type": "disk",
                "rm": True,
                "tran": "usb",
                "model": "SanDisk Ultra",
                "children": [
                    {
                        "name": "sdb1",
                        "type": "part",
                        "size": 16000000000,
                        "fstype": "exfat",
                        "mountpoint": str(usb_empty),
                    }
                ],
            },
            {
                "name": "sdc",
                "type": "disk",
                "rm": True,
                "tran": "usb",
                "model": "Kingston DataTraveler",
                "children": [
                    {
                        "name": "sdc1",
                        "type": "part",
                        "size": 32000000000,
                        "fstype": "vfat",
                        "mountpoint": str(usb_occupied),
                    },
                    {
                        "name": "sdc2",
                        "type": "part",
                        "size": 8000000000,
                        "fstype": "ext4",
                        "mountpoint": None,
                    },
                ],
            },
        ]
    }

    monkeypatch.setattr(network_guard, "_run_cmd", lambda _args: _lsblk_cp(payload))
    devs = usb_writer.list_removable_devices(sys_block_dir=sys_block)

    paths = [d.dev_path for d in devs]
    assert "/dev/nvme0n1p1" not in paths
    assert "/dev/nvme0n1p2" not in paths
    assert "/dev/loop0" not in paths
    assert paths == ["/dev/sdb1", "/dev/sdc1", "/dev/sdc2"]

    assert devs[0].is_empty is True
    assert devs[0].item_count == 0
    assert devs[1].is_empty is False
    assert devs[1].item_count == 2
    assert devs[2].mountpoint is None
    assert devs[2].is_empty is None


def test_mount_device_blocks_system_disk_and_mounts_valid_usb(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sys_block = tmp_path / "sys_block"
    (sys_block / "sdb").mkdir(parents=True)
    (sys_block / "sdb" / "removable").write_text("1\n", encoding="utf-8")

    mp = tmp_path / "media_sdb1"
    mp.mkdir()
    mounted = {"done": False}

    def fake_run(args: list[str]) -> subprocess.CompletedProcess[str]:
        if args[0] == "lsblk":
            return _lsblk_cp(
                {
                    "blockdevices": [
                        {
                            "name": "sdb",
                            "type": "disk",
                            "rm": True,
                            "tran": "usb",
                            "model": "USB Test",
                            "children": [
                                {
                                    "name": "sdb1",
                                    "type": "part",
                                    "size": 4000000000,
                                    "fstype": "vfat",
                                    "mountpoint": str(mp) if mounted["done"] else None,
                                }
                            ],
                        }
                    ]
                }
            )
        if args[0] == "udisksctl":
            mounted["done"] = True
            return subprocess.CompletedProcess(args, 0, f"Mounted /dev/sdb1 at {mp}.", "")
        raise AssertionError(f"Unexpected command: {args}")

    monkeypatch.setattr(network_guard, "_run_cmd", fake_run)

    with pytest.raises(ValueError, match="bloqueado|inválido"):
        usb_writer.mount_device("/dev/nvme0n1p2", sys_block_dir=sys_block)

    result_mp = usb_writer.mount_device("/dev/sdb1", sys_block_dir=sys_block)
    assert result_mp == mp


def test_write_redundant_copies_and_sha256_verification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = tmp_path / "cold_bundle_07cb678e.tar.gz.gpg"
    bundle.write_bytes(b"encrypted-backup-payload-test-vector" * 16)
    expected_sha = hashlib.sha256(bundle.read_bytes()).hexdigest()

    mountpoint = tmp_path / "usb_mount"
    mountpoint.mkdir()
    (mountpoint / "existing_doc.pdf").write_bytes(b"keep-me")

    fsync_calls: list[int] = []
    real_fsync = usb_writer.os.fsync

    def spy_fsync(fd: int) -> None:
        fsync_calls.append(fd)
        real_fsync(fd)

    monkeypatch.setattr(usb_writer.os, "fsync", spy_fsync)

    res = usb_writer.write_redundant_copies(
        bundle, mountpoint, copies=4, folder_name="backup_20261207_192500"
    )

    assert res.target_dir == mountpoint / "backup_20261207_192500"
    assert res.copies_requested == 4
    assert res.copies_verified == 4
    assert res.bundle_sha256 == expected_sha
    assert len(res.copy_paths) == 4
    assert (mountpoint / "existing_doc.pdf").read_bytes() == b"keep-me"
    assert len(fsync_calls) >= 5  # 4 cópias + CHECKSUMS.sha256 (+ dir)

    checksums_text = res.checksums_path.read_text(encoding="utf-8")
    for idx in range(1, 5):
        name = f"copy_{idx:02d}_{bundle.name}"
        assert (res.target_dir / name).read_bytes() == bundle.read_bytes()
        assert f"{expected_sha}  {name}" in checksums_text


def test_write_redundant_copies_detects_bitrot_and_invalid_inputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = tmp_path / "cold_bundle_07cb678e.zip"
    bundle.write_bytes(b"zip-payload")
    mountpoint = tmp_path / "usb"
    mountpoint.mkdir()

    with pytest.raises(ValueError, match="1 e 10"):
        usb_writer.write_redundant_copies(bundle, mountpoint, copies=11)

    with pytest.raises(ValueError, match="inválido"):
        usb_writer.write_redundant_copies(bundle, mountpoint, copies=1, folder_name="../escape")

    # Simula corrupção pós-escrita em uma das cópias
    monkeypatch.setattr(usb_writer, "_sha256_file", lambda _p: "0" * 64)
    with pytest.raises(RuntimeError, match="SHA-256"):
        usb_writer.write_redundant_copies(bundle, mountpoint, copies=2, folder_name="backup_test")


def test_default_timestamp_folder_is_discreet_and_format_size() -> None:
    name = usb_writer.default_timestamp_folder_name()
    assert name.startswith("backup_")
    lowered = name.lower()
    for forbidden in ("bitcoin", "seed", "wallet", "btc", "seedaegis"):
        assert forbidden not in lowered
    assert usb_writer.format_size(2 * 1024**3) == "2.0 GB"
    assert usb_writer.format_size(512 * 1024**2) == "512.0 MB"
