"""Componente Tkinter Canvas para gráfico radar hexagonal de 6 métricas."""

from __future__ import annotations

import math
from typing import Any

from bip84_vault.wallet_metrics import HealthStatus, WalletMetrics

_STATUS_COLORS: dict[HealthStatus, str] = {
    "SAUDÁVEL": "#22c55e",
    "ATENÇÃO": "#f59e0b",
    "ANOMALIA": "#ef4444",
}


class RadarChartCanvas:
    """Gráfico radar hexagonal em Dark Mode desenhado nativamente em ``tk.Canvas``."""

    def __init__(
        self,
        tk_module: Any,
        parent: Any,
        *,
        width: int = 230,
        height: int = 210,
        bg: str = "#111827",
        fg: str = "#e5e7eb",
        muted: str = "#94a3b8",
        grid_color: str = "#334155",
        font: tuple[str, int] = ("DejaVu Sans Mono", 8),
        bold_font: tuple[str, int, str] = ("DejaVu Sans Mono", 8, "bold"),
    ) -> None:
        self.width = width
        self.height = height
        self.bg = bg
        self.fg = fg
        self.muted = muted
        self.grid_color = grid_color
        self.font = font
        self.bold_font = bold_font

        self.canvas = tk_module.Canvas(
            parent,
            width=width,
            height=height,
            bg=bg,
            highlightthickness=1,
            highlightbackground=grid_color,
        )
        self.set_metrics(None)

    def pack(self, **kwargs: Any) -> None:
        self.canvas.pack(**kwargs)

    def set_metrics(self, metrics: WalletMetrics | None) -> None:
        c = self.canvas
        c.delete("all")
        cx = self.width / 2.0
        cy = self.height / 2.0 + 4.0
        radius = min(self.width, self.height) * 0.31

        if metrics is None:
            c.create_text(
                cx,
                self.height / 2.0,
                text="[Radar 6 Métricas]\nGere uma carteira",
                fill=self.muted,
                font=self.font,
                justify="center",
            )
            return

        axes = metrics.axes
        n_axes = len(axes)
        angles = [(-math.pi / 2.0) + (2.0 * math.pi * i / n_axes) for i in range(n_axes)]

        # Grade hexagonal concêntrica (25%, 50%, 75%, 100%)
        for frac in (0.25, 0.50, 0.75, 1.00):
            pts: list[float] = []
            for ang in angles:
                pts.extend([cx + radius * frac * math.cos(ang), cy + radius * frac * math.sin(ang)])
            c.create_polygon(pts, outline=self.grid_color, fill="", width=1)

        # Eixos radiais
        for ang in angles:
            c.create_line(
                cx,
                cy,
                cx + radius * math.cos(ang),
                cy + radius * math.sin(ang),
                fill=self.grid_color,
                width=1,
            )

        # Polígono dos scores
        color = _STATUS_COLORS.get(metrics.status, "#22c55e")
        poly_pts: list[float] = []
        vertex_coords: list[tuple[float, float]] = []
        for (label, score), ang in zip(axes, angles, strict=True):
            r = radius * max(0.05, min(1.0, score / 100.0))
            vx = cx + r * math.cos(ang)
            vy = cy + r * math.sin(ang)
            poly_pts.extend([vx, vy])
            vertex_coords.append((vx, vy))

            # Rótulo + valor fora do hexágono
            lx = cx + (radius + 24.0) * math.cos(ang)
            ly = cy + (radius + 20.0) * math.sin(ang)
            c.create_text(
                lx,
                ly,
                text=f"{label}\n{score:.0f}",
                fill=self.fg if score >= 70.0 else "#f87171",
                font=self.bold_font,
                justify="center",
            )

        c.create_polygon(
            poly_pts,
            outline=color,
            fill=color,
            stipple="gray25",
            width=2,
        )
        for vx, vy in vertex_coords:
            c.create_oval(vx - 3, vy - 3, vx + 3, vy + 3, fill=color, outline=self.bg, width=1)
