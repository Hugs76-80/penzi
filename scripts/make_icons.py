"""Draw the Penzi app icons (a white heart on rose) using only the standard library.

Run from the project root:  python scripts/make_icons.py
"""
import struct
import zlib
from pathlib import Path

ROSE = (187, 67, 92)  # #BB435C
WHITE = (255, 255, 255)
SAMPLES = 3  # 3x3 sub-samples per pixel smooths the edges
OUT = Path(__file__).resolve().parent.parent / "frontend" / "assets"


def in_heart(x: float, y: float) -> bool:
    """The classic heart curve, y pointing up."""
    return (x * x + y * y - 1) ** 3 - x * x * y**3 <= 0


def in_rounded_square(u: float, v: float, radius: float = 0.44) -> bool:
    """Is the point inside a square with rounded corners? u, v in [-1, 1]."""
    dx = max(abs(u) - (1 - radius), 0.0)
    dy = max(abs(v) - (1 - radius), 0.0)
    return dx * dx + dy * dy <= radius * radius


def draw(size: int, heart_width: float, rounded: bool) -> list[bytes]:
    """Return the image as rows of RGBA bytes.

    heart_width is the fraction of the icon the heart's width fills.
    """
    rows = []
    for py in range(size):
        row = bytearray()
        for px in range(size):
            heart = shape = 0
            for sy in range(SAMPLES):
                for sx in range(SAMPLES):
                    # u, v: position on the icon, -1..1, v pointing down
                    u = ((px + (sx + 0.5) / SAMPLES) / size - 0.5) * 2
                    v = ((py + (sy + 0.5) / SAMPLES) / size - 0.5) * 2
                    if not rounded or in_rounded_square(u, v):
                        shape += 1
                        # the curve spans about x -1.14..1.14, y -1.0..1.25
                        hx = u * 1.14 / heart_width
                        hy = -v * 1.14 / heart_width + 0.125
                        if in_heart(hx, hy):
                            heart += 1
            total = SAMPLES * SAMPLES
            mix = heart / shape if shape else 0.0
            r, g, b = (round(ROSE[i] * (1 - mix) + WHITE[i] * mix) for i in range(3))
            row += bytes((r, g, b, round(255 * shape / total)))
        rows.append(bytes(row))
    return rows


def write_png(path: Path, size: int, rows: list[bytes]) -> None:
    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    raw = b"".join(b"\x00" + row for row in rows)  # filter type 0 per row
    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)  # 8-bit RGBA
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )
    path.write_bytes(png)


ICONS = [
    # file name, pixels, heart width, rounded corners
    ("icon-192.png", 192, 0.62, True),
    ("icon-512.png", 512, 0.62, True),
    ("icon-maskable-512.png", 512, 0.46, False),  # heart kept inside the safe zone
    ("apple-touch-icon.png", 180, 0.58, False),
]

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, size, heart_width, rounded in ICONS:
        write_png(OUT / name, size, draw(size, heart_width, rounded))
        print("wrote", OUT / name)
