"""Motor offline de Auditoria de Exposição Quântica & Reuso de Endereços (BL-1902).

Analisa snapshots públicos de blockchain (Esplora/Mempool.space, Sparrow/Electrum
ou ``seedaegis-watch-fetch``) em conjunto com a ``zpub`` da conta BIP84,
classificando cada endereço quanto à exposição da chave pública ``secp256k1``
e gerando um plano de migração seguro para endereços virgens.

Invariante: 100% offline — zero imports de rede, zero ``random``, zero segredos.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

from bip84_vault import crypto_engine

SNAPSHOT_SCHEMA = "seedaegis-quantum-snapshot-v1"
_FORBIDDEN_SECRET_KEYS = frozenset(
    {
        "mnemonic",
        "seed",
        "seed_words",
        "words",
        "zprv",
        "xprv",
        "yprv",
        "tprv",
        "wif",
        "private_key",
        "privkey",
    }
)


class QuantumRiskState(str, Enum):
    """Classificação de exposição quântica de um endereço BIP84 (P2WPKH)."""

    CRITICAL = "CRITICAL"
    EXPOSED_EMPTY = "EXPOSED_EMPTY"
    PROTECTED = "PROTECTED"
    VIRGIN = "VIRGIN"


@dataclass(frozen=True)
class AddressSnapshot:
    """Dados públicos on-chain de um endereço BIP84."""

    address: str
    path: str = ""
    branch: int = 0
    index: int = 0
    balance_sats: int = 0
    funded_txo_count: int = 0
    spent_txo_count: int = 0
    tx_count: int = 0
    utxo_count: int | None = None

    @property
    def active_utxos(self) -> int:
        """Quantidade de UTXOs não gastas atualmente no endereço."""
        if self.utxo_count is not None:
            return max(0, self.utxo_count)
        return max(0, self.funded_txo_count - self.spent_txo_count)

    @property
    def pubkey_exposed(self) -> bool:
        """Retorna True se houve ao menos 1 gasto (chave pública no scriptWitness)."""
        return self.spent_txo_count > 0


@dataclass(frozen=True)
class AddressAuditItem:
    """Resultado da auditoria quântica para um endereço individual."""

    address: str
    path: str
    branch: int
    index: int
    balance_sats: int
    funded_txo_count: int
    spent_txo_count: int
    tx_count: int
    state: QuantumRiskState
    reused: bool
    utxo_count: int = 0


@dataclass(frozen=True)
class MigrationStep:
    """Sugestão Watch-Only de migração de fundos de endereço exposto para virgem."""

    source_address: str
    source_path: str
    source_balance_sats: int
    destination_address: str
    destination_path: str
    reason: str


@dataclass(frozen=True)
class QuantumAuditResult:
    """Resultado consolidado da auditoria quântica de uma conta BIP84."""

    zpub: str
    master_fingerprint: str
    source_format: str
    scanned_at: str
    total_addresses: int
    total_balance_sats: int
    exposed_balance_sats: int
    protected_balance_sats: int
    exposed_pct: float
    hygiene_score: int
    counts: dict[QuantumRiskState, int]
    items: list[AddressAuditItem]
    virgin_destinations: list[AddressAuditItem]
    migration_plan: list[MigrationStep]
    reused_addresses_count: int


# ---------------------------------------------------------------------------
# Helpers GPG AES-256 (100% locais, sem rede)
# ---------------------------------------------------------------------------


def _run_gpg_bytes(args: list[str], passphrase: str, stdin_bytes: bytes | None = None) -> bytes:
    gpg_bin = shutil.which("gpg")
    if not gpg_bin:
        raise RuntimeError("Binário 'gpg' não encontrado no sistema.")
    with tempfile.TemporaryDirectory() as gnupg_home:
        Path(gnupg_home).chmod(0o700)
        cmd = [
            gpg_bin,
            "--homedir",
            gnupg_home,
            "--batch",
            "--yes",
            "--pinentry-mode",
            "loopback",
            "--passphrase-fd",
            "0",
            *args,
        ]
        pass_bytes = passphrase.encode("utf-8") + b"\n"
        proc = subprocess.run(  # noqa: S603
            cmd,
            input=pass_bytes if stdin_bytes is None else pass_bytes + stdin_bytes,
            capture_output=True,
            check=False,
        )
        if proc.returncode != 0:
            err = proc.stderr.decode("utf-8", errors="replace").strip()
            raise ValueError(f"Falha GPG: {err or f'exit {proc.returncode}'}")
        return proc.stdout


def encrypt_bytes_gpg(data: bytes, out_path: Path, passphrase: str) -> Path:
    """Criptografa bytes em disco usando GPG simétrico AES-256."""
    if not passphrase:
        raise ValueError("Informe uma senha para criptografia GPG AES-256.")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "payload.bin"
        src.write_bytes(data)
        _run_gpg_bytes(
            [
                "--symmetric",
                "--cipher-algo",
                "AES256",
                "--output",
                str(out_path),
                str(src),
            ],
            passphrase=passphrase,
        )
    return out_path


def decrypt_file_gpg(src_path: Path, passphrase: str) -> bytes:
    """Descriptografa um arquivo ``.gpg`` simétrico para memória (bytes)."""
    if not passphrase:
        raise ValueError("Arquivo GPG requer senha para descriptografia.")
    return _run_gpg_bytes(["--decrypt", str(src_path)], passphrase=passphrase)


def is_gpg_file(path: Path) -> bool:
    """Verifica se o arquivo aparenta ser criptografado com GPG."""
    if path.suffix.lower() == ".gpg":
        return True
    try:
        head = path.read_bytes()[:64]
    except OSError:
        return False
    if head.startswith(b"-----BEGIN PGP MESSAGE-----"):
        return True
    stripped = head.lstrip()
    return bool(stripped) and not stripped.startswith((b"{", b"["))


# ---------------------------------------------------------------------------
# Validação anti-vazamento & parsers de snapshot
# ---------------------------------------------------------------------------


def _assert_no_secret_keys(node: Any) -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            kl = str(k).lower()
            if kl in _FORBIDDEN_SECRET_KEYS:
                raise ValueError(
                    f"Arquivo rejeitado por conter campo privado proibido ({k!r}). "
                    "Use apenas zpub e dados públicos."
                )
            if kl == "passphrase" and isinstance(v, str) and v.strip():
                raise ValueError("Arquivo rejeitado por conter passphrase em texto claro.")
            _assert_no_secret_keys(v)
    elif isinstance(node, list):
        for item in node:
            _assert_no_secret_keys(item)


def _parse_path_branch_index(
    path: str, fallback_branch: int = 0, fallback_idx: int = 0
) -> tuple[int, int]:
    if not path:
        return fallback_branch, fallback_idx
    parts = [p for p in path.strip().split("/") if p]
    if len(parts) >= 2:
        try:
            branch = int(parts[-2].rstrip("'hH"))
            idx = int(parts[-1].rstrip("'hH"))
            if branch in (0, 1) and idx >= 0:
                return branch, idx
        except ValueError:
            pass
    return fallback_branch, fallback_idx


def _parse_esplora_entry(item: dict[str, Any], idx_hint: int) -> AddressSnapshot:
    addr = str(item.get("address", "")).strip()
    if not addr:
        raise ValueError("Entrada Esplora sem campo 'address'.")
    chain = item.get("chain_stats") or {}
    mempool = item.get("mempool_stats") or {}
    funded_sum = int(chain.get("funded_txo_sum", 0)) + int(mempool.get("funded_txo_sum", 0))
    spent_sum = int(chain.get("spent_txo_sum", 0)) + int(mempool.get("spent_txo_sum", 0))
    funded_cnt = int(chain.get("funded_txo_count", 0)) + int(mempool.get("funded_txo_count", 0))
    spent_cnt = int(chain.get("spent_txo_count", 0)) + int(mempool.get("spent_txo_count", 0))
    tx_cnt = int(chain.get("tx_count", 0)) + int(mempool.get("tx_count", 0))
    path = str(item.get("path", ""))
    branch, idx = _parse_path_branch_index(
        path,
        int(item.get("branch", 0)),
        int(item.get("index", idx_hint)),
    )
    return AddressSnapshot(
        address=addr,
        path=path,
        branch=branch,
        index=idx,
        balance_sats=max(0, funded_sum - spent_sum),
        funded_txo_count=max(0, funded_cnt),
        spent_txo_count=max(0, spent_cnt),
        tx_count=max(0, tx_cnt),
        utxo_count=max(0, funded_cnt - spent_cnt),
    )


def _parse_generic_entry(item: dict[str, Any], idx_hint: int) -> AddressSnapshot:
    addr = str(item.get("address", "")).strip()
    if not addr:
        raise ValueError("Entrada de snapshot sem campo 'address'.")
    path = str(item.get("path", item.get("derivation", "")))
    branch, idx = _parse_path_branch_index(
        path,
        int(item.get("branch", 0)),
        int(item.get("index", idx_hint)),
    )
    if "balance_sats" in item:
        bal_sats = int(item["balance_sats"])
    elif "balance" in item:
        raw_bal = item["balance"]
        bal_sats = (
            int(round(float(raw_bal) * 100_000_000)) if isinstance(raw_bal, float) else int(raw_bal)
        )
    else:
        bal_sats = 0

    spent_cnt = int(item.get("spent_txo_count", item.get("spent_count", 0)))
    if spent_cnt == 0 and item.get("pubkey_exposed") is True:
        spent_cnt = 1
    funded_cnt = int(
        item.get(
            "funded_txo_count",
            item.get("received_count", 1 if bal_sats > 0 or spent_cnt > 0 else 0),
        )
    )
    tx_cnt = int(item.get("tx_count", item.get("txs", max(funded_cnt, spent_cnt))))
    return AddressSnapshot(
        address=addr,
        path=path,
        branch=branch,
        index=idx,
        balance_sats=max(0, bal_sats),
        funded_txo_count=max(0, funded_cnt),
        spent_txo_count=max(0, spent_cnt),
        tx_count=max(0, tx_cnt),
        utxo_count=int(item["utxo_count"])
        if "utxo_count" in item
        else max(0, funded_cnt - spent_cnt),
    )


def parse_snapshot_payload(raw_data: Any) -> tuple[str, str, str, str, list[AddressSnapshot]]:
    """Extrai ``(zpub, master_fingerprint, source_format, scanned_at, snapshots)`` de JSON."""
    _assert_no_secret_keys(raw_data)

    zpub = ""
    master_fp = ""
    source_format = "generic"
    scanned_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    entries_raw: list[Any]

    if isinstance(raw_data, dict):
        zpub = str(raw_data.get("zpub", "")).strip()
        master_fp = str(raw_data.get("master_fingerprint", "")).strip()
        scanned_at = str(raw_data.get("scanned_at", scanned_at)).strip()
        if raw_data.get("schema") == SNAPSHOT_SCHEMA:
            source_format = str(raw_data.get("source", SNAPSHOT_SCHEMA))
        elif "chain_stats" in raw_data:
            source_format = "esplora"
            return zpub, master_fp, source_format, scanned_at, [_parse_esplora_entry(raw_data, 0)]
        elif "addresses" in raw_data:
            source_format = str(raw_data.get("source", "watch_only"))
        entries_raw = raw_data.get("addresses", [])
        if not isinstance(entries_raw, list):
            raise ValueError("Campo 'addresses' deve ser uma lista.")
    elif isinstance(raw_data, list):
        entries_raw = raw_data
        source_format = (
            "esplora"
            if (
                entries_raw and isinstance(entries_raw[0], dict) and "chain_stats" in entries_raw[0]
            )
            else "sparrow"
        )
    else:
        raise ValueError("Formato de snapshot JSON inválido (esperado objeto ou lista).")

    snapshots: list[AddressSnapshot] = []
    for idx, item in enumerate(entries_raw):
        if not isinstance(item, dict):
            raise ValueError(f"Entrada #{idx} inválida no snapshot.")
        if "chain_stats" in item:
            snapshots.append(_parse_esplora_entry(item, idx))
        else:
            snapshots.append(_parse_generic_entry(item, idx))

    if zpub:
        info = crypto_engine.parse_zpub(zpub)
        if not master_fp:
            master_fp = info.zpub_fingerprint

    return zpub, master_fp, source_format, scanned_at, snapshots


def load_snapshot_file(
    path: Path, gpg_passphrase: str | None = None
) -> tuple[str, str, str, str, list[AddressSnapshot]]:
    """Carrega snapshot JSON (plain ou ``.gpg`` AES-256) e retorna dados normalizados."""
    if is_gpg_file(path):
        raw_bytes = decrypt_file_gpg(path, gpg_passphrase or "")
        text = raw_bytes.decode("utf-8")
    else:
        text = path.read_text(encoding="utf-8")
    data = json.loads(text)
    return parse_snapshot_payload(data)


# ---------------------------------------------------------------------------
# Classificação de Risco Quântico & Plano de Migração
# ---------------------------------------------------------------------------


def classify_address(snap: AddressSnapshot) -> QuantumRiskState:
    """Classifica um endereço nos 4 estados de exposição quântica (BL-1902)."""
    if snap.spent_txo_count > 0:
        if snap.balance_sats > 0:
            return QuantumRiskState.CRITICAL
        return QuantumRiskState.EXPOSED_EMPTY
    if snap.balance_sats > 0:
        return QuantumRiskState.PROTECTED
    return QuantumRiskState.VIRGIN


def audit_snapshots(
    snapshots: list[AddressSnapshot],
    *,
    zpub: str = "",
    master_fingerprint: str = "",
    source_format: str = SNAPSHOT_SCHEMA,
    scanned_at: str = "",
) -> QuantumAuditResult:
    """Executa a auditoria quântica completa e gera plano de migração Watch-Only."""
    if zpub:
        zinfo = crypto_engine.parse_zpub(zpub)
        if not master_fingerprint:
            master_fingerprint = zinfo.zpub_fingerprint

    # Mapeia snapshots por endereço e, se houver zpub, preenche/ordena endereços derivados
    by_addr: dict[str, AddressSnapshot] = {s.address: s for s in snapshots}
    ordered_snaps: list[AddressSnapshot] = []

    if zpub:
        max_recv = max([s.index for s in snapshots if s.branch == 0] + [19])
        max_chg = max([s.index for s in snapshots if s.branch == 1] + [9])
        recv_addrs = crypto_engine.derive_addresses_from_zpub(zpub, branch=0, count=max_recv + 1)
        chg_addrs = crypto_engine.derive_addresses_from_zpub(zpub, branch=1, count=max_chg + 1)
        seen: set[str] = set()
        for branch, derived_list in ((0, recv_addrs), (1, chg_addrs)):
            for d in derived_list:
                seen.add(d.address)
                existing = by_addr.get(d.address)
                if existing is not None:
                    ordered_snaps.append(
                        AddressSnapshot(
                            address=d.address,
                            path=d.path,
                            branch=branch,
                            index=d.index,
                            balance_sats=existing.balance_sats,
                            funded_txo_count=existing.funded_txo_count,
                            spent_txo_count=existing.spent_txo_count,
                            tx_count=existing.tx_count,
                            utxo_count=existing.active_utxos,
                        )
                    )
                else:
                    ordered_snaps.append(
                        AddressSnapshot(
                            address=d.address,
                            path=d.path,
                            branch=branch,
                            index=d.index,
                        )
                    )
        for s in snapshots:
            if s.address not in seen:
                ordered_snaps.append(s)
    else:
        ordered_snaps = list(snapshots)

    counts: dict[QuantumRiskState, int] = {st: 0 for st in QuantumRiskState}
    items: list[AddressAuditItem] = []
    total_sats = 0
    exposed_sats = 0
    protected_sats = 0
    reused_count = 0

    for snap in ordered_snaps:
        state = classify_address(snap)
        counts[state] += 1
        reused = snap.funded_txo_count > 1 or (snap.spent_txo_count > 0 and snap.balance_sats > 0)
        if reused:
            reused_count += 1
        total_sats += snap.balance_sats
        if state == QuantumRiskState.CRITICAL:
            exposed_sats += snap.balance_sats
        elif state == QuantumRiskState.PROTECTED:
            protected_sats += snap.balance_sats

        items.append(
            AddressAuditItem(
                address=snap.address,
                path=snap.path,
                branch=snap.branch,
                index=snap.index,
                balance_sats=snap.balance_sats,
                funded_txo_count=snap.funded_txo_count,
                spent_txo_count=snap.spent_txo_count,
                tx_count=snap.tx_count,
                state=state,
                reused=reused,
                utxo_count=snap.active_utxos,
            )
        )

    exposed_pct = (exposed_sats / total_sats * 100.0) if total_sats > 0 else 0.0

    if total_sats == 0:
        hygiene_score = max(60, 100 - 5 * counts[QuantumRiskState.EXPOSED_EMPTY])
    else:
        base_score = round(100.0 * (protected_sats / total_sats))
        penalty = min(25, 5 * counts[QuantumRiskState.CRITICAL]) + min(
            15, 2 * counts[QuantumRiskState.EXPOSED_EMPTY]
        )
        hygiene_score = max(0, min(100, base_score - penalty))

    # Destinos virgens (priorizando branch 0 em ordem crescente)
    virgin_destinations = sorted(
        [it for it in items if it.state == QuantumRiskState.VIRGIN],
        key=lambda it: (it.branch, it.index),
    )

    critical_items = sorted(
        [it for it in items if it.state == QuantumRiskState.CRITICAL],
        key=lambda it: -it.balance_sats,
    )

    # Se faltarem destinos virgens para todos os críticos e tivermos zpub, deriva extras
    extra_virgins: list[AddressAuditItem] = []
    if len(critical_items) > len(virgin_destinations) and zpub:
        needed = len(critical_items) - len(virgin_destinations)
        max_recv_idx = max([it.index for it in items if it.branch == 0] + [-1])
        derived_extra = crypto_engine.derive_addresses_from_zpub(
            zpub, branch=0, count=needed, start_index=max_recv_idx + 1
        )
        for d in derived_extra:
            extra_virgins.append(
                AddressAuditItem(
                    address=d.address,
                    path=d.path,
                    branch=0,
                    index=d.index,
                    balance_sats=0,
                    funded_txo_count=0,
                    spent_txo_count=0,
                    tx_count=0,
                    state=QuantumRiskState.VIRGIN,
                    reused=False,
                )
            )
    all_virgins = virgin_destinations + extra_virgins

    migration_plan: list[MigrationStep] = []
    for pos, crit in enumerate(critical_items):
        if pos < len(all_virgins):
            dest = all_virgins[pos]
            dest_addr = dest.address
            dest_path = dest.path
        else:
            dest_addr = "(derive next unused bc1q... address in your wallet)"
            dest_path = "m/84'/0'/0'/0/*"
        migration_plan.append(
            MigrationStep(
                source_address=crit.address,
                source_path=crit.path or "m/84'/0'/0'/?/?",
                source_balance_sats=crit.balance_sats,
                destination_address=dest_addr,
                destination_path=dest_path,
                reason="pubkey_exposed_with_balance",
            )
        )

    return QuantumAuditResult(
        zpub=zpub,
        master_fingerprint=master_fingerprint or "unknown",
        source_format=source_format,
        scanned_at=scanned_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        total_addresses=len(items),
        total_balance_sats=total_sats,
        exposed_balance_sats=exposed_sats,
        protected_balance_sats=protected_sats,
        exposed_pct=round(exposed_pct, 2),
        hygiene_score=hygiene_score,
        counts=counts,
        items=items,
        virgin_destinations=all_virgins[: max(10, len(critical_items))],
        migration_plan=migration_plan,
        reused_addresses_count=reused_count,
    )


def build_watch_query_payload(
    zpub: str,
    *,
    master_fingerprint: str = "",
    recv_count: int = 20,
    change_count: int = 10,
) -> dict[str, Any]:
    """Gera payload Watch-Only público (zpub + endereços derivados) para uso na máquina online."""
    info = crypto_engine.parse_zpub(zpub)
    fp = master_fingerprint.strip() or info.zpub_fingerprint
    recv = crypto_engine.derive_addresses_from_zpub(zpub, branch=0, count=recv_count)
    chg = crypto_engine.derive_addresses_from_zpub(zpub, branch=1, count=change_count)
    return {
        "schema": "seedaegis-watch-query-v1",
        "master_fingerprint": fp,
        "derivation_path": "m/84'/0'/0'",
        "zpub": zpub.strip(),
        "addresses": [
            {"branch": 0, "index": a.index, "path": a.path, "address": a.address} for a in recv
        ]
        + [{"branch": 1, "index": a.index, "path": a.path, "address": a.address} for a in chg],
    }


def export_watch_query_file(
    zpub: str,
    out_path: Path,
    *,
    master_fingerprint: str = "",
    gpg_passphrase: str | None = None,
) -> Path:
    """Salva payload Watch-Only em JSON (plain ou ``.gpg`` AES-256) para consulta online."""
    payload = build_watch_query_payload(zpub, master_fingerprint=master_fingerprint)
    raw = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if gpg_passphrase:
        return encrypt_bytes_gpg(raw, out_path, gpg_passphrase)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(raw)
    return out_path
