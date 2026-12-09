#!/usr/bin/env python3
"""SeedAegis Watch-Fetch — Utilitário CLI companion (ambiente ONLINE).

Este script vive FORA de ``src/bip84_vault/`` para preservar o invariante
Zero Rede do aplicativo principal. Ele consulta apenas endereços públicos
(derivados de ``zpub`` ou lidos de ``watch_only_*.json[.gpg]``) em uma API
Esplora (Mempool.space, Blockstream ou nó próprio local) e gera um snapshot
JSON (opcionalmente criptografado com GPG AES-256) para importação no
SeedAegis offline.

NUNCA informe mnemônicos, passphrases ou chaves privadas (zprv/xprv) aqui.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import getpass
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_REPO_SRC = Path(__file__).resolve().parent.parent / "src"
if _REPO_SRC.is_dir() and str(_REPO_SRC) not in sys.path:
    sys.path.insert(0, str(_REPO_SRC))

try:
    from bip84_vault import crypto_engine  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover
    crypto_engine = None  # type: ignore[assignment]


SNAPSHOT_SCHEMA = "seedaegis-quantum-snapshot-v1"
DEFAULT_API_URL = "https://mempool.space/api"


def _run_gpg(args: list[str], passphrase: str) -> bytes:
    gpg_bin = shutil.which("gpg")
    if not gpg_bin:
        raise RuntimeError("Binário 'gpg' não encontrado no sistema.")
    with tempfile.TemporaryDirectory() as gnupg_home:
        Path(gnupg_home).chmod(0o700)
        proc = subprocess.run(
            [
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
            ],
            input=passphrase.encode("utf-8") + b"\n",
            capture_output=True,
            check=False,
        )
        if proc.returncode != 0:
            err = proc.stderr.decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"Erro GPG: {err or f'exit {proc.returncode}'}")
        return proc.stdout


def _enable_tor_socks5(proxy_host: str, proxy_port: int) -> None:
    try:
        import socks  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "Modo --tor requer PySocks (python3-pysocks / pip install PySocks) "
            "ou execute o script via 'torsocks python3 tools/seedaegis-watch-fetch.py ...'."
        ) from exc
    socks.set_default_proxy(socks.SOCKS5, proxy_host, proxy_port, rdns=True)
    socket.socket = socks.socksocket  # type: ignore[misc]


def _fetch_address_esplora(api_url: str, address: str, timeout: int = 20) -> dict[str, Any]:
    endpoints = [api_url.rstrip("/")]
    if api_url.rstrip("/") == DEFAULT_API_URL:
        endpoints.append("https://blockstream.info/api")
    last_exc: Exception | None = None
    for base in endpoints:
        url = f"{base}/address/{address}"
        req = urllib.request.Request(url, headers={"User-Agent": "SeedAegis-WatchFetch/1.0"})
        for attempt in range(2):
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                last_exc = exc
                if exc.code == 429 and attempt == 0:
                    time.sleep(1.0)
                    continue
                break
            except urllib.error.URLError as exc:
                last_exc = exc
                break
    assert last_exc is not None
    raise last_exc


def _load_watch_input(path: Path, gpg_passphrase: str | None) -> dict[str, Any]:
    is_gpg = path.suffix.lower() == ".gpg"
    if not is_gpg:
        head = path.read_bytes()[:64].lstrip()
        is_gpg = bool(head) and not head.startswith((b"{", b"["))
    if is_gpg:
        pw = gpg_passphrase or getpass.getpass("Senha GPG para descriptografar entrada: ")
        raw = _run_gpg(["--decrypt", str(path)], pw).decode("utf-8")
    else:
        raw = path.read_text(encoding="utf-8")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Arquivo de entrada deve ser um objeto JSON Watch-Only.")
    for forbidden in ("mnemonic", "seed", "zprv", "xprv", "wif"):
        if forbidden in data:
            raise ValueError(f"Arquivo contém campo privado proibido ({forbidden!r}). Abortado.")
    return data


def _emit_stream(event: dict[str, Any]) -> None:
    print(json.dumps(event, ensure_ascii=False), flush=True)


def _scan_branch_sequential(
    zpub: str,
    branch: int,
    max_count: int,
    empty_stop: int,
    api_url: str,
    delay_s: float,
    *,
    stream: bool = False,
) -> list[dict[str, Any]]:
    """Varre um ramo 1 a 1 até ``max_count`` ou ``empty_stop`` endereços vazios consecutivos."""
    if crypto_engine is None:
        raise RuntimeError(
            "Módulo bip84_vault.crypto_engine não encontrado; execute a partir do repositório "
            "ou passe --input com os endereços já derivados."
        )
    addrs = crypto_engine.derive_addresses_from_zpub(zpub, branch=branch, count=max_count, start_index=0)
    results: list[dict[str, Any]] = []
    consecutive_unused = 0

    for item in addrs:
        if stream:
            _emit_stream(
                {
                    "event": "checking",
                    "branch": branch,
                    "index": item.index,
                    "address": item.address,
                    "path": item.path,
                }
            )
        info = _fetch_address_esplora(api_url, item.address)
        chain = info.get("chain_stats") or {}
        mempool = info.get("mempool_stats") or {}
        funded_sum = int(chain.get("funded_txo_sum", 0)) + int(mempool.get("funded_txo_sum", 0))
        spent_sum = int(chain.get("spent_txo_sum", 0)) + int(mempool.get("spent_txo_sum", 0))
        funded_cnt = int(chain.get("funded_txo_count", 0)) + int(mempool.get("funded_txo_count", 0))
        spent_cnt = int(chain.get("spent_txo_count", 0)) + int(mempool.get("spent_txo_count", 0))
        tx_cnt = int(chain.get("tx_count", 0)) + int(mempool.get("tx_count", 0))

        entry = {
            "address": item.address,
            "path": item.path,
            "branch": branch,
            "index": item.index,
            "balance_sats": max(0, funded_sum - spent_sum),
            "funded_txo_count": funded_cnt,
            "spent_txo_count": spent_cnt,
            "utxo_count": max(0, funded_cnt - spent_cnt),
            "tx_count": tx_cnt,
        }
        results.append(entry)
        if tx_cnt == 0:
            consecutive_unused += 1
        else:
            consecutive_unused = 0

        if stream:
            _emit_stream(
                {
                    "event": "result",
                    "entry": entry,
                    "consecutive_empty": consecutive_unused,
                }
            )
        if consecutive_unused >= empty_stop:
            break
        if delay_s > 0:
            time.sleep(delay_s)

    return results


def _scan_branch_with_gap_limit(
    zpub: str,
    branch: int,
    gap_limit: int,
    api_url: str,
    delay_s: float,
) -> list[dict[str, Any]]:
    if crypto_engine is None:
        raise RuntimeError(
            "Módulo bip84_vault.crypto_engine não encontrado; execute a partir do repositório "
            "ou passe --input com os endereços já derivados."
        )
    results: list[dict[str, Any]] = []
    idx = 0
    consecutive_unused = 0
    while consecutive_unused < gap_limit:
        batch = crypto_engine.derive_addresses_from_zpub(
            zpub, branch=branch, count=gap_limit, start_index=idx
        )
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            infos = list(pool.map(lambda it: _fetch_address_esplora(api_url, it.address), batch))
        for item, info in zip(batch, infos, strict=True):
            chain = info.get("chain_stats") or {}
            mempool = info.get("mempool_stats") or {}
            funded_sum = int(chain.get("funded_txo_sum", 0)) + int(mempool.get("funded_txo_sum", 0))
            spent_sum = int(chain.get("spent_txo_sum", 0)) + int(mempool.get("spent_txo_sum", 0))
            funded_cnt = int(chain.get("funded_txo_count", 0)) + int(mempool.get("funded_txo_count", 0))
            spent_cnt = int(chain.get("spent_txo_count", 0)) + int(mempool.get("spent_txo_count", 0))
            tx_cnt = int(chain.get("tx_count", 0)) + int(mempool.get("tx_count", 0))
            results.append(
                {
                    "address": item.address,
                    "path": item.path,
                    "branch": branch,
                    "index": item.index,
                    "balance_sats": max(0, funded_sum - spent_sum),
                    "funded_txo_count": funded_cnt,
                    "spent_txo_count": spent_cnt,
                    "utxo_count": max(0, funded_cnt - spent_cnt),
                    "tx_count": tx_cnt,
                }
            )
            if tx_cnt == 0:
                consecutive_unused += 1
            else:
                consecutive_unused = 0
        if delay_s > 0:
            time.sleep(delay_s)
        idx += gap_limit
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="SeedAegis Watch-Fetch: consulta pública Esplora/Mempool para Auditoria Quântica.",
    )
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--zpub", help="Chave pública estendida zpub (SLIP-132).")
    src.add_argument("--input", type=Path, help="Arquivo watch_only*.json ou .json.gpg.")
    parser.add_argument(
        "--api-url",
        default=DEFAULT_API_URL,
        help=f"Endpoint Esplora REST (padrão: {DEFAULT_API_URL}; ex.: http://127.0.0.1:3002/api).",
    )
    parser.add_argument("--gap-limit", type=int, default=20, help="Gap limit BIP44/84 (padrão: 20).")
    parser.add_argument(
        "--max-per-branch",
        type=int,
        default=0,
        help="Se > 0, usa varredura sequencial 1-a-1 limitada a N endereços por ramo (ex.: 50).",
    )
    parser.add_argument(
        "--empty-stop",
        type=int,
        default=3,
        help="No modo sequencial (--max-per-branch), para após K vazios consecutivos (padrão: 3).",
    )
    parser.add_argument(
        "--stream",
        action="store_true",
        help="Emite eventos JSONL em stdout durante a consulta 1-a-1 (usado pela UI).",
    )
    parser.add_argument("--tor", action="store_true", help="Roteia consultas via Tor SOCKS5 (127.0.0.1:9050).")
    parser.add_argument("--tor-port", type=int, default=9050, help="Porta SOCKS5 do Tor (padrão: 9050).")
    parser.add_argument("--delay", type=float, default=0.15, help="Atraso entre requisições (s).")
    parser.add_argument("--encrypt-gpg", action="store_true", help="Criptografa snapshot com GPG AES-256.")
    parser.add_argument("--gpg-passphrase", default=None, help="Senha GPG (se omitida, solicita no terminal).")
    parser.add_argument("--output", type=Path, default=None, help="Arquivo de saída (.json ou .json.gpg).")
    args = parser.parse_args(argv)

    print(
        "[!] AMBIENTE QUENTE (ONLINE): consulte apenas zpub/endereços públicos.\n"
        "    Privacidade: para evitar correlacionar seus endereços a terceiros, prefira --tor ou seu próprio nó Esplora.\n",
        file=sys.stderr,
    )

    if args.tor:
        _enable_tor_socks5("127.0.0.1", args.tor_port)

    zpub = (args.zpub or "").strip()
    master_fp = ""
    preloaded_addrs: list[dict[str, Any]] = []

    if args.input:
        payload = _load_watch_input(args.input, args.gpg_passphrase)
        zpub = str(payload.get("zpub", "")).strip()
        master_fp = str(payload.get("master_fingerprint", "")).strip()
        raw_addrs = payload.get("addresses", [])
        if isinstance(raw_addrs, list):
            preloaded_addrs = [a for a in raw_addrs if isinstance(a, dict) and "address" in a]

    if zpub and crypto_engine is not None:
        info = crypto_engine.parse_zpub(zpub)
        if not master_fp:
            master_fp = info.zpub_fingerprint

    scanned: list[dict[str, Any]] = []
    try:
        if zpub and crypto_engine is not None and (args.max_per_branch > 0 or args.stream):
            max_n = args.max_per_branch if args.max_per_branch > 0 else 50
            print(
                f"[*] Varrendo recebimento (0/*) 1-a-1 (máx {max_n}, parada={args.empty_stop} vazios)...",
                file=sys.stderr,
            )
            scanned.extend(
                _scan_branch_sequential(
                    zpub,
                    0,
                    max_n,
                    args.empty_stop,
                    args.api_url,
                    args.delay,
                    stream=args.stream,
                )
            )
            if args.stream:
                _emit_stream(
                    {"event": "branch_switch", "from": 0, "to": 1, "reason": "consecutive_empty"}
                )
            print(
                f"[*] Varrendo troco (1/*) 1-a-1 (máx {max_n}, parada={args.empty_stop} vazios)...",
                file=sys.stderr,
            )
            scanned.extend(
                _scan_branch_sequential(
                    zpub,
                    1,
                    max_n,
                    args.empty_stop,
                    args.api_url,
                    args.delay,
                    stream=args.stream,
                )
            )
        elif zpub and crypto_engine is not None:
            print(f"[*] Varrendo recebimento (0/*) com gap limit {args.gap_limit}...", file=sys.stderr)
            scanned.extend(_scan_branch_with_gap_limit(zpub, 0, args.gap_limit, args.api_url, args.delay))
            print(f"[*] Varrendo troco (1/*) com gap limit {args.gap_limit}...", file=sys.stderr)
            scanned.extend(_scan_branch_with_gap_limit(zpub, 1, args.gap_limit, args.api_url, args.delay))
        elif preloaded_addrs:
            print(f"[*] Consultando {len(preloaded_addrs)} endereços do arquivo...", file=sys.stderr)
            for idx, entry in enumerate(preloaded_addrs):
                addr = str(entry["address"])
                info_api = _fetch_address_esplora(args.api_url, addr)
                chain = info_api.get("chain_stats") or {}
                mempool = info_api.get("mempool_stats") or {}
                funded_sum = int(chain.get("funded_txo_sum", 0)) + int(mempool.get("funded_txo_sum", 0))
                spent_sum = int(chain.get("spent_txo_sum", 0)) + int(mempool.get("spent_txo_sum", 0))
                scanned.append(
                    {
                        "address": addr,
                        "path": str(entry.get("path", "")),
                        "branch": int(entry.get("branch", 0)),
                        "index": int(entry.get("index", idx)),
                        "balance_sats": max(0, funded_sum - spent_sum),
                        "funded_txo_count": int(chain.get("funded_txo_count", 0)) + int(mempool.get("funded_txo_count", 0)),
                        "spent_txo_count": int(chain.get("spent_txo_count", 0)) + int(mempool.get("spent_txo_count", 0)),
                        "tx_count": int(chain.get("tx_count", 0)) + int(mempool.get("tx_count", 0)),
                    }
                )
                if args.delay > 0:
                    time.sleep(args.delay)
        else:
            raise ValueError("Forneça --zpub ou um arquivo --input válido.")
    except urllib.error.URLError as exc:
        print(f"[ERRO] Falha de conexão ao consultar {args.api_url}: {exc}", file=sys.stderr)
        return 2

    fp_tag = master_fp or "wallet"
    out_path = args.output
    if out_path is None:
        ext = ".json.gpg" if args.encrypt_gpg else ".json"
        out_path = Path(f"blockchain_snapshot_{fp_tag}{ext}")

    snapshot = {
        "schema": SNAPSHOT_SCHEMA,
        "master_fingerprint": fp_tag,
        "zpub": zpub,
        "source": args.api_url,
        "scanned_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "addresses": scanned,
    }
    raw_json = (json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n").encode("utf-8")

    if args.encrypt_gpg:
        pw = args.gpg_passphrase or getpass.getpass("Nova senha GPG AES-256 para o snapshot: ")
        if not pw:
            print("[ERRO] Senha GPG vazia.", file=sys.stderr)
            return 1
        with tempfile.TemporaryDirectory() as tmp:
            tmp_json = Path(tmp) / "snapshot.json"
            tmp_json.write_bytes(raw_json)
            _run_gpg(["--symmetric", "--cipher-algo", "AES256", "--output", str(out_path), str(tmp_json)], pw)
    else:
        out_path.write_bytes(raw_json)

    if args.stream:
        _emit_stream({"event": "done", "snapshot": snapshot})

    print(f"[OK] Snapshot salvo em: {out_path} ({len(scanned)} endereços)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
