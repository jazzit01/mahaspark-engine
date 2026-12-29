"""YouTube thumbnails: several variants per video from the ``MahaSparkThumbnail`` composition (1280x720 JPEG).

A thumbnail is judged at the size of a postage stamp, so every variant is built the same way: ONE short punchy line
(about five words, a question or the hook, the last word in gold), ONE focal element (key figure, giant "?", photo or
alert plates) and a red tag. The first variant is uploaded automatically; the others are kept in ``out/thumbs/`` so you
can swap one in by hand or use YouTube Studio's "Test & compare" (the API cannot start that test).
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from config import OUT_DIR, PUBLIC_DIR, REMOTION_DIR

THUMB_DIR = OUT_DIR / "thumbs"
STYLES = {  # first style is the one uploaded
    "explainer": ["spotlight", "question", "duotone", "split", "plate", "paper", "bold"],
    "quiz": ["question", "countdown", "alert", "split", "paper", "bold"],
    "bulletin": ["spotlight", "plate", "bold", "split", "duotone", "alert", "paper"],
    "reel": ["poster", "bold", "alert", "paper", "split"],  # poster = big line + a picture of the topic (thumbMotifs.ts)
}
HUE_STEPS = [0, 0, 0]  # one steady brand blue: random colour shifts per thumbnail looked unprofessional
MAX_WORDS, MAX_CHARS = 8, 60  # a complete line: a headline is never cut in the middle of its meaning


def short_text(text: str, max_words: int = MAX_WORDS, max_chars: int = MAX_CHARS) -> str:
    """The thumbnail line. A headline that fits (8 words, 60 characters) is used WHOLE, because a cut like
    "फ्लॅटधारकांना मिळणार स्वतंत्र" says nothing. A longer text is cut at its last comma/colon/dash within the limits
    (a complete clause), else at the word limit. Never a dangling comma or full stop."""
    from editorial_engine import dedupe_repeats

    clean = dedupe_repeats(re.sub(r"\s+", " ", str(text or "")).strip())
    words = clean.split(" ")
    if len(words) <= max_words and len(clean) <= max_chars:
        return clean.strip(" ,.;:-–—") or clean
    window = " ".join(words[:max_words])[:max_chars]
    cut = max((window.rfind(ch) for ch in (",", ":", "–", "—", "|")), default=-1)
    if cut > 0 and len(window[:cut].split()) >= 3:
        return window[:cut].strip(" ,.;:-–—")
    out: list[str] = []
    for word in words:
        if len(out) >= max_words or len(" ".join(out + [word])) > max_chars:
            break
        out.append(word)
    return " ".join(out).strip(" ,.;:-–—") or clean[:max_chars]


PHOTO_STYLES = ("spotlight", "plate", "duotone", "split", "bold", "alert", "paper")  # the styles that show a photo
NEEDS_PHOTO = ("spotlight", "plate", "duotone")  # shown only when a real photo exists


def styles_for(kind: str, has_photo: bool, day: int | None = None, has_figure: bool = False) -> list[str]:
    """Style order for a video. With a real photo of the topic, the photo styles come first so the uploaded thumbnail
    shows the subject itself instead of abstract rings or a giant question mark."""
    styles = list(STYLES.get(kind, STYLES["reel"]))
    if not has_photo:
        styles = [st for st in styles if st not in NEEDS_PHOTO]
    else:
        styles.sort(key=lambda st: st not in ("spotlight", "plate", "duotone", "bold", "alert"))  # stable: photo-led styles first
    # the first style (the one uploaded) stays steady per kind; the other variants rotate daily so the folder and
    # Test & compare see different looks over time
    import datetime

    first, rest = styles[:1], styles[1:]
    if rest:
        shift = (datetime.date.today().toordinal() if day is None else day) % len(rest)
        rest = rest[shift:] + rest[:shift]
    return first + rest


# The picture of the poster thumbnail: the first group whose stem occurs in the story text wins (specific before general).
# The keys must match MOTIFS in remotion/src/thumbMotifs.ts (a test checks it).
MOTIF_WORDS = (
    ("court", ("न्यायालय", "कोर्ट", "न्यायाधीश", "खटला", "जामीन", "याचिका", "निकाल", "सर्वोच्च", "वकील", "शिक्षा")),
    ("fire", ("आग", "आगी", "स्फोट", "भडका")),
    ("siren", ("पोलीस", "पोलिस", "अटक", "गुन्हा", "गुन्हे", "खून", "हत्या", "हल्ला", "दरोडा", "फसवणूक", "चोरी", "बलात्कार", "तस्करी", "अपघात", "मृत्यू", "ठार")),
    ("water", ("पाणी", "पाण्या", "पाणीकपात", "धरण", "टंचाई", "जलसाठा", "नळ", "जलवाहिनी", "तलाव")),
    ("weather", ("पाऊस", "पावसा", "वादळ", "थंडी", "उष्णता", "तापमान", "हवामान", "पूरस्थिती", "महापूर", "अवकाळी", "चक्रीवादळ", "बर्फ")),
    ("power", ("वीज", "भारनियमन", "महावितरण", "विद्युत", "वीजबिल")),
    ("vote", ("निवडणूक", "मतदान", "उमेदवार", "महापालिका", "मतमोजणी", "प्रभाग", "जिल्हा परिषद")),
    ("health", ("रुग्ण", "डॉक्टर", "रुग्णालय", "आरोग्य", "लस", "आजार", "गर्भवती", "गर्भपात", "डेंग्यू", "कोरोना", "औषध", "साथ", "उपचार")),
    ("farm", ("शेतकरी", "शेती", "पीक", "कांदा", "कांद्या", "कापूस", "ऊस", "सोयाबीन", "हमीभाव", "कृषी", "खरीप", "रब्बी", "द्राक्ष")),
    ("school", ("शाळा", "विद्यार्थी", "परीक्षा", "शिक्षक", "महाविद्यालय", "विद्यापीठ", "शिक्षण", "अभ्यासक्रम", "भरती")),
    ("transport", ("मेट्रो", "रेल्वे", "लोकल", "रस्ता", "बस", "विमान", "वाहतूक", "महामार्ग", "एसटी", "टोल", "प्रवासी")),
    ("trophy", ("क्रिकेट", "सामना", "खेळाडू", "आयपीएल", "कबड्डी", "फुटबॉल", "स्पर्धा", "विजेता", "पदक", "कुस्ती")),
    ("money", ("रुपये", "कोटी", "भाव", "दर", "दरवाढ", "महागाई", "सोने", "चांदी", "शेअर", "बाजार", "भाडेवाढ", "पगार", "अनुदान", "करवाढ", "बँक", "कर्ज", "वेतन", "बजेट", "अर्थसंकल्प")),
    ("building", ("इमारत", "घर", "फ्लॅट", "रेरा", "म्हाडा", "बांधकाम", "झोपडपट्टी", "पुनर्विकास", "सोसायटी", "मालमत्ता")),
    ("document", ("शासन निर्णय", "जीआर", "योजना", "परिपत्रक", "अध्यादेश", "अधिसूचना", "मंत्रिमंडळ", "मान्यता", "मंजुरी", "नियम", "आदेश")),
    ("globe", ("अमेरिका", "चीन", "पाकिस्तान", "रशिया", "युक्रेन", "इस्रायल", "जागतिक", "ट्रम्प", "युद्ध", "आंतरराष्ट्रीय", "संयुक्त राष्ट्र")),
)
MOTIF_KEYS = tuple(key for key, _ in MOTIF_WORDS) + ("news",)
KIND_MOTIF = {"crime": "siren", "weather": "weather", "sports": "trophy", "business": "money", "health": "health",
              "politics": "vote", "government": "document", "world": "globe", "agri": "farm"}


def _has_word(tokens: list[str], text: str, stem: str) -> bool:
    """A stem matches a whole Marathi word plus a normal ending (पाणी -> पाण्याची is a different spelling and is listed separately):
    stems of 4+ letters may carry a suffix of up to 6 letters, shorter stems only 2, so "कर" does not fire on "करणार"."""
    if " " in stem:
        return stem in text
    room = 6 if len(stem) >= 4 else 2
    return any(t.startswith(stem) and len(t) - len(stem) <= room for t in tokens)


def motif_for(text: str, story_kind: str = "") -> str:
    """The picture for the poster thumbnail, deterministic: the first group (in MOTIF_WORDS order) with a word in the text,
    else the picture of the story kind, else the megaphone ("news")."""
    haystack = str(text or "")
    tokens = re.findall(r"[\u0900-\u097F]+", haystack)
    for key, words in MOTIF_WORDS:
        if any(_has_word(tokens, haystack, w) for w in words):
            return key
    return KIND_MOTIF.get(story_kind, "news")


ANCHOR_DIR = "anchor"
# the anchor's four expressions (cut-out PNGs in remotion/public/anchor/): navy shirt = serious/neutral, mustard = surprised,
# green = happy/smiling, maroon = concerned
ANCHOR_EXPRESSIONS = ("serious", "surprised", "smiling", "concerned")
ANCHOR_BY_MOOD = {"upbeat": "smiling", "breaking": "surprised", "crime": "serious", "neutral": "serious"}
# a breaking story of these kinds is a tragedy or an alert, not a surprise: the anchor looks concerned
CONCERNED_KINDS = ("crime", "weather", "health")
# death and suicide news never shows the anchor (owner rule): audio_mood "serious" means exactly that, and these words catch a
# death inside a story the model labelled breaking/crime (a fire with victims). Whole words only: बळी must not fire on बळीराजा.
DEATH_WORDS = ("मृत्यू", "मृत्यु", "मृत", "मृतांच", "मृतांना", "मृतदेह", "आत्महत्या", "आत्महत्येच", "ठार", "निधन", "बळी", "जीव गमाव", "प्राण गमाव")


def is_death_story(text: str = "") -> bool:
    haystack = str(text or "")
    tokens = re.findall(r"[\u0900-\u097F]+", haystack)
    return any(_has_word(tokens, haystack, w) for w in DEATH_WORDS)


def anchor_for(mood: str = "", story_type: str = "", text: str = "") -> str:
    """Which expression the anchor wears, from the story's audio_mood and kind; "" = no anchor at all (death and suicide news:
    the thumbnail is the headline and a picture only). Breaking -> surprised (concerned for crime/weather/health), wins and
    welfare -> smiling, crime, administrative and everything else -> serious/neutral."""
    mood = str(mood or "").lower()
    if mood == "serious" or is_death_story(text):
        return ""
    if mood == "breaking" and story_type in CONCERNED_KINDS:
        return "concerned"
    return ANCHOR_BY_MOOD.get(mood, "serious")


def anchor_src(expression: str = "serious") -> str | None:
    """Path (inside remotion/public) of the anchor cut-out for an expression; "" = no anchor (None); an unknown name falls back
    to serious, None when no file exists."""
    if not expression:
        return None
    for name in (expression, "serious"):
        rel = f"{ANCHOR_DIR}/{name}.png"
        if name in ANCHOR_EXPRESSIONS and (PUBLIC_DIR / rel).exists():
            return rel
    return None


def variant_props(style: str, text: str, tag: str = "", figure: str = "", photo: str | None = None, hue: int = 0, sub: str = "",
                  motif: str = "", anchor: str = "serious", image: str | None = None) -> dict:
    return {
        "motif": motif if motif in MOTIF_KEYS else motif_for(text),
        "anchor": anchor_src(anchor) if style == "poster" else None,
        "image": {"src": image} if (image and style == "poster") else None,
        "sub": re.sub(r"\s+", " ", str(sub or "")).strip()[:90] or None,
        "text": short_text(text),
        "tag": tag or None,
        "figure": figure or None,
        "photo": {"src": photo} if photo else None,
        "style": style,
        "hue": hue,
    }


def render_variants(kind: str, text: str, tag: str = "", figure: str = "", photo: str | None = None, base_hue: int = 0,
                    name: str | None = None, count: int = 3, sub: str = "", motif: str = "", anchor: str = "serious") -> list[Path]:
    """Render up to ``count`` variants; returns the paths that were made (first = the one to upload). Never raises."""
    THUMB_DIR.mkdir(parents=True, exist_ok=True)
    made: list[Path] = []
    chosen = list(zip(styles_for(kind, bool(photo), has_figure=bool(figure)), HUE_STEPS))[:count]
    picture = None
    if any(style == "poster" for style, _ in chosen):
        # one realistic AI picture of the topic for the poster (image_gen.py); None = the drawn picture is used
        try:
            import image_gen

            # Include the actual headline and supporting line so stories in the same category get distinct artwork.
            image_context = " | ".join(
                part for part in (
                    re.sub(r"\\s+", " ", str(text or "")).strip(),
                    re.sub(r"\\s+", " ", str(sub or "")).strip(),
                    re.sub(r"\\s+", " ", str(figure or "")).strip(),
                ) if part
            )
            picture = image_gen.generate(
                motif if motif in MOTIF_KEYS else motif_for(text),
                story_context=image_context,
            )
        except Exception as exc:  # noqa: BLE001
            print(f"⚠️ AI picture skipped: {exc}")
    for style, step in chosen:
        props = variant_props(style, text, tag, figure, photo, step, sub, motif, anchor, picture)
        props_file = PUBLIC_DIR / f"thumb_{style}.json"
        out = THUMB_DIR / f"{name or kind}-{style}.jpg"
        try:
            props_file.write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
            cmd = ["npx", "remotion", "still", "src/index.ts", "MahaSparkThumbnail", str(out),
                   f"--props=public/{props_file.name}", "--image-format=jpeg", "--jpeg-quality=88"]
            if subprocess.run(cmd, cwd=REMOTION_DIR).returncode == 0 and out.exists():
                made.append(out)
        except Exception as exc:  # noqa: BLE001
            print(f"⚠️ Thumbnail '{style}' failed: {exc}")
    if made:
        print(f"🖼️ Thumbnails: {', '.join(p.name for p in made)} in {THUMB_DIR} (the first one is uploaded)")
    return made
