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
PRODUCT_TAGLINE = "१००+ कमाईचे मार्ग, १० कॅटेगरीत"
PRODUCT_COVER = "promo/shatmarg-cover.jpg"  # under remotion/public
CTA_LINE = "पुस्तकाची लिंक डिस्क्रिप्शनमध्ये"
CTA_LINE_BIO = "पुस्तकाची लिंक बायोमध्ये"
# Who the book is for (owner's own list, shown as pills on the end card and in the description). Send the exact ten
# category names to replace this list.
AUDIENCES = ("महिला", "गावकरी", "शहरी", "ज्येष्ठ", "टीनएजर", "कमी शिक्षित", "शिक्षित")
DISCLAIMER = "ℹ️ हे कमाईच्या कल्पनांचं मार्गदर्शन आहे; उत्पन्नाची कोणतीही हमी नाही."

# Short, spoken-style hooks (everyday 2026 Marathi, not formal); a video shows two different ones (first 3 s, then ~60 %).
# No income figures or guarantees: the book is about ways to earn (self-employment, gig work, skills), not about results.
HOOKS = (
    "पैसे कमवायचे नवे मार्ग शोधताय? हे बघा",
    "नोकरी असो वा नसो, कमाईचे १०० मार्ग इथे आहेत",
    "गावात असा किंवा शहरात, तुमच्यासाठी काहीतरी आहे",
    "शिक्षण कमी असलं तरी मार्ग आहेत, फक्त सुरुवात करा",
    "गृहिणी, विद्यार्थी, ज्येष्ठ, सगळ्यांसाठी आयडिया",
    "घरबसल्या काही करायचंय? मग हे पुस्तक बघा",
    "साइड इन्कम हवंय? १०० आयडिया एका पुस्तकात",
    "आज वाचा, आजच ठरवा काय सुरू करायचं",
)
BANNED_CLAIMS = ("लाख", "हजार", "कोटी", "हमखास", "गॅरंटी", "खात्री", "श्रीमंत", "करोडपती", "महिन्याला", "रोज ")
PLATFORMS = ("youtube", "telegram", "facebook", "instagram")


def product_url(source: str = "") -> str:
    """The sales link. With ``source`` (youtube, telegram, facebook, instagram) UTM parameters are added so the shop's
    analytics can tell which platform a sale came from."""
    url = (get_env_value("PRODUCT_URL", "") or "").strip()
    if url and source:
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}utm_source={source}&utm_medium=video&utm_campaign=shatmarg"
    return url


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
    return {"name": PRODUCT_NAME, "tagline": PRODUCT_TAGLINE, "hooks": [first, second], "cta": CTA_LINE, "cover": PRODUCT_COVER, "audiences": list(AUDIENCES)}


def attach(props: dict, seed: str) -> dict:
    """Add (or, when off, remove) ``promo`` on a props dict and return it."""
    promo = promo_props(seed)
    if promo:
        props["promo"] = promo
    else:
        props.pop("promo", None)
    return props


def description_block(where: str = "youtube") -> str:
    """The product lines for a description or caption of one platform (see ``PLATFORMS``). Instagram captions cannot hold
    a clickable link, so they point to the bio."""
    if not enabled():
        return ""
    head = f"📘 {PRODUCT_NAME}: कमाईचे १००+ मार्ग, १० कॅटेगरीत ({', '.join(AUDIENCES)}), सगळ्यांसाठी.\nस्वयंरोजगार, गिग वर्क आणि स्किल्स, सगळं एका मराठी पुस्तकात."
    if where in ("instagram", "bio"):
        return f"{head}\n👉 {CTA_LINE_BIO}\n{DISCLAIMER}"
    return f"{head}\n👉 पुस्तक मिळवा: {product_url(where if where in PLATFORMS else 'youtube')}\n{DISCLAIMER}"
