"""Ponto de entrada: ``python -m bip84_vault`` ou ``bip84-vault``."""

from __future__ import annotations

import sys


def main() -> int:
    from .ui_main import run_app

    return run_app()


if __name__ == "__main__":
    sys.exit(main())
