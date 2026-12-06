"""Mini rasterizador RGB e codificador PNG 100% Python stdlib (zero dependências)."""

from __future__ import annotations

import struct
import zlib

# Fonte bitmap 3x5 compacta (cada caractere = 5 linhas de 3 bits)
_FONT_3X5: dict[str, tuple[int, int, int, int, int]] = {
    "0": (7, 5, 5, 5, 7),
    "1": (2, 6, 2, 2, 7),
    "2": (7, 1, 7, 4, 7),
    "3": (7, 1, 7, 1, 7),
    "4": (5, 5, 7, 1, 1),
    "5": (7, 4, 7, 1, 7),
    "6": (7, 4, 7, 5, 7),
    "7": (7, 1, 1, 1, 1),
    "8": (7, 5, 7, 5, 7),
    "9": (7, 5, 7, 1, 7),
    "A": (2, 5, 7, 5, 5),
    "B": (6, 5, 6, 5, 6),
    "C": (7, 4, 4, 4, 7),
    "D": (6, 5, 5, 5, 6),
    "E": (7, 4, 6, 4, 7),
    "F": (7, 4, 6, 4, 4),
    "G": (7, 4, 5, 5, 7),
    "H": (5, 5, 7, 5, 5),
    "I": (7, 2, 2, 2, 7),
    "J": (1, 1, 1, 5, 7),
    "K": (5, 5, 6, 5, 5),
    "L": (4, 4, 4, 4, 7),
    "M": (5, 7, 7, 5, 5),
    "N": (5, 7, 7, 7, 5),
    "O": (7, 5, 5, 5, 7),
    "P": (7, 5, 7, 4, 4),
    "Q": (7, 5, 5, 7, 1),
    "R": (7, 5, 6, 5, 5),
    "S": (7, 4, 7, 1, 7),
    "T": (7, 2, 2, 2, 2),
    "U": (5, 5, 5, 5, 7),
    "V": (5, 5, 5, 5, 2),
    "W": (5, 5, 7, 7, 5),
    "X": (5, 5, 2, 5, 5),
    "Y": (5, 5, 2, 2, 2),
    "Z": (7, 1, 2, 4, 7),
    " ": (0, 0, 0, 0, 0),
    ".": (0, 0, 0, 0, 2),
    ":": (0, 2, 0, 2, 0),
    "-": (0, 0, 7, 0, 0),
    "/": (1, 1, 2, 4, 4),
    "|": (2, 2, 2, 2, 2),
    "#": (5, 7, 5, 7, 5),
    "=": (0, 7, 0, 7, 0),
    "!": (2, 2, 2, 0, 2),
    "(": (1, 2, 2, 2, 1),
    ")": (4, 2, 2, 2, 4),
    "[": (6, 4, 4, 4, 6),
    "]": (3, 1, 1, 1, 3),
    "%": (5, 1, 2, 4, 5),
}


class MiniCanvas:
    """Canvas RGB em memória que exporta PNG válido via ``zlib`` + ``struct``."""

    def __init__(self, width: int, height: int, bg: tuple[int, int, int]) -> None:
        self.width = width
        self.height = height
        r, g, b = bg
        row = bytes([r, g, b]) * width
        self.buf = bytearray(row * height)

    def set_pixel(self, x: int, y: int, color: tuple[int, int, int]) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            idx = (y * self.width + x) * 3
            self.buf[idx] = color[0]
            self.buf[idx + 1] = color[1]
            self.buf[idx + 2] = color[2]

    def fill_rect(self, x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int]) -> None:
        for y in range(max(0, y0), min(self.height, y1 + 1)):
            for x in range(max(0, x0), min(self.width, x1 + 1)):
                idx = (y * self.width + x) * 3
                self.buf[idx] = color[0]
                self.buf[idx + 1] = color[1]
                self.buf[idx + 2] = color[2]

    def rect_outline(
        self, x0: int, y0: int, x1: int, y1: int, color: tuple[int, int, int], width: int = 1
    ) -> None:
        for w in range(width):
            self.line(x0 + w, y0 + w, x1 - w, y0 + w, color, 1)
            self.line(x0 + w, y1 - w, x1 - w, y1 - w, color, 1)
            self.line(x0 + w, y0 + w, x0 + w, y1 - w, color, 1)
            self.line(x1 - w, y0 + w, x1 - w, y1 - w, color, 1)

    def line(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        color: tuple[int, int, int],
        width: int = 1,
    ) -> None:
        ix0, iy0, ix1, iy1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
        dx, dy = abs(ix1 - ix0), abs(iy1 - iy0)
        sx = 1 if ix0 < ix1 else -1
        sy = 1 if iy0 < iy1 else -1
        err = dx - dy
        r = max(0, width // 2)
        while True:
            if r == 0:
                self.set_pixel(ix0, iy0, color)
            else:
                self.fill_circle(ix0, iy0, r, color)
            if ix0 == ix1 and iy0 == iy1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                ix0 += sx
            if e2 < dx:
                err += dx
                iy0 += sy

    def fill_circle(self, cx: float, cy: float, radius: int, color: tuple[int, int, int]) -> None:
        icx, icy = int(round(cx)), int(round(cy))
        r2 = radius * radius
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                if dx * dx + dy * dy <= r2:
                    self.set_pixel(icx + dx, icy + dy, color)

    def circle_outline(
        self, cx: float, cy: float, radius: int, color: tuple[int, int, int], width: int = 2
    ) -> None:
        icx, icy = int(round(cx)), int(round(cy))
        r_out = radius * radius
        r_in = max(0, radius - width) ** 2
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                d2 = dx * dx + dy * dy
                if r_in <= d2 <= r_out:
                    self.set_pixel(icx + dx, icy + dy, color)

    def text(
        self, x: float, y: float, label: str, color: tuple[int, int, int], scale: int = 2
    ) -> None:
        ix, iy = int(round(x)), int(round(y))
        cursor_x = ix
        for ch in label.upper():
            glyph = _FONT_3X5.get(ch, _FONT_3X5[" "])
            for row_i, bits in enumerate(glyph):
                for col_i in range(3):
                    if (bits >> (2 - col_i)) & 1:
                        px = cursor_x + col_i * scale
                        py = iy + row_i * scale
                        self.fill_rect(px, py, px + scale - 1, py + scale - 1, color)
            cursor_x += 4 * scale

    def to_png_bytes(self) -> bytes:
        stride = self.width * 3
        raw = bytearray()
        for y in range(self.height):
            raw.append(0)  # filter type None
            start = y * stride
            raw.extend(self.buf[start : start + stride])
        compressed = zlib.compress(bytes(raw), level=6)

        def chunk(tag: bytes, payload: bytes) -> bytes:
            body = tag + payload
            return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body))

        ihdr = struct.pack(">IIBBBBB", self.width, self.height, 8, 2, 0, 0, 0)
        return (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", compressed)
            + chunk(b"IEND", b"")
        )
