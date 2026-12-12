"""The white-panel news frame for reels and Shorts (owner's own artwork in ``remotion/public/frames/``).

Off by default. ``NEWS_FRAME=1`` (repository VARIABLE) makes ``story["frame"] = "news"``; Remotion then draws the frame
picture (logo and the "मुख्य बातमी" tab are part of it) and puts the headline, the context line, the key-figure graphic and
the captions inside it. Anything else keeps the animated studios. The book promotion stays on every video (the cover chip
and a price strip, see ``remotion/src/NewsFrame.tsx``).
"""

from __future__ import annotations

import zlib

from config import ROOT, get_env_value

FRAME_FILES = ("frames/news-landscape.jpg", "frames/news-portrait.jpg")
VARIANTS = ("red", "blue", "green", "saffron", "purple")  # red = the original artwork; the rest come from scripts/make_frame_variants.py
# Colour by kind of story (editorial_engine.story_type); anything else rotates by a hash of the story.
TYPE_VARIANT = {
    "crime": "red", "politics": "blue", "government": "purple", "agri": "green", "health": "green",
    "sports": "saffron", "business": "saffron", "weather": "blue", "world": "blue",
}


def enabled() -> bool:
    if (get_env_value("NEWS_FRAME", "") or "").strip().lower() not in ("1", "true", "yes", "on"):
        return False
    return all((ROOT / "remotion" / "public" / f).exists() for f in FRAME_FILES)  # never switch on without the artwork


def variant_for(kind: str = "", seed: str = "") -> str:
    """The colour of the frame: by story kind, else rotating by ``seed``. A missing variant file falls back to red."""
    name = TYPE_VARIANT.get(kind) or VARIANTS[zlib.crc32(("frame" + str(seed)).encode("utf-8")) % len(VARIANTS)]
    if name != "red" and not all((ROOT / "remotion" / "public" / f.replace(".jpg", f"-{name}.jpg")).exists() for f in FRAME_FILES):
        return "red"
    return name


def attach(story: dict) -> dict:
    """Set (or, when off, remove) ``frame`` / ``frame_variant`` on a story dict and return it."""
    if enabled():
        story["frame"] = "news"
        seed = " ".join(s.get("headline", "") for s in story.get("scenes", []))
        story["frame_variant"] = variant_for(str(story.get("story_type", "")), seed)
    else:
        story.pop("frame", None)
        story.pop("frame_variant", None)
    return story


def attach_bulletin(props: dict) -> dict:
    """The same for a bulletin: one steady frame, colour from a hash of its headlines."""
    if enabled():
        props["frame"] = "news"
        props["frame_variant"] = variant_for("", " ".join(i.get("headline", "") for i in props.get("items", [])))
    else:
        props.pop("frame", None)
        props.pop("frame_variant", None)
    return props
