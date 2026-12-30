"""
background.py – draws the page background image for the Power BI report.

Navy gradient sidebar (navigation), blue gradient header band and subtle
"power line" waves. Rendered at 2x (2560x1440) so it stays sharp on large screens.

    python tools/background.py          # writes background.png next to this file (preview)
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

SCALE = 2
W, H = 1280 * SCALE, 720 * SCALE
SIDEBAR, HEADER = 200 * SCALE, 88 * SCALE
PAGE_BG = (244, 246, 250)


def hex_rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def gradient(size, start, end, horizontal=True) -> Image.Image:
    w, h = size
    img = Image.new("RGB", size)
    px = img.load()
    steps = w if horizontal else h
    for i in range(steps):
        t = i / max(steps - 1, 1)
        c = tuple(round(a + (b - a) * t) for a, b in zip(start, end))
        if horizontal:
            for y in range(h):
                px[i, y] = c
        else:
            for x in range(w):
                px[x, i] = c
    return img


def waves(size, color, alpha, n, amplitude, base_y, period, phase_step, width) -> Image.Image:
    """Transparent layer with n thin sine waves ("power lines")."""
    w, h = size
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for k in range(n):
        pts = [(x, base_y + k * 9 * SCALE + amplitude * math.sin(x / period + k * phase_step))
               for x in range(0, w + 1, 4)]
        d.line(pts, fill=(*color, max(alpha - k * 6, 8)), width=width)
    return layer


def build(path: Path) -> Path:
    img = Image.new("RGB", (W, H), PAGE_BG)

    # header band: navy -> blue, with waves and soft circles
    band = gradient((W - SIDEBAR, HEADER), hex_rgb("#1A2F5A"), hex_rgb("#2B6FD1")).convert("RGBA")
    band.alpha_composite(waves(band.size, (255, 255, 255), 34, 4, 10 * SCALE, 46 * SCALE,
                               70 * SCALE, 0.9, 1 * SCALE))
    glow = Image.new("RGBA", band.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for cx, cy, r, a in ((band.width - 140 * SCALE, 10 * SCALE, 90 * SCALE, 28),
                         (band.width - 40 * SCALE, 80 * SCALE, 60 * SCALE, 22)):
        gd.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, a))
    band.alpha_composite(glow.filter(ImageFilter.GaussianBlur(18 * SCALE)))
    img.paste(band.convert("RGB"), (SIDEBAR, 0))

    # thin accent line under the header
    ImageDraw.Draw(img).rectangle((SIDEBAR, HEADER, W, HEADER + 2 * SCALE), fill=hex_rgb("#f2a600"))

    # sidebar: dark navy, vertical gradient, waves at the bottom
    side = gradient((SIDEBAR, H), hex_rgb("#0B1730"), hex_rgb("#1A2F5A"), horizontal=False).convert("RGBA")
    side.alpha_composite(waves(side.size, (51, 140, 237), 70, 5, 12 * SCALE, 560 * SCALE,
                               34 * SCALE, 0.7, 1 * SCALE))
    img.paste(side.convert("RGB"), (0, 0))

    # separator line in the sidebar under the logo
    ImageDraw.Draw(img).line((16 * SCALE, 86 * SCALE, SIDEBAR - 16 * SCALE, 86 * SCALE),
                             fill=hex_rgb("#2A4170"), width=1 * SCALE)

    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, optimize=True)
    return path


if __name__ == "__main__":
    print(build(Path(__file__).resolve().parent / "background_preview.png"))
