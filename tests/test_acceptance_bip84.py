"""Suíte de aceitação — espelho executável de docs/ACCEPTANCE_CRITERIA.md.

Convenção: cada CA começa como ``xfail(raises=NotImplementedError)`` com
``xfail_strict=true``. Quando o item do BACKLOG for implementado e o teste
passar, o pytest acusará XPASS(strict) — remova o marcador nesse momento.

Use APENAS vetores públicos de teste. Nunca coloque seeds reais aqui.
"""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

import pytest

from bip84_vault import backup_check, crypto_engine, exporter, network_guard
from bip84_vault.memory_sanitizer import SecretSession

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "bip84_vault"

# Vetores públicos (BIP39 test vectors / Ian Coleman)
TEST_MNEMONIC = "abandon " * 11 + "about"
CA01 = {
    "fingerprint": "73c5da0a",
    "zpub": "zpub6rFR7y4Q2AijBEqTUquhVz398htDFrtymD9xYYfG1m4wAcvPhXNfE3EfH1r1ADqtfSdVCToUG868RvUUkgDKf31mGDtKsAYz2oz2AGutZYs",
    "addr0": "bc1qcr8te4kr609gcawutmrza0j4xv80jy8z306fyu",
}
CA01_TREZOR = {
    "fingerprint": "b4e3f5ed",
    "zpub": "zpub6rXDN3yuixCtvAyzKn3uWLDr8qXKEQ2orduEL5AAysdHZmuPVUL2vbMQDEhp8L9hRsgM8J8idDNPdZjrob8R5e7x7UoYXVdfjDG96TLa7La",
    "addr0": "bc1qv5rmq0kt9yz3pm36wvzct7p3x6mtgehjul0feu",
}

todo = pytest.mark.xfail(raises=NotImplementedError, reason="pendente no BACKLOG")


# --------------------------------------------------------------------------
# CA-01 — Determinismo criptográfico e geração CSPRNG (BL-102, BL-103, BL-104)
# --------------------------------------------------------------------------
def test_bl102_generate_mnemonic_12_and_24_csprng():
    m12 = crypto_engine.generate_mnemonic(12)
    m24 = crypto_engine.generate_mnemonic(24)
    assert len(m12.split()) == 12 and crypto_engine.validate_mnemonic(m12)
    assert len(m24.split()) == 24 and crypto_engine.validate_mnemonic(m24)
    # Duas chamadas consecutivas jamais devem colidir
    assert m12 != crypto_engine.generate_mnemonic(12)


def test_bl102_hybrid_entropy_and_known_zero_vector():
    # 16 bytes zero -> "abandon abandon ... about" (vetor oficial BIP39)
    assert crypto_engine.entropy_to_mnemonic(b"\x00" * 16) == TEST_MNEMONIC
    # Entropia híbrida com dados físicos
    m_hybrid = crypto_engine.generate_mnemonic(24, extra_entropy=b"dice:6,2,5,1,4,3")
    assert len(m_hybrid.split()) == 24 and crypto_engine.validate_mnemonic(m_hybrid)
    # Checksum inválido deve ser rejeitado
    assert not crypto_engine.validate_mnemonic("abandon " * 12)
    with pytest.raises(ValueError):
        crypto_engine.generate_mnemonic(15)
    with pytest.raises(ValueError):
        crypto_engine.generate_mnemonic(12, extra_entropy=b"")


def test_ca01_bip84_without_passphrase():
    w = crypto_engine.derive_bip84(TEST_MNEMONIC)
    assert w.master_fingerprint == CA01["fingerprint"]
    assert w.zpub == CA01["zpub"]
    assert w.derivation_path == "m/84'/0'/0'"
    assert len(w.addresses) == 10
    assert w.addresses[0].path == "m/84'/0'/0'/0/0"
    assert w.addresses[9].path == "m/84'/0'/0'/0/9"
    assert w.addresses[0].address == CA01["addr0"]
    assert w.output_descriptor.startswith("wpkh([73c5da0a/84'/0'/0']xpub")
    assert w.output_descriptor.endswith("/0/*)")


def test_ca01_bip84_with_passphrase_trezor():
    w = crypto_engine.derive_bip84(TEST_MNEMONIC, passphrase="TREZOR")
    assert w.master_fingerprint == CA01_TREZOR["fingerprint"]
    assert w.zpub == CA01_TREZOR["zpub"]
    assert w.addresses[0].address == CA01_TREZOR["addr0"]
    # A passphrase jamais deve estar presente em WalletInfo
    assert "TREZOR" not in repr(w)


def test_ca01_passphrase_unicode_nfkd_normalization():
    # NFC ("é" = \u00e9) e NFD ("e" + \u0301) devem produzir exatamente a mesma carteira BIP84
    w_nfc = crypto_engine.derive_bip84(TEST_MNEMONIC, passphrase="Satoshi\u00e9")
    w_nfd = crypto_engine.derive_bip84(TEST_MNEMONIC, passphrase="Satoshie\u0301")
    assert w_nfc == w_nfd
    assert w_nfc.master_fingerprint != CA01["fingerprint"]


# --------------------------------------------------------------------------
# CA-02 — Integridade da wordlist e indexação 0001–2048 (BL-101, BL-105, BL-106)
# --------------------------------------------------------------------------
def test_ca02_wordlist_sha256():
    words = crypto_engine.load_wordlist()
    digest = hashlib.sha256(("\n".join(words) + "\n").encode()).hexdigest()
    assert len(words) == 2048
    assert words[0] == "abandon"
    assert words[-1] == "zoo"
    assert digest == crypto_engine.WORDLIST_SHA256


def test_ca02_wordlist_tamper_rejected(tmp_path: Path):
    corrupted = tmp_path / "bip39_corrupted.txt"
    corrupted.write_text("abandon\nability\n", encoding="utf-8")
    with pytest.raises(crypto_engine.WordlistIntegrityError):
        crypto_engine.load_wordlist(corrupted)


def test_ca02_one_based_indices_and_bits():
    table = crypto_engine.word_indices(TEST_MNEMONIC)
    assert len(table) == 12
    first, last = table[0], table[-1]
    assert (first.position, first.word, first.index_1b, first.index_0b, first.bits) == (
        1,
        "abandon",
        1,
        0,
        "00000000000",
    )
    assert first.code_1b == "0001" and first.code_0b == "0000"
    assert (last.position, last.word, last.index_1b, last.index_0b, last.bits) == (
        12,
        "about",
        4,
        3,
        "00000000011",
    )
    # Vetor oficial de entropia máxima (0xff * 16 -> 11x "zoo" + "wrong")
    max_mnemonic = crypto_engine.entropy_to_mnemonic(b"\xff" * 16)
    max_table = crypto_engine.word_indices(max_mnemonic)
    zoo_entry = max_table[0]
    assert (zoo_entry.word, zoo_entry.index_1b, zoo_entry.index_0b, zoo_entry.bits) == (
        "zoo",
        2048,
        2047,
        "11111111111",
    )
    assert zoo_entry.code_1b == "2048" and zoo_entry.code_0b == "2047"


def test_ca02_recover_from_indices():
    assert crypto_engine.mnemonic_from_indices([1] * 11 + [4]) == TEST_MNEMONIC
    assert crypto_engine.mnemonic_from_indices(["0001"] * 11 + ["0004"]) == TEST_MNEMONIC
    # Ida e volta (round-trip) de seed 24 palavras
    m24 = crypto_engine.generate_mnemonic(24)
    codes = [entry.code_1b for entry in crypto_engine.word_indices(m24)]
    assert crypto_engine.mnemonic_from_indices(codes) == m24
    # Casos negativos: fora da faixa (0 ou 2049), tamanho inválido e checksum inválido
    with pytest.raises(ValueError, match="fora da faixa"):
        crypto_engine.mnemonic_from_indices([0] + [1] * 11)
    with pytest.raises(ValueError, match="fora da faixa"):
        crypto_engine.mnemonic_from_indices([2049] + [1] * 11)
    with pytest.raises(ValueError, match="Quantidade de índices"):
        crypto_engine.mnemonic_from_indices([1, 2, 3])
    with pytest.raises(ValueError, match="Checksum BIP39 inválido"):
        crypto_engine.mnemonic_from_indices([1] * 12)


# --------------------------------------------------------------------------
# BL-107 & BL-108 — Cruzamento parametrizado com o oráculo e CLI --demo
# --------------------------------------------------------------------------
ORACLE_VECTORS = json.loads(
    (ROOT / "tests" / "vectors" / "iancoleman_bip84.json").read_text(encoding="utf-8")
)["vectors"]


@pytest.mark.parametrize("vec", ORACLE_VECTORS, ids=lambda v: v["id"])
def test_bl107_iancoleman_oracle_vectors(vec: dict):
    mnemonic = crypto_engine.entropy_to_mnemonic(bytes.fromhex(vec["entropy_hex"]))
    assert mnemonic == vec["mnemonic"]
    table = crypto_engine.word_indices(mnemonic)
    assert table[0].code_1b == vec["first_index_1b"]
    assert table[-1].code_1b == vec["last_index_1b"]
    wallet = crypto_engine.derive_bip84(mnemonic, passphrase=vec["passphrase"], n_addresses=3)
    assert wallet.master_fingerprint == vec["master_fingerprint"]
    assert wallet.zpub == vec["zpub"]
    assert wallet.xpub == vec["xpub"]
    assert wallet.output_descriptor == vec["output_descriptor"]
    assert wallet.addresses[0].address == vec["addr_0"]
    assert wallet.addresses[2].address == vec["addr_2"]


def test_bl108_demo_cli_only_allows_public_demo_flag(capsys):
    assert crypto_engine.run_demo_cli(["--demo"]) == 0
    out = capsys.readouterr().out
    assert "73c5da0a" in out and CA01["addr0"] in out and "12/12 palavras únicas" in out
    # Qualquer tentativa de passar argumentos extras/seeds reais deve ser recusada com código 2
    assert crypto_engine.run_demo_cli(["--seed", "abandon"]) == 2
    assert crypto_engine.run_demo_cli([]) == 2


def test_bl109_entropy_health_check_and_unique_words(monkeypatch):
    # 1. Buffers degenerados (zeros, constantes, metades repetidas) devem ser bloqueados
    with pytest.raises(crypto_engine.WeakEntropyError):
        crypto_engine.check_entropy_health(b"\x00" * 16)
    with pytest.raises(crypto_engine.WeakEntropyError):
        crypto_engine.check_entropy_health(b"\xff" * 32)
    with pytest.raises(crypto_engine.WeakEntropyError):
        crypto_engine.check_entropy_health(bytes(range(8)) * 2)
    # 2. Entropia extra viciada do usuário deve ser bloqueada
    with pytest.raises(crypto_engine.WeakEntropyError):
        crypto_engine.generate_mnemonic(12, extra_entropy=b"1111111111")
    with pytest.raises(crypto_engine.WeakEntropyError):
        crypto_engine.generate_mnemonic(12, extra_entropy=b"curta")
    # 3. Se uma rodada do CSPRNG produzir palavra duplicada, generate_mnemonic re-sorteia
    # Buffer com 8 bytes distintos mas primeiros 22 bits zero -> duas primeiras palavras "abandon"
    dup_word_entropy = b"\x00\x00\x00" + bytes(range(1, 14))
    good_entropy = bytes(range(1, 17))
    samples = iter([dup_word_entropy, good_entropy])
    monkeypatch.setattr(crypto_engine.secrets, "token_bytes", lambda n: next(samples))
    mnemonic = crypto_engine.generate_mnemonic(12)
    words = mnemonic.split()
    assert len(words) == 12 and len(set(words)) == 12
    # 4. Amostragem real em 24 palavras garante 24 palavras 100% distintas
    monkeypatch.undo()
    m24 = crypto_engine.generate_mnemonic(24)
    assert len(set(m24.split())) == 24


def test_s1_qa_defensive_branches_and_edge_cases(monkeypatch, tmp_path: Path):
    """Cobertura QA de todos os branches defensivos do motor criptográfico (Sprint 1)."""
    # 1. Wordlist ausente
    with pytest.raises(crypto_engine.WordlistIntegrityError, match="não encontrada"):
        crypto_engine.load_wordlist(tmp_path / "missing_bip39.txt")
    # 2. Tamanhos de bytes inválidos em entropy_to_mnemonic e check_entropy_health
    with pytest.raises(ValueError, match="16 bytes"):
        crypto_engine.entropy_to_mnemonic(b"\x01\x02\x03")
    with pytest.raises(ValueError, match="16 bytes"):
        crypto_engine.check_entropy_health(b"\x01\x02\x03")
    # 3. validate_mnemonic com tamanho inválido ou palavra inexistente no dicionário
    assert crypto_engine.validate_mnemonic("abandon ability able") is False
    assert crypto_engine.validate_mnemonic("satoshi " * 12) is False
    # 4. Esgotamento das 64 tentativas de rejection sampling
    dup_word_entropy = b"\x00\x00\x00" + bytes(range(1, 14))
    monkeypatch.setattr(crypto_engine.secrets, "token_bytes", lambda n: dup_word_entropy)
    with pytest.raises(crypto_engine.WeakEntropyError, match="após 64 tentativas"):
        crypto_engine.generate_mnemonic(12)
    monkeypatch.undo()
    # 5. word_indices, mnemonic_from_indices e derive_bip84 com entradas inválidas
    with pytest.raises(ValueError, match="inválido para conversão"):
        crypto_engine.word_indices("abandon " * 12)
    with pytest.raises(ValueError, match="não numérico"):
        crypto_engine.mnemonic_from_indices(["XXXX"] + ["0001"] * 11)
    with pytest.raises(ValueError, match="Mnemônico BIP39 inválido"):
        crypto_engine.derive_bip84("abandon " * 12)
    with pytest.raises(ValueError, match="n_addresses"):
        crypto_engine.derive_bip84(TEST_MNEMONIC, n_addresses=0)


# --------------------------------------------------------------------------
# CA-03 — Air-Gap Switch e interlock (BL-201..BL-205)
# --------------------------------------------------------------------------
def test_ca03_generation_blocked_when_online():
    online = network_guard.NetworkState(online=True, active_interfaces=["wlan0"])
    offline = network_guard.NetworkState(
        online=False, nm_networking="disabled", radios_blocked=True
    )
    assert network_guard.generation_allowed(online) is False
    assert network_guard.generation_allowed(online, simulation_mode=True) is True
    assert network_guard.generation_allowed(offline) is True


def test_ca03_interlock_wipes_before_reconnect(monkeypatch):
    calls: list[list[str]] = []
    monkeypatch.setattr(network_guard, "_run_cmd", lambda args: calls.append(args))
    session = SecretSession()
    session.load(TEST_MNEMONIC, "TREZOR")
    assert session.has_secrets is True
    network_guard.go_online(session)
    assert session.has_secrets is False
    assert ["rfkill", "unblock", "all"] in calls
    assert ["nmcli", "networking", "on"] in calls
    assert calls.index(["rfkill", "unblock", "all"]) < calls.index(["nmcli", "networking", "on"])


def test_bl201_get_state_reads_sysfs_and_tolerates_missing_nmcli(tmp_path, monkeypatch):
    import subprocess

    for name, state in [
        ("lo", "unknown"),
        ("br-1c13c373f77b", "up"),
        ("veth4358c92", "up"),
        ("docker0", "up"),
        ("eth0", "down"),
        ("wlan0", "up"),
    ]:
        d = tmp_path / name
        d.mkdir()
        (d / "operstate").write_text(f"{state}\n", encoding="utf-8")

    def fake_run(args: list[str]) -> subprocess.CompletedProcess[str]:
        if args == ["nmcli", "networking"]:
            return subprocess.CompletedProcess(args, 127, "", "not found")
        if args == ["rfkill", "list"]:
            return subprocess.CompletedProcess(
                args,
                0,
                "0: phy0: Wireless LAN\n\tSoft blocked: yes\n\tHard blocked: no\n",
                "",
            )
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(network_guard, "_run_cmd", fake_run)
    st = network_guard.get_state(sys_net_path=tmp_path)
    assert st.online is True
    assert st.active_interfaces == ["wlan0"]
    assert st.nm_networking == "unknown"
    assert st.radios_blocked is True

    # Quando wlan0 cai e nmcli não está habilitado, deve reportar offline
    (tmp_path / "wlan0" / "operstate").write_text("down\n", encoding="utf-8")
    st_off = network_guard.get_state(sys_net_path=tmp_path)
    assert st_off.online is False
    assert st_off.active_interfaces == []


def test_bl202_go_offline_pkexec_fallback(monkeypatch):
    import subprocess

    calls: list[list[str]] = []

    def fake_run(args: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        if args[0] in {"nmcli", "rfkill"} and args[1] in {"networking", "block"}:
            return subprocess.CompletedProcess(args, 1, "", "permission denied")
        if args == ["nmcli", "networking"]:
            return subprocess.CompletedProcess(args, 0, "disabled\n", "")
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(network_guard, "_run_cmd", fake_run)
    monkeypatch.setattr(
        network_guard,
        "get_state",
        lambda: network_guard.NetworkState(
            online=False, nm_networking="disabled", radios_blocked=True
        ),
    )
    st = network_guard.go_offline()
    assert st.online is False
    assert ["pkexec", "nmcli", "networking", "off"] in calls
    assert ["pkexec", "rfkill", "block", "all"] in calls


def test_bl202_go_offline_skips_pkexec_when_binary_missing(monkeypatch):
    import subprocess

    calls: list[list[str]] = []

    def fake_run(args: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args, 127, "", "command not found")

    monkeypatch.setattr(network_guard, "_run_cmd", fake_run)
    st = network_guard.go_offline()
    assert st.nm_networking == "unknown"
    assert not any(c[0] == "pkexec" for c in calls)


def test_bl203_secret_session_zeroes_buffers_and_interlock_guards():
    from bip84_vault.memory_sanitizer import clear_clipboard

    session = SecretSession()
    session.load(TEST_MNEMONIC, "TREZOR")
    mnemonic_buf = session._mnemonic
    passphrase_buf = session._passphrase
    assert any(b != 0 for b in mnemonic_buf)
    assert any(b != 0 for b in passphrase_buf)

    session.wipe()
    assert session.has_secrets is False
    assert len(mnemonic_buf) == 0 and len(passphrase_buf) == 0

    # clear_clipboard deve ser seguro em ambiente headless/sem tkinter
    clear_clipboard()

    # Interlock deve bloquear se has_secrets continuar True após wipe()
    class StubbornSession(SecretSession):
        def wipe(self) -> None:
            pass

    stubborn = StubbornSession()
    stubborn.load(TEST_MNEMONIC, "TREZOR")
    with pytest.raises(network_guard.AirGapInterlockError):
        network_guard.go_online(stubborn)


# --------------------------------------------------------------------------
# CA-04 — Validação obrigatória de transcrição (BL-303)
# --------------------------------------------------------------------------
def test_ca04_challenge_accepts_word_or_index():
    positions = backup_check.challenge_positions(12)
    assert len(set(positions)) == 3 and all(1 <= p <= 12 for p in positions)
    assert backup_check.verify_answers(TEST_MNEMONIC, {1: "abandon", 2: "0001", 12: "about"})
    assert backup_check.verify_answers(TEST_MNEMONIC, {1: "1", 12: "0004"})
    assert not backup_check.verify_answers(TEST_MNEMONIC, {12: "0003"})
    assert not backup_check.verify_answers(TEST_MNEMONIC, {})
    assert not backup_check.verify_answers(TEST_MNEMONIC, {99: "abandon"})
    with pytest.raises(ValueError):
        backup_check.challenge_positions(2, k=3)


# --------------------------------------------------------------------------
# CA-05 — Isolamento Cold × Watch-Only (BL-304, BL-306, BL-307)
# --------------------------------------------------------------------------
def test_ca05_watch_only_has_no_secrets():
    w = crypto_engine.derive_bip84(TEST_MNEMONIC)
    payload = exporter.build_watch_only_payload(w)
    blob = repr(payload).lower()
    assert not exporter.FORBIDDEN_PUBLIC_KEYS & set(payload)
    for secret in ("abandon", "about", "xprv", "zprv", "trezor"):
        assert secret not in blob


def test_ca05_cold_backup_never_prints_passphrase(tmp_path):
    w = crypto_engine.derive_bip84(TEST_MNEMONIC, passphrase="TREZOR")
    table = crypto_engine.word_indices(TEST_MNEMONIC)
    html = exporter.export_cold_backup(w, table, True, tmp_path).read_text(encoding="utf-8")
    assert "TREZOR" not in html and "SIM" in html
    html_no_pass = exporter.export_cold_backup(w, table, False, tmp_path).read_text(
        encoding="utf-8"
    )
    assert "NÃO" in html_no_pass


# --------------------------------------------------------------------------
# CA-06 — Documento imprimível da wordlist (BL-305)
# --------------------------------------------------------------------------
def test_ca06_wordlist_a4_document(tmp_path):
    html = exporter.render_wordlist_a4(tmp_path).read_text(encoding="utf-8")
    assert crypto_engine.WORDLIST_SHA256 in html
    assert "0001" in html and "abandon" in html and "2048" in html and "zoo" in html


def test_bl307_export_artifacts_anti_leak_scan(tmp_path):
    passphrase = "SecretPassphrase#2026"
    w = crypto_engine.derive_bip84(TEST_MNEMONIC, passphrase=passphrase)
    table = crypto_engine.word_indices(TEST_MNEMONIC)

    json_path = exporter.export_watch_only_json(w, tmp_path)
    cold_path = exporter.export_cold_backup(w, table, True, tmp_path)
    wordlist_path = exporter.render_wordlist_a4(tmp_path)

    public_data = json.loads(json_path.read_text(encoding="utf-8"))
    public_blob = json_path.read_text(encoding="utf-8").lower()
    assert public_data["master_fingerprint"] == w.master_fingerprint
    assert public_data["xpub"] == w.zpub
    assert not exporter.FORBIDDEN_PUBLIC_KEYS & set(public_data)
    for forbidden in ("abandon", "about", "0001", "0004", "xprv", "zprv", passphrase.lower()):
        assert forbidden not in public_blob

    cold_html = cold_path.read_text(encoding="utf-8")
    assert passphrase not in cold_html and "SIM" in cold_html
    assert w.addresses[0].address in cold_html
    assert wordlist_path.is_file()


def test_export_cold_bundle_zip_gpg_and_audit(tmp_path):
    import importlib.util
    import shutil

    w = crypto_engine.derive_bip84(TEST_MNEMONIC, passphrase="TREZOR")
    table = crypto_engine.word_indices(TEST_MNEMONIC)
    secret_words = {entry.word for entry in table}

    expected_files = {
        f"cold_backup_{w.master_fingerprint}.html",
        f"watch_only_{w.master_fingerprint}.json",
        f"seed_constellation_{w.master_fingerprint}.png",
        f"metal_punch_guide_{w.master_fingerprint}.html",
        f"recovery_playbook_{w.master_fingerprint}.html",
        f"descriptor_{w.master_fingerprint}.txt",
        "bip39_wordlist_0001_2048.html",
        "bip84_spec_summary.txt",
        "bitcoin.pdf",
        "CHECKSUMS.sha256",
    }
    if importlib.util.find_spec("qrcode") is not None:
        qr_path = exporter.export_zpub_qr_png(w, tmp_path)
        assert qr_path.name == f"watch_only_qr_{w.master_fingerprint}.png"
        assert qr_path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        expected_files.add(qr_path.name)
        expected_files.add(f"seed_qr_{w.master_fingerprint}.png")

    zip_path = exporter.export_cold_bundle(w, table, True, tmp_path)
    assert zip_path.name == f"cold_bundle_{w.master_fingerprint}.zip"
    zip_report, zip_files = exporter.audit_and_extract_bundle(
        zip_path, known_secret_words=secret_words
    )
    assert len(zip_report) == len(expected_files) and all(
        line.startswith("✅") for line in zip_report
    )
    assert set(zip_files) == expected_files

    if shutil.which("gpg"):
        gpg_path = exporter.export_cold_bundle(
            w, table, True, tmp_path, bundle_password="AuditPassword#2026"
        )
        assert gpg_path.name == f"cold_bundle_{w.master_fingerprint}.tar.gz.gpg"
        gpg_report, gpg_files = exporter.audit_and_extract_bundle(
            gpg_path, password="AuditPassword#2026", known_secret_words=secret_words
        )
        assert any("AES-256" in line for line in gpg_report)
        assert set(gpg_files) == set(zip_files)
        timestamped = {f"cold_backup_{w.master_fingerprint}.html", "CHECKSUMS.sha256"}
        for fname in set(zip_files) - timestamped:
            assert gpg_files[fname] == zip_files[fname]
        with pytest.raises(ValueError, match="Senha obrigatória"):
            exporter.audit_exported_artifact(gpg_path)
        with pytest.raises(ValueError, match="Falha ao descriptografar"):
            exporter.audit_exported_artifact(gpg_path, password="WrongPassword")


def test_audit_json_no_false_positive_on_substrings_and_catches_real_leak(tmp_path):
    w = crypto_engine.derive_bip84(TEST_MNEMONIC, passphrase="TREZOR")
    json_path = exporter.export_watch_only_json(w, tmp_path)
    # Palavras BIP39 válidas que aparecem como substring em "Cold_Vault_BIP84" ou chaves do schema.
    schema_substrings = {"old", "net", "out", "cat", "art"}
    report = exporter.audit_exported_artifact(json_path, known_secret_words=schema_substrings)
    assert len(report) == 1 and report[0].startswith("✅")

    leaked_path = tmp_path / "leaked.json"
    leaked_path.write_text(
        json_path.read_text(encoding="utf-8").replace("Cold_Vault_BIP84", "my old seed"),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="palavras da seed encontradas: \\['old'\\]"):
        exporter.audit_exported_artifact(leaked_path, known_secret_words=schema_substrings)


def test_derive_account_zprv_and_optional_cold_html_toggle(tmp_path):
    w = crypto_engine.derive_bip84(TEST_MNEMONIC, passphrase="")
    zprv = crypto_engine.derive_account_zprv(TEST_MNEMONIC, passphrase="")
    assert zprv == (
        "zprvAdG4iTXWBoARxkkzNpNh8r6Qag3irQB8PzEMkAFeTRXxHpbF9z4QgEvBRmfvqWvGp42t42nvgGpNgYSJA9iefm1yYNZKEm7z6qUWCroSQnE"
    )
    table = crypto_engine.word_indices(TEST_MNEMONIC)

    html_without = exporter.export_cold_backup(w, table, False, tmp_path / "no_zprv").read_text(
        encoding="utf-8"
    )
    assert zprv not in html_without

    html_with = exporter.export_cold_backup(
        w, table, False, tmp_path / "with_zprv", account_zprv=zprv
    ).read_text(encoding="utf-8")
    assert zprv in html_with

    # Watch-Only JSON nunca pode conter zprv mesmo quando export_cold_bundle recebe account_zprv
    zip_path = exporter.export_cold_bundle(w, table, False, tmp_path / "bundle", account_zprv=zprv)
    report, files = exporter.audit_and_extract_bundle(zip_path)
    assert all(line.startswith("✅") for line in report)
    assert zprv not in files[f"watch_only_{w.master_fingerprint}.json"].decode("utf-8")

    # Passphrase nunca pode ir para .zip sem senha
    with pytest.raises(ValueError, match="Proibido"):
        exporter.export_cold_bundle(
            w, table, True, tmp_path / "bad_zip", account_passphrase="TREZOR"
        )

    # Com senha GPG, inclui passphrase_<fp>.txt.gpg criptografado em AES-256
    import shutil

    if shutil.which("gpg") is not None:
        gpg_path = exporter.export_cold_bundle(
            w,
            table,
            True,
            tmp_path / "gpg_pass",
            bundle_password="pkg-secret-pass",
            account_passphrase="TREZOR",
        )
        g_report, g_files = exporter.audit_and_extract_bundle(gpg_path, password="pkg-secret-pass")
        pass_member = f"passphrase_{w.master_fingerprint}.txt.gpg"
        assert pass_member in g_files
        assert f"passphrase_{w.master_fingerprint}.txt" not in g_files
        assert b"TREZOR" not in g_files[pass_member]
        assert any(pass_member in line for line in g_report)


def test_bl501_multimodal_entropy_signals_and_mnemonic(tmp_path, monkeypatch):
    net = tmp_path / "net"
    (net / "wlo1").mkdir(parents=True)
    (net / "wlo1" / "address").write_text("aa:bb:cc:dd:ee:ff\n", encoding="utf-8")
    (net / "lo").mkdir(parents=True)
    (net / "lo" / "address").write_text("00:00:00:00:00:00\n", encoding="utf-8")

    monkeypatch.setattr(
        network_guard,
        "_run_cmd",
        lambda _args: (_ for _ in ()).throw(AssertionError("Não deve chamar nmcli")),
    )
    host_signals = network_guard.collect_local_entropy_signals(net)
    assert host_signals["mac_address"] == "wlo1=aa:bb:cc:dd:ee:ff"
    assert "ssid" not in host_signals
    assert set(host_signals.keys()) == {
        "mac_address",
        "firmware",
        "uefi_certs",
        "storage_fw",
        "pci_ids",
        "processor",
        "memory",
        "cpu_temp",
    }

    digest, hex_digest = crypto_engine.build_multimodal_entropy(
        {
            **host_signals,
            "tempo_atual": "2026-12-04T00:20:00|123456789",
            "animal": "Coruja",
            "pais": "Brasil",
            "musica": "Jazz",
            "pintura": "Impressionismo",
        }
    )
    assert len(digest) == 32 and len(hex_digest) == 64
    mnemonic = crypto_engine.generate_mnemonic(12, extra_entropy=digest)
    assert crypto_engine.validate_mnemonic(mnemonic)


def test_bl502_entropy_anti_bias_and_csprng_dominance():
    fixed_extra = b"brasil-jazz-coruja-impressionismo"
    generated = {crypto_engine.generate_mnemonic(12, extra_entropy=fixed_extra) for _ in range(5)}
    assert len(generated) == 5
    for m in generated:
        assert crypto_engine.validate_mnemonic(m)
        assert len(set(m.split())) == 12

    with pytest.raises(crypto_engine.WeakEntropyError):
        crypto_engine.generate_mnemonic(12, extra_entropy=b"aaaaaaaa")


def test_bl1101_hardware_telemetry_and_31_multimodal_categories(tmp_path):
    from bip84_vault.multimodal_catalog import MULTIMODAL_THEMES
    from bip84_vault.ui_main import MULTIMODAL_OPTIONS

    assert len(MULTIMODAL_OPTIONS) == 41
    for required_cat in (
        "corao",
        "tribos_povos",
        "fast_food",
        "relogios",
        "grifes",
        "avioes",
        "companhias_aereas",
        "bancos",
        "seguradoras",
        "acoes_mercado",
    ):
        assert required_cat in MULTIMODAL_OPTIONS
    for category, pool in MULTIMODAL_OPTIONS.items():
        assert len(pool) >= 24, f"{category} tem menos de 24 opções"

    themed_keys = [k for _, items in MULTIMODAL_THEMES for k, _ in items]
    assert set(themed_keys) == set(MULTIMODAL_OPTIONS.keys())

    dmi = tmp_path / "dmi"
    dmi.mkdir()
    (dmi / "product_name").write_text("ASUS X415\n", encoding="utf-8")
    (dmi / "bios_version").write_text("X415EA.310\n", encoding="utf-8")

    proc = tmp_path / "proc"
    proc.mkdir()
    (proc / "cpuinfo").write_text("model name\t: Intel i5-1135G7\n", encoding="utf-8")
    (proc / "meminfo").write_text(
        "MemTotal:       16384000 kB\nMemAvailable:    8192000 kB\n", encoding="utf-8"
    )

    thermal = tmp_path / "thermal"
    (thermal / "thermal_zone0").mkdir(parents=True)
    (thermal / "thermal_zone0" / "type").write_text("x86_pkg_temp\n", encoding="utf-8")
    (thermal / "thermal_zone0" / "temp").write_text("48500\n", encoding="utf-8")

    signals = network_guard.collect_local_entropy_signals(
        sys_net_path=tmp_path,
        dmi_path=dmi,
        proc_path=proc,
        thermal_path=thermal,
    )
    assert "ASUS X415" in signals["firmware"]
    assert "Intel i5-1135G7" in signals["processor"]
    assert "16000 MB total / 8000 MB livre" == signals["memory"]
    assert "x86_pkg_temp=48.5C" == signals["cpu_temp"]


# --------------------------------------------------------------------------
# Guardas de política (ativas desde o dia 1 — NÃO são xfail)
# --------------------------------------------------------------------------
FORBIDDEN_IMPORTS = {
    "socket",
    "requests",
    "urllib",
    "http",
    "httpx",
    "aiohttp",
    "ftplib",
    "smtplib",
    "telnetlib",
    "xmlrpc",
    "websocket",
    "random",
}


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(), filename=str(path))
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            mods.add(node.module.split(".")[0])
    return mods


@pytest.mark.parametrize("module", sorted(SRC.rglob("*.py")), ids=lambda p: p.name)
def test_policy_no_network_or_weak_rng_imports(module: Path):
    bad = _imported_modules(module) & FORBIDDEN_IMPORTS
    assert not bad, f"{module.name} importa módulos proibidos: {bad}"


def test_descriptor_audit_ignores_template_labels_but_catches_real_leaks(tmp_path: Path) -> None:
    w = crypto_engine.derive_bip84(TEST_MNEMONIC)
    desc_path = exporter.export_descriptor_txt(w, tmp_path)
    raw = desc_path.read_bytes()

    # Palavras BIP39 que coincidem com rótulos do template não devem gerar falso positivo
    res = exporter._audit_archive_member(
        desc_path.name, raw, {"receive", "master", "path", "change"}
    )
    assert res

    # Vazamento real de uma palavra da seed deve continuar sendo bloqueado
    leaked_raw = raw + b"\n# abandon\n"
    with pytest.raises(ValueError, match="vazamento detectado"):
        exporter._audit_archive_member(desc_path.name, leaked_raw, {"abandon"})
