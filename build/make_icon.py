"""Szip 图标：蓝底圆角方块、叠放文件、双向环形箭头。图标里不放文字。"""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

CLEAR = (0, 0, 0, 0)


def mix(a, b, t: float):
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(4))


def in_round(nx, ny, left, top, right, bottom, radius) -> bool:
    if nx < left or ny < top or nx > right or ny > bottom:
        return False
    cx = left + radius if nx < left + radius else right - radius if nx > right - radius else None
    cy = top + radius if ny < top + radius else bottom - radius if ny > bottom - radius else None
    if cx is None or cy is None:
        return True
    dx, dy = nx - cx, ny - cy
    return dx * dx + dy * dy <= radius * radius


def lerp(a, b, t):
    return a + (b - a) * t


def sample(nx: float, ny: float):
    if not in_round(nx, ny, 0.04, 0.04, 0.96, 0.96, 0.18):
        return CLEAR
    top = (0x23, 0x89, 0xF0, 255)
    bottom = (0x14, 0x68, 0xD1, 255)
    shade = (ny - 0.04) / 0.92
    color = mix(top, bottom, shade)
    # Soft highlight, upper left.
    hx, hy = nx - 0.28, ny - 0.18
    glow = math.exp(-(hx * hx / 0.08 + hy * hy / 0.05))
    color = mix(color, (255, 255, 255, 255), 0.22 * glow)

    back = (0xD6, 0xE7, 0xF8, 255)
    front = (255, 255, 255, 255)
    line = (0xD5, 0xDE, 0xE8, 255)
    orange = (0xFF, 0x9F, 0x3B, 255)
    if in_round(nx, ny, 0.38, 0.30, 0.78, 0.68, 0.035):
        color = back
    on_front = in_round(nx, ny, 0.24, 0.16, 0.64, 0.56, 0.035)
    if on_front:
        color = front
        if nx > 0.52 and ny < 0.30 and (nx - 0.52) + (0.30 - ny) < 0.12 and ny >= 0.16:
            color = orange
        elif color == front:
            for top in (0.28, 0.35, 0.42):
                if 0.30 < nx < 0.56 and top < ny < top + 0.018:
                    color = line

    # White ring with two arrow heads, sitting on the blue under the pages.
    cx, cy, radius, stroke = 0.50, 0.78, 0.115, 0.022
    dx, dy = nx - cx, ny - cy
    dist = math.hypot(dx, dy)
    angle = math.degrees(math.atan2(dy, dx)) % 360
    gap = (angle < 18 or angle > 342) or (162 < angle < 198)
    on_ring = abs(dist - radius) <= stroke / 2 and not gap

    def head(tip_deg: float, turn: float) -> bool:
        tip = math.radians(tip_deg)
        tx, ty = cx + math.cos(tip) * radius, cy + math.sin(tip) * radius
        direction = tip + turn * math.pi / 2
        point = (tx + math.cos(direction) * 0.02, ty + math.sin(direction) * 0.02)
        base = (tx - math.cos(direction) * 0.028, ty - math.sin(direction) * 0.028)
        side = direction + math.pi / 2
        wing = 0.034
        left = (base[0] + math.cos(side) * wing, base[1] + math.sin(side) * wing)
        right = (base[0] - math.cos(side) * wing, base[1] - math.sin(side) * wing)
        return _in_triangle(nx, ny, point, left, right)

    if on_ring or head(342, -1) or head(162, 1):
        color = (255, 255, 255, 255)
    return color


def _in_triangle(px, py, a, b, c) -> bool:
    def sign(p1, p2, p3):
        return (p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1])

    d1 = sign((px, py), a, b)
    d2 = sign((px, py), b, c)
    d3 = sign((px, py), c, a)
    has_neg = d1 < 0 or d2 < 0 or d3 < 0
    has_pos = d1 > 0 or d2 > 0 or d3 > 0
    return not (has_neg and has_pos)


def render_master(master: int = 1024):
    return [
        [sample((x + 0.5) / master, (y + 0.5) / master) for x in range(master)]
        for y in range(master)
    ]


def downscale(src, size: int) -> bytes:
    master = len(src)
    raw = bytearray()
    for y in range(size):
        y0 = int(y * master / size)
        y1 = max(y0 + 1, int((y + 1) * master / size))
        raw.append(0)
        for x in range(size):
            x0 = int(x * master / size)
            x1 = max(x0 + 1, int((x + 1) * master / size))
            acc = [0, 0, 0, 0]
            count = 0
            for yy in range(y0, y1):
                row = src[yy]
                for xx in range(x0, x1):
                    color = row[xx]
                    acc[0] += color[0]
                    acc[1] += color[1]
                    acc[2] += color[2]
                    acc[3] += color[3]
                    count += 1
            raw.extend(int(channel / count) for channel in acc)
    return bytes(raw)


def png(size: int, raw: bytes) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def dib(size: int, raw: bytes) -> bytes:
    """32-bit icon bitmap. Title bars stay sharp; PNG icons get scaled softly."""
    stride = size * 4 + 1
    xor = bytearray()
    for y in range(size - 1, -1, -1):
        row = raw[y * stride + 1 : (y + 1) * stride]
        for x in range(size):
            red, green, blue, alpha = row[x * 4 : x * 4 + 4]
            xor.extend((blue * alpha // 255, green * alpha // 255, red * alpha // 255, alpha))
    mask_row = ((size + 31) // 32) * 4
    mask = bytes(mask_row * size)
    header = struct.pack(
        "<IiiHHIIiiII",
        40,
        size,
        size * 2,
        1,
        32,
        0,
        len(xor) + len(mask),
        0,
        0,
        0,
        0,
    )
    return header + bytes(xor) + mask


def ico(images: list[tuple[int, bytes]]) -> bytes:
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = b""
    blobs = b""
    for size, blob in images:
        width = 0 if size >= 256 else size
        height = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", width, height, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
        blobs += blob
    return header + entries + blobs


def main() -> None:
    here = Path(__file__).resolve().parent
    master = render_master(1024)
    images = []
    for size in (16, 20, 24, 32, 40, 48, 64, 96, 128, 256):
        images.append((size, dib(size, downscale(master, size))))
    (here / "szip.ico").write_bytes(ico(images))
    (here / "szip-title.png").write_bytes(png(64, downscale(master, 64)))
    print(here / "szip.ico")


if __name__ == "__main__":
    main()
