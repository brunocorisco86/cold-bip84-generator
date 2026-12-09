"""Auditoria matemática de entropia e não-trivialidade para carteiras BIP84.

Implementa 6 métricas normalizadas em [0.0, 100.0] (100% Python stdlib):
- M1: Entropia de Colisão (Rényi H2 em nibbles) & Equilíbrio Monobit (entropia bruta)
- M2: Independência Sequencial (Runs NIST SP 800-22 + Autocorrelação multilag)
- M3: Dispersão Circular (Dirichlet) & Anti-Progressão dos índices BIP39 (0001–2048)
- M4: Margem Algébrica de Bordas Degeneradas do escalar k em secp256k1
- M5: Densidade NAF & Equilíbrio Binário da coordenada pública x(P_acct)
- M6: Dispersão KS no grupo E(F_p) & qualidade do chain_code BIP32

Invariante de segurança: ``WalletMetrics`` expõe apenas scores numéricos
arredondados, status e recomendações; jamais armazena bits de entropia,
escalares privados ou contagens reversíveis.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

HealthStatus = Literal["SAUDÁVEL", "ATENÇÃO", "ANOMALIA"]

_AXIS_LABELS: tuple[tuple[str, str], ...] = (
    ("H2", "Entropia Rényi H2 & Monobit"),
    ("Runs", "Independência (Runs & Autocorr.)"),
    ("BIP39", "Dispersão Índices BIP39"),
    ("Edge", "Margem Bordas secp256k1"),
    ("NAF", "Densidade NAF & Hamming x(P)"),
    ("Disp", "Dispersão Grupo E(Fp) & Chain"),
)

ELI5_METRIC_DOCS: dict[str, tuple[str, str]] = {
    "H2": (
        "M1 — Entropia de Colisão (Rényi H2) & Equilíbrio Monobit",
        "Imagine jogar uma moeda 128 ou 256 vezes. Se cair quase sempre cara, a moeda está "
        "viciada. O M1 confere se os bits 0 e 1 estão equilibrados e se nenhum grupinho de 4 "
        "bits (nibble) se repete além do normal.",
    ),
    "Runs": (
        "M2 — Independência Sequencial (Runs NIST & Autocorrelação)",
        "Mesmo com metade cara e metade coroa, alternar certinho 'cara, coroa, cara, coroa' "
        "é um padrão previsível. O M2 caça sequências, contadores e blocos espelhados.",
    ),
    "BIP39": (
        "M3 — Dispersão dos Índices BIP39 (0001–2048)",
        "Imagine escolher 12 ou 24 páginas de um livro com 2048 páginas. Pegar páginas "
        "seguidas (1, 2, 3...) facilita adivinhar. O M3 mede se as palavras estão espalhadas.",
    ),
    "Edge": (
        "M4 — Margem Algébrica na Curva Elíptica secp256k1",
        "Sua chave privada é um número gigante entre 1 e ~10^77. O M4 garante que ela não caiu "
        "perto de números fáceis nas 'pontas' (como 1, metade exata ou potências puras de 2).",
    ),
    "NAF": (
        "M5 — Densidade NAF & Equilíbrio Binário da Chave Pública",
        "Olhando apenas para a sua chave pública (como o número público da conta, sem revelar "
        "nenhum segredo), o M5 confere se os bits dela têm textura matemática natural.",
    ),
    "Disp": (
        "M6 — Dispersão dos Endereços no Grupo da Curva & Chain Code",
        "Quando a carteira cria dezenas ou centenas de endereços de recebimento, eles devem se "
        "espalhar pelo mapa da curva elíptica como gotas de chuva, e não amontoados num canto.",
    ),
}


@dataclass(frozen=True)
class AddressScoreSummary:
    """Resumo estatístico dos N primeiros endereços derivados (somente dados públicos)."""

    evaluated_count: int
    mean_naf_score: float
    min_naf_score: float
    max_naf_score: float
    healthy_ratio_pct: float
    sample_scores: tuple[tuple[int, str, str, float], ...]


@dataclass(frozen=True)
class WalletMetrics:
    """Resumo público de saúde matemática da carteira (sem segredos)."""

    m1_renyi_monobit: float
    m2_runs_autocorr: float
    m3_bip39_dispersion: float
    m4_scalar_edge: float
    m5_pubkey_naf: float
    m6_group_dispersion: float
    overall_score: float
    status: HealthStatus
    recommendations: tuple[str, ...]
    address_summary: AddressScoreSummary | None = None

    @property
    def axes(self) -> tuple[tuple[str, float], ...]:
        """Pares (rótulo_curto, score) na ordem dos 6 eixos do gráfico radar."""
        scores = (
            self.m1_renyi_monobit,
            self.m2_runs_autocorr,
            self.m3_bip39_dispersion,
            self.m4_scalar_edge,
            self.m5_pubkey_naf,
            self.m6_group_dispersion,
        )
        return tuple((short, score) for (short, _), score in zip(_AXIS_LABELS, scores, strict=True))

    @property
    def detailed_axes(self) -> tuple[tuple[str, str, float], ...]:
        """Triplas (rótulo_curto, descrição, score)."""
        scores = (
            self.m1_renyi_monobit,
            self.m2_runs_autocorr,
            self.m3_bip39_dispersion,
            self.m4_scalar_edge,
            self.m5_pubkey_naf,
            self.m6_group_dispersion,
        )
        return tuple(
            (short, desc, score) for (short, desc), score in zip(_AXIS_LABELS, scores, strict=True)
        )


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def _bytes_to_bits(data: bytes) -> list[int]:
    bits: list[int] = []
    for byte in data:
        for shift in range(7, -1, -1):
            bits.append((byte >> shift) & 1)
    return bits


def _naf_weight(x: int) -> int:
    """Peso da Non-Adjacent Form (NAF) de um inteiro não-negativo."""
    weight = 0
    while x > 0:
        if x & 1:
            z = 2 - (x & 3)
            x -= z
            weight += 1
        x >>= 1
    return weight


def score_renyi_monobit(entropy: bytes) -> float:
    """M1: Entropia de Colisão (Rényi H2 em nibbles) e Equilíbrio Monobit."""
    if not entropy:
        return 0.0

    bits = _bytes_to_bits(entropy)
    n_bits = len(bits)
    ones = sum(bits)

    z_mono = abs(2 * ones - n_bits) / math.sqrt(n_bits)
    s_mono = 100.0 * math.exp(-(max(0.0, z_mono - 0.5) ** 2) / (2.0 * 2.0**2))

    # Nibbles (16 símbolos): estimador não-enviesado da probabilidade de colisão
    counts = [0] * 16
    for byte in entropy:
        counts[(byte >> 4) & 0x0F] += 1
        counts[byte & 0x0F] += 1
    n_nibbles = 2 * len(entropy)
    if n_nibbles < 2:
        return 0.0

    p_col = sum(c * (c - 1) for c in counts) / (n_nibbles * (n_nibbles - 1))
    h2 = -math.log2(max(p_col, 1.0 / 16.0))
    s_h2 = 100.0 * (h2 / 4.0)

    return round(_clamp(math.sqrt(s_mono * s_h2)), 1)


def score_runs_autocorr(entropy: bytes) -> float:
    """M2: Independência Sequencial (Runs NIST SP 800-22 + Autocorrelação multilag)."""
    if len(entropy) < 4:
        return 0.0

    bits = _bytes_to_bits(entropy)
    n_bits = len(bits)
    pi = sum(bits) / n_bits
    if pi <= 0.0 or pi >= 1.0:
        return 0.0

    v_n = 1 + sum(1 for i in range(n_bits - 1) if bits[i] != bits[i + 1])
    denom = 2.0 * math.sqrt(n_bits) * pi * (1.0 - pi)
    if denom <= 0.0:
        return 0.0
    z_runs = abs(v_n - 2.0 * n_bits * pi * (1.0 - pi)) / denom
    s_runs = 100.0 * math.exp(-(max(0.0, z_runs - 0.6) ** 2) / (2.0 * 2.0**2))

    x = [2 * b - 1 for b in bits]
    lags = (1, 2, 4, 8, n_bits // 2)
    z_ac_max = 0.0
    for d in lags:
        if 0 < d < n_bits:
            m = n_bits - d
            rho = sum(x[i] * x[i + d] for i in range(m)) / m
            z_ac = math.sqrt(m) * abs(rho)
            if z_ac > z_ac_max:
                z_ac_max = z_ac

    s_ac = 100.0 * math.exp(-(max(0.0, z_ac_max - 1.4) ** 2) / (2.0 * 1.8**2))
    return round(_clamp(math.sqrt(s_runs * s_ac)), 1)


def score_bip39_dispersion(indices_0b: list[int]) -> float:
    """M3: Dispersão circular (Dirichlet) e anti-progressão dos índices 0..2047."""
    m = len(indices_0b)
    if m < 2:
        return 0.0

    uniqueness = len(set(indices_0b)) / m
    u_sorted = sorted(idx / 2048.0 for idx in indices_0b)
    deltas = [u_sorted[0] - (u_sorted[-1] - 1.0)]
    for i in range(1, m):
        deltas.append(u_sorted[i] - u_sorted[i - 1])

    entropy_deltas = -sum(d * math.log2(d) for d in deltas if d > 0.0)
    harmonic_m = sum(1.0 / j for j in range(1, m + 1))
    mu_m = (harmonic_m - 1.0) / math.log(m)
    expected_max = mu_m * math.log2(m)
    h_tilde = min(1.0, entropy_deltas / expected_max) if expected_max > 0.0 else 0.0

    # Correlação de Pearson entre posição (1..m) e índices originais
    mean_pos = (m + 1) / 2.0
    mean_idx = sum(indices_0b) / m
    cov = sum((i + 1 - mean_pos) * (idx - mean_idx) for i, idx in enumerate(indices_0b))
    var_pos = sum((i + 1 - mean_pos) ** 2 for i in range(m))
    var_idx = sum((idx - mean_idx) ** 2 for idx in indices_0b)
    if var_pos <= 0.0 or var_idx <= 0.0:
        p_seq = 0.0
    else:
        r_ord = cov / math.sqrt(var_pos * var_idx)
        p_seq = max(0.0, 1.0 - r_ord * r_ord)

    return round(_clamp(100.0 * uniqueness * math.sqrt(h_tilde * p_seq)), 1)


def score_scalar_edge_margin(k: int, n: int) -> float:
    """M4: Margem algébrica logarítmica do escalar privado k até bordas de secp256k1."""
    if k <= 0 or k >= n:
        return 0.0

    d_min = min(k, n - k, abs(k - (n // 2)))
    for j in range(256):
        pow2 = 1 << j
        if pow2 < n:
            d_min = min(d_min, abs(k - pow2), abs(k - (n - pow2)))

    b_eff = math.log2(max(1, d_min))
    raw = 100.0 * ((b_eff - 128.0) / (224.0 - 128.0))
    return round(_clamp(raw), 1)


def score_pubkey_naf(x_p: int) -> float:
    """M5: Densidade NAF e equilíbrio binário (Hamming) de x(P_acct) em 256 bits."""
    if x_p <= 0:
        return 0.0

    w_h = x_p.bit_count()
    w_naf = _naf_weight(x_p)

    z_h = abs(w_h - 128.0) / 8.0
    z_naf = abs(w_naf - (256.0 / 3.0)) / 4.354
    z_max = max(z_h, z_naf)

    if z_max <= 3.0:
        score = 100.0 - 3.0 * z_max
    else:
        score = 91.0 * math.exp(-((z_max - 3.0) ** 2) / (2.0 * 1.5**2))
    return round(_clamp(score), 1)


def score_group_dispersion(chain_code: bytes, pubkey_x_coords: list[int], p: int) -> float:
    """M6: Dispersão KS dos pontos derivados em E(F_p) e equilíbrio do chain_code."""
    m = len(pubkey_x_coords)
    if m < 2 or len(chain_code) != 32:
        return 0.0

    u = sorted(x / p for x in pubkey_x_coords)
    d_m = 0.0
    for j, val in enumerate(u):
        d_plus = abs(((j + 1) / m) - val)
        d_minus = abs(val - (j / m))
        d_m = max(d_m, d_plus, d_minus)

    k_stat = (math.sqrt(m) + 0.12 + (0.11 / math.sqrt(m))) * d_m
    w_c = int.from_bytes(chain_code, "big").bit_count()
    z_c = abs(w_c - 128.0) / 8.0

    penalty_k = 12.0 * (max(0.0, k_stat - 1.0) ** 2)
    penalty_c = 3.0 * (max(0.0, z_c - 3.0) ** 2)
    return round(_clamp(100.0 - penalty_k - penalty_c), 1)


def _build_recommendations(
    m1: float,
    m2: float,
    m3: float,
    m4: float,
    m5: float,
    m6: float,
    status: HealthStatus,
) -> tuple[str, ...]:
    recs: list[str] = []
    if m1 < 70.0:
        recs.append(
            "M1 (Entropia/Monobit): Viés de bits ou baixa entropia de colisão. "
            "Descarte esta seed e gere com CSPRNG + entropia multimodal."
        )
    if m2 < 70.0:
        recs.append(
            "M2 (Runs/Autocorrelação): Padrão sequencial ou repetitivo detectado. "
            "Evite entradas previsíveis ou buffers repetidos."
        )
    if m3 < 70.0:
        recs.append(
            "M3 (Índices BIP39): Palavras concentradas ou em progressão. "
            "Gere uma nova seed aleatória."
        )
    if m4 < 70.0:
        recs.append(
            "M4 (Bordas secp256k1): Escalar próximo de borda algébrica degenerada. "
            "Regenere imediatamente."
        )
    if m5 < 70.0 or m6 < 70.0:
        recs.append(
            "M5/M6 (Curva/Dispersão): Anomalia estatística nos pontos derivados da zpub. "
            "Verifique a derivação ou gere nova carteira."
        )

    if not recs:
        if status == "SAUDÁVEL":
            recs.append(
                "Carteira saudável: entropia e parâmetros secp256k1 adequados. "
                "Não regenere por oscilações normais na faixa verde (85–100)."
            )
        else:
            recs.append(
                "Oscilação estatística moderada detectada. Revise os eixos abaixo de 85 no radar."
            )
    return tuple(recs)


def _build_address_summary(
    derived_pubkey_x_coords: list[int],
    sample_addresses: list[tuple[int, str, str]] | None = None,
) -> AddressScoreSummary | None:
    if not derived_pubkey_x_coords:
        return None
    addr_scores = [score_pubkey_naf(x) for x in derived_pubkey_x_coords]
    count = len(addr_scores)
    healthy = sum(1 for s in addr_scores if s >= 85.0)
    samples: list[tuple[int, str, str, float]] = []
    if sample_addresses:
        for idx, path, addr in sample_addresses:
            sc = addr_scores[idx] if idx < count else score_pubkey_naf(derived_pubkey_x_coords[0])
            samples.append((idx, path, addr, sc))
    return AddressScoreSummary(
        evaluated_count=count,
        mean_naf_score=round(sum(addr_scores) / count, 1),
        min_naf_score=round(min(addr_scores), 1),
        max_naf_score=round(max(addr_scores), 1),
        healthy_ratio_pct=round(100.0 * healthy / count, 1),
        sample_scores=tuple(samples),
    )


def evaluate_wallet_metrics(
    *,
    entropy: bytes,
    indices_0b: list[int],
    account_scalar_k: int,
    account_pubkey_x: int,
    chain_code: bytes,
    derived_pubkey_x_coords: list[int],
    secp256k1_n: int,
    secp256k1_p: int,
    sample_addresses: list[tuple[int, str, str]] | None = None,
) -> WalletMetrics:
    """Calcula as 6 métricas matemáticas e retorna apenas scores públicos [0, 100]."""
    m1 = score_renyi_monobit(entropy)
    m2 = score_runs_autocorr(entropy)
    m3 = score_bip39_dispersion(indices_0b)
    m4 = score_scalar_edge_margin(account_scalar_k, secp256k1_n)
    m5 = score_pubkey_naf(account_pubkey_x)
    m6 = score_group_dispersion(chain_code, derived_pubkey_x_coords, secp256k1_p)

    scores = (m1, m2, m3, m4, m5, m6)
    avg = round(sum(scores) / len(scores), 1)
    min_score = min(scores)

    if min_score < 40.0 or avg < 70.0:
        status: HealthStatus = "ANOMALIA"
        overall = min(avg, 69.9) if min_score < 40.0 else avg
    elif avg < 85.0 or min_score < 70.0:
        status = "ATENÇÃO"
        overall = avg
    else:
        status = "SAUDÁVEL"
        overall = avg

    recs = _build_recommendations(m1, m2, m3, m4, m5, m6, status)
    addr_summary = _build_address_summary(derived_pubkey_x_coords, sample_addresses)
    return WalletMetrics(
        m1_renyi_monobit=m1,
        m2_runs_autocorr=m2,
        m3_bip39_dispersion=m3,
        m4_scalar_edge=m4,
        m5_pubkey_naf=m5,
        m6_group_dispersion=m6,
        overall_score=round(overall, 1),
        status=status,
        recommendations=recs,
        address_summary=addr_summary,
    )


@dataclass(frozen=True)
class ZpubEntropyMetrics:
    """Saúde matemática pública derivada exclusivamente da ``zpub`` (M5/M6 + endereços)."""

    m5_pubkey_naf: float
    m6_group_dispersion: float
    overall_score: float
    status: HealthStatus
    address_summary: AddressScoreSummary


def evaluate_zpub_metrics(
    *,
    account_pubkey_x: int,
    chain_code: bytes,
    derived_pubkey_x_coords: list[int],
    secp256k1_p: int,
    sample_addresses: list[tuple[int, str, str]] | None = None,
) -> ZpubEntropyMetrics:
    """Calcula M5/M6 e resumo de saúde dos endereços públicos derivados da ``zpub``."""
    m5 = score_pubkey_naf(account_pubkey_x)
    m6 = score_group_dispersion(chain_code, derived_pubkey_x_coords, secp256k1_p)
    avg = round((m5 + m6) / 2.0, 1)
    min_score = min(m5, m6)
    if min_score < 40.0 or avg < 70.0:
        status: HealthStatus = "ANOMALIA"
        overall = min(avg, 69.9) if min_score < 40.0 else avg
    elif avg < 85.0 or min_score < 70.0:
        status = "ATENÇÃO"
        overall = avg
    else:
        status = "SAUDÁVEL"
        overall = avg

    summary = _build_address_summary(derived_pubkey_x_coords, sample_addresses)
    if summary is None:
        raise ValueError("Lista de coordenadas X derivadas não pode estar vazia.")
    return ZpubEntropyMetrics(
        m5_pubkey_naf=m5,
        m6_group_dispersion=m6,
        overall_score=round(overall, 1),
        status=status,
        address_summary=summary,
    )
