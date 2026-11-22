"""Teste de sanidade do backup (validação de transcrição).

Responsável: agente ``ui-engineer`` · Sprint 3 · Critério CA-04.
Lógica pura e testável; a UI apenas apresenta o modal.
"""

from __future__ import annotations

CHALLENGE_SIZE = 3


def challenge_positions(word_count: int, k: int = CHALLENGE_SIZE) -> list[int]:
    """Sorteia ``k`` posições distintas (1-based) via ``secrets.SystemRandom`` (BL-303)."""
    raise NotImplementedError("BL-303")


def verify_answers(mnemonic: str, answers: dict[int, str]) -> bool:
    """Aceita palavra OU índice ``0001–2048`` para cada posição sorteada (BL-303)."""
    raise NotImplementedError("BL-303")
