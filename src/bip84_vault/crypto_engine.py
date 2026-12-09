"""Motor criptográfico BIP39 / BIP32 / BIP84.

Responsável: agente ``crypto-engineer`` · Sprint 1 · Critérios CA-01, CA-02.
Oráculo de validação: ``vendor/iancoleman-bip39`` (skill ``bip39-oracle``).
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import struct
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from bip84_vault.wallet_metrics import (
    WalletMetrics,
    ZpubEntropyMetrics,
    evaluate_wallet_metrics,
    evaluate_zpub_metrics,
)

#: SHA-256 oficial da wordlist inglesa BIP39 (2048 palavras separadas por "\n").
WORDLIST_SHA256 = "2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda"
WORDLIST_SIZE = 2048
WORDLIST_PATH = Path(__file__).resolve().parent / "assets" / "bip39_english.txt"

VALID_WORD_COUNTS = (12, 24)


class WordlistIntegrityError(RuntimeError):
    """Falha de integridade SHA-256 ou tamanho inválido na wordlist BIP39."""


class WeakEntropyError(ValueError):
    """Buffer de entropia reprovado no teste de saúde (zeros, repetição ou baixa diversidade)."""


@dataclass(frozen=True)
class WordIndex:
    """Representação dual de uma palavra da seed (UI e ficha Cold)."""

    position: int  # 1..12 ou 1..24
    word: str
    index_1b: int  # 1..2048 (padrão comercial de chapas de aço)
    index_0b: int  # 0..2047 (índice real de 11 bits)
    bits: str  # "00000000000".."11111111111"

    @property
    def code_1b(self) -> str:
        """Código comercial de 4 dígitos com zeros à esquerda ('0001'..'2048')."""
        return f"{self.index_1b:04d}"

    @property
    def code_0b(self) -> str:
        """Código técnico 0-based de 4 dígitos ('0000'..'2047')."""
        return f"{self.index_0b:04d}"


@dataclass(frozen=True)
class Address:
    index: int
    path: str
    address: str
    pubkey: str = ""


@dataclass(frozen=True)
class WalletInfo:
    """Dados PÚBLICOS derivados da seed. Nunca contém material privado."""

    master_fingerprint: str
    derivation_path: str
    zpub: str
    xpub: str
    output_descriptor: str
    addresses: list[Address] = field(default_factory=list)


def load_wordlist(path: Path | None = None) -> list[str]:
    """Carrega ``assets/bip39_english.txt`` e valida o SHA-256 (BL-101)."""
    target = path if path is not None else WORDLIST_PATH
    if not target.is_file():
        raise WordlistIntegrityError(f"Wordlist BIP39 não encontrada em: {target}")

    raw_bytes = target.read_bytes()
    digest = hashlib.sha256(raw_bytes).hexdigest()
    if digest != WORDLIST_SHA256:
        raise WordlistIntegrityError(
            f"SHA-256 da wordlist inválido: esperado {WORDLIST_SHA256}, obtido {digest}"
        )

    words = raw_bytes.decode("utf-8").splitlines()
    if len(words) != WORDLIST_SIZE:
        raise WordlistIntegrityError(
            f"Contagem de palavras inválida: esperado {WORDLIST_SIZE}, obtido {len(words)}"
        )
    return words


def entropy_to_mnemonic(entropy: bytes) -> str:
    """Converte 16 bytes (128 bits) ou 32 bytes (256 bits) em mnemônico BIP39."""
    if not isinstance(entropy, (bytes, bytearray)) or len(entropy) not in (16, 32):
        raise ValueError("Entropia BIP39 deve ter exatamente 16 bytes (128b) ou 32 bytes (256b).")

    raw = bytes(entropy)
    words = load_wordlist()
    checksum_len = (len(raw) * 8) // 32  # 4 bits (12w) ou 8 bits (24w)
    digest_first_byte = hashlib.sha256(raw).digest()[0]

    ent_bits = "".join(f"{b:08b}" for b in raw)
    cs_bits = f"{digest_first_byte:08b}"[:checksum_len]
    bitstream = ent_bits + cs_bits

    word_count = len(bitstream) // 11
    selected = [words[int(bitstream[i * 11 : (i + 1) * 11], 2)] for i in range(word_count)]
    return " ".join(selected)


def _decode_mnemonic_entropy_and_indices(mnemonic: str) -> tuple[bytes, list[int]]:
    """Decodifica um mnemônico BIP39 validando wordlist e checksum."""
    norm = unicodedata.normalize("NFKD", mnemonic).strip()
    tokens = norm.split()
    if len(tokens) not in VALID_WORD_COUNTS:
        raise ValueError(f"Contagem de palavras inválida: {len(tokens)}")

    words = load_wordlist()
    word_to_idx = {w: idx for idx, w in enumerate(words)}
    try:
        indices = [word_to_idx[w] for w in tokens]
    except KeyError as exc:
        raise ValueError(f"Palavra fora da wordlist BIP39: {exc}") from exc

    bitstream = "".join(f"{idx:011b}" for idx in indices)
    checksum_len = len(tokens) // 3
    ent_bits = bitstream[:-checksum_len]
    cs_bits = bitstream[-checksum_len:]

    entropy = int(ent_bits, 2).to_bytes(len(ent_bits) // 8, "big")
    expected_cs = f"{hashlib.sha256(entropy).digest()[0]:08b}"[:checksum_len]
    if cs_bits != expected_cs:
        raise ValueError("Checksum BIP39 inválido.")
    return entropy, indices


def mnemonic_to_entropy(mnemonic: str) -> bytes:
    """Extrai o buffer de entropia bruta (16 ou 32 bytes) de um mnemônico BIP39 válido."""
    entropy, _ = _decode_mnemonic_entropy_and_indices(mnemonic)
    return entropy


def validate_mnemonic(mnemonic: str) -> bool:
    """Valida se o mnemônico possui 12 ou 24 palavras oficiais e checksum BIP39 íntegro."""
    try:
        _decode_mnemonic_entropy_and_indices(mnemonic)
        return True
    except ValueError:
        return False


def check_entropy_health(entropy: bytes) -> None:
    """Valida a qualidade estatística mínima do buffer de entropia (BL-109).

    Inspirado nos Continuous Health Tests (FIPS 140-3): rejeita buffers zerados,
    constantes, metades repetidas ou com baixa diversidade de bytes distintos.
    """
    if not isinstance(entropy, (bytes, bytearray)) or len(entropy) not in (16, 32):
        raise ValueError("Entropia BIP39 deve ter exatamente 16 bytes (128b) ou 32 bytes (256b).")

    raw = bytes(entropy)
    half = len(raw) // 2
    min_distinct = 8 if len(raw) == 16 else 14

    if len(set(raw)) < min_distinct:
        raise WeakEntropyError(
            f"Entropia rejeitada por baixa diversidade "
            f"({len(set(raw))} bytes distintos de {len(raw)})."
        )
    if raw[:half] == raw[half:]:
        raise WeakEntropyError("Entropia rejeitada por repetição simétrica de blocos.")


def build_multimodal_entropy(signals: dict[str, str]) -> tuple[bytes, str]:
    """Combina sinais locais e respostas pessoais em um resumo SHA-256 de 32 bytes (BL-501)."""
    ordered = "|".join(f"{k}={signals.get(k, '').strip()}" for k in sorted(signals))
    if not ordered.replace("|", "").replace("=", ""):
        raise ValueError("Forneça ao menos um sinal para compor a entropia multimodal.")
    digest = hashlib.sha256(ordered.encode("utf-8")).digest()
    return digest, digest.hex()


def generate_mnemonic(
    words: int = 12,
    extra_entropy: bytes | None = None,
    *,
    unique_words: bool = True,
) -> str:
    """Gera mnemônico via CSPRNG (``secrets``), opcionalmente misturado via SHA-256
    com entropia física do usuário (BL-102 / BL-109).

    Quando ``unique_words=True`` (padrão), garante via rejection sampling que o
    buffer passe no ``check_entropy_health`` e que todas as 12 ou 24 palavras
    sejam 100% distintas entre si (sem códigos 0001-2048 duplicados).
    """
    if words not in VALID_WORD_COUNTS:
        raise ValueError(f"Número de palavras inválido ({words}); use 12 ou 24.")

    if extra_entropy is not None:
        if not isinstance(extra_entropy, (bytes, bytearray)) or len(extra_entropy) == 0:
            raise ValueError("extra_entropy deve ser um objeto bytes não vazio.")
        if len(extra_entropy) < 8 or len(set(extra_entropy)) < 4:
            raise WeakEntropyError(
                "Entropia extra muito curta ou repetitiva (mínimo 8 bytes e 4 símbolos distintos)."
            )

    entropy_bytes = 16 if words == 12 else 32
    for attempt in range(64):
        os_entropy = secrets.token_bytes(entropy_bytes)
        if extra_entropy is not None:
            mixed = hashlib.sha256(
                os_entropy + bytes(extra_entropy) + attempt.to_bytes(2, "big")
            ).digest()
            final_entropy = bytes(
                a ^ b for a, b in zip(os_entropy, mixed[:entropy_bytes], strict=True)
            )
        else:
            final_entropy = os_entropy

        check_entropy_health(final_entropy)
        mnemonic = entropy_to_mnemonic(final_entropy)
        if not unique_words or len(set(mnemonic.split())) == words:
            return mnemonic

    raise WeakEntropyError("Falha ao obter mnemônico com palavras únicas após 64 tentativas.")


def word_indices(mnemonic: str) -> list[WordIndex]:
    """Converte o mnemônico em tabela posição/palavra/índices/binário (BL-105)."""
    if not validate_mnemonic(mnemonic):
        raise ValueError("Mnemônico BIP39 inválido para conversão em tabela de índices.")

    tokens = unicodedata.normalize("NFKD", mnemonic).strip().split()
    words = load_wordlist()
    word_to_idx = {w: idx for idx, w in enumerate(words)}

    table: list[WordIndex] = []
    for pos, token in enumerate(tokens, start=1):
        idx_0b = word_to_idx[token]
        idx_1b = idx_0b + 1
        table.append(
            WordIndex(
                position=pos,
                word=token,
                index_1b=idx_1b,
                index_0b=idx_0b,
                bits=f"{idx_0b:011b}",
            )
        )
    return table


def mnemonic_from_indices(indices_1b: list[int | str]) -> str:
    """Recupera o mnemônico a partir dos índices ``0001–2048`` validando checksum (BL-106)."""
    if len(indices_1b) not in VALID_WORD_COUNTS:
        raise ValueError(f"Quantidade de índices inválida ({len(indices_1b)}); esperado 12 ou 24.")

    words = load_wordlist()
    recovered: list[str] = []
    for pos, raw_idx in enumerate(indices_1b, start=1):
        try:
            idx = int(str(raw_idx).strip(), 10)
        except ValueError as exc:
            raise ValueError(f"Posição {pos}: índice não numérico ({raw_idx!r}).") from exc
        if not (1 <= idx <= WORDLIST_SIZE):
            raise ValueError(f"Posição {pos}: índice {idx} fora da faixa permitida (0001..2048).")
        recovered.append(words[idx - 1])

    candidate = " ".join(recovered)
    if not validate_mnemonic(candidate):
        raise ValueError("Checksum BIP39 inválido para a sequência de índices informada.")
    return candidate


# ---------------------------------------------------------------------------
# Primitivas secp256k1 / BIP32 / SLIP-132 / Bech32 (BIP173) — puro Python stdlib
# ---------------------------------------------------------------------------
_SECP256K1_P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
_SECP256K1_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
_SECP256K1_G = (
    0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
    0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8,
)
_BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_BECH32_CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
_BECH32_GEN = (0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3)
_HARDENED = 0x80000000
_XPUB_VERSION = bytes.fromhex("0488b21e")  # BIP32 mainnet xpub
_ZPUB_VERSION = bytes.fromhex("04b24746")  # SLIP-132 mainnet P2WPKH zpub
_ZPRV_VERSION = bytes.fromhex("04b2430c")  # SLIP-132 mainnet P2WPKH zprv
_PRIVATE_EXT_VERSIONS = frozenset(
    {
        bytes.fromhex("0488ade4"),  # xprv
        bytes.fromhex("049d7878"),  # yprv
        _ZPRV_VERSION,  # zprv
        bytes.fromhex("04358394"),  # tprv
        bytes.fromhex("044a4e28"),  # uprv
        bytes.fromhex("045f18bc"),  # vprv
    }
)


def _point_add(
    p1: tuple[int, int] | None,
    p2: tuple[int, int] | None,
) -> tuple[int, int] | None:
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2 and y1 != y2:
        return None
    if x1 == x2:
        lam = (3 * x1 * x1 * pow(2 * y1, -1, _SECP256K1_P)) % _SECP256K1_P
    else:
        lam = ((y2 - y1) * pow(x2 - x1, -1, _SECP256K1_P)) % _SECP256K1_P
    x3 = (lam * lam - x1 - x2) % _SECP256K1_P
    y3 = (lam * (x1 - x3) - y1) % _SECP256K1_P
    return (x3, y3)


def _point_mul(k: int, pt: tuple[int, int] = _SECP256K1_G) -> tuple[int, int]:
    result: tuple[int, int] | None = None
    addend: tuple[int, int] | None = pt
    scalar = k
    while scalar:
        if scalar & 1:
            result = _point_add(result, addend)
        addend = _point_add(addend, addend)
        scalar >>= 1
    if result is None:  # pragma: no cover
        raise ValueError("Ponto no infinito inválido na derivação secp256k1.")
    return result


def _serialize_pubkey(pt: tuple[int, int]) -> bytes:
    x, y = pt
    prefix = b"\x02" if (y % 2 == 0) else b"\x03"
    return prefix + x.to_bytes(32, "big")


def _hash160(data: bytes) -> bytes:
    return hashlib.new("ripemd160", hashlib.sha256(data).digest()).digest()


def _b58check_encode(payload: bytes) -> str:
    checksum = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    raw = payload + checksum
    num = int.from_bytes(raw, "big")
    encoded: list[str] = []
    while num > 0:
        num, rem = divmod(num, 58)
        encoded.append(_BASE58_ALPHABET[rem])
    leading_zeros = len(raw) - len(raw.lstrip(b"\x00"))
    return ("1" * leading_zeros) + "".join(reversed(encoded))


def _b58check_decode(text: str) -> bytes:
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("Chave Base58Check vazia.")
    num = 0
    for ch in cleaned:
        idx = _BASE58_ALPHABET.find(ch)
        if idx < 0:
            raise ValueError(f"Caractere Base58 inválido: {ch!r}.")
        num = num * 58 + idx
    raw_body = num.to_bytes((num.bit_length() + 7) // 8, "big") if num else b""
    leading_zeros = len(cleaned) - len(cleaned.lstrip("1"))
    raw = (b"\x00" * leading_zeros) + raw_body
    if len(raw) < 4:
        raise ValueError("Dados Base58Check truncados.")
    payload, checksum = raw[:-4], raw[-4:]
    expected = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    if checksum != expected:
        raise ValueError("Checksum Base58Check inválido.")
    return payload


def _decompress_pubkey(pubkey: bytes) -> tuple[int, int]:
    if len(pubkey) != 33 or pubkey[0] not in (2, 3):
        raise ValueError("Chave pública comprimida inválida (esperado 33 bytes com prefixo 02/03).")
    x = int.from_bytes(pubkey[1:], "big")
    if x == 0 or x >= _SECP256K1_P:
        raise ValueError("Coordenada X da chave pública fora da curva secp256k1.")
    y_sq = (pow(x, 3, _SECP256K1_P) + 7) % _SECP256K1_P
    y = pow(y_sq, (_SECP256K1_P + 1) // 4, _SECP256K1_P)
    if (y * y) % _SECP256K1_P != y_sq:
        raise ValueError("Ponto não pertence à curva secp256k1.")
    if (y & 1) != (pubkey[0] - 2):
        y = _SECP256K1_P - y
    return x, y


def _bech32_polymod(values: list[int]) -> int:
    chk = 1
    for val in values:
        top = chk >> 25
        chk = ((chk & 0x1FFFFFF) << 5) ^ val
        for i in range(5):
            if (top >> i) & 1:
                chk ^= _BECH32_GEN[i]
    return chk


def _convertbits(data: bytes, frombits: int, tobits: int, pad: bool = True) -> list[int]:
    acc = 0
    bits = 0
    ret: list[int] = []
    maxv = (1 << tobits) - 1
    max_acc = (1 << (frombits + tobits - 1)) - 1
    for value in data:
        acc = ((acc << frombits) | value) & max_acc
        bits += frombits
        while bits >= tobits:
            bits -= tobits
            ret.append((acc >> bits) & maxv)
    if pad and bits:
        ret.append((acc << (tobits - bits)) & maxv)
    return ret


def _encode_p2wpkh_address(pubkey_bytes: bytes, hrp: str = "bc") -> str:
    witprog = _hash160(pubkey_bytes)
    data = [0] + _convertbits(witprog, 8, 5, pad=True)
    hrp_exp = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]
    polymod = _bech32_polymod(hrp_exp + data + [0, 0, 0, 0, 0, 0]) ^ 1
    checksum = [(polymod >> (5 * (5 - i))) & 31 for i in range(6)]
    return hrp + "1" + "".join(_BECH32_CHARSET[d] for d in (data + checksum))


def _ckd_priv(k_par: int, c_par: bytes, index: int) -> tuple[int, bytes]:
    if index >= _HARDENED:
        data = b"\x00" + k_par.to_bytes(32, "big") + struct.pack(">I", index)
    else:
        data = _serialize_pubkey(_point_mul(k_par)) + struct.pack(">I", index)
    digest = hmac.new(c_par, data, hashlib.sha512).digest()
    il = int.from_bytes(digest[:32], "big")
    ir = digest[32:]
    child_k = (il + k_par) % _SECP256K1_N
    if il >= _SECP256K1_N or child_k == 0:  # pragma: no cover
        raise ValueError("Chave derivada BIP32 inválida.")
    return child_k, ir


def _ckd_pub(pub_par: bytes, c_par: bytes, index: int) -> tuple[bytes, bytes]:
    if index < 0 or index >= _HARDENED:
        raise ValueError("Derivação pública BIP32 não suporta índices hardened.")
    data = pub_par + struct.pack(">I", index)
    digest = hmac.new(c_par, data, hashlib.sha512).digest()
    il = int.from_bytes(digest[:32], "big")
    ir = digest[32:]
    if il >= _SECP256K1_N:  # pragma: no cover
        raise ValueError("Chave pública derivada BIP32 inválida.")
    child_pt = _point_add(_point_mul(il), _decompress_pubkey(pub_par))
    if child_pt is None:  # pragma: no cover
        raise ValueError("Ponto derivado no infinito.")
    return _serialize_pubkey(child_pt), ir


@dataclass(frozen=True)
class ZpubInfo:
    """Metadados públicos extraídos de uma chave estendida ``zpub`` (SLIP-132)."""

    depth: int
    parent_fingerprint: str
    child_number: int
    chain_code: bytes
    pubkey: bytes
    zpub_fingerprint: str


def parse_zpub(zpub: str) -> ZpubInfo:
    """Decodifica e valida uma chave pública estendida ``zpub`` (SLIP-132 ``0x04b24746``)."""
    payload = _b58check_decode(zpub)
    if len(payload) != 78:
        raise ValueError(
            f"Tamanho inválido para chave estendida ({len(payload)} bytes; esperado 78)."
        )
    version = payload[:4]
    if version in _PRIVATE_EXT_VERSIONS:
        raise ValueError(
            "Chave estendida privada (xprv/yprv/zprv) não é permitida; informe apenas zpub pública."
        )
    if version != _ZPUB_VERSION:
        raise ValueError("Versão de chave estendida inválida: esperado zpub SLIP-132 (0x04b24746).")
    depth = payload[4]
    parent_fp = payload[5:9].hex()
    child_number = struct.unpack(">I", payload[9:13])[0]
    chain_code = payload[13:45]
    pubkey = payload[45:78]
    _decompress_pubkey(pubkey)
    return ZpubInfo(
        depth=depth,
        parent_fingerprint=parent_fp,
        child_number=child_number,
        chain_code=chain_code,
        pubkey=pubkey,
        zpub_fingerprint=_hash160(pubkey)[:4].hex(),
    )


def derive_addresses_from_zpub(
    zpub: str,
    branch: int = 0,
    count: int = 20,
    start_index: int = 0,
) -> list[Address]:
    """Deriva endereços BIP84 ``bc1q...`` apenas da ``zpub`` (sem chave privada, BL-1901)."""
    if branch not in (0, 1):
        raise ValueError("branch deve ser 0 (recebimento) ou 1 (troco).")
    if count < 1:
        raise ValueError("count deve ser >= 1.")
    if start_index < 0:
        raise ValueError("start_index deve ser >= 0.")

    info = parse_zpub(zpub)
    pub_branch, c_branch = _ckd_pub(info.pubkey, info.chain_code, branch)
    addresses: list[Address] = []
    for idx in range(start_index, start_index + count):
        pub_addr, _ = _ckd_pub(pub_branch, c_branch, idx)
        addresses.append(
            Address(
                index=idx,
                path=f"m/84'/0'/0'/{branch}/{idx}",
                address=_encode_p2wpkh_address(pub_addr),
                pubkey=pub_addr.hex(),
            )
        )
    return addresses


def derive_zpub_addresses_with_metrics(
    zpub: str,
    count_per_branch: int = 50,
) -> tuple[ZpubInfo, list[Address], list[Address], ZpubEntropyMetrics]:
    """Deriva ``count_per_branch`` endereços de recebimento/troco e calcula entropia pública."""
    if count_per_branch < 1:
        raise ValueError("count_per_branch deve ser >= 1.")
    info = parse_zpub(zpub)
    recv = derive_addresses_from_zpub(zpub, branch=0, count=count_per_branch)
    chg = derive_addresses_from_zpub(zpub, branch=1, count=count_per_branch)
    derived_x = [int(a.pubkey[2:], 16) for a in (*recv, *chg)]
    sample_addrs = [(a.index, a.path, a.address) for a in recv[:10]]
    metrics = evaluate_zpub_metrics(
        account_pubkey_x=int.from_bytes(info.pubkey[1:], "big"),
        chain_code=info.chain_code,
        derived_pubkey_x_coords=derived_x,
        secp256k1_p=_SECP256K1_P,
        sample_addresses=sample_addrs,
    )
    return info, recv, chg, metrics


def _serialize_ext_pubkey(
    version: bytes,
    depth: int,
    parent_fingerprint: bytes,
    child_number: int,
    chain_code: bytes,
    pubkey: bytes,
) -> str:
    payload = (
        version
        + bytes([depth])
        + parent_fingerprint
        + struct.pack(">I", child_number)
        + chain_code
        + pubkey
    )
    return _b58check_encode(payload)


def _derive_bip84_account(mnemonic: str, passphrase: str = "") -> tuple[str, bytes, int, bytes]:
    if not validate_mnemonic(mnemonic):
        raise ValueError("Mnemônico BIP39 inválido (palavras ou checksum incorretos).")

    norm_mnemonic = " ".join(unicodedata.normalize("NFKD", mnemonic).strip().split())
    norm_passphrase = unicodedata.normalize("NFKD", passphrase)

    seed = hashlib.pbkdf2_hmac(
        "sha512",
        norm_mnemonic.encode("utf-8"),
        ("mnemonic" + norm_passphrase).encode("utf-8"),
        2048,
    )

    master = hmac.new(b"Bitcoin seed", seed, hashlib.sha512).digest()
    k = int.from_bytes(master[:32], "big")
    c = master[32:]
    master_pub = _serialize_pubkey(_point_mul(k))
    master_fp = _hash160(master_pub)[:4].hex()

    # Derivação da conta BIP84: m / 84' / 0' / 0'
    account_steps = (84 | _HARDENED, 0 | _HARDENED, 0 | _HARDENED)
    parent_fp = b"\x00\x00\x00\x00"
    for step in account_steps:
        parent_fp = _hash160(_serialize_pubkey(_point_mul(k)))[:4]
        k, c = _ckd_priv(k, c, step)

    return master_fp, parent_fp, k, c


def derive_account_zprv(mnemonic: str, passphrase: str = "") -> str:
    """Deriva a chave estendida privada ``zprv`` da conta ``m/84'/0'/0'`` (uso Cold)."""
    _, parent_fp, k, c = _derive_bip84_account(mnemonic, passphrase)
    return _serialize_ext_pubkey(
        _ZPRV_VERSION, 3, parent_fp, 0 | _HARDENED, c, b"\x00" + k.to_bytes(32, "big")
    )


def _derive_bip84_with_internals(
    mnemonic: str,
    passphrase: str = "",
    n_addresses: int = 10,
    n_metric_addresses: int | None = None,
) -> tuple[WalletInfo, int, int, bytes, list[int]]:
    if n_addresses < 1:
        raise ValueError("n_addresses deve ser >= 1.")

    total_derived = max(n_addresses, n_metric_addresses or n_addresses)
    master_fp, parent_fp, k, c = _derive_bip84_account(mnemonic, passphrase)

    account_pt = _point_mul(k)
    account_pub = _serialize_pubkey(account_pt)
    zpub = _serialize_ext_pubkey(_ZPUB_VERSION, 3, parent_fp, 0 | _HARDENED, c, account_pub)
    xpub = _serialize_ext_pubkey(_XPUB_VERSION, 3, parent_fp, 0 | _HARDENED, c, account_pub)

    # Branch externo (recebimento): m/84'/0'/0'/0/i
    k_ext, c_ext = _ckd_priv(k, c, 0)
    addresses: list[Address] = []
    derived_x_coords: list[int] = []
    for idx in range(total_derived):
        k_addr, _ = _ckd_priv(k_ext, c_ext, idx)
        addr_pt = _point_mul(k_addr)
        derived_x_coords.append(addr_pt[0])
        if idx < n_addresses:
            pub_addr = _serialize_pubkey(addr_pt)
            addresses.append(
                Address(
                    index=idx,
                    path=f"m/84'/0'/0'/0/{idx}",
                    address=_encode_p2wpkh_address(pub_addr),
                    pubkey=pub_addr.hex(),
                )
            )

    descriptor = f"wpkh([{master_fp}/84'/0'/0']{xpub}/0/*)"
    wallet = WalletInfo(
        master_fingerprint=master_fp,
        derivation_path="m/84'/0'/0'",
        zpub=zpub,
        xpub=xpub,
        output_descriptor=descriptor,
        addresses=addresses,
    )
    return wallet, k, account_pt[0], c, derived_x_coords


def derive_bip84(mnemonic: str, passphrase: str = "", n_addresses: int = 10) -> WalletInfo:
    """Deriva fingerprint, zpub, descriptor e endereços ``m/84'/0'/0'/0/i`` (BL-103/BL-104)."""
    wallet, _, _, _, _ = _derive_bip84_with_internals(mnemonic, passphrase, n_addresses)
    return wallet


def derive_bip84_with_metrics(
    mnemonic: str,
    passphrase: str = "",
    n_addresses: int = 10,
    n_metric_addresses: int = 100,
) -> tuple[WalletInfo, WalletMetrics]:
    """Deriva ``WalletInfo`` e calcula as 6 métricas matemáticas (100 endereços por padrão)."""
    entropy, indices_0b = _decode_mnemonic_entropy_and_indices(mnemonic)
    wallet, k, account_x, chain_code, derived_x_coords = _derive_bip84_with_internals(
        mnemonic,
        passphrase,
        n_addresses,
        n_metric_addresses=n_metric_addresses,
    )
    sample_addrs = [(a.index, a.path, a.address) for a in wallet.addresses]
    metrics = evaluate_wallet_metrics(
        entropy=entropy,
        indices_0b=indices_0b,
        account_scalar_k=k,
        account_pubkey_x=account_x,
        chain_code=chain_code,
        derived_pubkey_x_coords=derived_x_coords,
        secp256k1_n=_SECP256K1_N,
        secp256k1_p=_SECP256K1_P,
        sample_addresses=sample_addrs,
    )
    return wallet, metrics


_DEMO_MNEMONIC = "abandon " * 11 + "about"


def run_demo_cli(argv: list[str] | None = None) -> int:
    """CLI de demonstração do Sprint 1 (BL-108).

    Opera exclusivamente com o vetor público oficial ``abandon ... about`` e
    recusa qualquer tentativa de passar seeds reais via argumentos de CLI.
    """
    args = list(sys.argv[1:] if argv is None else argv)
    if args != ["--demo"]:
        print(
            "Uso permitido: python -m bip84_vault.crypto_engine --demo\n"
            "Por segurança, este CLI aceita apenas '--demo' (vetor público BIP39).",
            file=sys.stderr,
        )
        return 2

    wallet = derive_bip84(_DEMO_MNEMONIC, passphrase="", n_addresses=5)
    print("=== [1/2] BIP84 Offline Vault — Oráculo Estático (CA-01 / CA-02) ===")
    print(f"Master Fingerprint : [{wallet.master_fingerprint}]")
    print(f"Derivation Path    : {wallet.derivation_path}")
    print(f"Account zpub       : {wallet.zpub}")
    print(f"Output Descriptor  : {wallet.output_descriptor}")
    print("\n--- Receiving Addresses (m/84'/0'/0'/0/0..4) ---")
    for addr in wallet.addresses:
        print(f"  {addr.path}: {addr.address}")

    live_mnemonic = generate_mnemonic(12)
    live_wallet = derive_bip84(live_mnemonic, passphrase="", n_addresses=5)
    live_table = word_indices(live_mnemonic)
    unique_count = len({row.word for row in live_table})
    print(
        f"\n=== [2/2] Simulação CSPRNG com Guarda BL-109 Ativa "
        f"({unique_count}/12 palavras únicas) ==="
    )
    print(f"Master Fingerprint : [{live_wallet.master_fingerprint}]")
    print(f"Derivation Path    : {live_wallet.derivation_path}")
    print(f"Account zpub       : {live_wallet.zpub}")
    print(f"Output Descriptor  : {live_wallet.output_descriptor}")
    print("\n--- Dual Table (CSPRNG Live Wallet) ---")
    for row in live_table:
        print(
            f"  #{row.position:02d} | {row.word:<10} | 1-based={row.code_1b} "
            f"| 0-based={row.code_0b} | bits={row.bits}"
        )
    print("\n--- Receiving Addresses (CSPRNG Live Wallet m/84'/0'/0'/0/0..4) ---")
    for addr in live_wallet.addresses:
        print(f"  {addr.path}: {addr.address}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(run_demo_cli())
