"""Recolour the red parts of the news frame artwork into other colours (the white panel, black and grey stay as they are).

``python scripts/make_frame_variants.py`` writes remotion/public/frames/news-<format>-<variant>.jpg from the red originals
news-landscape.jpg / news-portrait.jpg. Re-run it after replacing the originals with higher-resolution artwork.
"""

from __future__ import annotations

import colorsys
from pathlib import Path

import numpy as np
from PIL import Image

FRAMES = Path(__file__).resolve().parents[1] / "remotion" / "public" / "frames"
# variant -> (target hue 0-1, saturation multiplier, value multiplier)
VARIANTS = {"blue": (0.60, 1.0, 1.0), "green": (0.37, 0.95, 0.9), "saffron": (0.085, 1.0, 1.1), "purple": (0.77, 0.95, 1.0)}


def recolour(image: Image.Image, hue: float, sat_mul: float, val_mul: float) -> Image.Image:
    hsv = np.asarray(image.convert("RGB").convert("HSV")).astype(np.float32) / 255.0
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    red = ((h < 0.045) | (h > 0.94)) & (s > 0.35) & (v > 0.12)  # only the saturated reds: white panel, black and grey are untouched
    soft = np.clip((s - 0.25) / 0.2, 0, 1)  # soft edge so anti-aliased borders do not show a red halo
    mask = red * soft
    h2 = np.where(red, hue, h)
    s2 = np.where(red, np.clip(s * sat_mul, 0, 1), s)
    v2 = np.where(red, np.clip(v * val_mul, 0, 1), v)
    out = np.stack([h2, s2, v2], axis=-1)
    shifted = Image.fromarray((out * 255).astype(np.uint8), "HSV").convert("RGB")
    base = image.convert("RGB")
    return Image.composite(shifted, base, Image.fromarray((mask * 255).astype(np.uint8), "L"))


def main() -> None:
    for fmt in ("landscape", "portrait"):
        source = Image.open(FRAMES / f"news-{fmt}.jpg")
        for name, (hue, sat, val) in VARIANTS.items():
            target = FRAMES / f"news-{fmt}-{name}.jpg"
            recolour(source, hue, sat, val).save(target, quality=90)
            print("wrote", target.name)


if __name__ == "__main__":
    main()
