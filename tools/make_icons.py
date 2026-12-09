"""Erzeugt static/icon.svg und die PNG-Icons (Kompass) aus einer gemeinsamen Geometrie.

Einmalig lokal ausführen (Pillow wird nur hier gebraucht, nicht im Workflow):
    uv run --with pillow python tools/make_icons.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

STATIC = Path(__file__).resolve().parent.parent / "static"
GRID = 512
SUPERSAMPLE = 4
COLOR_FROM, COLOR_TO = (11, 95, 138), (20, 140, 150)
CORNER_RADIUS = 112
CENTER = 256
RING_R, RING_W = 176, 26
# Kompassnadel: Nord (hell) und Süd (halbtransparent) als Rauten um die Mitte.
NEEDLE_LEN, NEEDLE_HALF = 140, 38
NORTH = [(CENTER, CENTER - NEEDLE_LEN), (CENTER + NEEDLE_HALF, CENTER), (CENTER - NEEDLE_HALF, CENTER)]
SOUTH = [(CENTER, CENTER + NEEDLE_LEN), (CENTER - NEEDLE_HALF, CENTER), (CENTER + NEEDLE_HALF, CENTER)]
NORTH_COLOR = (255, 196, 61)


def _gradient(size: int) -> Image.Image:
    n = 64
    mask = Image.new("L", (n, n))
    mask.putdata([round(255 * (x + y) / (2 * (n - 1))) for y in range(n) for x in range(n)])
    mask = mask.resize((size, size), Image.BICUBIC)
    return Image.composite(Image.new("RGB", (size, size), COLOR_TO), Image.new("RGB", (size, size), COLOR_FROM), mask)


def render_png(size: int, *, rounded: bool, scale: float) -> Image.Image:
    s = size * SUPERSAMPLE
    k = s / GRID

    def tr(x: float, y: float) -> tuple[float, float]:
        return ((GRID / 2 + (x - GRID / 2) * scale) * k, (GRID / 2 + (y - GRID / 2) * scale) * k)

    image = _gradient(s).convert("RGBA")
    layer = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    (a, b), (c, d) = tr(CENTER - RING_R, CENTER - RING_R), tr(CENTER + RING_R, CENTER + RING_R)
    draw.ellipse((a, b, c, d), outline=(255, 255, 255, 255), width=round(RING_W * k * scale))
    draw.polygon([tr(x, y) for x, y in SOUTH], fill=(255, 255, 255, 170))
    draw.polygon([tr(x, y) for x, y in NORTH], fill=(*NORTH_COLOR, 255))
    (a, b), (c, d) = tr(CENTER - 14, CENTER - 14), tr(CENTER + 14, CENTER + 14)
    draw.ellipse((a, b, c, d), fill=(255, 255, 255, 255))
    image = Image.alpha_composite(image, layer)
    if rounded:
        mask = Image.new("L", (s, s), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, s - 1, s - 1), radius=CORNER_RADIUS * k, fill=255)
        image.putalpha(mask)
    return image.resize((size, size), Image.LANCZOS)


def render_svg() -> str:
    def points(poly: list[tuple[int, int]]) -> str:
        return " ".join(f"{x},{y}" for x, y in poly)

    start, end = ("#%02x%02x%02x" % c for c in (COLOR_FROM, COLOR_TO))
    north = "#%02x%02x%02x" % NORTH_COLOR
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {GRID} {GRID}">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{start}"/><stop offset="1" stop-color="{end}"/></linearGradient></defs>'
        f'<rect width="{GRID}" height="{GRID}" rx="{CORNER_RADIUS}" fill="url(#g)"/>'
        f'<circle cx="{CENTER}" cy="{CENTER}" r="{RING_R - RING_W / 2:g}" fill="none" stroke="#fff" stroke-width="{RING_W}"/>'
        f'<polygon points="{points(SOUTH)}" fill="#fff" fill-opacity="0.67"/>'
        f'<polygon points="{points(NORTH)}" fill="{north}"/>'
        f'<circle cx="{CENTER}" cy="{CENTER}" r="14" fill="#fff"/>'
        "</svg>\n"
    )


def main() -> None:
    STATIC.mkdir(parents=True, exist_ok=True)
    (STATIC / "icon.svg").write_text(render_svg(), encoding="utf-8", newline="\n")
    render_png(192, rounded=True, scale=1).save(STATIC / "icon-192.png", optimize=True)
    render_png(512, rounded=True, scale=1).save(STATIC / "icon-512.png", optimize=True)
    # Maskable: vollflächig, Motiv in der sicheren Zone (Kreis mit 80 % Durchmesser).
    render_png(512, rounded=False, scale=0.78).save(STATIC / "icon-maskable-512.png", optimize=True)
    # iOS rundet selbst ab und füllt Transparenz schwarz -> vollflächig und opak.
    render_png(180, rounded=False, scale=1).convert("RGB").save(STATIC / "apple-touch-icon.png", optimize=True)
    for path in sorted(STATIC.iterdir()):
        print(f"{path.name:28} {path.stat().st_size:>7} Bytes")


if __name__ == "__main__":
    main()
