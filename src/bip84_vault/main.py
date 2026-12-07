"""Ponto de entrada: ``python -m bip84_vault`` ou ``bip84-vault``.

Usa GTK4 + libadwaita como interface padrão (ADR-0003). Passe ``--legacy-tk``
para abrir a interface legada em Tkinter durante a transição.
"""

from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    if "--legacy-tk" in args:
        from .ui_main import run_app

        return run_app()

    try:
        from .ui.app import run_gtk_app
    except (ImportError, ValueError) as exc:
        print(
            "[bip84-vault] GTK4 + libadwaita não disponíveis neste ambiente "
            f"({exc}).\n"
            "  Instale no Ubuntu/Linux Mint:\n"
            "    sudo apt install -y python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1\n"
            "  Ou execute temporariamente com: bip84-vault --legacy-tk",
            file=sys.stderr,
        )
        return 1

    gtk_argv = [sys.argv[0], *args]
    return run_gtk_app(gtk_argv)


if __name__ == "__main__":
    sys.exit(main())
