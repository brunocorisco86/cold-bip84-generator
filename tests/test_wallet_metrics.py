"""Testes unitários, estatísticos e anti-vazamento das 6 métricas (Sprint 8)."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

import pytest

from bip84_vault import crypto_engine, exporter, wallet_metrics

_ABANDON_MNEMONIC = "abandon " * 11 + "about"


def test_mnemonic_to_entropy_roundtrip_and_invalid() -> None:
    raw = bytes.fromhex("00112233445566778899aabbccddeeff")
    mnemonic = crypto_engine.entropy_to_mnemonic(raw)
    assert crypto_engine.mnemonic_to_entropy(mnemonic) == raw

    bad_mnemonic = "abandon " * 12
    with pytest.raises(ValueError, match="Checksum"):
        crypto_engine.mnemonic_to_entropy(bad_mnemonic)


def test_abandon_mnemonic_triggers_anomaly_and_recommendations() -> None:
    wallet, metrics = crypto_engine.derive_bip84_with_metrics(_ABANDON_MNEMONIC)
    assert wallet.master_fingerprint == "73c5da0a"
    assert metrics.m1_renyi_monobit == 0.0
    assert metrics.m2_runs_autocorr == 0.0
    assert metrics.m3_bip39_dispersion < 10.0
    assert metrics.status == "ANOMALIA"
    assert metrics.overall_score < 70.0
    assert len(metrics.recommendations) >= 3


def test_pathological_entropy_and_indices_penalized() -> None:
    # Padrão alternado 0xAA: Monobit = 100, mas Rényi H2 = 0 e Runs = 0
    alt = b"\xaa" * 16
    assert wallet_metrics.score_renyi_monobit(alt) == 0.0
    assert wallet_metrics.score_runs_autocorr(alt) == 0.0

    # Contador sequencial 0x00..0x0F: autocorrelação em lag 8 detecta
    seq_bytes = bytes(range(16))
    assert wallet_metrics.score_runs_autocorr(seq_bytes) < 25.0

    # Progressão aritmética nos índices BIP39
    assert wallet_metrics.score_bip39_dispersion(list(range(12))) == 0.0


def test_scalar_edge_margin_and_pubkey_naf() -> None:
    n = crypto_engine._SECP256K1_N
    assert wallet_metrics.score_scalar_edge_margin(1, n) == 0.0
    assert wallet_metrics.score_scalar_edge_margin(n - 1, n) == 0.0
    assert wallet_metrics.score_scalar_edge_margin(1 << 100, n) == 0.0
    assert wallet_metrics.score_scalar_edge_margin(n // 2, n) == 0.0

    # Coordenada pública degenerada (peso de Hamming 1) deve ser penalizada
    assert wallet_metrics.score_pubkey_naf(1 << 255) < 10.0


def test_csprng_wallets_score_healthy() -> None:
    scores: list[float] = []
    healthy_count = 0
    for word_count in (12, 24):
        for _ in range(15):
            mnemonic = crypto_engine.generate_mnemonic(word_count)
            _, metrics = crypto_engine.derive_bip84_with_metrics(mnemonic, n_metric_addresses=20)
            scores.append(metrics.overall_score)
            if metrics.status == "SAUDÁVEL":
                healthy_count += 1
            assert len(metrics.axes) == 6
            for _, val in metrics.axes:
                assert 0.0 <= val <= 100.0

    avg = sum(scores) / len(scores)
    assert avg >= 85.0
    assert healthy_count >= 25  # >= 83% na faixa saudável em 30 amostras CSPRNG


def test_metrics_never_leak_secrets() -> None:
    mnemonic = "legal winner thank year wave sausage worth useful legal winner thank yellow"
    entropy_hex = crypto_engine.mnemonic_to_entropy(mnemonic).hex()
    zprv = crypto_engine.derive_account_zprv(mnemonic)
    _, metrics = crypto_engine.derive_bip84_with_metrics(mnemonic, n_metric_addresses=20)

    serialized = repr(metrics)
    assert entropy_hex not in serialized
    assert zprv not in serialized
    for word in mnemonic.split():
        assert re.search(rf"\b{re.escape(word)}\b", serialized) is None


def test_100_addresses_and_entropy_report_in_bundle(tmp_path: Path) -> None:
    mnemonic = "legal winner thank year wave sausage worth useful legal winner thank yellow"
    words = crypto_engine.word_indices(mnemonic)
    wallet, metrics = crypto_engine.derive_bip84_with_metrics(mnemonic)

    assert metrics.address_summary is not None
    assert metrics.address_summary.evaluated_count == 100
    assert len(metrics.address_summary.sample_scores) == 10
    assert 0.0 <= metrics.address_summary.mean_naf_score <= 100.0
    assert len(wallet.addresses[0].pubkey) == 66
    assert wallet.addresses[0].pubkey[:2] in ("02", "03")

    report_path = exporter.export_entropy_report(wallet, metrics, tmp_path)
    report_html = report_path.read_text(encoding="utf-8")
    report_body = report_html.split("<body>", 1)[1]
    assert "ELI5" in report_body
    assert "100 primeiros endereços" in report_body
    assert wallet.master_fingerprint in report_body
    assert wallet.addresses[0].pubkey in report_body
    assert crypto_engine.derive_account_zprv(mnemonic) not in report_html
    for word in mnemonic.split():
        assert re.search(rf"\b{re.escape(word)}\b", report_body) is None

    bundle_path = exporter.export_cold_bundle(wallet, words, False, tmp_path, metrics=metrics)
    with zipfile.ZipFile(bundle_path, "r") as zf:
        names = zf.namelist()
        assert f"entropy_report_{wallet.master_fingerprint}.html" in names
        assert f"seed_constellation_{wallet.master_fingerprint}.png" in names
        assert f"metal_punch_guide_{wallet.master_fingerprint}.html" in names
        assert f"recovery_playbook_{wallet.master_fingerprint}.html" in names
        assert f"descriptor_{wallet.master_fingerprint}.txt" in names
        assert "bip84_spec_summary.txt" in names
        assert "bitcoin.pdf" in names
        assert "CHECKSUMS.sha256" in names

    png_bytes = exporter.render_seed_constellation_png_bytes(wallet, words, metrics=metrics)
    assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n")
