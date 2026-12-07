"""Gráfico radar hexagonal de 6 métricas renderizado em Cairo vetorial (GTK4)."""

from __future__ import annotations

import math
from typing import Any

from bip84_vault.ui._gtk import Gtk
from bip84_vault.wallet_metrics import HealthStatus, WalletMetrics

_STATUS_RGB: dict[HealthStatus, tuple[float, float, float]] = {
    "SAUDÁVEL": (0.133, 0.773, 0.369),  # #22c55e
    "ATENÇÃO": (0.961, 0.620, 0.043),  # #f59e0b
    "ANOMALIA": (0.937, 0.267, 0.267),  # #ef4444
}


class RadarCanvas(Gtk.DrawingArea):
    """Gráfico radar hexagonal em Dark Mode com antialiasing vetorial via Cairo."""

    def __init__(self, width: int = 240, height: int = 220) -> None:
        super().__init__()
        self._metrics: WalletMetrics | None = None
        self.set_content_width(width)
        self.set_content_height(height)
        self.set_hexpand(False)
        self.set_vexpand(False)
        self.set_draw_func(self._on_draw)

    def set_metrics(self, metrics: WalletMetrics | None) -> None:
        self._metrics = metrics
        self.queue_draw()

    def _on_draw(self, _area: Gtk.DrawingArea, cr: Any, width: int, height: int) -> None:
        # Fundo escuro arredondado
        cr.set_source_rgb(0.067, 0.094, 0.153)  # #111827
        cr.rectangle(0, 0, width, height)
        cr.fill()

        # Borda sutil
        cr.set_source_rgb(0.200, 0.255, 0.333)  # #334155
        cr.set_line_width(1.0)
        cr.rectangle(0.5, 0.5, width - 1.0, height - 1.0)
        cr.stroke()

        cx = width / 2.0
        cy = height / 2.0 + 4.0
        radius = min(width, height) * 0.30

        cr.select_font_face("DejaVu Sans Mono", 0, 0)

        if self._metrics is None:
            cr.set_source_rgb(0.580, 0.639, 0.722)  # #94a3b8
            cr.set_font_size(10.5)
            self._draw_centered_lines(
                cr, cx, height / 2.0, ["[Radar 6 Métricas]", "Gere uma carteira"]
            )
            return

        axes = self._metrics.axes
        n_axes = len(axes)
        angles = [(-math.pi / 2.0) + (2.0 * math.pi * i / n_axes) for i in range(n_axes)]

        # Grade hexagonal concêntrica (25%, 50%, 75%, 100%)
        cr.set_source_rgb(0.200, 0.255, 0.333)
        cr.set_line_width(1.0)
        for frac in (0.25, 0.50, 0.75, 1.00):
            for idx, ang in enumerate(angles):
                px = cx + radius * frac * math.cos(ang)
                py = cy + radius * frac * math.sin(ang)
                if idx == 0:
                    cr.move_to(px, py)
                else:
                    cr.line_to(px, py)
            cr.close_path()
            cr.stroke()

        # Eixos radiais
        for ang in angles:
            cr.move_to(cx, cy)
            cr.line_to(cx + radius * math.cos(ang), cy + radius * math.sin(ang))
            cr.stroke()

        # Polígono de scores
        r_col, g_col, b_col = _STATUS_RGB.get(self._metrics.status, (0.133, 0.773, 0.369))
        vertices: list[tuple[float, float]] = []
        for (_label, score), ang in zip(axes, angles, strict=True):
            dist = radius * max(0.05, min(1.0, score / 100.0))
            vertices.append((cx + dist * math.cos(ang), cy + dist * math.sin(ang)))

        # Preenchimento translúcido
        for idx, (vx, vy) in enumerate(vertices):
            if idx == 0:
                cr.move_to(vx, vy)
            else:
                cr.line_to(vx, vy)
        cr.close_path()
        cr.set_source_rgba(r_col, g_col, b_col, 0.28)
        cr.fill_preserve()

        # Contorno do polígono
        cr.set_source_rgb(r_col, g_col, b_col)
        cr.set_line_width(2.0)
        cr.stroke()

        # Vértices circulares
        for vx, vy in vertices:
            cr.arc(vx, vy, 3.5, 0, 2.0 * math.pi)
            cr.set_source_rgb(r_col, g_col, b_col)
            cr.fill_preserve()
            cr.set_source_rgb(0.067, 0.094, 0.153)
            cr.set_line_width(1.0)
            cr.stroke()

        # Rótulos + notas fora do hexágono
        cr.select_font_face("DejaVu Sans Mono", 0, 1)  # bold
        cr.set_font_size(9.5)
        for (label, score), ang in zip(axes, angles, strict=True):
            lx = cx + (radius + 27.0) * math.cos(ang)
            ly = cy + (radius + 22.0) * math.sin(ang)
            if score >= 70.0:
                cr.set_source_rgb(0.898, 0.906, 0.922)  # #e5e7eb
            else:
                cr.set_source_rgb(0.973, 0.443, 0.443)  # #f87171
            self._draw_centered_lines(cr, lx, ly, [label, f"{score:.0f}"], line_height=11.0)

    @staticmethod
    def _draw_centered_lines(
        cr: Any, cx: float, cy: float, lines: list[str], line_height: float = 14.0
    ) -> None:
        total_h = line_height * len(lines)
        start_y = cy - total_h / 2.0 + line_height * 0.75
        for idx, text in enumerate(lines):
            ext = cr.text_extents(text)
            tx = cx - (ext.width / 2.0 + ext.x_bearing)
            ty = start_y + idx * line_height
            cr.move_to(tx, ty)
            cr.show_text(text)
