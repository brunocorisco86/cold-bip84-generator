"""Testes de aceitação e unidade para Sprint 19 — Auditoria Quântica (BL-1901..BL-1907)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from bip84_vault import crypto_engine, exporter, i18n, quantum_audit
from bip84_vault.quantum_audit import (
    AddressSnapshot,
    QuantumRiskState,
    audit_snapshots,
    classify_address,
    export_watch_query_file,
    load_snapshot_file,
    parse_snapshot_payload,
)
from bip84_vault.ui.state import VaultState

TEST_MNEMONIC = "abandon " * 11 + "about"


def test_zpub_derivation_matches_bip84_private_derivation() -> None:
    wallet = crypto_engine.derive_bip84(TEST_MNEMONIC, passphrase="TREZOR", n_addresses=5)
    derived_recv = crypto_engine.derive_addresses_from_zpub(wallet.zpub, branch=0, count=5)
    assert [a.address for a in derived_recv] == [a.address for a in wallet.addresses]
    assert [a.path for a in derived_recv] == [a.path for a in wallet.addresses]
    assert [a.pubkey for a in derived_recv] == [a.pubkey for a in wallet.addresses]

    derived_chg = crypto_engine.derive_addresses_from_zpub(wallet.zpub, branch=1, count=3)
    assert len(derived_chg) == 3
    assert all(a.address.startswith("bc1q") for a in derived_chg)
    assert [a.path for a in derived_chg] == [
        "m/84'/0'/0'/1/0",
        "m/84'/0'/0'/1/1",
        "m/84'/0'/0'/1/2",
    ]
    assert set(a.address for a in derived_chg).isdisjoint({a.address for a in derived_recv})


def test_zpub_rejects_private_keys_and_invalid_versions() -> None:
    wallet = crypto_engine.derive_bip84(TEST_MNEMONIC, n_addresses=1)
    zprv = crypto_engine.derive_account_zprv(TEST_MNEMONIC)

    with pytest.raises(ValueError, match="privada"):
        crypto_engine.parse_zpub(zprv)

    with pytest.raises(ValueError, match="zpub SLIP-132"):
        crypto_engine.parse_zpub(wallet.xpub)

    with pytest.raises(ValueError):
        crypto_engine.parse_zpub(wallet.zpub[:-1] + ("1" if wallet.zpub[-1] != "1" else "2"))

    with pytest.raises(ValueError):
        crypto_engine.derive_addresses_from_zpub(wallet.zpub, branch=2, count=1)


def test_classify_four_quantum_risk_states() -> None:
    assert (
        classify_address(
            AddressSnapshot(
                address="bc1q1", balance_sats=50_000, spent_txo_count=1, funded_txo_count=2
            )
        )
        == QuantumRiskState.CRITICAL
    )
    assert (
        classify_address(
            AddressSnapshot(address="bc1q2", balance_sats=0, spent_txo_count=1, funded_txo_count=1)
        )
        == QuantumRiskState.EXPOSED_EMPTY
    )
    assert (
        classify_address(
            AddressSnapshot(
                address="bc1q3", balance_sats=100_000, spent_txo_count=0, funded_txo_count=1
            )
        )
        == QuantumRiskState.PROTECTED
    )
    assert (
        classify_address(
            AddressSnapshot(address="bc1q4", balance_sats=0, spent_txo_count=0, funded_txo_count=0)
        )
        == QuantumRiskState.VIRGIN
    )


def test_audit_snapshots_score_and_migration_to_virgin_addresses() -> None:
    wallet = crypto_engine.derive_bip84(TEST_MNEMONIC, n_addresses=4)
    a0, a1, a2, a3 = [a.address for a in wallet.addresses]

    snaps = [
        AddressSnapshot(
            address=a0,
            path="m/84'/0'/0'/0/0",
            branch=0,
            index=0,
            balance_sats=300_000,
            funded_txo_count=2,
            spent_txo_count=1,
            tx_count=2,
        ),
        AddressSnapshot(
            address=a1,
            path="m/84'/0'/0'/0/1",
            branch=0,
            index=1,
            balance_sats=0,
            funded_txo_count=1,
            spent_txo_count=1,
            tx_count=1,
        ),
        AddressSnapshot(
            address=a2,
            path="m/84'/0'/0'/0/2",
            branch=0,
            index=2,
            balance_sats=700_000,
            funded_txo_count=1,
            spent_txo_count=0,
            tx_count=1,
        ),
    ]
    res = audit_snapshots(snaps, zpub=wallet.zpub, master_fingerprint=wallet.master_fingerprint)

    assert res.total_balance_sats == 1_000_000
    assert res.exposed_balance_sats == 300_000
    assert res.protected_balance_sats == 700_000
    assert res.exposed_pct == 30.0
    assert res.counts[QuantumRiskState.CRITICAL] == 1
    assert res.counts[QuantumRiskState.EXPOSED_EMPTY] == 1
    assert res.counts[QuantumRiskState.PROTECTED] == 1
    assert res.counts[QuantumRiskState.VIRGIN] >= 1
    assert 0 < res.hygiene_score < 100

    assert len(res.migration_plan) == 1
    step = res.migration_plan[0]
    assert step.source_address == a0
    assert step.source_balance_sats == 300_000
    assert step.destination_address == a3
    assert step.destination_path == "m/84'/0'/0'/0/3"


def test_parse_esplora_and_reject_secret_keys() -> None:
    esplora_payload = [
        {
            "address": "bc1qcr8te4kr609gcawutmrza0j4xv80jy8z306fyu",
            "chain_stats": {
                "funded_txo_count": 1,
                "funded_txo_sum": 120_000,
                "spent_txo_count": 0,
                "spent_txo_sum": 0,
                "tx_count": 1,
            },
            "mempool_stats": {
                "funded_txo_count": 0,
                "funded_txo_sum": 0,
                "spent_txo_count": 0,
                "spent_txo_sum": 0,
                "tx_count": 0,
            },
        }
    ]
    _, _, fmt, _, snaps = parse_snapshot_payload(esplora_payload)
    assert fmt == "esplora"
    assert len(snaps) == 1
    assert snaps[0].balance_sats == 120_000
    assert snaps[0].spent_txo_count == 0

    with pytest.raises(ValueError, match="privado proibido"):
        parse_snapshot_payload({"mnemonic": TEST_MNEMONIC, "addresses": []})

    with pytest.raises(ValueError, match="passphrase"):
        parse_snapshot_payload({"passphrase": "TREZOR", "addresses": []})


def test_ram_interlock_blocks_quantum_tab_when_secrets_active() -> None:
    state = VaultState()
    assert state.quantum_tab_allowed is True

    state.session.load(TEST_MNEMONIC, "TREZOR")
    assert state.quantum_tab_allowed is False

    state.wipe_all()
    assert state.quantum_tab_allowed is True

    state.set_multimodal_entropy(b"\x11" * 32, "MM-TEST")
    assert state.quantum_tab_allowed is False

    state.wipe_all()
    assert state.quantum_tab_allowed is True


def test_export_quantum_report_all_locales_and_optional_gpg(tmp_path: Path) -> None:
    wallet = crypto_engine.derive_bip84(TEST_MNEMONIC, n_addresses=3)
    snaps = [
        AddressSnapshot(
            address=wallet.addresses[0].address,
            path="m/84'/0'/0'/0/0",
            branch=0,
            index=0,
            balance_sats=50_000,
            funded_txo_count=2,
            spent_txo_count=1,
            tx_count=2,
        )
    ]
    res = audit_snapshots(snaps, zpub=wallet.zpub, master_fingerprint=wallet.master_fingerprint)

    for loc in i18n.SUPPORTED_LOCALES:
        out_dir = tmp_path / loc
        rep = exporter.export_quantum_audit_report(res, outdir=out_dir, locale=loc)
        assert rep.exists()
        findings = exporter.audit_exported_artifact(rep)
        assert findings
        html_txt = rep.read_text(encoding="utf-8")
        assert wallet.addresses[0].address in html_txt
        assert "abandon" not in html_txt

    if shutil.which("gpg"):
        query_gpg = tmp_path / "watch_query.json.gpg"
        export_watch_query_file(
            wallet.zpub,
            query_gpg,
            master_fingerprint=wallet.master_fingerprint,
            gpg_passphrase="test-aes-password",
        )
        assert query_gpg.exists()

        snap_gpg = tmp_path / "snapshot.json.gpg"
        snap_payload = {
            "schema": quantum_audit.SNAPSHOT_SCHEMA,
            "master_fingerprint": wallet.master_fingerprint,
            "zpub": wallet.zpub,
            "addresses": [
                {
                    "address": wallet.addresses[0].address,
                    "path": "m/84'/0'/0'/0/0",
                    "branch": 0,
                    "index": 0,
                    "balance_sats": 50_000,
                    "funded_txo_count": 2,
                    "spent_txo_count": 1,
                    "tx_count": 2,
                }
            ],
        }
        quantum_audit.encrypt_bytes_gpg(
            json.dumps(snap_payload).encode("utf-8"), snap_gpg, "snap-pass"
        )
        zpub_loaded, fp_loaded, _, _, snaps_loaded = load_snapshot_file(
            snap_gpg, gpg_passphrase="snap-pass"
        )
        assert zpub_loaded == wallet.zpub
        assert fp_loaded == wallet.master_fingerprint
        assert snaps_loaded[0].balance_sats == 50_000

        rep_gpg = exporter.export_quantum_audit_report(
            res, outdir=tmp_path / "gpg_rep", gpg_passphrase="rep-pass"
        )
        assert rep_gpg.name.endswith(".html.gpg")
        assert rep_gpg.exists()


def test_derive_zpub_addresses_with_metrics_50_50() -> None:
    wallet, wallet_metrics = crypto_engine.derive_bip84_with_metrics(
        TEST_MNEMONIC, passphrase="TREZOR", n_addresses=10, n_metric_addresses=100
    )
    info, recv, chg, z_metrics = crypto_engine.derive_zpub_addresses_with_metrics(
        wallet.zpub, count_per_branch=50
    )
    assert info.depth == 3
    assert len(recv) == 50
    assert len(chg) == 50
    assert z_metrics.address_summary.evaluated_count == 100
    assert z_metrics.m5_pubkey_naf == wallet_metrics.m5_pubkey_naf
    assert z_metrics.status in ("SAUDÁVEL", "ATENÇÃO", "ANOMALIA")


def test_watch_fetch_sequential_stops_after_3_empty_and_streams(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "watch_fetch_mod",
        Path(__file__).resolve().parents[1] / "tools" / "seedaegis-watch-fetch.py",
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    wallet = crypto_engine.derive_bip84(TEST_MNEMONIC, n_addresses=2)
    active_addr = wallet.addresses[0].address

    def _fake_fetch(_api: str, addr: str, timeout: int = 20) -> dict:
        if addr == active_addr:
            return {
                "address": addr,
                "chain_stats": {
                    "funded_txo_count": 1,
                    "funded_txo_sum": 50_000,
                    "spent_txo_count": 0,
                    "spent_txo_sum": 0,
                    "tx_count": 1,
                },
                "mempool_stats": {},
            }
        return {
            "address": addr,
            "chain_stats": {"tx_count": 0},
            "mempool_stats": {},
        }

    monkeypatch.setattr(mod, "_fetch_address_esplora", _fake_fetch)
    events: list[dict] = []
    monkeypatch.setattr(mod, "_emit_stream", events.append)

    out_file = tmp_path / "snap.json"
    rc = mod.main(
        [
            "--zpub",
            wallet.zpub,
            "--max-per-branch",
            "50",
            "--empty-stop",
            "3",
            "--delay",
            "0",
            "--stream",
            "--output",
            str(out_file),
        ]
    )
    assert rc == 0
    assert out_file.exists()
    data = json.loads(out_file.read_text(encoding="utf-8"))
    # Ramo 0: addr 0 ativo + 3 vazios (0..3 = 4); Ramo 1: 3 vazios (0..2 = 3) -> total 7
    assert len(data["addresses"]) == 7
    assert data["addresses"][0]["balance_sats"] == 50_000
    assert data["addresses"][0]["utxo_count"] == 1
    assert any(e.get("event") == "branch_switch" for e in events)
    assert events[-1].get("event") == "done"
