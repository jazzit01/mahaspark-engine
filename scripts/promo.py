"""Book promotion (owner decision, Dec 2026): every reel/Short, bulletin, explainer and quiz promotes our own product,
the Marathi book "शतमार्ग" (100+ practical business ideas). One place for the wording, the link and the rules.

- The link comes from the environment (``PRODUCT_URL``), never from the code. Without it NOTHING is promoted: a banner that
  says "link in the description" with no link there would only annoy viewers. ``PROMO_ENABLED=0`` also turns it off.
- Honest copy only: no income promises ("लाखो कमवा", "हमखास", "गॅरंटी"); the hooks only say what the book is (ideas to start).
  ``HOOKS`` are checked by a test against ``BANNED_CLAIMS``.
- Remotion reads ``story["promo"]`` / ``bulletin["promo"]`` / ``long["promo"]`` (see ``remotion/src/promo/``).
"""

from __future__ import annotations

import zlib

from config import get_env_value

PRODUCT_NAME = "शतमार्ग"
PRODUCT_TAGLINE = "१००+ मराठी व्यवसाय कल्पना"
PRODUCT_COVER = "promo/shatmarg-cover.jpg"  # under remotion/public
CTA_LINE = "पुस्तकाची लिंक डिस्क्रिप्शनमध्ये"
CTA_LINE_BIO = "पुस्तकाची लिंक बायोमध्ये"

# Short hooks, in the order they are rotated; a video shows two different ones (first 3 s, then about 60%).
HOOKS = (
    "स्वतःचा व्यवसाय सुरू करायचाय? हे पुस्तक वाचा",
    "१०० हून अधिक मराठी व्यवसाय कल्पना एकाच पुस्तकात",
    "कमी किंवा शून्य खर्चात सुरू होणाऱ्या कल्पना",
    "नोकरीसोबत जोडधंदा हवा आहे? हे पुस्तक वाचा",
    "विद्यार्थी, महिला, ग्रामीण आणि शहरी, सर्वांसाठी कल्पना",
    "आज वाचा, उद्याच सुरू करा तुमची कल्पना",
)
BANNED_CLAIMS = ("लाख", "कमवा", "हमखास", "गॅरंटी", "खात्री", "श्रीमंत", "करोडपती")


def product_url() -> str:
    return (get_env_value("PRODUCT_URL", "") or "").strip()


def enabled() -> bool:
    off = (get_env_value("PROMO_ENABLED", "1") or "1").strip().lower() in ("0", "false", "no", "off")
    return bool(product_url()) and not off


def pick_hooks(seed: str) -> tuple[str, str]:
    """Two DIFFERENT hooks, deterministic per video, so neighbouring videos start with different lines."""
    first = zlib.crc32(("promo" + str(seed)).encode("utf-8")) % len(HOOKS)
    second = (first + 1 + zlib.crc32(("promo2" + str(seed)).encode("utf-8")) % (len(HOOKS) - 1)) % len(HOOKS)
    return HOOKS[first], HOOKS[second]


def promo_props(seed: str) -> dict | None:
    """The ``promo`` object for the Remotion props, or None when the promotion is off."""
    if not enabled():
        return None
    first, second = pick_hooks(seed)
    return {"name": PRODUCT_NAME, "tagline": PRODUCT_TAGLINE, "hooks": [first, second], "cta": CTA_LINE, "cover": PRODUCT_COVER}


def attach(props: dict, seed: str) -> dict:
    """Add (or, when off, remove) ``promo`` on a props dict and return it."""
    promo = promo_props(seed)
    if promo:
        props["promo"] = promo
    else:
        props.pop("promo", None)
    return props


def description_block(where: str = "description") -> str:
    """The product lines for a description or caption. ``where``: description (YouTube, Telegram, Facebook) or bio (Instagram)."""
    if not enabled():
        return ""
    if where == "bio":
        return f"📘 {PRODUCT_NAME}: {PRODUCT_TAGLINE}, मराठीत प्रॅक्टिकल पुस्तक\n👉 {CTA_LINE_BIO}"
    return f"📘 {PRODUCT_NAME}: {PRODUCT_TAGLINE}, मराठीत प्रॅक्टिकल पुस्तक\n👉 पुस्तक मिळवा: {product_url()}"
