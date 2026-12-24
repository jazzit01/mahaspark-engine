"""Book promotion (owner decision, Dec 2026): every reel/Short, bulletin, explainer and quiz promotes our own product,
the Marathi book "शतमार्ग" (100+ practical business ideas). One place for the wording, the link and the rules.

- The link comes from the environment (``PRODUCT_URL``), never from the code. Without it NOTHING is promoted: a banner that
  says "link in the description" with no link there would only annoy viewers. ``PROMO_ENABLED=0`` also turns it off.
- Honest copy only: no income promises ("लाखो कमवा", "हमखास", "गॅरंटी"); the hooks only say what the book is (ideas to start).
  ``HOOKS`` are checked by a test against ``BANNED_CLAIMS``.
- Remotion reads ``story["promo"]`` / ``bulletin["promo"]`` / ``long["promo"]`` (see ``remotion/src/promo/``).
"""

from __future__ import annotations

import datetime
import zlib

from config import get_env_value

PRODUCT_NAME = "शतमार्ग"
PRODUCT_TAGLINE = "१००+ कमाईचे मार्ग, एका पुस्तकात"
PRODUCT_COVER = "promo/shatmarg-cover.jpg"  # under remotion/public
CTA_LINE = "पुस्तकाची लिंक बायो/डिस्क्रिप्शनमध्ये"  # the same video goes to YouTube (description) and Instagram (bio)
CTA_LINE_BIO = "पुस्तकाची लिंक बायोमध्ये"
# Launch offer (owner, Dec 2026): price after 90 % off the MRP, "for a limited period". Defaults can be overridden by the
# repository variables PRODUCT_PRICE / PRODUCT_MRP. PROMO_OFFER=0 hides the offer; PROMO_OFFER_UNTIL=YYYY-MM-DD makes the
# "limited period" claim expire by itself (after that date only the plain promotion remains).
DEFAULT_PRICE = 49
DEFAULT_MRP = 490
OFFER_NOTE = "मर्यादित काळासाठी"
DISCLAIMER = "ℹ️ हे कमाईच्या कल्पनांचं मार्गदर्शन आहे; उत्पन्नाची कोणतीही हमी नाही."

# Short, spoken-style hooks (everyday 2026 Marathi, not formal); a video shows two different ones (first 3 s, then ~60 %).
# No income figures or guarantees: the book is about ways to earn (self-employment, gig work, skills), not about results.
HOOKS = (
    "पगार पुरत नाही? मग काहीतरी वेगळं करून बघा",
    "घरबसल्या कमाई करायची आहे? आयडिया इथे आहेत",
    "कमी पैशात सुरू होतील असे १०० मार्ग",
    "नोकरी असली तरी साइड इन्कम हवंच, हो ना?",
    "आज ठरवा, उद्यापासून स्वतःचं काहीतरी सुरू करा",
    "बॉस नको? मग स्वतःचं काहीतरी सुरू करा",
    "वेळ आहे, पण पैसे नाहीत? हे पुस्तक बघा",
    "एक पुस्तक, १०० आयडिया, तुमची नवी सुरुवात",
)
BANNED_CLAIMS = ("लाख", "हजार", "कोटी", "हमखास", "गॅरंटी", "खात्री", "श्रीमंत", "करोडपती", "महिन्याला", "रोज ")
PLATFORMS = ("youtube", "telegram", "facebook", "instagram")


def product_url(source: str = "") -> str:
    """The sales link, exactly as set in PRODUCT_URL (plain and real: owner decision, no tracking parameters). Only with
    PRODUCT_UTM=1 and a ``source`` (youtube, telegram, facebook) are UTM parameters added."""
    url = (get_env_value("PRODUCT_URL", "") or "").strip()
    if url and not url.lower().startswith(("http://", "https://")):
        url = "https://" + url.lstrip("/")  # YouTube and Facebook only make a link clickable when it starts with https://
    if url and source and (get_env_value("PRODUCT_UTM", "") or "").strip() == "1":
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}utm_source={source}&utm_medium=video&utm_campaign=shatmarg"
    return url


def _digits(value: int | str) -> str:
    """Latin digits to Devanagari digits (on-screen numbers are Devanagari)."""
    return str(value).translate(str.maketrans("0123456789", "०१२३४५६७८९"))


def _int_env(name: str, default: int) -> int:
    try:
        value = int((get_env_value(name, "") or "").strip())
    except ValueError:
        return default
    return value if value > 0 else default


def offer_active(today: datetime.date | None = None) -> bool:
    if (get_env_value("PROMO_OFFER", "1") or "1").strip().lower() in ("0", "false", "no", "off"):
        return False
    until = (get_env_value("PROMO_OFFER_UNTIL", "") or "").strip()
    if until:
        try:
            if (today or datetime.date.today()) > datetime.date.fromisoformat(until):
                return False
        except ValueError:
            pass
    return _int_env("PRODUCT_PRICE", DEFAULT_PRICE) < _int_env("PRODUCT_MRP", DEFAULT_MRP)


def offer() -> dict | None:
    """The launch price as on-screen text (Devanagari digits), or None when the offer is off or over."""
    if not offer_active():
        return None
    price, mrp = _int_env("PRODUCT_PRICE", DEFAULT_PRICE), _int_env("PRODUCT_MRP", DEFAULT_MRP)
    percent = round((mrp - price) * 100 / mrp)
    return {"price": f"₹{_digits(price)}", "mrp": f"₹{_digits(mrp)}", "off": f"{_digits(percent)}% सूट", "note": OFFER_NOTE}


def offer_line() -> str:
    o = offer()
    return f"💥 {o['note']} ऑफर: {o['mrp']} फक्त {o['price']}/- ({o['off']})" if o else ""


def frame_lines() -> list[list[str]]:
    """Short human two-line messages for the framed look: a hook, what the book is, who it is for, the offer, FOMO, a nudge.

    Edit freely, but no income promises (BANNED_CLAIMS) and no scarcity that is not true: the "limited period" lines exist only
    while the offer is on (PROMO_OFFER / PROMO_OFFER_UNTIL)."""
    deal = offer()
    lines = [
        ["पगार पुरत नाही? मग हे वाचा", "कमाईचे १००+ मार्ग एकाच पुस्तकात"],
        [f"{PRODUCT_NAME}: प्रत्येकासाठी यात एक मार्ग आहे"],
    ]
    if deal:
        lines.append(["मर्यादित काळासाठी ऑफर:", f"{deal['mrp']} फक्त {deal['price']}/- ({deal['off']})"])
        lines.append(["ऑफर संपण्याआधी पुस्तक मिळवा", "लिंक बायो / डिस्क्रिप्शनमध्ये"])
    else:
        lines.append(["पुस्तक हवंय? लिंक आहे", "बायो / डिस्क्रिप्शनमध्ये"])
    lines.append(["आज ठरवा, उद्या सुरू करा", "तुमचा पहिला मार्ग यातच आहे"])
    return lines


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
    props = {"name": PRODUCT_NAME, "tagline": PRODUCT_TAGLINE, "hooks": [first, second], "cta": CTA_LINE, "cover": PRODUCT_COVER}
    props["frame_lines"] = frame_lines()
    deal = offer()
    if deal:
        props["offer"] = deal
    return props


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
    head = f"📘 {PRODUCT_NAME}: कमाईचे १००+ मार्ग, एका मराठी पुस्तकात.\nस्वयंरोजगार, गिग वर्क आणि स्किल्स, सगळं सोप्या भाषेत."
    if offer_line():
        head += "\n" + offer_line()
    if where in ("instagram", "bio"):
        return f"{head}\n👉 {CTA_LINE_BIO}\n{DISCLAIMER}"
    return f"{head}\n👉 पुस्तक मिळवा:\n{product_url(where if where in PLATFORMS else 'youtube')}\n{DISCLAIMER}"


def caption_block(where: str = "youtube") -> str:
    """The book in TWO short lines for the fixed caption template (``captions.py``): what it is (+ the offer), then the link
    (Instagram cannot hold a clickable link, so it says "link in bio"). Empty when the promotion is off."""
    if not enabled():
        return ""
    first = f"📘 {PRODUCT_NAME}: कमाईचे १००+ मार्ग, एका मराठी पुस्तकात"
    deal = offer()
    if deal:
        first += f" | {deal['mrp']} फक्त {deal['price']}/- ({deal['off']})"
    if where in ("instagram", "bio"):
        return f"{first}\n👉 {CTA_LINE_BIO}"
    return f"{first}\n👉 {product_url(where if where in PLATFORMS else 'youtube')}"
