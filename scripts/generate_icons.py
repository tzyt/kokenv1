"""Pure-Python PNG & SVG icon generator for the Köken PWA (no Pillow required)."""

from __future__ import annotations

from pathlib import Path
import struct
import zlib

ROOT = Path(__file__).resolve().parent.parent
ICONS_DIR = ROOT / "static" / "icons"

BG = (0xF6, 0xF1, 0xE7)        # #f6f1e7 aged paper
CARD = (0xFF, 0xFD, 0xF8)      # #fffdf8 ivory
BORDER = (0xDF, 0xD6, 0xC3)    # #dfd6c3 archival border
ACCENT = (0x8C, 0x3B, 0x2B)    # #8c3b2b terracotta burgundy
GOLD = (0xB8, 0x86, 0x2D)      # warm archival gold


def _encode_png(width: int, height: int, rgb_rows: list[bytes]) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw = b"".join(b"\x00" + row for row in rgb_rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, level=9))
        + chunk(b"IEND", b"")
    )


def _dist_to_segment(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    vx, vy = bx - ax, by - ay
    wx, wy = px - ax, py - ay
    seg_len_sq = vx * vx + vy * vy
    if seg_len_sq == 0:
        return ((px - ax) ** 2 + (py - ay) ** 2) ** 0.5
    t = max(0.0, min(1.0, (wx * vx + wy * vy) / seg_len_sq))
    cx, cy = ax + t * vx, ay + t * vy
    return ((px - cx) ** 2 + (py - cy) ** 2) ** 0.5


def _render_icon(size: int) -> bytes:
    rows: list[bytes] = []
    pad = size * 0.08
    inner_min = pad
    inner_max = size - pad
    radius = size * 0.18
    border_w = max(2.0, size * 0.022)

    # Letter 'K' coordinates in normalized [0..1] space
    kx_left = 0.34
    ky_top = 0.27
    ky_bot = 0.73
    ky_mid = 0.50
    kx_right = 0.68
    stroke = max(3.0, size * 0.068)

    for y in range(size):
        row = bytearray(size * 3)
        for x in range(size):
            px, py = x + 0.5, y + 0.5
            color = BG

            # Rounded inner card
            rx = max(inner_min + radius - px, 0.0, px - (inner_max - radius))
            ry = max(inner_min + radius - py, 0.0, py - (inner_max - radius))
            in_card = (rx * rx + ry * ry) ** 0.5 <= radius
            if in_card:
                in_border = (rx * rx + ry * ry) ** 0.5 >= (radius - border_w)
                color = BORDER if in_border else CARD

            # Subtle gold ring ornament
            dc = ((px - size * 0.5) ** 2 + (py - size * 0.5) ** 2) ** 0.5
            if abs(dc - size * 0.355) <= max(1.0, size * 0.008):
                color = GOLD

            # Stylized serif-feel 'K'
            nx, ny = px / size, py / size
            d1 = _dist_to_segment(nx, ny, kx_left, ky_top, kx_left, ky_bot) * size
            d2 = _dist_to_segment(nx, ny, kx_left + 0.02, ky_mid + 0.01, kx_right, ky_top) * size
            d3 = _dist_to_segment(nx, ny, kx_left + 0.06, ky_mid - 0.02, kx_right, ky_bot) * size
            # Small top/bottom serifs on vertical stem
            d4 = _dist_to_segment(nx, ny, kx_left - 0.04, ky_top, kx_left + 0.04, ky_top) * size
            d5 = _dist_to_segment(nx, ny, kx_left - 0.04, ky_bot, kx_left + 0.04, ky_bot) * size
            if min(d1, d2, d3, d4 * 1.4, d5 * 1.4) <= stroke * 0.55:
                color = ACCENT

            idx = x * 3
            row[idx] = color[0]
            row[idx + 1] = color[1]
            row[idx + 2] = color[2]
        rows.append(bytes(row))
    return _encode_png(size, size, rows)


_SVG_ICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect width="512" height="512" fill="#f6f1e7"/>
  <rect x="40" y="40" width="432" height="432" rx="88" fill="#fffdf8" stroke="#dfd6c3" stroke-width="12"/>
  <circle cx="256" cy="256" r="180" fill="none" stroke="#b8862d" stroke-width="4" opacity="0.65"/>
  <text x="256" y="330" text-anchor="middle" font-family="Georgia, 'Times New Roman', serif" font-weight="700" font-size="250" fill="#8c3b2b">K</text>
</svg>
"""


def main() -> None:
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    for size in (192, 512):
        out = ICONS_DIR / f"icon-{size}.png"
        out.write_bytes(_render_icon(size))
        print(f"Generated {out} ({out.stat().st_size} bytes)")
    svg_out = ICONS_DIR / "icon.svg"
    svg_out.write_text(_SVG_ICON, encoding="utf-8")
    print(f"Generated {svg_out}")


if __name__ == "__main__":
    main()
