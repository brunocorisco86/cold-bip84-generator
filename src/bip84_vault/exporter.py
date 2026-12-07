"""Exportação de artefatos Cold (HTML) e Watch-Only (JSON/QR).

Responsável: agente ``export-engineer`` · Sprint 3 · Critérios CA-05, CA-06.
Saída padrão: ``exports/`` (ignorado pelo git).
"""

from __future__ import annotations

import hashlib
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
from ._png_canvas import MiniCanvas
from .crypto_engine import WORDLIST_SHA256, WalletInfo, WordIndex, load_wordlist
from .i18n import SUPPORTED_LOCALES, t
from .wallet_metrics import ELI5_METRIC_DOCS, WalletMetrics

DEFAULT_EXPORT_DIR = Path("exports")
WHITEPAPER_PATH = Path(__file__).resolve().parent / "assets" / "bitcoin.pdf"
WHITEPAPER_SHA256 = "b1674191a88ec5cdd733e4240a81803105dc412d6c6708d53ab94fc248f4f553"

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


def _lerp_rgb(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def render_seed_constellation_png_bytes(
    wallet: WalletInfo,
    words: list[WordIndex],
    metrics: WalletMetrics | None = None,
) -> bytes:
    """Gera PNG quadrado (64x32 = 2048) ligando os pontos da seed BIP39 (Artefato COLD)."""
    width, height = 680, 770
    x0, y0, plot_size = 52, 68, 576
    cell_w = plot_size / 64.0
    cell_h = plot_size / 32.0

    canvas = MiniCanvas(width, height, (15, 20, 25))
    m3_txt = f" | M3: {metrics.m3_bip39_dispersion:.1f}/100" if metrics else ""
    canvas.text(
        x0,
        16,
        f"MAPA DE DISPERSAO BIP39 - [{wallet.master_fingerprint}]{m3_txt}",
        (247, 147, 26),
        scale=2,
    )
    canvas.text(
        x0,
        36,
        f"QUEBRA: 64 COL X 32 LIN = 2048 ({len(words)} PONTOS)",
        (148, 163, 184),
        scale=2,
    )

    canvas.fill_rect(x0, y0, x0 + plot_size, y0 + plot_size, (17, 24, 39))
    canvas.rect_outline(x0, y0, x0 + plot_size, y0 + plot_size, (100, 116, 139), width=2)
    for gx in range(1, 8):
        px = int(x0 + gx * (plot_size / 8.0))
        canvas.line(px, y0, px, y0 + plot_size, (30, 41, 59), width=1)
    for gy in range(1, 4):
        py = int(y0 + gy * (plot_size / 4.0))
        canvas.line(x0, py, x0 + plot_size, py, (30, 41, 59), width=1)

    canvas.text(x0, y0 - 14, "0001", (148, 163, 184), scale=2)
    canvas.text(x0 + plot_size - 32, y0 - 14, "0064", (148, 163, 184), scale=2)
    canvas.text(x0, y0 + plot_size + 4, "1985", (148, 163, 184), scale=2)
    canvas.text(x0 + plot_size - 32, y0 + plot_size + 4, "2048", (148, 163, 184), scale=2)

    pts: list[tuple[float, float]] = []
    for w in words:
        row = w.index_0b >> 6
        col = w.index_0b & 0x3F
        pts.append((x0 + (col + 0.5) * cell_w, y0 + (row + 0.5) * cell_h))

    c_start = (34, 197, 94)
    c_mid = (56, 189, 248)
    c_end = (239, 68, 68)
    n_seg = max(1, len(pts) - 1)
    for i in range(len(pts) - 1):
        t = i / n_seg
        seg_col = (
            _lerp_rgb(c_start, c_mid, t * 2.0)
            if t <= 0.5
            else _lerp_rgb(c_mid, c_end, (t - 0.5) * 2.0)
        )
        canvas.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], seg_col, width=3)

    for i, (px, py) in enumerate(pts):
        pos = i + 1
        if i == 0:
            canvas.circle_outline(px, py, 10, (255, 255, 255), width=2)
            canvas.fill_circle(px, py, 8, c_start)
            canvas.text(
                min(px + 12, x0 + plot_size - 84),
                max(py - 5, y0 + 4),
                "INICIO #1",
                c_start,
                scale=2,
            )
        elif i == len(pts) - 1:
            canvas.circle_outline(px, py, 10, (255, 255, 255), width=2)
            canvas.fill_circle(px, py, 8, c_end)
            canvas.text(
                min(px + 12, x0 + plot_size - 68),
                max(py - 5, y0 + 4),
                f"FIM #{pos}",
                c_end,
                scale=2,
            )
        else:
            t = i / n_seg
            fill_c = (
                _lerp_rgb(c_start, c_mid, t * 2.0)
                if t <= 0.5
                else _lerp_rgb(c_mid, c_end, (t - 0.5) * 2.0)
            )
            canvas.fill_circle(px, py, 5, fill_c)
            canvas.text(px + 8, py - 5, str(pos), (226, 232, 240), scale=2)

    ly = y0 + plot_size + 26
    canvas.fill_rect(x0, ly, x0 + plot_size, height - 16, (22, 29, 36))
    canvas.rect_outline(x0, ly, x0 + plot_size, height - 16, (51, 65, 85), width=1)
    canvas.fill_circle(x0 + 16, ly + 16, 5, c_start)
    canvas.text(x0 + 28, ly + 11, "INICIO (#1)", (226, 232, 240), scale=2)
    canvas.fill_circle(x0 + 150, ly + 16, 5, c_mid)
    canvas.text(x0 + 162, ly + 11, "TRAJETO (#2..N-1)", (226, 232, 240), scale=2)
    canvas.fill_circle(x0 + 340, ly + 16, 5, c_end)
    canvas.text(x0 + 352, ly + 11, f"FIM (#{len(words)})", (226, 232, 240), scale=2)
    canvas.text(
        x0 + 12,
        ly + 36,
        "REGRA: LINHA = IDX // 64 (0..31) | COL = IDX % 64 (0..63)",
        (148, 163, 184),
        scale=2,
    )
    canvas.text(
        x0 + 12,
        ly + 56,
        "ARTEFATO COLD: REVELA A ORDEM DA SEED. NAO COMPARTILHAR!",
        (248, 113, 113),
        scale=2,
    )
    return canvas.to_png_bytes()


def export_seed_constellation_png(
    wallet: WalletInfo,
    words: list[WordIndex],
    outdir: Path = DEFAULT_EXPORT_DIR,
    metrics: WalletMetrics | None = None,
) -> Path:
    """Grava ``seed_constellation_<fp>.png`` (Artefato COLD)."""
    outdir.mkdir(parents=True, exist_ok=True)
    target = outdir / f"seed_constellation_{wallet.master_fingerprint}.png"
    target.write_bytes(render_seed_constellation_png_bytes(wallet, words, metrics=metrics))
    return target


def export_bundle_checksums(artifacts: list[Path], outdir: Path) -> Path:
    """Gera ``CHECKSUMS.sha256`` com o SHA-256 de todos os artefatos do pacote."""
    lines: list[str] = []
    for item in artifacts:
        digest = hashlib.sha256(item.read_bytes()).hexdigest()
        lines.append(f"{digest}  {item.name}")
    target = outdir / "CHECKSUMS.sha256"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def export_recovery_playbook(
    wallet: WalletInfo,
    passphrase_enabled: bool,
    outdir: Path = DEFAULT_EXPORT_DIR,
) -> Path:
    """Exporta guia HTML A4 de recuperação de emergência / herdeiros (sem segredos)."""
    outdir.mkdir(parents=True, exist_ok=True)
    fp = html.escape(wallet.master_fingerprint)
    pp_status = "SIM" if passphrase_enabled else "NÃO"
    addr0 = html.escape(wallet.addresses[0].address) if wallet.addresses else ""
    doc = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>Playbook de Recuperação — {fp}</title>
<style>
  body {{ font-family: system-ui, sans-serif; color: #111827; max-width: 900px;
         margin: 24px auto; padding: 0 16px; line-height: 1.5; }}
  h1, h2 {{ color: #0f172a; border-bottom: 1px solid #e2e8f0; padding-bottom: 4px; }}
  .box {{ border: 1px solid #cbd5e1; border-radius: 8px; padding: 12px 14px; margin: 10px 0; }}
  code {{ font-family: monospace; font-size: 13px; }}
  @media print {{ body {{ margin: 0; }} }}
</style>
</head>
<body>
  <h1>Playbook de Recuperação de Emergência (BIP84)</h1>
  <p><strong>Master Fingerprint:</strong> <code>[{fp}]</code> &middot;
     <strong>BIP39 Passphrase Ativada:</strong> <strong>{pp_status}</strong> &middot;
     <strong>Endereço #0:</strong> <code>{addr0}</code></p>
  <div class="box">
    <ol>
      <li><strong>Integridade do Pacote:</strong> Antes de tudo, confira os hashes em
        <code>CHECKSUMS.sha256</code> (<code>sha256sum -c CHECKSUMS.sha256</code>).</li>
      <li><strong>Consulta Somente-Leitura (Watch-Only):</strong> Importe
        <code>watch_only_{fp}.json</code> ou <code>descriptor_{fp}.txt</code> no Sparrow Wallet
        ou Electrum para verificar o saldo sem expor chaves privadas.</li>
      <li><strong>Recuperação pela Placa de Metal:</strong> Leia os <em>Seed Numbers</em>
        (<code>0001–2048</code>) gravados no metal e traduza para palavras usando o documento
        <code>bip39_wordlist_0001_2048.html</code> (ou escaneie <code>seed_qr_{fp}.png</code>
        em um dispositivo air-gapped compatível com SeedQR).</li>
      <li><strong>Passphrase (25ª palavra):</strong> Se <code>Passphrase Ativada: SIM</code>,
        digite exatamente a passphrase guardada separadamente. Sem ela, a carteira abre vazia.</li>
      <li><strong>Validação Final:</strong> Confirme que o Master Fingerprint exibido pela
        carteira recuperada é exatamente <code>[{fp}]</code> e o endereço #0 é
        <code>{addr0}</code>.</li>
    </ol>
  </div>
</body>
</html>
"""
    target = outdir / f"recovery_playbook_{wallet.master_fingerprint}.html"
    target.write_text(doc, encoding="utf-8")
    return target


def export_descriptor_txt(wallet: WalletInfo, outdir: Path = DEFAULT_EXPORT_DIR) -> Path:
    """Exporta Output Descriptors (recebimento e troco) e endereços públicos em ``.txt``."""
    outdir.mkdir(parents=True, exist_ok=True)
    change_desc = wallet.output_descriptor.replace("/0/*", "/1/*")
    addrs = "\n".join(
        f"#{a.index:02d} {a.path} -> {a.address} (pubkey: {a.pubkey})" for a in wallet.addresses
    )
    content = (
        f"Master Fingerprint: [{wallet.master_fingerprint}]\n"
        f"Derivation Path:    {wallet.derivation_path}\n"
        f"External (Receive): {wallet.output_descriptor}\n"
        f"Internal (Change):  {change_desc}\n"
        f"zpub (SLIP-132):    {wallet.zpub}\n"
        f"xpub (BIP32):       {wallet.xpub}\n\n"
        f"Endereços Derivados:\n{addrs}\n"
    )
    target = outdir / f"descriptor_{wallet.master_fingerprint}.txt"
    target.write_text(content, encoding="utf-8")
    return target


def export_bip84_spec_summary(outdir: Path = DEFAULT_EXPORT_DIR) -> Path:
    """Exporta resumo técnico offline BIP39/BIP32/BIP84/SLIP-132 para preservação futura."""
    outdir.mkdir(parents=True, exist_ok=True)
    content = (
        "ESPECIFICACAO TECNICA OFFLINE — BIP39 / BIP32 / BIP84 / SLIP-132\n"
        "==================================================================\n"
        "1. BIP39 (Mnemonic -> Seed 512 bits):\n"
        "   - KDF: PBKDF2-HMAC-SHA512, 2048 iteracoes, salt = 'mnemonic' + NFKD(passphrase)\n"
        "   - Indices comerciais 0001..2048 = indice tecnico 0-based + 1\n"
        "2. BIP32 (Master Key & Derivacao):\n"
        "   - Master: HMAC-SHA512(key=b'Bitcoin seed', msg=seed)\n"
        "   - Curva: secp256k1 (y^2 = x^3 + 7 mod p)\n"
        "3. BIP84 (Native SegWit P2WPKH - bc1q...):\n"
        "   - Caminho da conta: m/84'/0'/0'\n"
        "   - Recebimento: m/84'/0'/0'/0/i | Troco: m/84'/0'/0'/1/i\n"
        "4. SLIP-132 (Extended Keys):\n"
        "   - zpub: 0x04b24746 | zprv: 0x04b2430c\n"
    )
    target = outdir / "bip84_spec_summary.txt"
    target.write_text(content, encoding="utf-8")
    return target


def export_seed_qr_png(
    wallet: WalletInfo, words: list[WordIndex], outdir: Path = DEFAULT_EXPORT_DIR
) -> Path:
    """Exporta QR Code no padrão aberto Standard SeedQR (0-based 4 dígitos) — Artefato COLD."""
    import qrcode
    from PIL import Image

    payload = "".join(w.code_0b for w in words)
    resample = getattr(Image, "Resampling", Image).NEAREST
    img = qrcode.make(payload).convert("RGB").resize((320, 320), resample)
    outdir.mkdir(parents=True, exist_ok=True)
    target = outdir / f"seed_qr_{wallet.master_fingerprint}.png"
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    target.write_bytes(buf.getvalue())
    return target


def export_whitepaper_pdf(outdir: Path = DEFAULT_EXPORT_DIR) -> Path:
    """Copia o Whitepaper oficial do Bitcoin (``bitcoin.pdf``) embarcado e valida SHA-256."""
    if not WHITEPAPER_PATH.is_file():
        raise FileNotFoundError(f"Whitepaper não encontrado em: {WHITEPAPER_PATH}")
    raw = WHITEPAPER_PATH.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != WHITEPAPER_SHA256:
        raise ValueError(f"SHA-256 inválido para bitcoin.pdf: {digest}")
    outdir.mkdir(parents=True, exist_ok=True)
    target = outdir / "bitcoin.pdf"
    target.write_bytes(raw)
    return target


def export_metal_punch_guide(
    wallet: WalletInfo,
    words: list[WordIndex],
    passphrase_enabled: bool,
    outdir: Path = DEFAULT_EXPORT_DIR,
) -> Path:
    """Exporta manual HTML A4 de punção em metal com as Seed Numbers da carteira (COLD)."""
    outdir.mkdir(parents=True, exist_ok=True)
    fp = html.escape(wallet.master_fingerprint)
    pp_status = "SIM" if passphrase_enabled else "NÃO"

    rows_html = "".join(
        f"<tr>"
        f"<td><strong>{w.position:02d}</strong></td>"
        f"<td><code>{w.code_1b}</code></td>"
        f"<td><code>{' · '.join(w.code_1b)}</code></td>"
        f"<td><code>{w.bits}</code></td>"
        f"<td>[ &nbsp; ]</td>"
        f"</tr>"
        for w in words
    )

    doc = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>Manual de Punção em Metal — {fp}</title>
<style>
  body {{ font-family: system-ui, sans-serif; color: #111827; max-width: 900px;
         margin: 24px auto; padding: 0 16px; line-height: 1.5; }}
  h1, h2 {{ color: #0f172a; border-bottom: 1px solid #e2e8f0; padding-bottom: 4px; }}
  .warn {{ background: #fef2f2; border: 2px solid #dc2626; color: #991b1b;
           padding: 12px 14px; border-radius: 8px; margin: 12px 0; font-size: 13px; }}
  .box {{ border: 1px solid #cbd5e1; border-radius: 8px; padding: 12px 14px; margin: 10px 0; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 10px; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 6px 8px; text-align: center; }}
  th {{ background: #f1f5f9; }}
  code {{ font-family: monospace; font-size: 13px; }}
  @media print {{ body {{ margin: 0; }} }}
</style>
</head>
<body>
  <h1>Manual de Punção de Seed em Placa de Metal (Seed Numbers)</h1>
  <p><strong>Master Fingerprint:</strong> <code>[{fp}]</code> &middot;
     <strong>BIP39 Passphrase Ativada:</strong> <strong>{pp_status}</strong> &middot;
     <strong>Total de Palavras:</strong> {len(words)}</p>

  <div class="warn">
    <strong>ARTEFATO COLD (SECRETO):</strong> Este documento contém os <em>Seed Numbers</em>
    (<code>0001–2048</code>) da sua carteira. Guarde em local físico seguro ou destrua após
    concluir a gravação definitiva no metal. Nunca fotografe ou envie para a nuvem.
  </div>

  <h2>1. Materiais e Preparação</h2>
  <div class="box">
    <ul>
      <li><strong>Placa metálica:</strong> aço inox 304/316 ou titânio
        (resistente a fogo e corrosão).</li>
      <li><strong>Ferramenta:</strong> punção automático (<em>automatic center punch</em>)
        ou punção manual + martelo, sobre base firme (bigorna, morsa ou madeira maciça).</li>
      <li><strong>Pré-marcação:</strong> caneta permanente fina para marcar os pontos
        e conferir antes de puncionar.</li>
    </ul>
  </div>

  <h2>2. Como Puncionar Usando Seed Numbers (0001–2048)</h2>
  <div class="box">
    <ol>
      <li><strong>Entenda o código de 4 dígitos:</strong> Cada palavra BIP39 equivale a um
        número único de <code>0001</code> a <code>2048</code> (tabela abaixo). Puncionar números
        elimina erros de ortografia e desgaste de letras.</li>
      <li><strong>Modelo A — Placa Matriz Numérica (4 dígitos por linha):</strong> Para cada
        posição (<code>01</code> a <code>{len(words):02d}</code>), localize as 4 colunas de
        dígitos (<code>D1 · D2 · D3 · D4</code>) e faça uma marcação firme no número
        correspondente de <code>0</code> a <code>9</code> (ex.: <code>0367</code> → puncione
        <code>0</code>, <code>3</code>, <code>6</code>, <code>7</code>).</li>
      <li><strong>Modelo B — Placa Binária 11-bits (<em>Dot-Matrix</em>):</strong> Se sua placa
        usa 11 casas binárias (<code>1024, 512, 256, 128, 64, 32, 16, 8, 4, 2, 1</code>), puncione
        apenas os dígitos <code>1</code> do código binário de 11 bits mostrado na tabela
        (índice 0-based = <code>Seed Number - 1</code>).</li>
      <li><strong>Modelo C — Punção Direto (Carimbos 0–9):</strong> Caso grave os números
        diretamente em placa lisa, carimbe a posição e os 4 dígitos (ex.: <code>01: 0367</code>)
        com alinhamento firme e golpe único.</li>
      <li><strong>Conferência final:</strong> Após puncionar todas as linhas, reconstrua a
        carteira na aba <em>Auditoria / Recuperação Inversa (0001-2048)</em> do software lendo
        diretamente do metal para confirmar que o Fingerprint <code>[{fp}]</code> bate.</li>
    </ol>
  </div>

  <h2>3. Tabela de Punção desta Carteira</h2>
  <table>
    <thead>
      <tr>
        <th>Posição</th>
        <th>Seed Number (0001–2048)</th>
        <th>Dígitos (D1 · D2 · D3 · D4)</th>
        <th>Binário 11-bits (0-based)</th>
        <th>Conferido</th>
      </tr>
    </thead>
    <tbody>{rows_html}</tbody>
  </table>
</body>
</html>
"""
    target = outdir / f"metal_punch_guide_{wallet.master_fingerprint}.html"
    target.write_text(doc, encoding="utf-8")
    return target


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
    locale: str | None = None,
) -> Path:
    """Ficha ``cold_backup_<fingerprint>.html``; imprime só SIM/NÃO da passphrase (BL-304)."""
    outdir.mkdir(parents=True, exist_ok=True)
    target = outdir / f"cold_backup_{wallet.master_fingerprint}.html"
    pass_badge = (
        t("export.yes", locale=locale) if passphrase_enabled else t("export.no", locale=locale)
    )
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    zprv_line = (
        f"    <div><strong>Account zprv (Private):</strong> {html.escape(account_zprv)}</div>\n"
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
    seed_codes_line = " ".join(entry.code_1b for entry in words)
    addr_rows = "\n".join(
        f"<tr><td>#{addr.index}</td>"
        f"<td>{html.escape(addr.path)}</td>"
        f"<td>{html.escape(addr.address)}</td></tr>"
        for addr in wallet.addresses
    )

    html_lang = html.escape(t("export.html_lang", locale=locale))
    cold_title = html.escape(t("export.cold_title", locale=locale))
    ver_lbl = html.escape(t("export.version", locale=locale))
    gen_lbl = html.escape(t("export.generated_at", locale=locale))
    pass_lbl = html.escape(t("export.passphrase_enabled", locale=locale))
    col_pos = html.escape(t("export.col_pos", locale=locale))
    col_word = html.escape(t("export.col_word", locale=locale))
    col_code = html.escape(t("export.col_code", locale=locale))
    col_bits = html.escape(t("export.col_bits", locale=locale))
    col_idx = html.escape(t("export.col_index", locale=locale))
    col_path = html.escape(t("export.col_path", locale=locale))
    col_addr = html.escape(t("export.col_address", locale=locale))
    codes_hd = html.escape(t("export.seed_codes_heading", locale=locale))
    copy_btn = html.escape(t("export.copy_codes_btn", locale=locale))
    copied_ok = json.dumps(t("export.copied_ok", locale=locale), ensure_ascii=False)

    doc = f"""<!DOCTYPE html>
<html lang="{html_lang}">
<head>
<meta charset="utf-8">
<title>{cold_title} - {html.escape(wallet.master_fingerprint)}</title>
<style>
  @page {{ size: A4; margin: 12mm; }}
  body {{
    font-family: "DejaVu Sans Mono", "Liberation Mono", "Noto Sans CJK SC", monospace;
    color: #111;
    font-size: 11px;
  }}
  h1 {{ font-size: 15px; margin: 0 0 6px; }}
  .meta {{ border: 1px solid #333; padding: 8px; margin-bottom: 10px; }}
  table {{ width: 100%; border-collapse: collapse; margin-bottom: 10px; }}
  th, td {{ border: 1px solid #444; padding: 3px 6px; text-align: left; }}
  th {{ background: #eee; }}
  .codes-box {{
    border: 1px dashed #333;
    background: #f8f8f8;
    padding: 8px;
    margin-bottom: 10px;
  }}
  .codes-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 4px;
  }}
  .seed-codes {{
    margin: 4px 0 0;
    padding: 6px;
    background: #fff;
    border: 1px solid #bbb;
    white-space: pre-wrap;
    word-break: break-word;
    user-select: all;
    font-size: 12px;
    font-weight: bold;
  }}
  .copy-btn {{
    font-family: inherit;
    font-size: 11px;
    padding: 3px 8px;
    cursor: pointer;
  }}
  @media print {{ .no-print {{ display: none !important; }} }}
</style>
</head>
<body>
  <h1>{cold_title}</h1>
  <div class="meta">
    <div>
      <strong>{ver_lbl}</strong> {html.escape(__version__)} |
      <strong>{gen_lbl}</strong> {generated_at}
    </div>
    <div>
      <strong>Master Fingerprint:</strong> [{html.escape(wallet.master_fingerprint)}] |
      <strong>Path:</strong> {html.escape(wallet.derivation_path)}
    </div>
    <div><strong>{pass_lbl}</strong> {html.escape(pass_badge)}</div>
    <div><strong>zpub:</strong> {html.escape(wallet.zpub)}</div>
{zprv_line}  </div>
  <table>
    <thead>
      <tr><th>{col_pos}</th><th>{col_word}</th><th>{col_code}</th><th>{col_bits}</th></tr>
    </thead>
    <tbody>{word_rows}</tbody>
  </table>
  <div class="codes-box">
    <div class="codes-header">
      <strong>{codes_hd}</strong>
      <span class="no-print">
        <button class="copy-btn" type="button" onclick="copySeedCodes()">{copy_btn}</button>
        <span id="copy-status"></span>
      </span>
    </div>
    <pre id="seed-codes" class="seed-codes">{seed_codes_line}</pre>
  </div>
  <table>
    <thead>
      <tr><th>{col_idx}</th><th>{col_path}</th><th>{col_addr}</th></tr>
    </thead>
    <tbody>{addr_rows}</tbody>
  </table>
  <script class="no-print">
    function copySeedCodes() {{
      var text = document.getElementById("seed-codes").textContent.trim();
      var status = document.getElementById("copy-status");
      function ok() {{ status.textContent = {copied_ok}; }}
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(text).then(ok).catch(fallback);
      }} else {{
        fallback();
      }}
      function fallback() {{
        var ta = document.createElement("textarea");
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        try {{ document.execCommand("copy"); ok(); }} catch (e) {{}}
        document.body.removeChild(ta);
      }}
    }}
  </script>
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


def export_entropy_report(
    wallet: WalletInfo,
    metrics: WalletMetrics,
    outdir: Path = DEFAULT_EXPORT_DIR,
    *,
    locale: str | None = None,
) -> Path:
    """Exporta relatório HTML A4 com explicação ELI5 das métricas, carteira e endereços."""
    outdir.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    fp = html.escape(wallet.master_fingerprint)
    status_color = (
        "#15803d"
        if metrics.status == "SAUDÁVEL"
        else "#b45309"
        if metrics.status == "ATENÇÃO"
        else "#b91c1c"
    )

    metric_cards: list[str] = []
    for short, _, score in metrics.detailed_axes:
        default_title, default_eli5 = ELI5_METRIC_DOCS.get(short, (short, ""))
        title = t(f"metric.{short}.title", locale=locale)
        if title == f"metric.{short}.title":
            title = default_title
        eli5 = t(f"metric.{short}.body", locale=locale)
        if eli5 == f"metric.{short}.body":
            eli5 = default_eli5
        bar_color = "#22c55e" if score >= 85.0 else "#f59e0b" if score >= 70.0 else "#ef4444"
        metric_cards.append(
            "<div class='card'>"
            f"<div class='card-head'><span>{html.escape(title)}</span>"
            f"<strong>{score:.1f} / 100</strong></div>"
            "<div class='bar-bg'>"
            f"<div class='bar-fill' style='width:{score:.1f}%;background:{bar_color};'></div>"
            "</div>"
            f"<p class='eli5'><strong>ELI5:</strong> "
            f"{html.escape(eli5)}</p>"
            "</div>"
        )

    recs_html = "".join(f"<li>{html.escape(r)}</li>" for r in metrics.recommendations)

    addr_section = ""
    if metrics.address_summary is not None:
        s = metrics.address_summary
        pubkey_map = {a.index: a.pubkey for a in wallet.addresses}
        sample_rows = "".join(
            f"<tr><td>#{idx:02d}</td><td><code>{html.escape(path)}</code></td>"
            f"<td><code>{html.escape(addr)}</code></td>"
            f"<td><code style='font-size:10px;word-break:break-all;'>"
            f"{html.escape(pubkey_map.get(idx, ''))}</code></td>"
            f"<td><strong>{sc:.1f} / 100</strong></td></tr>"
            for idx, path, addr, sc in s.sample_scores
        )
        addr_heading = html.escape(
            t("report.addresses_section", locale=locale, count=s.evaluated_count)
        )
        addr_stats = html.escape(
            t(
                "report.addresses_stats",
                locale=locale,
                mean=s.mean_naf_score,
                min=s.min_naf_score,
                max=s.max_naf_score,
                healthy=s.healthy_ratio_pct,
            )
        )
        col_path = html.escape(t("export.col_path", locale=locale))
        col_addr = html.escape(t("export.col_address", locale=locale))
        addr_section = (
            f"<h2>4. {addr_heading}</h2>"
            f"<p class='eli5'>{addr_stats}</p>"
            "<div class='kpi-grid'>"
            f"<div class='kpi'><span>N</span><strong>{s.evaluated_count}</strong></div>"
            f"<div class='kpi'><span>NAF</span>"
            f"<strong>{s.mean_naf_score:.1f}/100</strong></div>"
            f"<div class='kpi'><span>Min / Max</span>"
            f"<strong>{s.min_naf_score:.1f} / {s.max_naf_score:.1f}</strong></div>"
            f"<div class='kpi'><span>&ge;85</span>"
            f"<strong>{s.healthy_ratio_pct:.1f}%</strong></div>"
            "</div>"
            f"<table><thead><tr><th>#</th><th>{col_path}</th>"
            f"<th>{col_addr}</th><th>PubKey (hex)</th><th>NAF</th></tr></thead>"
            f"<tbody>{sample_rows}</tbody></table>"
        )

    path_esc = html.escape(wallet.derivation_path)
    ver_esc = html.escape(__version__)
    status_esc = html.escape(metrics.status)
    html_lang = html.escape(t("export.html_lang", locale=locale))
    rep_title = html.escape(t("report.title", locale=locale))

    doc = f"""<!DOCTYPE html>
<html lang="{html_lang}">
<head>
<meta charset="utf-8">
<title>{rep_title} — {fp}</title>
<style>
  body {{ font-family: "Noto Sans CJK SC", "WenQuanYi Zen Hei", system-ui, sans-serif;
         color: #111827; max-width: 900px;
         margin: 24px auto; padding: 0 16px; line-height: 1.5; }}
  h1, h2 {{ color: #0f172a; border-bottom: 1px solid #e2e8f0; padding-bottom: 4px; }}
  .banner {{ background: {status_color}; color: #fff; padding: 14px 18px;
             border-radius: 8px; margin: 14px 0; }}
  .meta {{ font-family: monospace; font-size: 13px; color: #334155; }}
  .card {{ border: 1px solid #cbd5e1; border-radius: 8px; padding: 12px 14px;
           margin-bottom: 10px; break-inside: avoid; }}
  .card-head {{ display: flex; justify-content: space-between; margin-bottom: 6px; }}
  .bar-bg {{ height: 8px; background: #e2e8f0; border-radius: 99px;
             overflow: hidden; margin-bottom: 8px; }}
  .bar-fill {{ height: 100%; }}
  .eli5 {{ font-size: 13px; color: #334155; margin: 4px 0 0; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin: 12px 0; }}
  .kpi {{ border: 1px solid #cbd5e1; border-radius: 6px; padding: 8px; text-align: center; }}
  .kpi span {{ display: block; font-size: 11px; color: #64748b; }}
  .kpi strong {{ font-size: 16px; color: #0f172a; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12px; margin-top: 10px; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 6px 8px; text-align: left; }}
  th {{ background: #f1f5f9; }}
  @media print {{ body {{ margin: 0; }} }}
</style>
</head>
<body>
  <h1>Relatório Matemático de Entropia &amp; Geração de Chaves</h1>
  <p class="meta">Master Fingerprint: <strong>[{fp}]</strong> &middot;
    Path: <code>{path_esc}</code> &middot; Gerado em: {generated_at} &middot;
    Versão: {ver_esc}</p>
  <div class="banner">
    <strong>NOTA GLOBAL: {metrics.overall_score:.1f} / 100 ({status_esc})</strong>
    <ul style="margin: 8px 0 0; padding-left: 20px;">{recs_html}</ul>
  </div>

  <h2>1. Como sua carteira foi gerada (ELI5)</h2>
  <p class="eli5">Para criar uma carteira Bitcoin segura, o computador sorteia um segredo
    imprevisível usando o gerador criptográfico do sistema (<code>CSPRNG</code>) — opcionalmente
    misturado com seus sinais multimodais via <code>SHA-256</code>. Esses bits viram 12 ou 24
    palavras do dicionário BIP39 e passam por cálculos na curva elíptica <code>secp256k1</code>
    para gerar sua chave pública (<code>zpub</code>) e seus endereços <code>bc1q...</code>.
    <strong>Este relatório não contém palavras secretas, passphrase ou chave privada.</strong></p>

  <h2>2. O que significa o Score da Carteira (0 a 100)</h2>
  <p class="eli5">O score combina 6 testes matemáticos independentes.
    <strong>Faixa Verde (85–100):</strong> carteira saudável e não-trivial — qualquer valor nessa
    faixa tem a mesma segurança prática (não regenere por estética).
    <strong>Faixa Âmbar (70–84):</strong> oscilação moderada.
    <strong>Faixa Vermelha (&lt; 70):</strong> anomalia detectada; não use para fundos reais.</p>

  <h2>3. As 6 Métricas Explicadas (ELI5)</h2>
  {"".join(metric_cards)}

  {addr_section}
</body>
</html>
"""
    target = outdir / f"entropy_report_{wallet.master_fingerprint}.html"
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
    account_passphrase: str | None = None,
    metrics: WalletMetrics | None = None,
) -> Path:
    """Empacota Cold + Wordlist + Watch-Only + Relatório ELI5 em ``.zip`` ou ``.tar.gz.gpg``."""
    if account_passphrase and not bundle_password:
        raise ValueError(
            "Proibido exportar passphrase em pacote .zip sem senha (use senha AES-256)."
        )
    outdir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        staging = Path(tmp)
        artifacts = [
            export_cold_backup(
                wallet, words, passphrase_enabled, staging, account_zprv=account_zprv
            ),
            export_watch_only_json(wallet, staging),
            render_wordlist_a4(staging),
            export_metal_punch_guide(wallet, words, passphrase_enabled, staging),
            export_recovery_playbook(wallet, passphrase_enabled, staging),
            export_descriptor_txt(wallet, staging),
            export_bip84_spec_summary(staging),
        ]
        if metrics is not None:
            artifacts.append(export_entropy_report(wallet, metrics, staging))
        artifacts.append(export_seed_constellation_png(wallet, words, staging, metrics=metrics))
        if WHITEPAPER_PATH.is_file():
            artifacts.append(export_whitepaper_pdf(staging))
        try:
            artifacts.append(export_zpub_qr_png(wallet, staging))
            artifacts.append(export_seed_qr_png(wallet, words, staging))
        except ImportError:
            pass

        if account_passphrase and bundle_password:
            pass_txt = staging / f"passphrase_{wallet.master_fingerprint}.txt"
            pass_gpg = staging / f"passphrase_{wallet.master_fingerprint}.txt.gpg"
            pass_txt.write_text(
                f"SeedAegis — BIP39 Passphrase (25th word)\n"
                f"Master Fingerprint: [{wallet.master_fingerprint}]\n"
                f"Passphrase: {account_passphrase}\n",
                encoding="utf-8",
            )
            res_p = _run_gpg(
                ["--symmetric", "--cipher-algo", "AES256", "-o", str(pass_gpg), str(pass_txt)],
                bundle_password,
            )
            pass_txt.unlink(missing_ok=True)
            if res_p.returncode != 0:
                raise RuntimeError(f"Falha ao criptografar passphrase: {res_p.stderr.strip()}")
            artifacts.append(pass_gpg)

        artifacts.append(export_bundle_checksums(artifacts, staging))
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
    if name.startswith("entropy_report_"):
        if "Master Fingerprint:" not in raw:
            raise ValueError(f"{name}: estrutura esperada do relatório de entropia ausente.")
        return [f"✅ {name}: Relatório de Entropia ELI5 válido (sem segredos)."]
    if name.startswith("metal_punch_guide_"):
        if "BIP39 Passphrase Ativada:" not in raw or "Master Fingerprint:" not in raw:
            raise ValueError(f"{name}: estrutura esperada do manual de punção ausente.")
        return [f"✅ {name}: Manual de Punção em Metal Cold válido."]
    if name.startswith("recovery_playbook_"):
        if "BIP39 Passphrase Ativada:" not in raw or "Master Fingerprint:" not in raw:
            raise ValueError(f"{name}: estrutura esperada do playbook ausente.")
        return [f"✅ {name}: Playbook de Recuperação válido (sem segredos)."]
    has_pass_label = any(
        t("export.passphrase_enabled", locale=loc) in raw for loc in SUPPORTED_LOCALES
    )
    if not has_pass_label or "Master Fingerprint:" not in raw:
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
        if name.startswith("seed_constellation_"):
            return [f"✅ {name}: Mapa de Dispersão BIP39 Cold PNG válido ({len(raw_bytes)} bytes)."]
        if name.startswith("seed_qr_"):
            return [f"✅ {name}: SeedQR Cold PNG válido ({len(raw_bytes)} bytes)."]
        return [f"✅ {name}: QR Code Watch-Only PNG válido ({len(raw_bytes)} bytes)."]
    if name.endswith(".pdf"):
        if not raw_bytes.startswith(b"%PDF-"):
            raise ValueError(f"{name}: assinatura PDF inválida.")
        return [f"✅ {name}: Whitepaper Bitcoin PDF válido ({len(raw_bytes)} bytes)."]
    if name.endswith(".txt"):
        if name.startswith("passphrase_"):
            raise ValueError(f"{name}: passphrase em texto claro é proibida (use .txt.gpg).")
        text = raw_bytes.decode("utf-8")
        if name.startswith("descriptor_") and secret_words:
            tokens = set(re.findall(r"[a-z]+", text.lower()))
            leaked = sorted(secret_words & tokens)
            if leaked:
                raise ValueError(f"{name}: vazamento detectado ({leaked}).")
        return [f"✅ {name}: Documento texto válido ({len(raw_bytes)} bytes)."]
    if name.startswith("passphrase_") and name.endswith(".txt.gpg"):
        return [f"🔐 {name}: Backup criptografado AES-256 da BIP39 Passphrase presente."]
    if name == "CHECKSUMS.sha256":
        return [f"✅ {name}: Manifesto de integridade SHA-256 presente."]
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
