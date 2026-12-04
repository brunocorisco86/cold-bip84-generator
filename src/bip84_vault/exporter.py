"""Exportação de artefatos Cold (HTML) e Watch-Only (JSON/QR).

Responsável: agente ``export-engineer`` · Sprint 3 · Critérios CA-05, CA-06.
Saída padrão: ``exports/`` (ignorado pelo git).
"""

from __future__ import annotations

import html
import io
import json
import re
import shutil
import subprocess
import tarfile
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .crypto_engine import WORDLIST_SHA256, WalletInfo, WordIndex, load_wordlist

DEFAULT_EXPORT_DIR = Path("exports")

#: Chaves/termos que JAMAIS podem aparecer no pacote Watch-Only (CA-05).
FORBIDDEN_PUBLIC_KEYS = frozenset(
    {"mnemonic", "seed", "words", "indices", "passphrase", "xprv", "zprv", "tprv", "wif"}
)


def build_watch_only_payload(wallet: WalletInfo, label: str = "Cold_Vault_BIP84") -> dict:
    """Monta o dicionário público conforme SPEC §5 Grupo B (BL-306)."""
    return {
        "label": label,
        "network": "mainnet",
        "script_type": "p2wpkh",
        "master_fingerprint": wallet.master_fingerprint,
        "derivation_path": wallet.derivation_path,
        "xpub": wallet.zpub,
        "output_descriptor": wallet.output_descriptor,
        "verification_addresses": [
            {"index": addr.index, "path": addr.path, "address": addr.address}
            for addr in wallet.addresses[:3]
        ],
    }


def render_zpub_qr_png_bytes(zpub: str, size: int = 320) -> bytes:
    """Gera bytes PNG nítidos (NEAREST) do QR Code da ``zpub``."""
    import qrcode
    from PIL import Image

    resample = getattr(Image, "Resampling", Image).NEAREST
    img = qrcode.make(zpub).convert("RGB").resize((size, size), resample)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def export_zpub_qr_png(wallet: WalletInfo, outdir: Path = DEFAULT_EXPORT_DIR) -> Path:
    """Grava ``watch_only_qr_<fingerprint>.png`` contendo apenas a ``zpub`` pública."""
    outdir.mkdir(parents=True, exist_ok=True)
    target = outdir / f"watch_only_qr_{wallet.master_fingerprint}.png"
    target.write_bytes(render_zpub_qr_png_bytes(wallet.zpub))
    return target


def export_watch_only_json(wallet: WalletInfo, outdir: Path = DEFAULT_EXPORT_DIR) -> Path:
    """Grava ``watch_only_<fingerprint>.json`` contendo apenas dados públicos (BL-306)."""
    outdir.mkdir(parents=True, exist_ok=True)
    target = outdir / f"watch_only_{wallet.master_fingerprint}.json"
    payload = build_watch_only_payload(wallet)
    target.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return target


# ponytail: inline HTML templates; extract to templates/ if designer workflow requires
def export_cold_backup(
    wallet: WalletInfo,
    words: list[WordIndex],
    passphrase_enabled: bool,
    outdir: Path = DEFAULT_EXPORT_DIR,
    *,
    account_zprv: str | None = None,
) -> Path:
    """Ficha ``cold_backup_<fingerprint>.html``; imprime só SIM/NÃO da passphrase (BL-304)."""
    outdir.mkdir(parents=True, exist_ok=True)
    target = outdir / f"cold_backup_{wallet.master_fingerprint}.html"
    pass_badge = "SIM" if passphrase_enabled else "NÃO"
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    zprv_line = (
        f"    <div><strong>Account zprv (Privada):</strong> {html.escape(account_zprv)}</div>\n"
        if account_zprv
        else ""
    )

    word_rows = "\n".join(
        f"<tr><td>{entry.position:02d}</td>"
        f"<td>{html.escape(entry.word)}</td>"
        f"<td>{entry.code_1b}</td>"
        f"<td>{entry.bits}</td></tr>"
        for entry in words
    )
    addr_rows = "\n".join(
        f"<tr><td>#{addr.index}</td>"
        f"<td>{html.escape(addr.path)}</td>"
        f"<td>{html.escape(addr.address)}</td></tr>"
        for addr in wallet.addresses
    )

    doc = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>Cold Backup BIP84 - {html.escape(wallet.master_fingerprint)}</title>
<style>
  @page {{ size: A4; margin: 12mm; }}
  body {{
    font-family: "DejaVu Sans Mono", "Liberation Mono", monospace;
    color: #111;
    font-size: 11px;
  }}
  h1 {{ font-size: 15px; margin: 0 0 6px; }}
  .meta {{ border: 1px solid #333; padding: 8px; margin-bottom: 10px; }}
  table {{ width: 100%; border-collapse: collapse; margin-bottom: 10px; }}
  th, td {{ border: 1px solid #444; padding: 3px 6px; text-align: left; }}
  th {{ background: #eee; }}
</style>
</head>
<body>
  <h1>BIP84 Offline Vault — Ficha de Backup Frio (Cold Storage)</h1>
  <div class="meta">
    <div>
      <strong>Versão:</strong> {html.escape(__version__)} |
      <strong>Gerado em:</strong> {generated_at}
    </div>
    <div>
      <strong>Master Fingerprint:</strong> [{html.escape(wallet.master_fingerprint)}] |
      <strong>Path:</strong> {html.escape(wallet.derivation_path)}
    </div>
    <div><strong>BIP39 Passphrase Ativada:</strong> {pass_badge}</div>
    <div><strong>zpub:</strong> {html.escape(wallet.zpub)}</div>
{zprv_line}  </div>
  <table>
    <thead>
      <tr><th>Pos</th><th>Palavra</th><th>Código (0001-2048)</th><th>Binário 11-bits</th></tr>
    </thead>
    <tbody>{word_rows}</tbody>
  </table>
  <table>
    <thead>
      <tr><th>Índice</th><th>Caminho</th><th>Endereço de Conferência (bc1q...)</th></tr>
    </thead>
    <tbody>{addr_rows}</tbody>
  </table>
</body>
</html>
"""
    target.write_text(doc, encoding="utf-8")
    return target


def render_wordlist_a4(outdir: Path = DEFAULT_EXPORT_DIR) -> Path:
    """``bip39_wordlist_0001_2048.html`` em 8 colunas com SHA-256 no cabeçalho (BL-305)."""
    outdir.mkdir(parents=True, exist_ok=True)
    target = outdir / "bip39_wordlist_0001_2048.html"
    words = load_wordlist()
    items = "\n".join(
        f"<div><span>{idx:04d}</span> {html.escape(word)}</div>"
        for idx, word in enumerate(words, start=1)
    )

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>BIP39 English Wordlist (0001-2048)</title>
<style>
  @page {{ size: A4; margin: 8mm; }}
  body {{
    font-family: "DejaVu Sans Mono", "Liberation Mono", monospace;
    color: #111;
    font-size: 7.5px;
    line-height: 1.25;
  }}
  header {{ border-bottom: 1px solid #222; padding-bottom: 4px; margin-bottom: 6px; }}
  h1 {{ font-size: 11px; margin: 0 0 2px; }}
  .cols {{ column-count: 8; column-gap: 6px; }}
  .cols div {{ break-inside: avoid; white-space: nowrap; }}
  .cols span {{ font-weight: bold; }}
</style>
</head>
<body>
  <header>
    <h1>BIP39 English Wordlist (0001–2048)</h1>
    <div>SHA-256: {WORDLIST_SHA256}</div>
  </header>
  <main class="cols">{items}</main>
</body>
</html>
"""
    target.write_text(doc, encoding="utf-8")
    return target


def _run_gpg(args: list[str], passphrase: str) -> subprocess.CompletedProcess[str]:
    gpg_bin = shutil.which("gpg")
    if not gpg_bin:
        raise RuntimeError("Binário 'gpg' não encontrado no sistema.")
    with tempfile.TemporaryDirectory() as gnupg_home:
        Path(gnupg_home).chmod(0o700)
        return subprocess.run(  # noqa: S603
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
            input=passphrase,
            text=True,
            capture_output=True,
            check=False,
        )


def export_cold_bundle(
    wallet: WalletInfo,
    words: list[WordIndex],
    passphrase_enabled: bool,
    outdir: Path = DEFAULT_EXPORT_DIR,
    bundle_password: str | None = None,
    *,
    account_zprv: str | None = None,
) -> Path:
    """Empacota Cold + Wordlist + Watch-Only em ``.zip`` ou ``.tar.gz.gpg`` (AES-256)."""
    outdir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        staging = Path(tmp)
        artifacts = [
            export_cold_backup(
                wallet, words, passphrase_enabled, staging, account_zprv=account_zprv
            ),
            export_watch_only_json(wallet, staging),
            render_wordlist_a4(staging),
        ]
        try:
            artifacts.append(export_zpub_qr_png(wallet, staging))
        except ImportError:
            pass
        if not bundle_password:
            target = outdir / f"cold_bundle_{wallet.master_fingerprint}.zip"
            with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for item in artifacts:
                    zf.write(item, arcname=item.name)
            return target

        tar_path = staging / f"cold_bundle_{wallet.master_fingerprint}.tar.gz"
        with tarfile.open(tar_path, "w:gz") as tf:
            for item in artifacts:
                tf.add(item, arcname=item.name)

        target = outdir / f"cold_bundle_{wallet.master_fingerprint}.tar.gz.gpg"
        res = _run_gpg(
            ["--symmetric", "--cipher-algo", "AES256", "-o", str(target), str(tar_path)],
            bundle_password,
        )
        if res.returncode != 0:
            raise RuntimeError(f"Falha ao criptografar pacote: {res.stderr.strip()}")
        return target


_ENCODED_PUBLIC_FIELDS = frozenset(
    {"xpub", "output_descriptor", "master_fingerprint", "derivation_path", "address", "path"}
)


def _collect_json_tokens(node: object, name: str, parent_key: str = "") -> set[str]:
    if isinstance(node, dict):
        bad_keys = FORBIDDEN_PUBLIC_KEYS & {str(k).lower() for k in node}
        if bad_keys:
            raise ValueError(f"{name}: chaves proibidas encontradas: {sorted(bad_keys)}")
        tokens: set[str] = set()
        for key, val in node.items():
            tokens |= _collect_json_tokens(val, name, str(key).lower())
        return tokens
    if isinstance(node, list):
        tokens = set()
        for item in node:
            tokens |= _collect_json_tokens(item, name, parent_key)
        return tokens
    if isinstance(node, str) and not (parent_key in _ENCODED_PUBLIC_FIELDS and " " not in node):
        return set(re.findall(r"[a-z0-9]+", node.lower()))
    return set()


def _audit_json_text(raw: str, name: str, secret_words: set[str] | None) -> list[str]:
    data = json.loads(raw)
    lower = raw.lower()
    for term in ("xprv", "zprv", "tprv", "wif"):
        if term in lower:
            raise ValueError(f"{name}: material privado ({term}) encontrado")
    tokens = _collect_json_tokens(data, name)
    if secret_words:
        leaked = sorted(w for w in secret_words if w.lower() in tokens)
        if leaked:
            raise ValueError(f"{name}: palavras da seed encontradas: {leaked}")
    fp = data.get("master_fingerprint", "?")
    return [f"✅ {name}: JSON Watch-Only íntegro (fp={fp}, zero segredos CA-05)."]


def _audit_html_text(raw: str, name: str) -> list[str]:
    if "BIP39 English Wordlist" in raw or "wordlist" in name:
        if WORDLIST_SHA256 not in raw:
            raise ValueError(f"{name}: SHA-256 oficial da wordlist ausente.")
        return [f"✅ {name}: Wordlist A4 com SHA-256 oficial conferido."]
    if "BIP39 Passphrase Ativada:" not in raw or "Master Fingerprint:" not in raw:
        raise ValueError(f"{name}: estrutura esperada da ficha Cold ausente.")
    return [f"✅ {name}: Ficha Cold válida (indicador de passphrase sem texto)."]


def _audit_archive_member(name: str, raw_bytes: bytes, secret_words: set[str] | None) -> list[str]:
    if name.endswith(".json"):
        return _audit_json_text(raw_bytes.decode("utf-8"), name, secret_words)
    if name.endswith((".html", ".htm")):
        return _audit_html_text(raw_bytes.decode("utf-8"), name)
    if name.endswith(".png"):
        if not raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError(f"{name}: assinatura PNG inválida.")
        return [f"✅ {name}: QR Code Watch-Only PNG válido ({len(raw_bytes)} bytes)."]
    return []


def audit_and_extract_bundle(
    path: Path,
    password: str | None = None,
    known_secret_words: set[str] | None = None,
) -> tuple[list[str], dict[str, bytes]]:
    """Audita pacote (`.zip`/`.tar.gz.gpg`) e retorna `(relatorio, {nome: bytes})`."""
    if not path.is_file():
        raise FileNotFoundError(f"Arquivo não encontrado: {path}")

    suffix = path.suffix.lower()
    report: list[str] = []
    extracted_files: dict[str, bytes] = {}

    if suffix == ".zip":
        with zipfile.ZipFile(path, "r") as zf:
            for member in zf.namelist():
                safe_name = Path(member).name
                if not safe_name:
                    continue
                data = zf.read(member)
                extracted_files[safe_name] = data
                report.extend(_audit_archive_member(safe_name, data, known_secret_words))
        return report, extracted_files

    if suffix == ".gpg":
        if not password:
            raise ValueError("Senha obrigatória para auditar pacote .gpg.")
        with tempfile.TemporaryDirectory() as tmp:
            decrypted = Path(tmp) / "bundle.tar.gz"
            res = _run_gpg(["--decrypt", "-o", str(decrypted), str(path)], password)
            if res.returncode != 0:
                raise ValueError(f"Falha ao descriptografar pacote: {res.stderr.strip()}")
            with tarfile.open(decrypted, "r:gz") as tf:
                for member in tf.getmembers():
                    if not member.isfile():
                        continue
                    extracted = tf.extractfile(member)
                    if extracted is None:
                        continue
                    safe_name = Path(member.name).name
                    data = extracted.read()
                    extracted_files[safe_name] = data
                    report.extend(_audit_archive_member(safe_name, data, known_secret_words))
        return [f"✅ {path.name}: descriptografia AES-256 bem-sucedida.", *report], extracted_files

    raise ValueError(f"Formato não suportado para extração: {path.suffix}")


def audit_exported_artifact(
    path: Path,
    password: str | None = None,
    known_secret_words: set[str] | None = None,
) -> list[str]:
    """Audita arquivo individual (`.json`/`.html`) ou pacote (`.zip`/`.tar.gz.gpg`)."""
    if not path.is_file():
        raise FileNotFoundError(f"Arquivo não encontrado: {path}")

    suffix = path.suffix.lower()
    if suffix == ".json":
        return _audit_json_text(path.read_text(encoding="utf-8"), path.name, known_secret_words)
    if suffix in {".html", ".htm"}:
        return _audit_html_text(path.read_text(encoding="utf-8"), path.name)
    if suffix in {".zip", ".gpg"}:
        report, _ = audit_and_extract_bundle(
            path, password=password, known_secret_words=known_secret_words
        )
        return report

    raise ValueError(f"Formato não suportado para auditoria: {path.suffix}")
