"""Teste de sanidade do backup (validação de transcrição).

Responsável: agente ``ui-engineer`` · Sprint 3 · Critério CA-04.
Lógica pura e testável; a UI apenas apresenta o modal.
"""

from __future__ import annotations

import secrets

from .crypto_engine import word_indices

CHALLENGE_SIZE = 3


def challenge_positions(word_count: int, k: int = CHALLENGE_SIZE) -> list[int]:
    """Sorteia ``k`` posições distintas (1-based) via ``secrets.SystemRandom`` (BL-303)."""
    if k <= 0 or word_count < k:
        raise ValueError(f"word_count ({word_count}) deve ser >= k ({k}) > 0.")
    return sorted(secrets.SystemRandom().sample(range(1, word_count + 1), k))


def verify_answers(mnemonic: str, answers: dict[int, str]) -> bool:
    """Aceita palavra OU índice ``0001–2048`` para cada posição sorteada (BL-303)."""
    if not answers:
        return False
    table = word_indices(mnemonic)
    for pos, raw_answer in answers.items():
        if not (1 <= pos <= len(table)):
            return False
        entry = table[pos - 1]
        ans = raw_answer.strip().lower()
        if ans == entry.word:
            continue
        if ans.isdigit() and int(ans) == entry.index_1b:
            continue
        return False
    return True
