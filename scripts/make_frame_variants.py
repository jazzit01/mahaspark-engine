"""Colour variants of the white-panel news frame (original artwork, recoloured with code).

Reads ``remotion/public/frames/news-<orientation>.jpg`` (the red originals) and writes ``news-<orientation>-<variant>.jpg``
for blue, green, saffron and purple: only strongly red pixels outside the logo area change hue; the white panel, the
white/black type and the logo stay as they are. Run it again after replacing the two originals with higher-resolution
files (same file names): ``python scripts/make_frame_variants.py``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

FRAMES = Path(__file__).resolve().parent.parent / "remotion" / "public" / "frames"
# target hue in degrees (red is 0)
VARIANTS = {"blue": 214, "green": 142, "saffron": 28, "purple": 276}
# logo areas as fractions of (width, height): left, top, right, bottom (kept red)
LOGO = {"landscape": (0.0, 0.0, 0.14, 0.17), "portrait": (0.30, 0.0, 0.70, 0.14)}


def recolour(im: Image.Image, hue_deg: float, logo: tuple[float, float, float, float]) -> Image.Image:
    hsv = np.asarray(im.convert("RGB").convert("HSV")).astype(np.float32).copy()
    h, s, v = hsv[..., 0] / 255.0 * 360.0, hsv[..., 1] / 255.0, hsv[..., 2] / 255.0
    reddish = ((h <= 18) | (h >= 340)) & (s > 0.45) & (v > 0.12)
    height, width = h.shape
    x0, y0, x1, y1 = int(logo[0] * width), int(logo[1] * height), int(logo[2] * width), int(logo[3] * height)
    reddish[y0:y1, x0:x1] = False
    hsv[..., 0] = np.where(reddish, hue_deg / 360.0 * 255.0, hsv[..., 0])
    return Image.fromarray(hsv.astype(np.uint8), "HSV").convert("RGB")


def main() -> int:
    for orientation in ("landscape", "portrait"):
        src = FRAMES / f"news-{orientation}.jpg"
        if not src.exists():
            print(f"missing {src}", file=sys.stderr)
            return 1
        base = Image.open(src)
        for name, hue in VARIANTS.items():
            out = FRAMES / f"news-{orientation}-{name}.jpg"
            recolour(base, hue, LOGO[orientation]).save(out, quality=92)
            print("wrote", out.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
