"""The white-panel news frame for reels and Shorts (owner's own artwork in ``remotion/public/frames/``).

Off by default. ``NEWS_FRAME=1`` (repository VARIABLE) makes ``story["frame"] = "news"``; Remotion then draws the frame
picture (logo and the "मुख्य बातमी" tab are part of it) and puts the headline, the context line, the key-figure graphic and
the captions inside it. Anything else keeps the animated studios. The book promotion stays on every video (the cover chip
and a price strip, see ``remotion/src/NewsFrame.tsx``).
"""

from __future__ import annotations

from config import ROOT, get_env_value

FRAME_FILES = ("frames/news-landscape.jpg", "frames/news-portrait.jpg")


def enabled() -> bool:
    if (get_env_value("NEWS_FRAME", "") or "").strip().lower() not in ("1", "true", "yes", "on"):
        return False
    return all((ROOT / "remotion" / "public" / f).exists() for f in FRAME_FILES)  # never switch on without the artwork


def attach(story: dict) -> dict:
    """Set (or, when off, remove) ``frame`` on a story dict and return it."""
    if enabled():
        story["frame"] = "news"
    else:
        story.pop("frame", None)
    return story
